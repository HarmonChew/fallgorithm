"""Experiment 047's checks: the two settings, the pinned V29, the game wiring (one change: the
mid network), the command surface, the bar's two parts, and stored rows through the row
checks, the gate and the table. No game is played and the engine is not used (start states
are faked where a path asks for one)."""

from __future__ import annotations

import json

import pytest

from block_stack_ai import experiment036 as e36, experiment039 as e39
from block_stack_ai import experiment047 as e47, native

V36_SEARCH = {"commit_level": 18, "adjust_k": 8, "adjust_max_level": 28, "deep2_level": 18,
              "deep2_k": 4, "deep3": [29, 1000, 2, 2, 2]}
V36_MID = "experiments/036-20hz-full-reteach/stage3/value_sweep1.bin"


# ---------------------------------------------------------------- the settings

def test_two_settings_one_search():
    assert e47.SETTINGS == ("base", "v29")
    assert e47.search_of("base") == e47.search_of("v29") == V36_SEARCH == e36.search()
    with pytest.raises(ValueError, match="one of"):
        e47.search_of("d3v18")


def test_v29_changes_only_the_mid_network():
    base, v29 = e47.networks("base"), e47.networks("v29")
    agent = e47.e36eval.v36()
    assert base == {role: {"path": agent[role], "sha256": sha}
                    for role, sha in zip(("early", "mid", "late"), agent["shas"])}
    assert base["mid"]["path"] == V36_MID
    assert v29 == base | {"mid": {"path": e47.V29, "sha256": e47.V29_SHA256}}
    assert e47.V29 == "experiments/030-v29-search-taught/value_sweep8.bin"
    assert e47.V29_SHA256 == \
        "6d6883a4f2e6db8bc65f98e6fab4ab84b4fb389425bedf3010b35f94eb523239"


def test_a_v29_file_of_another_sha_is_refused(monkeypatch):
    monkeypatch.setattr(e47, "V29_SHA256", "0" * 64)
    with pytest.raises(ValueError, match="not the pinned file"):
        e47.network_paths("v29")
    with pytest.raises(ValueError, match="not the pinned file"):
        e47._game(7, "v29")
    with pytest.raises(ValueError, match="not the pinned file"):
        e47.networks("v29")
    e47.network_paths("base")  # base does not read V29


def test_the_game_is_v36s_with_only_the_mid_network_swapped(monkeypatch):
    """Both settings reach native.late_hybrid_game with 036's v36 arguments; v29 differs
    in the mid network's bytes alone."""
    calls = []

    def fake(net, game, seed, **kw):
        calls.append((net, game, seed, kw))
        return {"inputs": b""}, None

    monkeypatch.setattr(native, "late_hybrid_game", fake)
    monkeypatch.setattr(e36.e33, "check_tap_spacing", lambda inputs, interval: 0)
    agent = e47.e36eval.v36()
    e36._game(7, agent["early"], agent["mid"])  # how 036 played v36
    e47._game(7, "base")
    e47._game(7, "v29")
    plain = lambda kw: {k: v for k, v in kw.items()  # noqa: E731
                        if k not in ("params", "dump", "mid")}
    (n36, g36, s36, v36), (nb, gb, sb, base), (nv, gv, sv, v29) = calls
    assert (nb, gb, sb) == (n36, g36, s36) == (nv, gv, sv)
    assert plain(base) == plain(v36) == plain(v29)
    assert bytes(base["params"]) == bytes(v36["params"]) == bytes(v29["params"])
    assert base["mid"] == v36["mid"] == e47._abs(V36_MID).read_bytes()
    assert v29["mid"] == e47._abs(e47.V29).read_bytes() != base["mid"]
    assert base["deep3"] == (29, 1000, 2, 2, 2)


# ---------------------------------------------------------------- the command surface

def test_argparse_surface(monkeypatch, tmp_path):
    called = {}
    monkeypatch.setattr(e47, "gate", lambda games, jobs: called.setdefault(
        "gate", (games, jobs)) and {"matched_games": 0, "games": games, "matched": False})
    monkeypatch.setattr(e47, "play", lambda *a: called.setdefault("play", a) and 0)
    assert e47.main(["gate", "--games", "3", "--jobs", "8"]) == 1
    assert called["gate"] == (3, 3)
    assert e47.main(["play", "--setting", "v29", "--jobs", "2", "--limit", "5"]) == 0
    assert called["play"] == ("v29", e47.RUNS / "v29.jsonl", 2, 5)
    for bad in (["play", "--setting", "base", "--jobs", "1"],
                ["play", "--setting", "v29"], ["table", "--rows", "x"], ["check"]):
        with pytest.raises(SystemExit):
            e47.main(bad)
    assert e47.main(["table", "--rows", str(tmp_path / "none.jsonl"),
                     "--out", str(tmp_path / "t.json")]) == 1


