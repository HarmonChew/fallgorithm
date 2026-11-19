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

import base64  # noqa: E402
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


def _by_level(**levels):
    """register.game_stats' by_level rows: level -> (single, double, triple, four_line)."""
    return {level.lstrip("L"): dict(zip(("single", "double", "triple", "four_line"), counts))
            | {"points": 0} for level, counts in levels.items()}


def _episode():
    # 18: 2 singles, 1 double, 10 tetrises (44 lines); 19: 20 tetrises (80); 25: 5 doubles,
    # 2 triples (16): 140 lines
    return {"seed": 4, "initial_state_hash": "a", "wall_seconds": 12.34,
            "result": {"final_state_hash": "b", "score": 100, "lines": 140, "level": 25,
                       "stopping_reason": "game_over", "decision_seconds": 11.0},
            "stats": {"bands": {"18": 60, "19-28": 40, "29-38": 0, "39+": 0},
                      "by_level": _by_level(L18=(2, 1, 0, 10), L19=(0, 0, 0, 20),
                                            L25=(0, 5, 2, 0))},
            "tap_check": {"tap_hz": 20, "interval_frames": 3, "presses": 9, "passed": True}}


def test_game_record_takes_the_episode_fields():
    episode = _episode()
    got = e39.game_record(episode, "state", {"agent": "v36"})
    assert got == {"seed": 4, "start_state": "state", "initial_state_hash": "a",
                   "final_state_hash": "b", "score": 100, "lines": 140, "level": 25,
                   "stopping_reason": "game_over",
                   "bands": {"18": 60, "19-28": 40, "29-38": 0, "39+": 0},
                   "clears": {"single": 2, "double": 6, "triple": 2, "tetris": 30},
                   "band_clears": {
                       "18": {"single": 2, "double": 1, "triple": 0, "tetris": 10},
                       "19-28": {"single": 0, "double": 5, "triple": 2, "tetris": 20},
                       "29-38": {"single": 0, "double": 0, "triple": 0, "tetris": 0},
                       "39+": {"single": 0, "double": 0, "triple": 0, "tetris": 0}},
                   "tap_check": episode["tap_check"],
                   "wall_seconds": 12.3, "decision_seconds": 11.0, "agent": "v36"}
    episode["stats"]["bands"]["18"] = 61
    with pytest.raises(ValueError):
        e39.game_record(episode, "state", {})


def test_band_clears_sum_to_the_lines_and_the_totals_by_type():
    episode = _episode()
    got = e39.game_record(episode, "state", {"agent": "v36", "tap_hz": 20})
    by_band = got["band_clears"]
    for clear in e39.CLEARS:
        assert sum(by_band[b][clear] for b in e39.BANDS) == got["clears"][clear] == sum(
            row[e39.ENGINE_CLEARS[clear]] for row in episode["stats"]["by_level"].values())
    assert sum(e39.CLEARS[c] * by_band[b][c] for b in e39.BANDS for c in e39.CLEARS) \
        == got["lines"] == 140
    # levels 29-38 and 39+ land in their own bands
    episode["stats"]["by_level"] |= _by_level(L29=(1, 0, 0, 0), L39=(0, 0, 0, 1))
    episode["result"]["lines"] = 145
    got = e39.game_record(episode, "state", {})
    assert got["band_clears"]["29-38"]["single"] == 1
    assert got["band_clears"]["39+"]["tetris"] == 1
    # the clears must sum to the game's lines
    episode["result"]["lines"] = 144
    with pytest.raises(ValueError, match="lines"):
        e39.game_record(episode, "state", {})


def test_game_record_needs_a_passed_tap_check_of_its_format():
    episode = _episode()
    del episode["tap_check"]
    with pytest.raises(ValueError, match="tap-spacing"):
        e39.game_record(episode, "state", {"tap_hz": 20})
    episode = _episode()
    with pytest.raises(ValueError, match="tap-spacing"):  # a 20 Hz check on a 30 Hz row
        e39.game_record(episode, "state", {"tap_hz": 30})


def _taps(*frames, length=40, button=1):
    inputs = bytearray(length)
    for frame in frames:
        inputs[frame] = button  # one-frame presses
    return bytes(inputs)


def test_tap_check_by_the_format():
    # presses of a kind 3 frames apart: both formats pass
    assert e39.tap_check("v36", _taps(0, 3, 6)) == {
        "tap_hz": 20, "interval_frames": 3, "presses": 3, "passed": True}
    assert e39.tap_check("v39r", _taps(0, 3, 6))["passed"]
    # 2 frames apart: 30 Hz passes, 20 Hz fails
    assert e39.tap_check("v39r", _taps(0, 2, 4)) == {
        "tap_hz": 30, "interval_frames": 2, "presses": 3, "passed": True}
    with pytest.raises(ValueError, match="tap interval 3"):
        e39.tap_check("v36", _taps(0, 2, 4))
    # a left then a right on the next frame: one kind 1 frame apart, both fail
    with pytest.raises(ValueError, match="tap interval 2"):
        e39.tap_check("v39r", bytes([1, 2]))
    # a shift and a rotation are separate timers
    assert e39.tap_check("v39r", bytes([1, 8, 0, 1, 8]))["presses"] == 4


