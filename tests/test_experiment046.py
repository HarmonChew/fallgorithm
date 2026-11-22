"""Experiment 046's checks: the two settings and their native calls, the gate's row compare,
the timing and gate wiring, play's refusals and the table arithmetic. No game is played and
the engine is not used: ``native.late_hybrid_game`` is faked, start states are faked, and the
stored probe B files are replaced by synthetic rows."""

from __future__ import annotations

import json

import pytest

from block_stack_ai import experiment028 as e28, experiment035 as e35
from block_stack_ai import experiment039 as e39, experiment041 as e41
from block_stack_ai import experiment046 as e46, native, register, runner

ENGINE = {"commit": "4d46782", "dirty": False, "kind": "committed"}
LIB = {"path": "/somewhere/lib.so", "sha256": "67d501e3", "abi_version": 29}


def _versions(commit="c0ffee", engine=ENGINE, dirty=False):
    return {"engine": engine, "fallgorithm": {"commit": commit, "dirty": dirty,
                                              "kind": "committed"}}


# ---------------------------------------------------------------- settings

def test_d3w_is_d3v18_with_only_deep3_wider():
    base, arm = e46.search_of("d3v18"), e46.search_of("d3w")
    assert base == e41.search_of("d3v18")
    assert base["deep3"] == [29, 1000, 2, 2, 2]
    assert arm["deep3"] == [29, 1000, 4, 4, 2] == e46.D3W
    assert {k: v for k, v in arm.items() if k != "deep3"} == \
        {k: v for k, v in base.items() if k != "deep3"}
    assert e46.SETTINGS == ("d3v18", "d3w")
    with pytest.raises(ValueError, match="one of"):
        e46.search_of("d3")


def test_networks_are_041s_d3v18_set_for_both():
    for setting in e46.SETTINGS:
        assert e46.networks(setting) == e41.networks("d3v18")
        assert e46.network_paths(setting) == e41.network_paths("d3v18")
    assert e46.networks("d3w")["early"]["path"] == e41.V18


def test_game_passes_each_setting_its_own_deep3_and_041s_call_otherwise(monkeypatch):
    calls = []

    def fake(net, game, seed, **kw):
        calls.append((net, game, seed, kw))
        return {"inputs": b""}, None

    monkeypatch.setattr(native, "late_hybrid_game", fake)
    e41._game(7, "d3v18")  # how 041 played d3v18
    for setting in e46.SETTINGS:
        e46._game(7, setting)
    reference, base, arm = calls
    plain = lambda kw: {k: v for k, v in kw.items()  # noqa: E731
                        if k not in ("params", "limits", "deep3")}
    for call in (base, arm):
        assert call[:3] == reference[:3]  # early network, game, seed
        assert plain(call[3]) == plain(reference[3])
        assert bytes(call[3]["params"]) == bytes(reference[3]["params"])
        assert call[3]["limits"].tap_interval == 2  # 30 Hz
    assert base[3]["deep3"] == reference[3]["deep3"] == (29, 1000, 2, 2, 2)
    assert arm[3]["deep3"] == (29, 1000, 4, 4, 2)
    assert isinstance(arm[3]["deep3"], tuple)
    assert arm[3]["switch_level"] == e28.NEVER and arm[3]["explore"] == 0.0


def test_job_runs_the_30_hz_tap_check(monkeypatch):
    seen = []
    monkeypatch.setattr(register, "checked_game",
                        lambda frozen, seed, play, agent: {"seed": seed, "inputs": "",
                                                           "agent": agent})
    monkeypatch.setattr(e39, "tap_check",
                        lambda agent, inputs: seen.append(agent) or {"passed": True})
    got = e46._job(("d3w", 5))
    assert seen == ["v39r"] and got["agent"] == "d3w" and got["tap_check"]["passed"]
    assert "wall_seconds" in got


# ---------------------------------------------------------------- synthetic rows

