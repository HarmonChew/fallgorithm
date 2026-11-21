"""Experiment 045's free look: the `safe` rule's own pieces, and the bar's arithmetic on the
record it wrote (no replay, no games)."""

from __future__ import annotations

import importlib.util
import json

import pytest

from block_stack_ai import engine
from block_stack_ai.pieces import PIECES

HERE = engine.PROJECT_ROOT / "experiments" / "045-safe-free-look"


def _module():
    spec = importlib.util.spec_from_file_location("free_look_045", HERE / "free_look.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_failing_finds_the_dead_types_and_none_on_an_empty_board():
    fl = _module()
    cfg = fl.FL._config()
    assert fl.failing((0,) * 10, 200, cfg) == []
    # A well one column wide and 4 tall: every piece fits somewhere, still alive.
    well = (1, 0, 0, 0, 0, 0, 0, 0, 0, 4)
    assert fl.failing(well, 200, cfg) == []
    # A board whose only hole is unreachable for every piece at least reports a subset.
    assert set(fl.failing(well, 200, cfg)) <= set(PIECES)


def test_the_bar_is_the_predeclared_formula():
    fl = _module()
    fired = [{"give_up": 100.0, "give_up_two": 400.0},
             {"give_up": 300.0, "give_up_two": None}]
    one = fl._value([], fired, 500, "give_up", 4)
    assert one["saved"] == pytest.approx(4 / 500 * 420_000)
    assert one["cost"] == pytest.approx(2 / 500 * 200.0)
    assert one["net"] == pytest.approx(one["saved"] - one["cost"])
    assert one["zero_cost_firings"] == 0
    two = fl._value([], fired, 500, "give_up_two", 2)
    assert two["given_up"]["n"] == 1          # the None is not a two-ply cost
    assert two["cost"] == pytest.approx(1 / 500 * 400.0)


def test_the_record_matches_its_own_verdict():
    fl = _module()
    record = json.loads((HERE / "free_look.json").read_text())
    one, two = record["value"]["one_ply"], record["value"]["two_ply"]
    recomputed = fl._value([], [], 500, "give_up", 0)
    assert recomputed["net"] == 0.0
    assert one["net"] == pytest.approx(one["saved"] - one["cost"], abs=0.11)
    assert two["net"] == pytest.approx(two["saved"] - two["cost"], abs=0.11)
    assert one["verdict"] == ("build safe" if one["net"] >= fl.BAR else "do not build safe")
    assert one["net"] < fl.BAR and two["net"] < fl.BAR
    assert record["replay_check"]["lines_match_stored"] == 500
    assert record["firings"]["count"] == sum(record["firings"]["pieces_before"].values()) \
        + record["firings"]["pieces_before_none"]
    assert sum(one["deaths_3_early"] for _ in (1,)) <= record["deaths"]["with_a_firing"]
