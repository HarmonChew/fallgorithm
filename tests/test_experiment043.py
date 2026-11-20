import numpy as np
import pytest
import torch

from block_stack_ai import experiment020 as e20, experiment023 as e23
from block_stack_ai import experiment043 as e43, native


def rows(game, lines, last, columns=None):
    n = len(game)
    return {"game": np.array(game), "lines": np.array(lines, np.int16),
            "last": np.array(last, np.int8),
            "columns": (np.zeros((n, native.WIDTH), np.uint32) if columns is None
                        else np.array(columns, np.uint32)),
            "drought": np.zeros(n, np.int16),
            "features": np.zeros((n, native.BOARD_FEATURES), np.int16)}


def native_or_skip():
    try:
        native.load()
    except Exception as error:  # noqa: BLE001 - any missing or stale library
        pytest.skip(f"native library unavailable: {error}")


def test_pairs_follow_stored_order_within_games_and_count_drops():
    d = rows([0, 0, 0, 0, 1, 1], [0, 4, 228, 232, 0, 0], [-1, 0, 1, 2, -1, 5])
    parent, child, counts = e43.search_pairs(d)
    np.testing.assert_array_equal(parent, [0, 1, 2, 4])
    np.testing.assert_array_equal(child, [1, 2, 3, 5])
    assert counts == {"rows": 6, "games": 2, "boards_below_230": 5, "pairs": 4,
                      "dropped_last_board_of_game": 1, "dropped_child_without_piece": 0,
                      "rows_past_230_with_successor": 0}


def test_pairs_refuse_interleaved_games():
    with pytest.raises(ValueError, match="contiguous"):
        e43.search_pairs(rows([0, 1, 0], [0, 0, 0], [-1, -1, 0]))


def test_agreement_votes_only_validated_boards_on_the_placed_piece():
    w = native.WIDTH
    d = rows([0, 0, 0], [0, 0, 4], [-1, 3, 6], columns=[[0] * w, [1] * w, [2] * w])
    parent, child = np.array([0, 1]), np.array([1, 2])
    choices = np.zeros((2, 7, native.DUMP_STRIDE), np.int32)
    choices[0, 3, :w] = 1                      # piece 3 on board 0: the search's board
    choices[1, 6, :w], choices[1, 6, w] = 2, 4  # piece 6 on board 1: the search's board
    ok = np.array([True, True])
    assert e43.search_agreement(choices, d, parent, child, ok)["matching"] == 2
    choices[1, 6, w] = 0                       # same columns, wrong lines
    found = e43.search_agreement(choices, d, parent, child, ok)
    assert (found["matching"], found["votes"], found["agreement"]) == (1, 2, 0.5)
    found = e43.search_agreement(choices, d, parent, child, np.array([True, False]))
    assert (found["matching"], found["votes"]) == (1, 1)


def test_bar_needs_two_points_on_the_same_votes_inclusive():
    base = {"votes": 1000, "matching": 700}
    assert e43.passes({"votes": 1000, "matching": 720}, base)
    assert not e43.passes({"votes": 1000, "matching": 719}, base)
    with pytest.raises(ValueError, match="same votes"):
        e43.passes({"votes": 999, "matching": 900}, base)


def test_widen_keeps_the_function_and_the_global_rng():
    torch.manual_seed(0)
    narrow = e20.ValueNet(8, 4, torch.zeros(e20.INPUTS), torch.ones(e20.INPUTS))
    x = torch.randn(32, e20.INPUTS)
    state = torch.random.get_rng_state()
    wide = e43.widen(narrow, 16, 8, 0.0, torch.Generator().manual_seed(1))
    assert torch.equal(state, torch.random.get_rng_state())
    assert [wide.layers[0].out_features, wide.layers[2].out_features] == [16, 8]
    torch.testing.assert_close(wide(x), narrow(x), rtol=1e-5, atol=1e-5)


