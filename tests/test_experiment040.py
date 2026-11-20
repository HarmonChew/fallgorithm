"""Experiment 040's checks: the arm registry, the native-code refusals, the game wiring, the
timing rule, and a stored row file through the row schema, the gate and the table. No game is
played and the engine is not used (start states are faked where a path asks for one)."""

from __future__ import annotations

import json

import pytest

from block_stack_ai import experiment036 as e36, experiment039 as e39
from block_stack_ai import experiment040 as e40, experiment041 as e41, native

V36_SEARCH = {"commit_level": 18, "adjust_k": 8, "adjust_max_level": 28, "deep2_level": 18,
              "deep2_k": 4, "deep3": [29, 1000, 2, 2, 2]}


# ---------------------------------------------------------------- the registry

def test_the_four_arms_are_declared_and_two_play():
    assert e40.SETTINGS == ("base", "d3w", "d3e", "d4x", "safe")
    assert e40.PLAYABLE == ("base", "d3w", "d3e")
    assert e40.ARMS["d4x"].native and e40.ARMS["safe"].native
    assert e40.ARMS["d3w"].native is None and e40.ARMS["d3e"].native is None


def test_base_is_v36_search_and_the_arms_change_only_deep3():
    assert e40.search_of("base") == V36_SEARCH == e36.search()
    assert e40.search_of("d3w", timed=False) == V36_SEARCH | {"deep3": [29, 1000, 4, 4, 2]}
    assert e40.search_of("d3e", timed=False) == V36_SEARCH | {"deep3": [18, 1000, 2, 2, 2]}
    assert e40.D3W_CUT == [34, 38, 4, 4, 2]
    with pytest.raises(ValueError, match="one of"):
        e40.search_of("d3")


@pytest.mark.parametrize("arm", ["d4x", "safe"])
def test_native_arms_refuse_with_a_native_code_error(arm, tmp_path):
    with pytest.raises(e40.NativeCodeRequired, match="needs native code"):
        e40.search_of(arm)
    with pytest.raises(e40.NativeCodeRequired):
        e40.search_of(arm, timed=False)
    with pytest.raises(e40.NativeCodeRequired):
        e40.play(arm, tmp_path / "rows.jsonl", jobs=1)
    assert e40.main(["play", "--setting", arm, "--jobs", "1",
                     "--out", str(tmp_path / "rows.jsonl")]) == 1
    assert not (tmp_path / "rows.jsonl").exists()


def test_playable_arms_use_only_the_existing_native_options(monkeypatch):
    """d3w and d3e reach native.late_hybrid_game with v36's arguments and their deep3 only
    (fn_deep3_game: no lead, no new entry point)."""
    calls = []

    def fake(net, game, seed, **kw):
        calls.append(kw)
        return {"inputs": b""}, None

    monkeypatch.setattr(native, "late_hybrid_game", fake)
    monkeypatch.setattr(e36.e33, "check_tap_spacing", lambda inputs, interval: 0)
    agent = e40.e36eval.v36()
    e36._game(7, agent["early"], agent["mid"])  # how 036 played v36
    for setting in e40.PLAYABLE:
        e40._game(7, e40.search_of(setting, timed=False))
    plain = lambda kw: {k: v for k, v in kw.items()  # noqa: E731
                        if k not in ("params", "dump", "deep3")}
    v36, base, *arms = calls
    assert plain(base) == plain(v36) and base["deep3"] == v36["deep3"]
    assert bytes(base["params"]) == bytes(v36["params"])
    assert "lead" not in base and base["deep3"] == (29, 1000, 2, 2, 2)
    for kw, setting in zip(arms, e40.PLAYABLE[1:]):
        assert "lead" not in kw
        assert kw["deep3"] == tuple(e40.ARMS[setting].deep3)
        assert plain(kw) == plain(base) and bytes(kw["params"]) == bytes(base["params"])
    # the native layer accepts these values (c_api checks roots > 0 needs k, k2 >= 1)
    for setting in ("d3w", "d3e"):
        assert all(v >= 1 for v in e40.ARMS[setting].deep3)