def _played(inputs):
    return lambda job: {"seed": job[1] if isinstance(job[1], int) else job[0],
                        "inputs": base64.b64encode(bytes(inputs)).decode("ascii")}


def test_job_checks_the_taps_of_both_agents(monkeypatch):
    from block_stack_ai import experiment031eval as e31eval, experiment036eval as e36eval
    monkeypatch.setattr(e31eval, "chosen", lambda: {"weights": None})
    monkeypatch.setattr(e36eval, "v36", lambda: {"early": "e", "mid": "m"})
    monkeypatch.setattr(e31eval, "play_game", _played([1, 0, 1]))  # 2 frames apart
    monkeypatch.setattr(e36, "_probe_job", _played([1, 0, 1]))
    assert e39._job(("v39r", 7))["tap_check"] == {
        "tap_hz": 30, "interval_frames": 2, "presses": 2, "passed": True}
    with pytest.raises(ValueError, match="v36 seed 7: the tap spacing"):
        e39._job(("v36", 7))
    monkeypatch.setattr(e36, "_probe_job", _played([1, 0, 0, 1]))
    assert e39._job(("v36", 7))["tap_check"]["passed"]
    monkeypatch.setattr(e31eval, "play_game", _played([1, 2]))  # 1 frame apart
    with pytest.raises(ValueError, match="v39r seed 7: the tap spacing"):
        e39._job(("v39r", 7))


# ---------------------------------------------------------------- play's guards

def _ids(sha="s1", commit="c1", library=None, dirty=False):
    return {"agent": "v36", "tap_hz": 20, "seeds_file_sha256": sha,
            "library": library or {"path": "lib.so", "sha256": "L1", "abi_version": 29},
            "versions": {"engine": {"commit": "e1", "dirty": False},
                         "fallgorithm": {"commit": commit, "dirty": dirty}}}


def test_resume_refuses_another_seeds_file_commit_or_library(tmp_path):
    out = tmp_path / "out.jsonl"
    done = [{"seed": 3} | _ids()]
    e39.require_resumable(done, _ids(), out)  # the same run resumes
    for other, name in ((_ids(sha="s2"), "seeds file sha256"),
                        (_ids(commit="c2"), "fallgorithm commit"),
                        (_ids(library={"path": "lib.so", "sha256": "L2", "abi_version": 29}),
                         "library")):
        with pytest.raises(ValueError, match=name):
            e39.require_resumable(done, other, out)


def _play_setup(tmp_path, monkeypatch, versions):
    from block_stack_ai import experiment035 as e35, runner
    seeds = tmp_path / "seeds.json"
    seeds.write_text("[61737]")
    monkeypatch.setattr(e35, "library_record", lambda: _ids()["library"])
    monkeypatch.setattr(runner, "_record_versions", lambda: versions)
    monkeypatch.setattr(e39, "Pool", None)  # no game may start
    return seeds


def test_play_refuses_a_dirty_tree(tmp_path, monkeypatch):
    seeds = _play_setup(tmp_path, monkeypatch, _ids(dirty=True)["versions"])
    monkeypatch.setattr(e39.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": ""})())
    with pytest.raises(ValueError, match="dirty"):
        e39.play("v36", seeds, tmp_path / "out.jsonl", 1)
    # uncommitted changes in git status, even when the recorded versions say clean
    seeds = _play_setup(tmp_path, monkeypatch, _ids()["versions"])
    monkeypatch.setattr(e39.subprocess, "run",
                        lambda *a, **k: type("R", (), {"stdout": " M src/x.py\n"})())
    with pytest.raises(ValueError, match="dirty"):
        e39.play("v36", seeds, tmp_path / "out.jsonl", 1)
    assert not (tmp_path / "out.jsonl").exists()


def test_play_refuses_to_resume_another_run(tmp_path, monkeypatch):
    seeds = _play_setup(tmp_path, monkeypatch, _ids(commit="c2")["versions"])
    monkeypatch.setattr(e39.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": ""})())
    import hashlib
    out = tmp_path / "out.jsonl"
    row = {"seed": 3} | _ids(sha=hashlib.sha256(seeds.read_bytes()).hexdigest())
    out.write_text(json.dumps(row) + "\n")
    with pytest.raises(ValueError, match="fallgorithm commit"):
        e39.play("v36", seeds, out, 1)
    assert out.read_text() == json.dumps(row) + "\n"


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