def _row(setting, seed, score, *, commit="1e731b89", library=LIB, engine=ENGINE,
         tetrises=10):
    lines = 4 * tetrises
    band_clears = {b: dict.fromkeys(e39.CLEARS, 0) for b in e39.BANDS}
    band_clears["18"]["tetris"] = tetrises
    return {"seed": seed, "start_state": f"state-{seed}",
            "initial_state_hash": f"init-{seed}", "final_state_hash": f"final-{seed}",
            "score": score, "lines": lines, "level": 18 + lines // 10,
            "stopping_reason": "game_over",
            "bands": {"18": score, "19-28": 0, "29-38": 0, "39+": 0},
            "clears": {"single": 0, "double": 0, "triple": 0, "tetris": tetrises},
            "band_clears": band_clears,
            "tap_check": {"tap_hz": 30, "interval_frames": 2, "presses": 100,
                          "passed": True},
            "wall_seconds": 100.0, "decision_seconds": 99.0, "agent": setting,
            "record_agent": "v39r", "tap_hz": 30, "search": e46.search_of(setting),
            "networks": e46.networks(setting), "library": dict(library),
            "versions": _versions(commit, engine), "seeds_file": str(e46.PROBE_B),
            "seeds_file_sha256": "1025098a", "seeds_list": "file"}


SEEDS = list(range(1000, 1500))


def _base():
    return {s: _row("d3v18", s, 1_000_000 + 997 * (s % 101)) for s in SEEDS}


def _arm(base, gain, seeds=SEEDS, **kw):
    # a paired difference of mean ``gain`` with spread (+-6,000 alternately)
    return [_row("d3w", s, base[s]["score"] + gain + (6_000 if i % 2 else -6_000),
                 commit="c0ffee", **kw) for i, s in enumerate(seeds)]


def _wiring(tmp_path, monkeypatch, library=LIB, engine=ENGINE, matched=True):
    path = tmp_path / "wiring_check.json"
    path.write_text(json.dumps({"matched": matched, "matched_games": 28, "library": library,
                                "versions": _versions(engine=engine)}))
    monkeypatch.setattr(e46, "WIRING", path)


# ---------------------------------------------------------------- the gate

def test_gate_compare_accepts_a_matching_row_and_names_one_changed_field():
    stored = _row("d3v18", 1, 2_000_000)
    replay = json.loads(json.dumps(stored))
    # what may differ: timings, the fallgorithm commit, the library's path
    replay |= {"wall_seconds": 250.0, "decision_seconds": 248.0,
               "versions": _versions(commit="later"),
               "library": LIB | {"path": "/elsewhere/lib.so"}}
    assert e46.row_differences(replay, stored) == []
    for key, value in (("score", 2_000_001), ("final_state_hash", "other"),
                       ("bands", stored["bands"] | {"18": 1}),
                       ("search", e46.search_of("d3w")), ("seeds_file_sha256", "x"),
                       ("tap_check", stored["tap_check"] | {"presses": 99})):
        assert e46.row_differences(replay | {key: value}, stored) == [key]
    assert e46.row_differences(replay | {"versions": _versions(engine={"commit": "e2"})},
                               stored) == ["versions"]
    assert e46.row_differences(replay | {"library": LIB | {"sha256": "other"}},
                               stored) == ["library"]
    missing = dict(replay)
    del missing["clears"]
    assert e46.row_differences(missing, stored) == ["clears"]


def _probe_b_file(tmp_path, monkeypatch, seeds):
    path = tmp_path / "probe_b_seeds.json"
    path.write_text(json.dumps({"seeds": seeds}))
    monkeypatch.setattr(e46, "PROBE_B", path)
    return path


def test_gate_writes_the_wiring_check(tmp_path, monkeypatch):
    base = _base()
    _probe_b_file(tmp_path, monkeypatch, SEEDS)
    monkeypatch.setattr(e46, "probe_b", lambda: SEEDS)
    monkeypatch.setattr(e46, "base_rows", lambda: base)
    monkeypatch.setattr(e46, "WIRING", tmp_path / "wiring_check.json")
    monkeypatch.setattr(e35, "library_record", lambda: LIB | {"path": "/here/lib.so"})
    monkeypatch.setattr(runner, "_record_versions", lambda: _versions("later"))
    monkeypatch.setattr(e39.e20, "_identity", lambda seed: f"state-{seed}")
    jobs = []

    def fake_map(fn, items, n):
        jobs.extend(items)
        assert fn is e46._row_job
        rows = [base[seed] | {"wall_seconds": 1.0} for _, seed, _, _ in items]
        rows[3] = rows[3] | {"score": 1}
        return rows

    monkeypatch.setattr(e46, "_map", fake_map)
    found = e46.gate(28, 4)
    assert [(s, seed) for s, seed, _, _ in jobs] == [("d3v18", s) for s in SEEDS[:28]]
    assert jobs[0][3]["search"] == e46.search_of("d3v18")
    assert found["games"] == 28 and found["matched_games"] == 27 and not found["matched"]
    assert found["per_game"][3]["fields_differing"] == ["score"]
    written = json.loads((tmp_path / "wiring_check.json").read_text())
    for key in ("games", "matched_games", "matched", "per_game", "library", "versions",
                "wall_seconds"):
        assert key in written