# ---------------------------------------------------------------- the timing rule

def _timed(**seconds):
    return {label: {"mean_seconds_a_game": s} for label, s in seconds.items()}


def test_timing_rule():
    fast = e40.timing_decision(_timed(base=180, d3w=300, d3e=340))
    assert fast["d3w"] == {"deep3": e40.D3W_FULL, "dropped": False,
                           "reason": "full: under 350 s"}
    assert fast["d3e"]["deep3"] == e40.D3E and not fast["d3e"]["dropped"]
    slow = e40.timing_decision(_timed(base=180, d3w=500, d3w_cut=320, d3e=351))
    assert slow["d3w"]["deep3"] == e40.D3W_CUT and not slow["d3w"]["dropped"]
    assert slow["d3e"]["dropped"]
    worst = e40.timing_decision(_timed(base=180, d3w=500, d3w_cut=400, d3e=200))
    assert worst["d3w"]["dropped"]


def test_play_resolves_through_timing_and_refuses_without_it(monkeypatch, tmp_path):
    monkeypatch.setattr(e40, "TIMING", tmp_path / "timing.json")
    with pytest.raises(ValueError, match="run time first"):
        e40.search_of("d3w")
    decision = e40.timing_decision(_timed(base=180, d3w=500, d3w_cut=320, d3e=400))
    (tmp_path / "timing.json").write_text(json.dumps({"decision": decision}))
    assert e40.search_of("d3w")["deep3"] == e40.D3W_CUT
    with pytest.raises(ValueError, match="dropped"):
        e40.search_of("d3e")


# ---------------------------------------------------------------- stored rows

@pytest.fixture(scope="module")
def stored():
    return e40.stored()


def test_stored_base_is_v36_on_probe_a(stored):
    assert list(stored) == e36.probe_seeds("A") and len(stored) == 500


def _row_file(tmp_path, stored, setting, count, shift=0):
    """A row file as play writes it, built from stored v36 games (score moved by
    ``shift`` to stand for an arm), with run ids of this module."""
    ids = {"agent": setting, "record_agent": "v36", "tap_hz": 20,
           "search": e40.search_of("base") if setting == "base"
           else e40.search_of(setting, timed=False),
           "networks": e40.networks(),
           "library": {"path": "x", "sha256": "abc", "abi_version": 29},
           "versions": {"fallgorithm": {"commit": "c0ffee", "dirty": False},
                        "engine": {"commit": "e1"}},
           "seeds_file": str(e36.SEEDS), "seeds_file_sha256": "s", "seeds_list": "probe A"}
    rows = []
    for seed in list(stored)[:count]:
        row = e40.stored_row(stored[seed], f"state-{seed}") | ids
        row["score"] += shift
        row["bands"] = row["bands"] | {"29-38": row["bands"]["29-38"] + shift}
        rows.append(row)
    path = tmp_path / f"{setting}.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path, rows


def _gate_file(tmp_path, monkeypatch, rows, matched=True):
    wiring = tmp_path / "wiring_check.json"
    wiring.write_text(json.dumps({"matched": matched, "matched_games": 28,
                                  "library": rows[0]["library"],
                                  "versions": rows[0]["versions"]}))
    monkeypatch.setattr(e40, "WIRING", wiring)


def test_row_schema_is_039_game_record(tmp_path, stored):
    path, rows = _row_file(tmp_path, stored, "d3w", 3)
    back = e39.read_records(path)
    assert back == rows
    for field in e40.ROW_FIELDS + ("wall_seconds", "decision_seconds", "agent",
                                   "record_agent", "search", "networks", "library",
                                   "versions", "seeds_file_sha256", "seeds_list"):
        assert field in back[0]
    assert back[0]["tap_check"]["tap_hz"] == 20 and back[0]["tap_check"]["passed"]
    assert sum(back[0]["bands"].values()) == back[0]["score"]
    e40.check_rows(back, stored, str(path))


