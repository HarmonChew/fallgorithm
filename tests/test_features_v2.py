"""FeatureSet V2 (Experiment 055): hand-built boards with hand-computed expectations."""

import numpy as np
import pytest

from block_stack_ai import features_v2 as f, native


@pytest.fixture(scope="module", autouse=True)
def native_or_skip():
    try:
        native.load()
    except Exception as error:  # noqa: BLE001 - any missing or stale library
        pytest.skip(f"native library unavailable: {error}")


def grid(*rows_bottom_up: str) -> np.ndarray:
    """Columns ``(1, 10)`` from rows written bottom row first ('#' filled)."""
    cols = np.zeros(10, np.uint32)
    for y, row in enumerate(rows_bottom_up):
        assert len(row) == 10
        for c, ch in enumerate(row):
            if ch == "#":
                cols[c] |= 1 << (19 - y)  # bit 0 is the TOP visible row
    return cols[None]


def run(columns, lines=0, drought=0, last=-1) -> np.ndarray:
    return f.features(columns, np.array([lines]), np.array([drought]), np.array([last]))[0]


def part(x, group):
    a, b = f.OFFSETS[group]
    return x[a:b]


def per_column(x):
    return part(x, "per_column").reshape(10, 6)  # [column, k]


# board 1: columns 0-2 with holes; heights 3, 4, 3, then empty
def board_holes() -> np.ndarray:
    # col0: y0, y2 ; col1: y0, y1, y3 ; col2: y2
    return grid("##........",   # y0
                ".#........",   # y1
                "#.#.......",   # y2
                ".#........")   # y3


def board_well() -> np.ndarray:
    # y0-y5: columns 0-8 filled, column 9 empty; y6: column 0 only
    return grid(*(["#########."] * 6 + ["#........."]))


def board_tie() -> np.ndarray:
    # y0-y2: columns 1-8 filled; columns 0 and 9 are equal wells of depth 3
    return grid(*([".########."] * 3))


def test_dimension_and_group_offsets():
    assert f.DIM == 336
    assert f.OFFSETS == {"cells": (0, 200), "per_column": (200, 260),
                         "surface_diffs": (260, 278), "globals": (278, 294),
                         "best_well": (294, 304), "reach_deficit": (304, 314),
                         "context": (314, 336)}
    assert len(f.GLOBAL_NAMES) == 16
    assert run(board_holes()).shape == (336,) and run(board_holes()).dtype == np.float32
    assert f.features(np.zeros((0, 10), np.uint32), np.zeros(0), np.zeros(0),
                      np.zeros(0)).shape == (0, 336)


def test_empty_board():
    x = run(np.zeros((1, 10), np.uint32))
    assert not part(x, "cells").any() and not part(x, "best_well").any()
    assert not part(x, "reach_deficit").any()
    assert not part(x, "surface_diffs").any() and not part(x, "globals").any()
    # an empty column has one transition: the floor (filled) to its first empty cell
    assert per_column(x)[:, 3].tolist() == [1] * 10
    assert per_column(x)[:, [0, 1, 2, 4, 5]].sum() == 0


def test_cells_use_bottom_up_index_ten_y_plus_c():
    x = run(board_holes())
    cells = part(x, "cells")
    on = {(y, c) for y in range(20) for c in range(10) if cells[10 * y + c]}
    assert on == {(0, 0), (0, 1), (1, 1), (2, 0), (2, 2), (3, 1)}
    assert cells.sum() == 6


def test_per_column_geometry_with_holes():
    pc = per_column(run(board_holes()))
    # k: height, holes, hole_depth, col_trans, well_depth_at, well_reserve_at
    assert pc[0].tolist() == [3, 1, 1, 3, 1, 0]
    assert pc[1].tolist() == [4, 1, 1, 3, 0, 0]
    assert pc[2].tolist() == [3, 2, 1, 3, 0, 0]
    for c in range(3, 10):
        assert pc[c].tolist() == [0, 0, 0, 1, 0, 0]


def test_surface_diffs_clamped_then_absolute():
    x = run(board_holes())
    sd = part(x, "surface_diffs")
    assert sd[:9].tolist() == [1, -1, -3, 0, 0, 0, 0, 0, 0]
    assert sd[9:].tolist() == [1, 1, 3, 0, 0, 0, 0, 0, 0]
    sd = part(run(board_well()), "surface_diffs")
    assert sd[:9].tolist() == [-1, 0, 0, 0, 0, 0, 0, 0, -4]  # -6 clamped to -4
    assert sd[9:].tolist() == [1, 0, 0, 0, 0, 0, 0, 0, 6]  # the absolute value is not clamped


