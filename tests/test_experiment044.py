import math

import numpy as np
import pytest

from block_stack_ai import experiment044 as e44, native


def native_or_skip():
    try:
        native.load()
    except Exception as error:  # noqa: BLE001 - any missing or stale library
        pytest.skip(f"native library unavailable: {error}")


def test_sample_is_validated_votes_without_replacement_and_prefix_stable():
    ok = np.array([True, False, True, True, False, True, True, True])
    drawn = e44.sample_votes(ok, 4, seed=7)
    assert len(drawn) == 4 and len(set(drawn)) == 4
    assert all(ok[drawn])
    # a smaller draw with the same seed is the prefix of the larger one
    np.testing.assert_array_equal(e44.sample_votes(ok, 2, seed=7), drawn[:2])
    # more than there are: all the validated votes
    assert sorted(e44.sample_votes(ok, 100, seed=7)) == [0, 2, 3, 5, 6, 7]


def test_disagreement_counts_and_percent():
    assert e44.disagreement(np.array([True, False, False, True, False])) == {
        "boards": 5, "count": 2, "percent": 40.0}
    assert e44.disagreement(np.array([], bool))["percent"] is None


def test_value_spread_hand_case():
    found = e44.value_spread(np.array([3.0, 2.0, 5.0]), np.array([1.0, 2.5, 4.0]))
    # differences 2, -0.5, 1
    assert found["boards"] == 3
    assert found["deep_mean"] == pytest.approx(10 / 3)
    assert found["stored_mean"] == pytest.approx(7.5 / 3)
    assert found["difference_mean"] == pytest.approx(2.5 / 3)
    assert found["difference_sd"] == pytest.approx(np.std([2, -0.5, 1], ddof=1))
    assert found["share_deep_higher"] == pytest.approx(2 / 3)
    assert e44.value_spread(np.array([]), np.array([]))["deep_mean"] is None
    assert e44.value_spread(np.array([1.0]), np.array([0.0]))["difference_sd"] is None


def test_extrapolate_is_labelled_and_divides_by_processes():
    found = e44.extrapolate(0.18, 100_000, 2)
    assert found == {"estimate": True, "boards": 100_000, "core_hours": 5.0,
                     "processes": 2, "wall_hours": 2.5}


def test_relabel_cost_searches_every_row_and_values_the_changed_ones():
    found = e44.relabel_cost(0.36, 0.072, 10.0, 1_000_000, 2)
    assert found["estimate"] is True
    assert found["rows_expected_to_change"] == pytest.approx(100_000)
    assert found["search_all_rows"]["core_hours"] == pytest.approx(100.0)
    assert found["value_changed_rows"]["core_hours"] == pytest.approx(2.0)
    assert found["core_hours"] == pytest.approx(102.0)
    assert found["wall_hours"] == pytest.approx(51.0)
    assert e44.relabel_cost(0.36, None, 10.0, 1_000_000, 2)["core_hours"] == pytest.approx(100.0)


def _result(same, seconds, values=None, board=("b",)):
    record = {"same": same, "search_seconds": seconds, "none": False, "board": board}
    if values is not None:
        record |= {"deep_value": values[0], "stored_value": values[1],
                   "value_seconds": values[2]}
    return record


def test_arm_summary_record_arithmetic_on_a_hand_made_round():
    results = [
        {"c036": _result(True, 0.05), "d3_18": _result(True, 0.2)},
        {"c036": _result(False, 0.05, (4.0, 3.0, 0.02), ("x",)),
         "d3_18": _result(False, 0.2, (5.0, 4.5, 0.2), ("x",))},
        {"c036": _result(False, 0.05, (2.0, 2.5, 0.02), ("y",)),
         "d3_18": _result(True, 0.2)},
        {"c036": _result(True, 0.05)},  # d3_18 ran on a prefix only
    ]
    c = e44.arm_summary(results, "c036", votes=100_000, processes=2)
    assert c["disagreement_with_stored"] == {"boards": 4, "count": 2, "percent": 50.0}
    assert c["search_seconds_per_board"] == pytest.approx(0.05)
    assert c["value_seconds_per_board"] == pytest.approx(0.04 / 4)  # two boards each
    v = c["values_on_disagreements"]
    assert v["boards"] == 2 and v["difference_mean"] == pytest.approx(0.25)
    assert v["share_deep_higher"] == pytest.approx(0.5)
    assert c["full_round"]["core_hours"] == pytest.approx(0.05 * 100_000 / 3600)
    assert c["relabel_training_rows"]["rows_expected_to_change"] == pytest.approx(
        e44.TRAINING_ROWS / 2)
    d = e44.arm_summary(results, "d3_18", votes=100_000, processes=2)
    assert d["disagreement_with_stored"] == {"boards": 3, "count": 1,
                                             "percent": pytest.approx(100 / 3)}
    assert d["search_seconds_per_board"] == pytest.approx(0.2)
    # against the calibration, on the boards both ran on: board 3 differs (c036 "y",
    # d3_18 the stored board "b")
    assert e44.versus_calibration(results, "d3_18") == {"boards": 3, "count": 1,
                                                        "percent": pytest.approx(100 / 3)}


def test_arm_summary_without_disagreements_has_no_value_seconds():
    found = e44.arm_summary([{"c036": _result(True, 0.1)}], "c036", 10, 1)
    assert found["value_seconds_per_board"] is None
    assert found["relabel_training_rows"]["value_changed_rows"] is None
    assert found["relabel_training_rows"]["rows_expected_to_change"] == 0


def test_settled_row_layout():
    row = e44._settled_row(tuple((i + 1) << 2 for i in range(native.WIDTH)), 120, 3, 6)
    assert row.dtype == np.int32 and len(row) == native.DUMP_STRIDE
    assert list(row[:native.WIDTH]) == list(range(1, native.WIDTH + 1))
    assert list(row[native.WIDTH:native.WIDTH + 4]) == [120, 0, 3, 6]


def test_arms_are_036s_search_and_its_deeper_variants():
    found = e44.arms()
    assert found["c036"]["deep3"][0] == 29 and found["c036"]["evaluator"] == ["backup2", 4]
    assert found["d3_18"]["deep3"] == [18] + found["c036"]["deep3"][1:]
    assert found["d3_18_r4"]["deep3"][2] == 4
    for arm in found.values():
        assert (arm["commit_level"], arm["deep2_level"], arm["deep2_k"]) == (18, 18, 4)


def test_board_job_on_an_empty_board_agrees_with_its_own_choice():
    native_or_skip()
    empty = np.zeros(native.DUMP_STRIDE, np.int32)
    empty[native.WIDTH] = 0
    piece = native.PIECES.index("O")
    arms = [(n, a) for n, a in e44.arms().items() if n == "c036"]
    net = (e44.runner.PROJECT_ROOT / e44.e43.round_player(3))
    if not net.exists():
        pytest.skip("036's stage 2 networks are not in this checkout")
    first = e44.board_job(net.read_bytes(), empty, e44._settled_row(
        tuple([0] * native.WIDTH), 0, 1, piece), arms)["c036"]
    assert first["board"] is not None and not first["none"]
    # feed the search's own board back as the stored choice: it must agree with itself
    columns, cleared = first["board"]
    again = e44.board_job(net.read_bytes(), empty,
                          e44._settled_row(columns, cleared, 1, piece), arms)["c036"]
    assert again["same"] and "deep_value" not in again
    assert math.isfinite(again["search_seconds"])