def test_base_is_never_played(tmp_path):
    with pytest.raises(ValueError, match="not played"):
        e47.play("base", tmp_path / "rows.jsonl", jobs=1)
    assert not (tmp_path / "rows.jsonl").exists()


def test_timing_is_4_seeds_by_7_copies():
    seeds = e47.timing_seeds()
    assert len(seeds) == 28 and seeds[:7] == [e36.probe_seeds("A")[0]] * 7
    assert sorted(set(seeds), key=seeds.index) == e36.probe_seeds("A")[:4]


# ---------------------------------------------------------------- the bar

def _pair(gain, share):
    return {"score": {"mean": gain, "ci95_low": gain - 1, "ci95_high": gain + 1},
            "mix": {"29-38": {"tetris_share_of_lines": share}}}


def test_the_bar_needs_both_parts():
    assert (e47.BAR_GAIN, e47.BAR_SHARE) == (25_000, 0.05)
    assert e47.bar(_pair(25_000, 0.05))["passed"]
    gain_short = e47.bar(_pair(24_999, 0.20))
    assert not gain_short["gain_ok"] and gain_short["share_ok"] and not gain_short["passed"]
    share_short = e47.bar(_pair(60_000, 0.049))
    assert share_short["gain_ok"] and not share_short["share_ok"]
    assert not share_short["passed"]
    assert not e47.bar(_pair(60_000, None))["passed"]


# ---------------------------------------------------------------- stored rows

@pytest.fixture(scope="module")
def stored():
    return e47.stored()


def test_stored_base_is_v36_on_probe_a(stored):
    assert list(stored) == e36.probe_seeds("A") and len(stored) == 500
    assert e47.BASE_GAMES_SHA256 == \
        "a23096817be65b4ec76e08848e484c815591aab001cf461578b6f5b4f039c93b"