def test_globals_holes_board_all_sixteen():
    g = dict(zip(f.GLOBAL_NAMES, part(run(board_holes()), "globals")))
    assert g == {
        "total_holes": 4, "hole_rows": 3, "total_hole_depth": 3, "agg_height_all": 10,
        "agg_height_ex_best_well": 10,  # best well depth 1 < 2: nothing excluded
        "bumpiness_ex_best_well": 5, "max_height": 4, "mid_max_height": 0, "row_trans": 14,
        "best_well_depth": 1, "best_well_reserve": 0, "pits_ex_best_well": 0,
        "rows_with_9": 0, "rows_with_8": 0, "checkerboard_parity": 4, "overhang_cells": 2}
    assert not part(run(board_holes()), "best_well").any()  # depth < 2: one-hot all zero


def test_globals_well_board_and_reserve_cap():
    x = run(board_well())
    g = dict(zip(f.GLOBAL_NAMES, part(x, "globals")))
    assert g == {
        "total_holes": 0, "hole_rows": 0, "total_hole_depth": 0, "agg_height_all": 55,
        "agg_height_ex_best_well": 55,  # the well column is empty
        "bumpiness_ex_best_well": 1,  # the pair (8, 9) touches the well and is left out
        "max_height": 7, "mid_max_height": 6, "row_trans": 14,
        "best_well_depth": 6,
        "best_well_reserve": 4,  # six full rows above the floor, capped at rows 0..3
        "pits_ex_best_well": 0, "rows_with_9": 6, "rows_with_8": 0,
        "checkerboard_parity": 1, "overhang_cells": 0}
    assert part(x, "best_well").tolist() == [0] * 9 + [1]
    pc = per_column(x)
    assert pc[9].tolist() == [0, 0, 0, 1, 6, 4]
    assert pc[0].tolist() == [7, 0, 0, 1, 0, 0]
    assert pc[1].tolist() == [6, 0, 0, 1, 0, 0]


def test_best_well_tie_goes_to_lowest_column_and_excluded_sums():
    x = run(board_tie())
    g = dict(zip(f.GLOBAL_NAMES, part(x, "globals")))
    assert part(x, "best_well").tolist() == [1] + [0] * 9  # depth 3 at columns 0 and 9
    assert g["best_well_depth"] == 3 and g["best_well_reserve"] == 0
    assert g["agg_height_all"] == 24 and g["agg_height_ex_best_well"] == 24
    assert g["bumpiness_ex_best_well"] == 3  # only the pair (8, 9): (0, 1) is excluded
    assert g["pits_ex_best_well"] == 1  # column 9 is a second pit; column 0 is the best well
    assert g["rows_with_8"] == 3 and g["rows_with_9"] == 0
    assert g["row_trans"] == 12 and g["checkerboard_parity"] == 0


def test_best_well_needs_depth_two_and_excludes_only_when_active():
    # one column of depth exactly 2 between walls of height 2: active, excluded
    cols = grid(*(["###.######"] * 2))
    x = run(cols)
    assert part(x, "best_well").tolist() == [0, 0, 0, 1, 0, 0, 0, 0, 0, 0]
    g = dict(zip(f.GLOBAL_NAMES, part(x, "globals")))
    assert g["best_well_depth"] == 2 and g["best_well_reserve"] == 2
    assert g["agg_height_ex_best_well"] == 18 and g["agg_height_all"] == 18


def test_exclusion_of_a_best_well_column_with_height():
    # row 0 full, rows 1-3 missing column 5: heights 4 except column 5 (height 1), depth 3
    cols = grid("##########", *(["#####.####"] * 3))
    x = run(cols)
    assert part(x, "best_well").tolist() == [0, 0, 0, 0, 0, 1, 0, 0, 0, 0]
    g = dict(zip(f.GLOBAL_NAMES, part(x, "globals")))
    assert g["agg_height_all"] == 37 and g["agg_height_ex_best_well"] == 36
    assert g["bumpiness_ex_best_well"] == 0  # (4, 5) and (5, 6) touch the well: 6 in all
    assert g["best_well_depth"] == 3 and g["best_well_reserve"] == 3
    assert g["rows_with_9"] == 3 and g["pits_ex_best_well"] == 0


def test_pits_ex_best_well_counts_other_depth_three_columns():
    # columns 2 and 6 are empty between height-3 neighbours: two depth-3 wells
    cols = grid(*(["##.###.###"] * 3))
    x = run(cols)
    assert part(x, "best_well").tolist() == [0, 0, 1, 0, 0, 0, 0, 0, 0, 0]
    g = dict(zip(f.GLOBAL_NAMES, part(x, "globals")))
    assert g["pits_ex_best_well"] == 1 and g["best_well_depth"] == 3
    assert g["rows_with_8"] == 3