def test_widen_noise_breaks_symmetry_reproducibly():
    torch.manual_seed(0)
    narrow = e20.ValueNet(8, 4, torch.zeros(e20.INPUTS), torch.ones(e20.INPUTS))
    one = e43.widen(narrow, 16, 8, 0.01, torch.Generator().manual_seed(43))
    two = e43.widen(narrow, 16, 8, 0.01, torch.Generator().manual_seed(43))
    first = one.layers[0].weight
    assert torch.equal(first, two.layers[0].weight)
    assert torch.equal(first[:8], narrow.layers[0].weight)
    assert not torch.equal(first[8:], narrow.layers[0].weight)


def test_reach_check_accepts_a_placement_and_rejects_a_teleport():
    native_or_skip()
    w = native.WIDTH
    flat_i = [0x80000] * 4 + [0] * (w - 4)  # an I lying on the floor, columns 0-3
    floating = [0x1] * 4 + [0] * (w - 4)    # the same I on the top row
    d = rows([0, 0, 0, 0], [0, 0, 0, 0], [-1, 0, -1, 0],
             columns=[[0] * w, flat_i, [0] * w, floating])
    ok = e43.validate_pairs(d, np.array([0, 2]), np.array([1, 3]))
    np.testing.assert_array_equal(ok, [True, False])


def test_a_wide_export_loads_natively_with_the_same_values(tmp_path):
    native_or_skip()
    torch.manual_seed(5)
    model = e20.ValueNet(*e43.WIDE, torch.zeros(e20.INPUTS), torch.ones(e20.INPUTS))
    weights = tmp_path / "wide.bin"
    e20.export(model, weights)
    rng = np.random.default_rng(0)
    board = rows([0] * 20, rng.integers(0, 229, 20), rng.integers(-1, 7, 20),
                 columns=rng.integers(0, 1 << 20, (20, native.WIDTH)) & 0xFF000)
    board["features"] = np.array([native.board_features(tuple(int(c) << 2 for c in b))
                                  for b in board["columns"]], np.int16)
    found = e43.native_check(model, weights, e23._rows(board))
    assert found["header"][2:] == list(e43.WIDE)


def test_mcnemar_exact_on_known_cases():
    assert e43.mcnemar_exact(100, 100) == 1.0
    assert e43.mcnemar_exact(0, 0) == 1.0
    # b=30, c=10: 2 x sum_{i<=10} C(40, i) / 2^40 = 2 x 1,221,246,132 / 1,099,511,627,776
    assert e43.mcnemar_exact(30, 10) == pytest.approx(0.0022214337732293643, rel=1e-12)
    assert e43.mcnemar_exact(10, 30) == e43.mcnemar_exact(30, 10)
    assert e43.mcnemar_exact(5, 0) == pytest.approx(2 / 32)


def test_round_player_paths():
    assert e43.round_player(3) == e43.PLAYED_ROUND3
    assert e43.round_player(5) == "experiments/036-20hz-full-reteach/stage2/value_sweep5.bin"
    with pytest.raises(ValueError):
        e43.round_player(0)


def test_paired_bootstrap_is_seeded_and_brackets_the_difference():
    rng = np.random.default_rng(0)
    first = rng.random(5000) < 0.70
    second = first.copy()
    flip = rng.random(5000) < 0.10
    second[flip] = rng.random(int(flip.sum())) < 0.75
    low, high = e43.paired_bootstrap(first, second, resamples=500, seed=43)
    assert (low, high) == e43.paired_bootstrap(first, second, resamples=500, seed=43)
    assert (low, high) != e43.paired_bootstrap(first, second, resamples=500, seed=44)
    diff = 100 * (second.mean() - first.mean())
    assert low < diff < high and high - low < 2
    same = e43.paired_bootstrap(first, first, resamples=50)
    assert same == (0.0, 0.0)


def test_paired_counts_and_bar():
    base = np.array([1, 1, 0, 0, 1, 0, 0, 0, 0, 0], bool)
    wide = np.array([1, 0, 1, 1, 1, 1, 0, 0, 0, 0], bool)
    found = e43.paired(base, wide)
    assert (found["wide_only"], found["baseline_only"], found["both_match"],
            found["neither_match"]) == (3, 1, 2, 4)
    assert found["mcnemar_exact_p"] == pytest.approx(2 * 5 / 16)
    assert found["bar_passed"] and found["difference_points"] == pytest.approx(20.0)
