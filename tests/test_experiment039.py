"""Experiment 039's checks: the stored record games it replays and its command line."""

from __future__ import annotations

from block_stack_ai import experiment025 as e25, experiment039 as e39


def test_stored_record_games_are_the_heldout_seeds_in_order():
    for agent in e39.STORED:
        episodes = e39._stored(agent)
        assert [e["seed"] for e in episodes] == e25._seeds("heldout")
        assert all(isinstance(e["inputs"], str) for e in episodes[:e39.REPLAY_GAMES])


def test_main_runs_the_named_command(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(e39, "free_states", lambda: calls.append("free") or {
        "register_rule": {"used": 1, "free": 2}, "rule_037": {"used": 3, "free": 4}})
    monkeypatch.setattr(e39, "timing", lambda jobs: calls.append(("timing", jobs)) or {
        "parts": {"v36": {"mean_game_seconds": 1.0, "matched": 4, "games": 4}}})
    assert e39.main(["free-states"]) == 0
    assert e39.main(["timing", "--jobs", "9"]) == 0
    assert calls == ["free", ("timing", 4)]
    assert "v36: 1.0 s a game, 4/4 matched" in capsys.readouterr().out


# ---------------------------------------------------------------- play's records, table

import json  # noqa: E402

import numpy as np  # noqa: E402
import pytest  # noqa: E402

from block_stack_ai import experiment036 as e36  # noqa: E402


def _record(seed, score, lines, bands, agent="v36", hz=20, wall=10.0):
    return {"seed": seed, "start_state": f"s{seed}", "score": score, "lines": lines,
            "level": 18, "bands": dict(zip(e39.BANDS, bands)), "wall_seconds": wall,
            "agent": agent, "tap_hz": hz}


def test_read_seeds_takes_a_list_or_pool_seeds(tmp_path):
    path = tmp_path / "s.json"
    path.write_text("[5, 3, 9]")
    assert e39.read_seeds(path) == [5, 3, 9]
    path.write_text(json.dumps({"pool_seeds": [7, 1], "clean_pool": 2}))
    assert e39.read_seeds(path) == [7, 1]
    for bad in ("[1, 1]", "[70000]", "[1.5]", '{"x": [1]}'):
        path.write_text(bad)
        with pytest.raises(ValueError):
            e39.read_seeds(path)


def test_game_record_takes_the_episode_fields():
    episode = {"seed": 4, "initial_state_hash": "a", "wall_seconds": 12.34,
               "result": {"final_state_hash": "b", "score": 100, "lines": 140, "level": 19,
                          "stopping_reason": "game_over", "decision_seconds": 11.0},
               "stats": {"bands": {"18": 60, "19-28": 40, "29-38": 0, "39+": 0}}}
    got = e39.game_record(episode, "state", {"agent": "v36"})
    assert got == {"seed": 4, "start_state": "state", "initial_state_hash": "a",
                   "final_state_hash": "b", "score": 100, "lines": 140, "level": 19,
                   "stopping_reason": "game_over",
                   "bands": {"18": 60, "19-28": 40, "29-38": 0, "39+": 0},
                   "wall_seconds": 12.3, "decision_seconds": 11.0, "agent": "v36"}
    episode["stats"]["bands"]["18"] = 61
    with pytest.raises(ValueError):
        e39.game_record(episode, "state", {})


def test_summary_by_hand():
    records = [_record(1, 100, 120, (100, 0, 0, 0)), _record(2, 200, 230, (150, 50, 0, 0)),
               _record(3, 300, 330, (100, 100, 100, 0)),
               _record(4, 400, 430, (100, 100, 100, 100), wall=30.0)]
    got = e39.summary(records)
    assert got["games"] == 4 and got["mean"] == 250
    assert got["sd"] == pytest.approx((50_000 / 3) ** 0.5)  # ddof 1
    assert got["se"] == pytest.approx(got["sd"] / 2)
    # numpy linear: position p/100 * (n - 1) between the sorted scores
    assert got["p50"] == 250 and got["p10"] == pytest.approx(130)
    assert got["p1"] == pytest.approx(103) and got["p99"] == pytest.approx(397)
    assert got["lines_mean"] == 277.5
    assert (got["reach_130"], got["reach_230"], got["reach_330"]) == (0.75, 0.75, 0.5)
    assert got["bands"] == {"18": 112.5, "19-28": 62.5, "29-38": 50, "39+": 25}
    assert got["wall_seconds_mean"] == 15


def test_bootstrap_vs_reference():
    scores = np.array([100.0, 200, 300, 400])
    exact = e39.bootstrap_vs_reference(scores, 50.0, 0.0)  # a reference with no noise
    assert exact["mean"] == 200 and exact["resamples"] == 10_000 and exact["rng_seed"] == 12
    assert 50 <= exact["ci95_low"] < 200 < exact["ci95_high"] <= 350
    assert e39.bootstrap_vs_reference(scores, 50.0, 0.0) == exact  # fixed seed
    flat = e39.bootstrap_vs_reference(np.full(50, 7.0), 2.0, 0.0)
    assert (flat["ci95_low"], flat["mean"], flat["ci95_high"]) == (5, 5, 5)
    # a constant sample against a noisy reference: the interval is 5 -/+ 1.96 se
    noisy = e39.bootstrap_vs_reference(np.full(50, 7.0), 2.0, 1.0)
    assert noisy["ci95_low"] == pytest.approx(5 - 1.96, abs=0.06)
    assert noisy["ci95_high"] == pytest.approx(5 + 1.96, abs=0.06)
    # with no reference noise, our side matches bootstrap_difference's resampling width
    rng = np.random.default_rng(3)
    mine = rng.normal(1000, 100, 400)
    ours = e39.bootstrap_vs_reference(mine, 0.0, 0.0)
    theirs = e36.bootstrap_difference(mine, np.zeros(400))
    assert ours["ci95_high"] - ours["ci95_low"] == pytest.approx(
        theirs["ci95_high"] - theirs["ci95_low"], rel=0.05)


def test_table_against_the_same_speed(tmp_path):
    ours = tmp_path / "v36.jsonl"
    ours.write_text("\n".join(json.dumps(_record(s, 1000 + 10 * s, 300, (1000 + 10 * s, 0, 0, 0)))
                              for s in range(10)) + "\n{cut-off")
    setting = {"mean": 1000.0, "se": 0.0, "bands": {b: 0.0 for b in e39.BANDS}}
    ref = tmp_path / "ref.json"
    ref.write_text(json.dumps({"settings": {"20hz/normal/high": setting,
                                            "30hz/normal/high": setting | {"mean": 9.0}}}))
    got = e39.table([ours], ref, tmp_path / "table.json")
    part = got["agents"]["v36"]
    assert part["summary"]["mean"] == 1045 and list(part["versus"]) == ["20hz/normal/high"]
    versus = part["versus"]["20hz/normal/high"]
    assert versus["mean"] == 45 and versus["bands"]["18"] == 1045
    assert versus["ci95_low"] < 45 < versus["ci95_high"]
    assert json.loads((tmp_path / "table.json").read_text()) == got
    twice = tmp_path / "again.jsonl"
    twice.write_text(json.dumps(_record(3, 1, 1, (1, 0, 0, 0))))
    with pytest.raises(ValueError):
        e39.table([ours, twice], ref, tmp_path / "t2.json")