def test_reach_ceiling_table_values():
    t = f.ceiling_table()
    assert t.shape == (12, 10)
    assert t[0].tolist() == [15, 16, 17, 18, 18, 18, 18, 18, 17, 16]  # level 18
    assert t[1].tolist() == [14, 15, 17, 18, 18, 18, 18, 18, 17, 15]  # level 19
    assert t[11].tolist() == [9, 12, 15, 18, 18, 18, 18, 18, 15, 12]  # level 29
    assert (f.literal_ceiling_table() == 18).all()  # the full-row reading is degenerate


def test_reach_deficit_by_level():
    cols = np.zeros(10, np.uint32)
    cols[0] = ((1 << 17) - 1) << 3  # height 17
    cols[9] = ((1 << 14) - 1) << 6  # height 14
    cols = cols[None]
    d18 = part(run(cols, lines=0), "reach_deficit")
    assert d18.tolist() == [2, 0, 0, 0, 0, 0, 0, 0, 0, 0]  # 17 - 15; 14 < 16
    d29 = part(run(cols, lines=230), "reach_deficit")
    assert d29.tolist() == [8, 0, 0, 0, 0, 0, 0, 0, 0, 2]  # 17 - 9; 14 - 12
    # levels above 29 use the level 29 row
    assert part(run(cols, lines=400), "reach_deficit").tolist() == d29.tolist()


def test_hats_at_knots_and_between():
    knots = np.array([5, 10, 20, 40, 70, 110, 200, 300])
    assert np.allclose(f.hats(knots), np.eye(8))
    assert np.allclose(f.hats(np.array([0.0, 430.0])), 0)
    h = f.hats(np.array([2.5, 25.0, 205.0, 365.0]))
    assert h[0].tolist() == [0.5] + [0] * 7
    assert np.allclose(h[1], [0, 0, 0.75, 0.25, 0, 0, 0, 0])
    assert np.allclose(h[2], [0, 0, 0, 0, 0, 0, 0.95, 0.05])
    assert np.allclose(h[3], [0, 0, 0, 0, 0, 0, 0, 65 / 130])


def test_context_group():
    cols = np.zeros((1, 10), np.uint32)
    # level 18 band, 430 lines left, drought 12 (flag on), last piece L (index 2)
    c = part(run(cols, lines=0, drought=12, last=2), "context")
    assert c[:4].tolist() == [1, 0, 0, 0]
    assert c[4] == pytest.approx(4.3) and not c[5:13].any()
    assert c[13] == pytest.approx(1.2) and c[14] == 1
    assert c[15:].tolist() == [0, 0, 1, 0, 0, 0, 0]
    # 225 lines: level 28 (band 1), 205 lines left between knots 200 and 300
    c = part(run(cols, lines=225, drought=11, last=-1), "context")
    assert c[:4].tolist() == [0, 1, 0, 0] and c[4] == pytest.approx(2.05)
    assert c[5:13][6] == pytest.approx(0.95) and c[5:13][7] == pytest.approx(0.05)
    assert c[13] == pytest.approx(1.1) and c[14] == 0 and not c[15:].any()
    # 230: level 29 (band 2); 390 lines: 40 left at a knot, band 3 (level 39+)
    assert part(run(cols, lines=230), "context")[:4].tolist() == [0, 0, 1, 0]
    c = part(run(cols, lines=390, last=6), "context")
    assert c[:4].tolist() == [0, 0, 0, 1] and c[5:13][3] == 1 and c[5:13].sum() == 1
    assert c[15:].tolist() == [0, 0, 0, 0, 0, 0, 1]  # Z is index 6


def test_batch_matches_single_rows():
    rng = np.random.default_rng(3)
    cols = (rng.integers(0, 2 ** 20, (7, 10), dtype=np.uint32)
            & rng.integers(0, 2 ** 20, (7, 10), dtype=np.uint32))
    lines = rng.integers(0, 330, 7)
    drought = rng.integers(0, 20, 7)
    last = rng.integers(-1, 7, 7)
    both = f.features(cols, lines, drought, last)
    for i in range(7):
        assert np.array_equal(both[i], f.features(cols[i:i + 1], lines[i:i + 1],
                                                  drought[i:i + 1], last[i:i + 1])[0])


def test_rejects_bits_above_the_visible_rows():
    cols = np.zeros((1, 10), np.uint32)
    cols[0, 0] = 1 << 20
    with pytest.raises(ValueError):
        f.features(cols, np.zeros(1), np.zeros(1), np.zeros(1))
