"""Fit a value network using targets from two-piece search.

Use a separate file for the candidate. Frozen benchmark weights are never overwritten.
See training/README.md for the fitting procedure and its limits.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch

from fallgorithm import AGENTS, CONFIG, ROOT, Limits, native, check_taps

TETRIS_18 = 1200 * 19
CELLS = native.WIDTH * 20
INPUTS = CELLS + native.BOARD_FEATURES + 4 + 1 + 1 + 7
KEYS = ("columns", "lines", "drought", "last", "features")
LATE_FROM = 320
# Calibration multiplier for the shared late network at 20 Hz.
LATE_SCALE = 0.24779340496521382


def speed_band(lines: torch.Tensor, start_level: int = 18) -> torch.Tensor:
    """0 for the start level, 1 for 19-28, 2 for 29-38, 3 for 39+ (start level 18 only)."""
    if start_level != 18:
        raise ValueError("the speed bands are written for start level 18")
    return (lines >= 130).long() + (lines >= 230).long() + (lines >= 330).long()


def inputs(columns: torch.Tensor, features: torch.Tensor, lines: torch.Tensor,
           drought: torch.Tensor, last: torch.Tensor, line_cap: int) -> torch.Tensor:
    """The network's INPUTS numbers per board, as float32 (unnormalised)."""
    n = len(columns)
    every = torch.arange(n, device=columns.device)
    rows = torch.arange(20, device=columns.device)
    cells = (columns.long()[:, :, None] >> rows) & 1  # board, column, row
    out = torch.zeros(n, INPUTS, device=columns.device)
    out[:, :CELLS] = cells.transpose(1, 2).reshape(n, CELLS).float()
    at = CELLS + native.BOARD_FEATURES
    out[:, CELLS:at] = features.float()
    out[every, at + speed_band(lines.long())] = 1.0
    out[:, at + 4] = (line_cap - lines.float()).clamp(min=0) / 100
    out[:, at + 5] = drought.float()
    piece = last.long()
    known = piece >= 0
    out[every[known], at + 6 + piece[known]] = 1.0
    return out