def _row_file(tmp_path, stored, count, shift=0, tetris=0, setting="v29"):
    """A row file as play writes it, built from stored v36 games (score moved by ``shift``;
    up to ``tetris`` sets of four 29-38 singles a game turned into one tetris each), with
    run ids of this module."""
    ids = {"agent": setting, "record_agent": "v36", "tap_hz": 20,
           "search": e47.search_of(setting), "networks": e47.networks(setting),
           "library": {"path": "x", "sha256": "abc", "abi_version": 29},
           "versions": {"fallgorithm": {"commit": "c0ffee", "dirty": False},
                        "engine": {"commit": "e1"}},
           "seeds_file": str(e36.SEEDS), "seeds_file_sha256": "s", "seeds_list": "probe A"}
    rows = []
    for seed in list(stored)[:count]:
        row = e47.stored_row(stored[seed], f"state-{seed}") | ids
        row["score"] += shift
        row["bands"] = row["bands"] | {"29-38": row["bands"]["29-38"] + shift}
        band = row["band_clears"]["29-38"]
        k = min(tetris, band["single"] // 4)
        row["band_clears"] = row["band_clears"] | {
            "29-38": band | {"single": band["single"] - 4 * k, "tetris": band["tetris"] + k}}
        rows.append(row)
    path = tmp_path / f"{setting}.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path, rows


def _gate_file(tmp_path, monkeypatch, rows, matched=True):
    wiring = tmp_path / "wiring_check.json"
    wiring.write_text(json.dumps({"matched": matched, "matched_games": 28,
                                  "library": rows[0]["library"],
                                  "versions": rows[0]["versions"]}))
    monkeypatch.setattr(e47, "WIRING", wiring)


def test_row_schema_is_039_game_record(tmp_path, stored):
    path, rows = _row_file(tmp_path, stored, 3)
    back = e39.read_records(path)
    assert back == rows
    for field in e47.ROW_FIELDS + ("wall_seconds", "decision_seconds", "agent",
                                   "record_agent", "search", "networks", "library",
                                   "versions", "seeds_file_sha256", "seeds_list"):
        assert field in back[0]
    assert back[0]["networks"]["mid"]["path"] == e47.V29
    assert back[0]["tap_check"]["tap_hz"] == 20 and back[0]["tap_check"]["passed"]
    e47.check_rows(back, stored, str(path))


def test_check_rows_refuses_what_cannot_pair(tmp_path, stored):
    _, rows = _row_file(tmp_path, stored, 3)
    with pytest.raises(ValueError, match="no rows"):
        e47.check_rows([], stored, "x")
    with pytest.raises(ValueError, match="twice"):
        e47.check_rows(rows + rows[:1], stored, "x")
    with pytest.raises(ValueError, match="mix networks"):
        e47.check_rows([rows[0], rows[1] | {"networks": e47.networks("base")}], stored, "x")
    with pytest.raises(ValueError, match="not v29's"):
        e47.check_rows([r | {"networks": e47.networks("base")} for r in rows], stored, "x")
    with pytest.raises(ValueError, match="search is not v36's"):
        e47.check_rows([r | {"search": V36_SEARCH | {"deep3": [29, 1000, 4, 4, 2]}}
                        for r in rows], stored, "x")
    with pytest.raises(ValueError, match="not 'v29'"):
        e47.check_rows([r | {"agent": "base"} for r in rows], stored, "x")
    with pytest.raises(ValueError, match="another state"):
        e47.check_rows([rows[0] | {"initial_state_hash": "0"}], stored, "x")
    with pytest.raises(ValueError, match="no stored v36 game"):
        e47.check_rows([rows[0] | {"seed": 70_000}], stored, "x")
    with pytest.raises(ValueError, match="mix fallgorithm commit"):
        e47.check_rows([rows[0], rows[1] | {"versions": rows[1]["versions"] | {
            "fallgorithm": {"commit": "other", "dirty": False}}}], stored, "x")


def test_the_gate_accepts_its_rows_and_refuses_another_build(tmp_path, monkeypatch, stored):
    _, rows = _row_file(tmp_path, stored, 2)
    _gate_file(tmp_path, monkeypatch, rows)
    e47.require_gate(rows[0]["library"], rows[0]["versions"]["engine"])
    with pytest.raises(ValueError, match="another native library"):
        e47.require_gate(rows[0]["library"] | {"sha256": "def"},
                         rows[0]["versions"]["engine"])
    with pytest.raises(ValueError, match="another engine"):
        e47.require_gate(rows[0]["library"], {"commit": "e2"})
    _gate_file(tmp_path, monkeypatch, rows, matched=False)
    with pytest.raises(ValueError, match="did not match"):
        e47.require_gate(rows[0]["library"], rows[0]["versions"]["engine"])
    monkeypatch.setattr(e47, "WIRING", tmp_path / "missing.json")
    with pytest.raises(ValueError, match="run gate"):
        e47.require_gate(rows[0]["library"], rows[0]["versions"]["engine"])


def test_play_refuses_without_the_gate(tmp_path, monkeypatch):
    monkeypatch.setattr(e47, "WIRING", tmp_path / "missing.json")
    assert e47.main(["play", "--setting", "v29", "--jobs", "1",
                     "--out", str(tmp_path / "rows.jsonl")]) == 1
    assert not (tmp_path / "rows.jsonl").exists()


def test_table_pairs_a_complete_file_and_applies_the_bar(tmp_path, monkeypatch, stored,
                                                         capsys):
    path, rows = _row_file(tmp_path, stored, 500, shift=30_000, tetris=3)
    _gate_file(tmp_path, monkeypatch, rows)
    found = e47.table(path, tmp_path / "table.json")
    pair = found["vs_base"]
    assert found["complete"] and found["games"] == 500
    assert pair["score"]["mean"] == pytest.approx(30_000)
    assert pair["bands"]["29-38"]["mean"] == pytest.approx(30_000)
    assert pair["wins"]["higher"] == 500
    share = pair["mix"]["29-38"]["tetris_share_of_lines"]
    assert share == pytest.approx(
        found["mix"]["v29"]["29-38"]["tetris_share_of_lines"]
        - found["mix"]["v36_same_seeds"]["29-38"]["tetris_share_of_lines"])
    assert found["bar"]["gain_ok"]
    assert found["bar"]["share_change"] == share
    assert found["bar"]["share_ok"] == (share >= 0.05)
    assert found["report"]["deaths"] == found["base_report_same_seeds"]["deaths"]
    assert json.loads((tmp_path / "table.json").read_text())["complete"]
    assert e47.main(["table", "--rows", str(path), "--out", str(tmp_path / "t2.json")]) == 0
    printed = capsys.readouterr().out.splitlines()
    assert printed[0].startswith("v29: 500 games, vs v36 +30,000")
    assert printed[1].startswith("bar (a) gain +30,000 >= +25,000: pass")
    assert printed[2].startswith("bar (b) 29-38 tetris share")
    assert printed[3] in ("bar v29: PASS", "bar v29: FAIL")


def test_table_gives_no_verdict_on_a_partial_set(tmp_path, monkeypatch, stored, capsys):
    path, rows = _row_file(tmp_path, stored, 40, shift=-5_000)
    _gate_file(tmp_path, monkeypatch, rows)
    assert e47.main(["table", "--rows", str(path), "--out", str(tmp_path / "t.json")]) == 0
    printed = capsys.readouterr().out.splitlines()
    assert printed[0].endswith("(partial: no verdict)")
    assert "fail" in printed[1] and len(printed) == 3


def test_table_refuses_rows_without_the_gate(tmp_path, monkeypatch, stored):
    path, _ = _row_file(tmp_path, stored, 5)
    monkeypatch.setattr(e47, "WIRING", tmp_path / "missing.json")
    with pytest.raises(ValueError, match="run gate"):
        e47.table(path, tmp_path / "table.json")
