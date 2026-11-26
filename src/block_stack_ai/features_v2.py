"""FeatureSet V2 (Experiment 055, predeclared.md section 4): 336 inputs per board, computed
vectorised in numpy from cache rows ``(columns, lines, drought, last)``.

A stored column is a 20-bit visible mask whose bit 0 is the TOP visible row (no hidden-row
bits). ``filled(y, c)`` has ``y = 0`` the bottom row: ``(columns[c] >> (19 - y)) & 1``.
Column height ``h[c]`` is one more than the highest filled ``y`` (0 for an empty column).
Walls count as height 20. Native columns carry two hidden rows, so a native column is the
visible mask shifted left by 2 (``experiment044._settled_row`` stores them shifted back).

Groups, in order (``OFFSETS``): cells 200, per-column 60 (``6 * c + k``), surface
differences 18, globals 16, best-well one-hot 10, reach deficit 10, context 22 = 336.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import numpy as np

from . import native

WIDTH, ROWS = 10, 20
START_LEVEL, LINE_CAP = 18, 430
LEVELS = tuple(range(18, 30))  # the reach-ceiling table's levels
REACH_PIECES = ("J", "L", "S", "T", "Z")
KNOTS = (0, 5, 10, 20, 40, 70, 110, 200, 300, 430)
GLOBAL_NAMES = (
    "total_holes", "hole_rows", "total_hole_depth", "agg_height_all",
    "agg_height_ex_best_well", "bumpiness_ex_best_well", "max_height", "mid_max_height",
    "row_trans", "best_well_depth", "best_well_reserve", "pits_ex_best_well", "rows_with_9",
    "rows_with_8", "checkerboard_parity", "overhang_cells")
GROUPS = (("cells", 200), ("per_column", 60), ("surface_diffs", 18), ("globals", 16),
          ("best_well", 10), ("reach_deficit", 10), ("context", 22))
OFFSETS: dict[str, tuple[int, int]] = {}
_at = 0
for _name, _size in GROUPS:
    OFFSETS[_name] = (_at, _at + _size)
    _at += _size
DIM = _at
assert DIM == 336
CHUNK = 100_000


# ---------------------------------------------------------------- the reach-ceiling table

def _flat(h: int) -> tuple[int, ...]:
    """Native columns of the flat board filling every cell with ``y < h`` in all ten
    columns (visible bit ``19 - y`` per filled row, then two hidden rows)."""
    visible = ((1 << h) - 1) << (ROWS - h) if h else 0
    return (visible << 2,) * WIDTH


def _flat_occupancy(columns: tuple[int, ...], piece: str, period: int, rows: int,
                    literal: bool = False) -> np.ndarray:
    """Which columns some reachable placement of ``piece`` on ``columns`` occupies.

    The placements are the native reach on the flat board. The flat board has every cell
    below ``h`` filled, so its rows are FULL and ``native.settle`` on it clears them, which
    changes every column (the literal reading of predeclared.md section 4: every column
    "occupied" whenever any placement exists, ``literal=True``). By default the same
    placement ``(orientation, x, y)`` is settled on an EMPTY board instead, where one piece
    clears nothing, and the columns that differ from empty are the occupied ones."""
    found = np.zeros(WIDTH, bool)
    empty = (0,) * WIDTH
    for orientation, x, y, _ in native.reachable(columns, piece, native.Flight(),
                                                 period=period, rows=rows, interval=3):
        if literal:
            settled, _ = native.settle(columns, piece, orientation, x, y)
            found |= np.array([a != b for a, b in zip(settled, columns)])
        else:
            settled, _ = native.settle(empty, piece, orientation, x, y)
            found |= np.array([a != 0 for a in settled])
    return found


def _ceiling(literal: bool) -> np.ndarray:
    """``[level - 18, column]``: the largest flat height ``h`` (0..19) at which each of J,
    L, S, T and Z has a reachable placement (native reach from the spawn at the level's
    gravity, tap interval 3) occupying that column; -1 if even ``h = 0`` fails."""
    table = np.full((len(LEVELS), WIDTH), -1, np.int16)
    for i, level in enumerate(LEVELS):
        period, rows = native.gravity(level, native.DOUBLE_KILLSCREEN)
        for h in range(ROWS):
            columns = _flat(h)
            every = np.ones(WIDTH, bool)
            for piece in REACH_PIECES:
                every &= _flat_occupancy(columns, piece, period, rows, literal)
            table[i, every] = h  # h ascends, so the last success is the largest
    return table


@lru_cache(maxsize=1)
def ceiling_table() -> np.ndarray:
    """The reach-ceiling table used by the features (see ``_flat_occupancy``)."""
    return _ceiling(False)


@lru_cache(maxsize=1)
def literal_ceiling_table() -> np.ndarray:
    """The table under the literal reading (settle on the full-row flat board), kept as
    evidence: it is 18 for every column and level."""
    return _ceiling(True)


def ceiling_record() -> dict[str, list[int]]:
    table = ceiling_table()
    return {str(level): table[i].tolist() for i, level in enumerate(LEVELS)}


@lru_cache(maxsize=1)
def _level_of_lines() -> np.ndarray:
    return np.array([native.level_for_lines(L, START_LEVEL) for L in range(LINE_CAP + 600)],
                    np.int16)


def level_of(lines: np.ndarray) -> np.ndarray:
    table = _level_of_lines()
    return table[np.clip(np.asarray(lines).astype(np.int64), 0, len(table) - 1)]


# ---------------------------------------------------------------- hats

def hats(lines_left: np.ndarray) -> np.ndarray:
    """The 8 triangular hats over ``lines_left`` centred at knots 5, 10, 20, 40, 70, 110,
    200, 300: 1 at the knot, falling linearly to 0 at the neighbouring knots in KNOTS."""
    x = np.asarray(lines_left, np.float64)[:, None]
    low = np.array(KNOTS[0:8], np.float64)
    mid = np.array(KNOTS[1:9], np.float64)
    high = np.array(KNOTS[2:10], np.float64)
    rising = (x - low) / (mid - low)
    falling = (high - x) / (high - mid)
    return np.clip(np.minimum(rising, falling), 0.0, 1.0)


# ---------------------------------------------------------------- the features

def _chunk(columns: np.ndarray, lines: np.ndarray, drought: np.ndarray, last: np.ndarray,
           ceiling: np.ndarray) -> np.ndarray:
    n = len(columns)
    out = np.zeros((n, DIM), np.float32)
    y = np.arange(ROWS)
    bits = ((columns.astype(np.int64)[:, None, :] >> (ROWS - 1 - y)[None, :, None]) & 1
            ).astype(np.int8)  # (n, y, c)
    yy = y[None, :, None]
    h = ((yy + 1) * bits).max(axis=1).astype(np.int64)  # (n, 10)
    below = yy < h[:, None, :]
    hole = (bits == 0) & below  # (n, y, c)
    holes = hole.sum(axis=1)  # (n, 10)
    lowest = np.where(hole, yy, ROWS + 1).min(axis=1)
    hole_depth = ((bits == 1) & (yy > lowest[:, None, :])).sum(axis=1)
    padded = np.concatenate([np.ones((n, 1, WIDTH), np.int8), bits,
                             np.zeros((n, 1, WIDTH), np.int8)], axis=1)
    col_trans = (padded[:, 1:] != padded[:, :-1]).sum(axis=1)
    wall = np.full((n, 1), ROWS, np.int64)
    hp = np.concatenate([wall, h, wall], axis=1)
    well = np.maximum(0, np.minimum(hp[:, :-2], hp[:, 2:]) - h)  # well_depth_at
    rowcount = bits.sum(axis=2)  # (n, y)
    nine = np.concatenate([np.zeros((n, 1), np.int64), np.cumsum(rowcount == 9, axis=1)],
                          axis=1)  # nine[:, k] = rows y < k with exactly 9 filled
    top = np.minimum(h + 3, ROWS - 1)
    reserve = (np.take_along_axis(nine, top + 1, 1) - np.take_along_axis(nine, h, 1))
    reserve = np.maximum(reserve, 0)

    a, b = OFFSETS["cells"]
    out[:, a:b] = bits.reshape(n, ROWS * WIDTH)  # index 10 * y + c
    a, _ = OFFSETS["per_column"]
    for k, values in enumerate((h, holes, hole_depth, col_trans, well, reserve)):
        out[:, a + k:a + 6 * WIDTH:6] = values

    d = h[:, 1:] - h[:, :-1]
    a, _ = OFFSETS["surface_diffs"]
    out[:, a:a + 9] = np.clip(d, -4, 4)
    out[:, a + 9:a + 18] = np.abs(d)

    best = well.argmax(axis=1)  # lowest column on ties
    best_depth = well[np.arange(n), best]
    active = best_depth >= 2
    onehot = np.zeros((n, WIDTH), np.float32)
    onehot[np.arange(n)[active], best[active]] = 1.0
    keep = ~(onehot > 0)  # columns that stay in the _ex_best_well sums
    pair_keep = keep[:, :-1] & keep[:, 1:]  # pairs not touching b
    row_in = yy[:, :, 0] < h.max(axis=1)[:, None]  # rows y < max_height
    rows_padded = np.concatenate([np.ones((n, ROWS, 1), np.int8), bits.transpose(0, 1, 2),
                                  np.ones((n, ROWS, 1), np.int8)], axis=2)
    row_trans = ((rows_padded[:, :, 1:] != rows_padded[:, :, :-1]).sum(axis=2) * row_in
                 ).sum(axis=1)
    sign = np.where((y[:, None] + np.arange(WIDTH)[None, :]) % 2 == 0, 1, -1)
    neighbour = np.minimum(hp[:, :-2], hp[:, 2:])  # walls are height 20: never <= y
    overhang = (hole & (neighbour[:, None, :] <= yy)).sum(axis=(1, 2))
    best_reserve = np.where(active, reserve[np.arange(n), best], 0)
    g = np.stack([
        holes.sum(1), hole.any(axis=2).sum(1), hole_depth.sum(1), h.sum(1),
        (h * keep).sum(1), (np.abs(d) * pair_keep).sum(1), h.max(1), h[:, 3:7].max(1),
        row_trans, best_depth, best_reserve, ((well >= 3) & keep).sum(1),
        (rowcount == 9).sum(1), (rowcount == 8).sum(1), (bits * sign[None]).sum(axis=(1, 2)),
        overhang], axis=1)
    a, b = OFFSETS["globals"]
    out[:, a:b] = g
    a, b = OFFSETS["best_well"]
    out[:, a:b] = onehot

    level = np.clip(level_of(lines), LEVELS[0], LEVELS[-1])
    deficit = np.maximum(0, h - ceiling[level - LEVELS[0]])
    a, b = OFFSETS["reach_deficit"]
    out[:, a:b] = deficit

    a, b = OFFSETS["context"]
    lvl = level_of(lines)
    band = (lvl >= 19).astype(int) + (lvl >= 29) + (lvl >= 39)
    out[np.arange(n), a + band] = 1.0
    left = LINE_CAP - np.asarray(lines, np.float64)
    out[:, a + 4] = left / 100
    out[:, a + 5:a + 13] = hats(left)
    dr = np.asarray(drought, np.float64)
    out[:, a + 13] = dr / 10
    out[:, a + 14] = dr >= 12
    last = np.asarray(last).astype(np.int64)
    known = last >= 0
    out[np.arange(n)[known], a + 15 + last[known]] = 1.0
    return out


def features(columns: np.ndarray, lines: np.ndarray, drought: np.ndarray, last: np.ndarray,
             ceiling: np.ndarray | None = None) -> np.ndarray:
    """FeatureSet V2 of ``n`` boards as float32 ``(n, 336)``. ``columns`` is ``(n, 10)``
    visible masks (bit 0 the top row), ``lines``, ``drought`` and ``last`` are ``(n,)``
    (``last`` -1 for none). ``ceiling`` is the reach-ceiling table (built from the native
    reach by default)."""
    columns = np.asarray(columns)
    lines, drought, last = (np.asarray(x) for x in (lines, drought, last))
    n = len(columns)
    if columns.shape != (n, WIDTH) or not (len(lines) == len(drought) == len(last) == n):
        raise ValueError("columns must be (n, 10) with one lines, drought and last per row")
    if n and (columns.astype(np.int64) >> ROWS).any():
        raise ValueError("a column has bits above the 20 visible rows")
    if ceiling is None:
        ceiling = ceiling_table()
    out = np.empty((n, DIM), np.float32)
    for start in range(0, n, CHUNK):
        s = slice(start, min(start + CHUNK, n))
        out[s] = _chunk(columns[s], lines[s], drought[s], last[s], ceiling)
    return out


def group_slices() -> dict[str, slice]:
    return {name: slice(a, b) for name, (a, b) in OFFSETS.items()}


def describe() -> dict[str, Any]:
    return {"dim": DIM, "offsets": {k: list(v) for k, v in OFFSETS.items()},
            "globals": list(GLOBAL_NAMES)}