class ValueNet(torch.nn.Module):
    """INPUTS (or ``inputs``) -> hidden -> hidden2 -> 1 with ReLUs, inputs normalised by
    fixed numbers."""

    def __init__(self, hidden: int, hidden2: int, mean: torch.Tensor, std: torch.Tensor,
                 inputs: int = INPUTS):
        super().__init__()
        self.register_buffer("mean", mean)
        self.register_buffer("std", std)
        self.layers = torch.nn.Sequential(
            torch.nn.Linear(inputs, hidden), torch.nn.ReLU(), torch.nn.Linear(hidden, hidden2),
            torch.nn.ReLU(), torch.nn.Linear(hidden2, 1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.layers((x - self.mean) / self.std).squeeze(1)


def export(model: ValueNet, path: Path, magic: int = 0x30323046) -> str:
    """The weights as native/net.hpp reads them, normalisation folded into the first
    layer: a header of int32 (``magic``, the inputs, hidden, hidden2), then float32
    first-layer rows (one per input), its biases, the second layer's rows (one per output),
    its biases, the output weights and bias. Returns the file's sha256."""
    first, _, second, _, third = model.layers
    with torch.no_grad():
        w1 = (first.weight / model.std).double()  # hidden x INPUTS
        b1 = first.bias.double() - (w1 * model.mean.double()).sum(1)
        parts = [w1.T, b1, second.weight.double(), second.bias.double(),
                 third.weight.double().squeeze(0), third.bias.double()]
    header = np.array([magic, first.in_features, first.out_features, second.out_features],
                      np.int32)
    data = header.tobytes() + b"".join(p.float().cpu().numpy().astype("<f4").tobytes()
                                       for p in parts)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def read_export(path: Path, magic: int = 0x30323046, inputs: int = INPUTS) -> ValueNet:
    """A ValueNet with an exported file's weights (mean 0, std 1: folded)."""
    data = path.read_bytes()
    found, n_in, hidden, hidden2 = np.frombuffer(data[:16], "<i4")
    if found != magic or n_in != inputs:
        raise ValueError(f"{path} is not a network for these inputs")
    numbers = torch.from_numpy(np.frombuffer(data[16:], "<f4").copy())
    model = ValueNet(int(hidden), int(hidden2), torch.zeros(inputs), torch.ones(inputs), inputs)
    first, _, second, _, third = model.layers
    sizes = [inputs * hidden, hidden, hidden * hidden2, hidden2, hidden2, 1]
    if sum(sizes) != len(numbers):
        raise ValueError(f"{path} has the wrong length")
    chunks = torch.split(numbers, sizes)
    with torch.no_grad():
        first.weight.copy_(chunks[0].reshape(inputs, hidden).T)
        first.bias.copy_(chunks[1])
        second.weight.copy_(chunks[2].reshape(hidden2, hidden))
        second.bias.copy_(chunks[3])
        third.weight.copy_(chunks[4].reshape(1, hidden2))
        third.bias.copy_(chunks[5])
    return model


def _batch_inputs(t: dict[str, Any], index: torch.Tensor, line_cap: int) -> torch.Tensor:
    return inputs(t["columns"][index], t["features"][index], t["lines"][index],
                  t["drought"][index], t["last"][index], line_cap)


def _boards(rows: np.ndarray) -> dict[str, np.ndarray]:
    w = native.WIDTH
    return {"columns": rows[:, :w].astype(np.uint32), "lines": rows[:, w].astype(np.int16),
            "drought": rows[:, w + 2].astype(np.int16), "last": rows[:, w + 3].astype(np.int8),
            "features": rows[:, w + 4:].astype(np.int16)}


def _tensors(boards: dict[str, np.ndarray], target: np.ndarray, device: str) -> dict[str, Any]:
    t = {key: torch.from_numpy(boards[key].astype(np.int32 if key == "columns"
                                                  else boards[key].dtype)).to(device)
         for key in KEYS}
    t["target"] = torch.from_numpy(target.astype(np.float32)).to(device)
    return t


def _fit(model: ValueNet, t: dict[str, Any], settings: dict[str, Any],
         line_cap: int) -> list[dict[str, Any]]:
    n = len(t["lines"])
    steps = settings["epochs"] * n // settings["batch"]
    optimiser = torch.optim.Adam(model.parameters(), lr=settings["lr"])
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimiser, settings["lr"], total_steps=steps)
    log, tick = [], time.time()
    model.train()
    for step in range(steps):
        index = torch.randint(n, (settings["batch"],), device=t["lines"].device)
        loss = torch.nn.functional.mse_loss(model(_batch_inputs(t, index, line_cap)),
                                            t["target"][index])
        optimiser.zero_grad(set_to_none=True)
        loss.backward()
        optimiser.step()
        schedule.step()
        if (step + 1) % max(1, steps // 5) == 0:
            log.append({"step": step + 1, "loss": round(loss.item(), 4),
                        "seconds": round(time.time() - tick, 1)})
            print(log[-1], file=sys.stderr, flush=True)
    model.eval()
    return log


def handover_returns(backup: np.ndarray, data: dict[str, np.ndarray], lam: float,
                     late_from: int = LATE_FROM) -> np.ndarray:
    """Each board's lambda-return along its own game, in Tetrises at level 18, for the
    boards below ``late_from`` lines (in order); ``backup`` holds every board's backup, and
    for a hand-over board (``late_from`` or more, at most one per game, its last) the
    late network's backup A_h, which ends the chain there:
    G_t = (1 - lam) B_t + lam (points until the next board + G_{t+1}), with G_h = A_h, and
    after a game's last board the rest of its points (G = 0 once it is over)."""
    points = data["score"].astype(np.float64) / TETRIS_18
    final = data["final"].astype(np.float64) / TETRIS_18
    lines, game = data["lines"], data["game"]
    out = np.zeros(len(backup))
    for t in range(len(backup) - 1, -1, -1):
        if lines[t] >= late_from:
            out[t] = backup[t]
            continue
        if t == len(backup) - 1 or game[t + 1] != game[t]:
            step, following = final[t] - points[t], 0.0
        else:
            step, following = points[t + 1] - points[t], out[t + 1]
        out[t] = (1 - lam) * backup[t] + lam * (step + following)
    return out[lines < late_from]


def collect(agent, seed, band):
    """Keep the first board in the next band as the endpoint for returns."""
    spec = AGENTS[agent]
    limits = Limits(tap_hz=spec["hz"], reaction_ms=300)
    nets = {k: (ROOT / "weights" / v).read_bytes() for k, v in spec["weights"].items()}
    lo, hi = {"early": (0, 230), "mid": (230, 320), "late": (320, 1000)}[band]
    game, raw = native.play_game(
        nets["early"], CONFIG["game"], seed, mid=nets["mid"], mid_from_lines=230,
        late=nets["late"], late_from_lines=LATE_FROM,
        line_cap=CONFIG["line_cap"], frame_cap=CONFIG["frame_cap"], limits=limits,
        explore=0.005, explore_from_lines=lo,
        explore_to_lines=hi, explore_seed=seed, dump=True, **CONFIG["search"])
    check_taps(game["inputs"], limits.tap_interval)
    rows = np.frombuffer(raw, np.int32).reshape(-1, native.DUMP_STRIDE)
    rows = rows[rows[:, native.WIDTH] >= lo]
    crossed = np.flatnonzero(rows[:, native.WIDTH] >= hi)
    if crossed.size:
        rows = rows[:crossed[0] + 1]
    if not len(rows):
        return None
    return rows, game["score"]


def targets(rows, final, teacher, successor, split, interval, rng):
    """Back up the played boards and children with a common scale at the boundary."""
    cfg = dict(line_cap=430, start_level=18, double_killscreen=True, tap_interval=interval)

    def bootstrap(batch):
        values = np.zeros(len(batch))
        below = batch[:, native.WIDTH] < split
        for mask, net in ((below, teacher), (~below, successor)):
            if mask.any():
                values[mask] = native.backup2_values(net, batch[mask].tobytes(), k=4, **cfg)
        if split == LATE_FROM and interval == 3:
            values[~below] = np.maximum(0, LATE_SCALE * values[~below])
        return values / TETRIS_18

    played = rows[rows[:, native.WIDTH] < split]
    data = dict(score=rows[:, native.WIDTH + 1], final=np.full(len(rows), final),
                lines=rows[:, native.WIDTH], game=np.zeros(len(rows)))
    goals = handover_returns(bootstrap(rows), data, 0.95, split)
    sample = played[rng.random(len(played)) < 1 / 3]
    if not len(sample):
        return played, goals
    _, raw = native.backup_values(teacher, sample.tobytes(), children=True, **cfg)
    kids = np.frombuffer(raw, np.int32).reshape(-1, native.DUMP_STRIDE)
    kids = kids[kids[:, native.WIDTH] >= 0]
    return np.concatenate([played, kids]), np.concatenate([goals, bootstrap(kids)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("agent", choices=AGENTS)
    parser.add_argument("band", choices=["early", "mid", "late"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--seeds", nargs="+", type=int, required=True)
    parser.add_argument("--rng", type=int, default=23)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        parser.error("choose a new output path")
    if args.band == "late" and args.agent == "20hz":
        parser.error("the shared late network is trained at 30 Hz with 30hz")
    if len(set(args.seeds)) != len(args.seeds) or any(not 0 <= n <= 65535 for n in args.seeds):
        parser.error("supply distinct 16-bit training seeds")
    spec = AGENTS[args.agent]
    previous = ROOT / "weights" / spec["weights"][args.band]
    split, next_band = {"early": (230, "mid"), "mid": (320, "late"), "late": (1000, "late")}[args.band]
    successor = (ROOT / "weights" / spec["weights"][next_band]).read_bytes()
    rng = np.random.default_rng(args.rng)
    samples = []
    for seed in args.seeds:
        game = collect(args.agent, seed, args.band)
        if game is not None:
            samples.append(targets(*game, previous.read_bytes(), successor, split, 60 // spec["hz"], rng))
    if not samples:
        parser.error("no games reached this band")
    rows, goals = (np.concatenate(parts) for parts in zip(*samples))
    torch.manual_seed(args.rng)
    model = read_export(previous).to(args.device)
    data = _tensors(_boards(rows), goals, args.device)
    # Reduce the batch for tiny reproduction runs so the 1-cycle schedule has enough steps.
    settings = dict(batch=min(4096, max(1, len(rows) // 8)), epochs=3, lr=0.0003)
    _fit(model, data, settings, 430)
    print(f"{len(rows)} training positions, SHA-256 {export(model, args.output)}")


if __name__ == "__main__":
    main()
