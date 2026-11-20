from pathlib import Path

import numpy as np
import pytest

from block_stack_ai import experiment036 as e36
from block_stack_ai import experiment042 as e42, native


def round_rows(game, last, lines, score, final):
    return {"game": np.array(game), "last": np.array(last), "lines": np.array(lines),
            "score": np.array(score) * e36.TETRIS_18, "final": np.array(final) * e36.TETRIS_18}


def test_prefix_targets_group_games_across_rounds_without_future_pieces():
    first = round_rows([0] * 5, [-1, 1, 2, 4, 3], [0, 0, 4, 4, 230],
                       [0, 0, 1, 2, 50], [70] * 5)
    second = round_rows([0, 0, 0, 1, 1, 1], [-1, 1, 2, -1, 1, 3], [0] * 6,
                        [0, 2, 4, 0, 1, 2], [50] * 3 + [30] * 3)
    np.testing.assert_allclose(e42.prefix_targets([first, second]),
                               [50, 50, 59, 58, 50, 48, 56, 50, 49, 28])


def test_recipes_only_replace_played_goals_and_lambda_one_keeps_handover():
    part = round_rows([0, 0, 0, 1], [-1, 1, 2, -1], [129, 129, 230, 130],
                      [0, 1, 10, 0], [51, 51, 51, 9])
    features = np.zeros((5, 1))
    features[:, 0] = [9, 10, 10, 10, 10]
    built = {"goal": np.array([1., 2., 3., 4., 5.]), "kind": np.array([0, 0, 0, 1, 2]),
             "lines": np.array([129, 129, 130, 129, 230]), "features": features,
             "rest": np.array([51., 50., 9., np.nan, np.nan]), "handover_value": np.array([7.])}
    goals = e42.recipe_goals(built, [part])
    np.testing.assert_array_equal(goals["baseline"], [1, 2, 3, 4, 5])
    np.testing.assert_array_equal(goals["risky_outcome"], [1, 50, 3, 4, 5])
    np.testing.assert_array_equal(goals["prefix_mean_outcome"], [30, 50, 30, 4, 5])
    np.testing.assert_allclose(goals["lambda1_triple_epochs"], [17, 16, 9, 4, 5])


def test_choice_sample_repeats_037_selection(monkeypatch):
    count = 4000
    monkeypatch.setattr(e36, "round_seeds", lambda *_: [10, 11])
    zero = {key: np.zeros(count, np.int16) for key in ("lines", "drought", "last")}
    zero["columns"] = np.zeros((count, native.WIDTH), np.uint32)
    zero["features"] = np.zeros((count, native.DUMP_STRIDE - native.WIDTH - 4), np.int16)
    zero["columns"][:, 0] = np.arange(count)
    zero["seed"] = np.full(count, 10)
    zero["seed"][::10] = 12
    zero["lines"][::13] = 230
    eligible = np.flatnonzero((zero["seed"] == 10) & (zero["lines"] < 230))
    indices = np.sort(np.random.default_rng(1).choice(len(eligible), 3000, replace=False))
    np.testing.assert_array_equal(e42.choice_rows(zero)[:, 0], eligible[indices])


def test_choice_agreement_counts_legal_pairs_and_compares_children():
    reference = np.zeros((2, 7, native.DUMP_STRIDE), np.int32)
    reference[0, 0, native.WIDTH] = -1
    choices = reference.copy()
    choices[0, :, 0] = 1
    assert e42.choice_agreement(reference, choices) == {
        "boards": 2, "matching_choices": 7, "legal_choices": 13, "agreement": 7 / 13}
    choices[0, 0, native.WIDTH] = 0
    with pytest.raises(ValueError, match="legal"):
        e42.choice_agreement(reference, choices)


def test_bar_is_inclusive_and_uses_absolute_risk_bias():
    assert all(e42.passes_bar(-4, 12, 0.86, -3).values())
    assert not any(e42.passes_bar(-4.01, 12, 0.85999, -3.001).values())


def test_cache_key_mismatch_fails_before_fit(monkeypatch, tmp_path):
    monkeypatch.setattr(e36, "DATA", tmp_path)
    monkeypatch.setattr(e36, "cache_key", lambda *_: "expected key")
    cache = tmp_path / "stage2" / "targets3.npz"
    cache.parent.mkdir()
    np.savez(cache, key="stale key")
    with pytest.raises(ValueError, match="Cached targets do not match"):
        e42.training_targets([], Path("weights.bin"))