def test_check_rows_refuses_what_cannot_pair(tmp_path, stored):
    _, rows = _row_file(tmp_path, stored, "d3w", 3)
    with pytest.raises(ValueError, match="twice"):
        e40.check_rows(rows + rows[:1], stored, "x")
    with pytest.raises(ValueError, match="mix search"):
        e40.check_rows([rows[0], rows[1] | {"search": e40.search_of("base")}], stored, "x")
    with pytest.raises(ValueError, match="another state"):
        e40.check_rows([rows[0] | {"initial_state_hash": "0"}], stored, "x")
    with pytest.raises(ValueError, match="no stored v36 game"):
        e40.check_rows([rows[0] | {"seed": 70_000}], stored, "x")
    with pytest.raises(e40.NativeCodeRequired):
        e40.check_rows([r | {"agent": "safe"} for r in rows], stored, "x")


def test_the_gate_accepts_its_rows_and_refuses_another_build(tmp_path, monkeypatch, stored):
    _, rows = _row_file(tmp_path, stored, "d3w", 2)
    _gate_file(tmp_path, monkeypatch, rows)
    e40.require_gate(rows[0]["library"], rows[0]["versions"]["engine"])
    with pytest.raises(ValueError, match="another native library"):
        e40.require_gate(rows[0]["library"] | {"sha256": "def"},
                         rows[0]["versions"]["engine"])
    with pytest.raises(ValueError, match="another engine"):
        e40.require_gate(rows[0]["library"], {"commit": "e2"})
    _gate_file(tmp_path, monkeypatch, rows, matched=False)
    with pytest.raises(ValueError, match="did not match"):
        e40.require_gate(rows[0]["library"], rows[0]["versions"]["engine"])


def test_table_pairs_a_stored_row_file_and_applies_the_bar(tmp_path, monkeypatch, stored):
    complete, rows = _row_file(tmp_path, stored, "d3w", 500, shift=20_000)
    partial, _ = _row_file(tmp_path, stored, "d3e", 40, shift=-5_000)
    _gate_file(tmp_path, monkeypatch, rows)
    found = e40.table([complete, partial], tmp_path / "table.json")
    d3w, d3e = found["settings"]["d3w"], found["settings"]["d3e"]
    assert d3w["complete"] and not d3e["complete"]
    assert d3w["vs_base"]["score"]["mean"] == pytest.approx(20_000)
    assert d3w["vs_base"]["bands"]["29-38"]["mean"] == pytest.approx(20_000)
    assert d3w["vs_base"]["wins"]["higher"] == 500
    assert found["bar"]["arms"] == {"d3w": e41.bar(d3w["vs_base"])}
    assert found["bar"]["arms"]["d3w"]["passed"]
    assert "d3e" not in found["bar"]["arms"]  # a partial set gets no verdict
    assert found["next"] == "d3w gains: it is the setting for the record attempt"
    report = d3w["report"]
    base = found["base_report"]
    assert report["deaths"] == base["deaths"]  # only the scores were moved
    assert sum(base["deaths"].values()) + base["other_endings"] == 500
    assert set(report["deaths"]) == {"before 230", "230-319", "320-329", "330+"}
    assert 0 <= report["p39"] <= report["p320"] <= 1
    assert report["by_band"]["29-38"]["points"] == pytest.approx(
        base["by_band"]["29-38"]["points"] + 20_000)
    assert json.loads((tmp_path / "table.json").read_text())["settings"]["d3w"]["complete"]


def test_table_refuses_rows_without_the_gate(tmp_path, monkeypatch, stored):
    path, _ = _row_file(tmp_path, stored, "d3w", 5)
    monkeypatch.setattr(e40, "WIRING", tmp_path / "missing.json")
    with pytest.raises(ValueError, match="run check"):
        e40.table([path], tmp_path / "table.json")