def test_timing_plays_d3w_on_4_seeds_7_times(tmp_path, monkeypatch):
    base = _base()
    _probe_b_file(tmp_path, monkeypatch, SEEDS)
    monkeypatch.setattr(e46, "probe_b", lambda: SEEDS)
    monkeypatch.setattr(e46, "TIMING", tmp_path / "timing.json")
    monkeypatch.setattr(e46, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(e35, "library_record", lambda: LIB)
    monkeypatch.setattr(runner, "_record_versions", lambda: _versions())
    monkeypatch.setattr(e39, "require_clean", lambda versions: None)
    monkeypatch.setattr(e39.e20, "_identity", lambda seed: f"state-{seed}")
    monkeypatch.setattr(e46, "_map", lambda fn, items, n: [
        _row("d3w", seed, 1_000_000 + i) | {"wall_seconds": 600.0 + i}
        for i, (_, seed, _, _) in enumerate(items)])
    found = e46.timing(28)
    assert found["games"] == 28 and found["seeds"] == SEEDS[:4]
    assert found["search"]["deep3"] == e46.D3W and found["jobs"] == 28
    assert found["mean_seconds_a_game"] == pytest.approx(613.5)
    assert found["mean_score"] == pytest.approx(1_000_013.5) and found["mean_lines"] == 40
    assert len((tmp_path / "runs" / "timing-d3w.jsonl").read_text().splitlines()) == 28
    assert set(json.loads((tmp_path / "timing.json").read_text())) >= {
        "search", "seeds", "jobs", "seconds_a_game", "mean_seconds_a_game", "mean_score",
        "mean_lines"}


# ---------------------------------------------------------------- play's refusals

def _play_setup(tmp_path, monkeypatch, library=LIB):
    _probe_b_file(tmp_path, monkeypatch, SEEDS)
    monkeypatch.setattr(e46, "probe_b", lambda: SEEDS)
    monkeypatch.setattr(e35, "library_record", lambda: library)
    monkeypatch.setattr(runner, "_record_versions", lambda: _versions())
    monkeypatch.setattr(e39, "require_clean", lambda versions: None)
    monkeypatch.setattr(e46, "Pool", None)  # no game may start


def test_play_refuses_a_library_the_gate_did_not_match(tmp_path, monkeypatch):
    _play_setup(tmp_path, monkeypatch, library=LIB | {"sha256": "another"})
    _wiring(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="library"):
        e46.play("d3w", tmp_path / "d3w.jsonl", 1)
    _wiring(tmp_path, monkeypatch, matched=False)
    with pytest.raises(ValueError, match="did not match"):
        e46.play("d3w", tmp_path / "d3w.jsonl", 1)
    assert not (tmp_path / "d3w.jsonl").exists()


def test_play_refuses_to_resume_a_file_of_another_setting(tmp_path, monkeypatch):
    _play_setup(tmp_path, monkeypatch)
    _wiring(tmp_path, monkeypatch)
    out = tmp_path / "d3w.jsonl"
    other = _row("d3v18", SEEDS[0], 1, commit="c0ffee") | {
        "seeds_file_sha256": e46._sha(e46.PROBE_B)}
    out.write_text(json.dumps(other) + "\n")
    with pytest.raises(ValueError, match="agent"):
        e46.play("d3w", out, 1)


# ---------------------------------------------------------------- the table

def test_table_plus_20000_all_positive_passes_the_bar(tmp_path, monkeypatch):
    _wiring(tmp_path, monkeypatch)
    base = _base()
    found = e46.compare(_arm(base, 20_000), base, SEEDS)
    assert found["complete"] and found["games"] == 500
    assert found["vs_base"]["score"]["mean"] == pytest.approx(20_000)
    assert found["vs_base"]["wins"]["higher"] == 500
    assert found["bar"] == e41.bar(found["vs_base"]) and found["bar"]["passed"]
    assert found["identity"]["arm"]["commits"] == ["c0ffee"]
    assert found["identity"]["base"]["commits"] == ["1e731b89"]
    assert found["report"]["games"] == 500 and "deaths" in found["report"]
    assert "18" in found["band_style"]


def test_table_plus_10000_fails_the_bar(tmp_path, monkeypatch):
    _wiring(tmp_path, monkeypatch)
    base = _base()
    found = e46.compare(_arm(base, 10_000), base, SEEDS)
    assert found["vs_base"]["score"]["mean"] == pytest.approx(10_000)
    assert found["bar"]["interval_above_0"] and not found["bar"]["gain_at_least_15000"]
    assert not found["bar"]["passed"]


def test_a_partial_set_gets_no_bar_line(tmp_path, monkeypatch, capsys):
    _wiring(tmp_path, monkeypatch)
    base = _base()
    rows = tmp_path / "d3w.jsonl"
    rows.write_text("".join(json.dumps(r) + "\n" for r in _arm(base, 20_000, SEEDS[:40])))
    monkeypatch.setattr(e46, "base_rows", lambda: base)
    monkeypatch.setattr(e46, "probe_b", lambda: SEEDS)
    assert e46.main(["table", "--rows", str(rows), "--out", str(tmp_path / "t.json")]) == 0
    printed = capsys.readouterr().out
    assert "partial: no verdict" in printed and "bar" not in printed
    written = json.loads((tmp_path / "t.json").read_text())
    assert written["bar"] is None and not written["complete"] and written["games"] == 40


def test_table_refuses_another_agents_rows(tmp_path, monkeypatch):
    _wiring(tmp_path, monkeypatch)
    base = _base()
    rows = _arm(base, 20_000, SEEDS[:5])
    rows[2] = rows[2] | {"agent": "d3v18"}
    with pytest.raises(ValueError, match="not d3w"):
        e46.compare(rows, base, SEEDS)
    with pytest.raises(ValueError, match="not d3w"):
        e46.compare([r | {"record_agent": "v36"} for r in rows[:2]], base, SEEDS)


def test_table_refuses_a_duplicate_seed(tmp_path, monkeypatch):
    _wiring(tmp_path, monkeypatch)
    base = _base()
    rows = _arm(base, 20_000, SEEDS[:5])
    with pytest.raises(ValueError, match="twice"):
        e46.compare(rows + rows[:1], base, SEEDS)


def test_table_refuses_rows_whose_library_differs_from_the_wiring_check(tmp_path,
                                                                        monkeypatch):
    other = LIB | {"sha256": "another"}
    base = {s: r | {"library": other} for s, r in _base().items()}
    _wiring(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="library"):
        e46.compare(_arm(base, 20_000, SEEDS[:5], library=other), base, SEEDS)
    # the path alone may differ
    base = _base()
    moved = LIB | {"path": "/elsewhere/lib.so"}
    e46.compare(_arm(base, 20_000, SEEDS[:5], library=moved), base, SEEDS)


def test_table_refuses_an_arm_and_base_of_different_engine_or_library(tmp_path,
                                                                      monkeypatch):
    _wiring(tmp_path, monkeypatch)
    base = _base()
    with pytest.raises(ValueError, match="differ in engine"):
        e46.compare(_arm(base, 0, SEEDS[:5], engine={"commit": "e2"}), base, SEEDS)
    with pytest.raises(ValueError, match="differ in library"):
        e46.compare(_arm(base, 0, SEEDS[:5], library=LIB | {"abi_version": 30}), base,
                    SEEDS)


def test_table_refuses_a_seed_the_base_does_not_hold_or_another_start(tmp_path,
                                                                      monkeypatch):
    _wiring(tmp_path, monkeypatch)
    base = _base()
    rows = _arm(base, 0, SEEDS[:3])
    with pytest.raises(ValueError, match="no base row"):
        e46.compare(rows + [rows[0] | {"seed": 7}], base, SEEDS)
    with pytest.raises(ValueError, match="another state"):
        e46.compare([rows[0] | {"initial_state_hash": "x"}], base, SEEDS)


# ---------------------------------------------------------------- the command line

@pytest.mark.parametrize("command", ["gate", "time", "play", "table"])
def test_each_subcommand_has_help(command, capsys):
    with pytest.raises(SystemExit) as stop:
        e46.main([command, "--help"])
    assert stop.value.code == 0
    assert "usage" in capsys.readouterr().out


def test_play_defaults_to_probe_b_and_runs_046(monkeypatch):
    calls = []
    monkeypatch.setattr(e46, "play", lambda *a: calls.append(a) or 0)
    assert e46.main(["play", "--setting", "d3w", "--jobs", "28"]) == 0
    assert calls == [("d3w", e46.RUNS / "d3w.jsonl", 28, None, None)]
    assert e46.PROBE_B.as_posix() == "runs/041/probe_b_seeds.json"
    assert e46.BASE_ROWS.as_posix() == "runs/041/b_d3v18.jsonl"

