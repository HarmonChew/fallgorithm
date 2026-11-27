"""056a's fixed-format CPU value network, QAT, and native offline evaluator."""

from __future__ import annotations

import ctypes as C
from functools import lru_cache

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from . import features_v2 as fv2, native
from .experiment055_fit import hl_readout

SPARSE = 691
CONTEXT = 32
DIM = SPARSE + CONTEXT
CAP = 430
BAND_STARTS = (0, 130, 230, 330)
MAGIC = 0x45554E4E
W_SCALE = 64
A_SCALE = 127


def bands(lines: np.ndarray) -> np.ndarray:
    return np.searchsorted(BAND_STARTS[1:], lines, side="right")


@lru_cache(maxsize=1)
def ceilings() -> np.ndarray:
    table = np.full((4, 10), -1, np.int8)
    for band, level in enumerate((18, 19, 29, 39)):
        period, rows = native.gravity(level, native.DOUBLE_KILLSCREEN)
        for height in range(20):
            board = fv2._flat(height)
            every = np.ones(10, bool)
            for piece in fv2.REACH_PIECES:
                every &= fv2._flat_occupancy(board, piece, period, rows)
            table[band, every] = height
    return table


@lru_cache(maxsize=1)
def stage_bytes() -> np.ndarray:
    lines = np.arange(CAP + 1)
    left = CAP - lines
    stage = np.zeros((len(lines), CONTEXT), np.uint8)
    stage[lines, bands(lines)] = A_SCALE
    stage[:, 4] = np.floor(left * A_SCALE / CAP + 0.5)
    stage[:, 5:13] = np.floor(fv2.hats(left) * A_SCALE + 0.5)
    return stage


def features(boards: dict[str, np.ndarray]) -> np.ndarray:
    """One byte per feature, with binary sparse slots and 0–127 context."""
    n = len(boards["lines"])
    out = np.zeros((n, DIM), np.uint8)
    columns = boards["columns"]
    y, c = np.arange(20), np.arange(10)
    ceiling = ceilings()
    for begin in range(0, n, 32_768):
        end = min(begin + 32_768, n)
        part = out[begin:end]
        lines = boards["lines"][begin:end].astype(np.int32)
        drought = boards["drought"][begin:end].astype(np.int32)
        last = boards["last"][begin:end].astype(np.int32)

        cells = (columns[begin:end, None, :] >> (19 - y)[None, :, None]) & 1
        part[:, :200] = cells.reshape(len(part), 200)
        h = ((y + 1)[None, :, None] * cells).max(axis=1)
        holes = h - cells.sum(axis=1)
        shift = np.clip(np.diff(h, axis=1), -4, 4) + 4
        fill = cells.sum(axis=2)
        near = np.concatenate((np.zeros((len(part), 1), np.int64),
                               np.cumsum(fill == 9, axis=1)), axis=1)
        reserve = (np.take_along_axis(near, np.minimum(h + 4, 20), axis=1)
                   - np.take_along_axis(near, h, axis=1))
        deficit = np.clip(h - ceiling[bands(lines)], 0, 3)

        rows = np.arange(len(part))
        part[rows[:, None], 200 + 21 * c + h] = 1
        part[rows[:, None], 410 + 9 * c[:-1] + shift] = 1
        part[rows[:, None], 491 + 5 * c + reserve] = 1
        part[rows[:, None], 541 + 5 * c + np.minimum(holes, 4)] = 1
        part[:, 591:651:3] = fill == 9
        part[:, 592:651:3] = fill == 8
        part[:, 593:651:3] = fill == 0
        part[rows[:, None], 651 + 4 * c + deficit] = 1

        part[:, SPARSE:] = stage_bytes()[np.minimum(lines, CAP)]
        part[:, SPARSE + 13] = (np.minimum(drought, 64) * A_SCALE + 32) // 64
        part[:, SPARSE + 14] = (drought >= 12) * A_SCALE
        known = last >= 0
        part[rows[known], SPARSE + 15 + last[known]] = A_SCALE
    return out


def round_up(x: torch.Tensor) -> torch.Tensor:
    """Nearest integer, with an exact half rounded towards positive infinity."""
    return torch.floor(x + 0.5)


def ste_round(x: torch.Tensor) -> torch.Tensor:
    return x + (round_up(x) - x).detach()


def weight_units(weights: torch.Tensor) -> torch.Tensor:
    return (weights * W_SCALE).clamp(-127, 127)


class Nnue(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.first = nn.Linear(DIM, 512)
        self.second = nn.Linear(512, 64)
        self.third = nn.Linear(64, 64)
        self.output = nn.Linear(64, 51)

    def forward(self, x: torch.Tensor, *, quantized: bool = True) -> torch.Tensor:
        sparse, context = x[:, :SPARSE], x[:, SPARSE:]
        if not quantized:
            unit_input = torch.cat((sparse, context / A_SCALE), dim=1)
            h1 = self.first(unit_input).clamp(0, 1)
            h2 = self.second(h1).clamp(0, 1)
            h3 = self.third(h2).clamp(0, 1)
            return self.output(h3)

        w1 = ste_round(weight_units(self.first.weight))
        sparse_sum = F.linear(sparse, w1[:, :SPARSE], ste_round(self.first.bias * W_SCALE))
        context_sum = ste_round(F.linear(context, w1[:, SPARSE:]) / A_SCALE)
        h = ste_round((sparse_sum + context_sum).clamp(0, W_SCALE) * (A_SCALE / W_SCALE))
        for layer in (self.second, self.third):
            w = ste_round(weight_units(layer.weight))
            bias = ste_round(layer.bias * (W_SCALE * A_SCALE))
            h = ste_round((F.linear(h, w, bias) / W_SCALE).clamp(0, A_SCALE))
        return self.output(h / A_SCALE)


def export(model: Nnue, baseline: np.ndarray) -> bytes:
    """Fixed-width NNUE-V1 binary, little endian."""
    def data(tensor: torch.Tensor, dtype: str) -> bytes:
        return tensor.detach().numpy().astype(dtype).tobytes()

    def dense(layer: nn.Linear) -> bytes:
        weights = round_up(weight_units(layer.weight))
        packed = weights.reshape(64, -1, 4).permute(1, 0, 2)
        bias = round_up(layer.bias * (W_SCALE * A_SCALE))
        return data(packed, "i1") + data(bias, "<i4")

    return b"".join((
        MAGIC.to_bytes(4, "little"), ceilings().tobytes(), stage_bytes().tobytes(),
        baseline.astype("<f4").tobytes(),
        data(round_up(weight_units(model.first.weight)).T, "i1"),
        data(round_up(model.first.bias * W_SCALE), "<i4"),
        dense(model.second), dense(model.third),
        data(model.output.weight.T, "<f4"), data(model.output.bias, "<f4"),
    ))


@torch.no_grad()
def values(model: Nnue, baseline: np.ndarray, x: np.ndarray, lines: np.ndarray, *,
           quantized: bool) -> np.ndarray:
    outputs = []
    for begin in range(0, len(x), 16_384):
        xb = torch.from_numpy(x[begin:begin + 16_384]).float()
        outputs.append(hl_readout(model(xb, quantized=quantized)).numpy())
    return baseline[np.minimum(lines, CAP)].astype(np.float32) + np.concatenate(outputs)


def board_rows(boards: dict[str, np.ndarray]) -> np.ndarray:
    w = native.WIDTH
    rows = np.zeros((len(boards["lines"]), native.DUMP_STRIDE), np.int32)
    rows[:, :w] = boards["columns"]
    rows[:, w] = boards["lines"]
    rows[:, w + 2] = boards["drought"]
    rows[:, w + 3] = boards["last"]
    return rows


@lru_cache(maxsize=1)
def _api() -> C.CDLL:
    lib = native.load()
    lib.fn_nnue_has_vnni.argtypes = []
    lib.fn_nnue_has_vnni.restype = C.c_int
    p_rows = C.POINTER(C.c_int32)
    lib.fn_nnue_values.argtypes = [
        C.c_char_p, C.c_int, p_rows, C.c_int, C.c_int,
        C.POINTER(C.c_float), C.POINTER(C.c_uint8),
    ]
    lib.fn_nnue_values.restype = C.c_int
    lib.fn_nnue_bench.argtypes = [
        C.c_char_p, C.c_int, p_rows, C.c_int, C.c_int, C.c_int, C.c_int,
        C.POINTER(C.c_double), C.POINTER(C.c_double),
    ]
    lib.fn_nnue_bench.restype = C.c_int
    return lib


def has_vnni() -> bool:
    return bool(_api().fn_nnue_has_vnni())


def _dump_rows(rows: np.ndarray) -> np.ndarray:
    if rows.ndim != 2 or rows.shape[1] != native.DUMP_STRIDE:
        raise ValueError("NNUE expects two-dimensional native dump rows")
    return np.ascontiguousarray(rows, np.int32)


def native_values(net: bytes, rows: np.ndarray, *, scalar: bool = False,
                  read_features: bool = False) -> tuple[np.ndarray, np.ndarray | None]:
    rows = _dump_rows(rows)
    val = np.empty(len(rows), np.float32)
    features = np.empty((len(rows), DIM), np.uint8) if read_features else None
    if _api().fn_nnue_values(
        net, len(net), rows.ctypes.data_as(C.POINTER(C.c_int32)), len(rows), int(scalar),
        val.ctypes.data_as(C.POINTER(C.c_float)),
        None if features is None else features.ctypes.data_as(C.POINTER(C.c_uint8)),
    ):
        raise native.NativeError("Invalid NNUE-V1 weights or dump rows")
    return val, features


def benchmark(net: bytes, rows: np.ndarray, *, quantized: bool, warmup: int,
              passes: int) -> tuple[float, float]:
    rows = _dump_rows(rows)
    ns, checksum = C.c_double(), C.c_double()
    if _api().fn_nnue_bench(
        net, len(net), rows.ctypes.data_as(C.POINTER(C.c_int32)), len(rows), int(quantized),
        warmup, passes, C.byref(ns), C.byref(checksum),
    ):
        raise native.NativeError("Could not benchmark the supplied weights and rows")
    return ns.value / 1_000, checksum.value
