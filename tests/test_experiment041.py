"""Experiment 041's checks: the setting wiring, play's refusals and the table arithmetic."""

from __future__ import annotations

import hashlib
import json

import pytest

from block_stack_ai import experiment012 as e12, experiment028 as e28, experiment031 as e31
from block_stack_ai import experiment035 as e35, experiment039 as e39, experiment041 as e41
from block_stack_ai import native, runner


# ---------------------------------------------------------------- settings

def test_base_is_v39r_search_and_arms_change_only_their_keys():
    base = e41.search_of("base")
    assert base == {"commit_level": e28.COMMIT_LEVEL, "adjust_k": e28.ADJUST_K,
                    "adjust_max_level": e28.ADJUST_MAX_LEVEL, "deep2_level": e28.DEEP2_LEVEL,
                    "deep2_k": e28.DEEP2_K, "deep3": None}
    assert base == {"commit_level": 29, "adjust_k": 8, "adjust_max_level": 28,
                    "deep2_level": 29, "deep2_k": 4, "deep3": None}
    c18_d18 = base | {"commit_level": 18, "deep2_level": 18}
    assert e41.search_of("c18_d18") == c18_d18
    assert e41.search_of("v18") == c18_d18
    assert e41.search_of("d3") == c18_d18 | {"deep3": [29, e28.NEVER, 2, 2, 2]}
    assert e41.search_of("d3")["deep3"] == e35.D3_FULL == e35.d3_setting()
    assert e41.search_of("n18") == base and e41.search_of("n29") == base
    with pytest.raises(ValueError):
        e41.search_of("c18")


def test_networks_are_v39r_s_and_v18_swaps_only_the_early_one():
    base = e41.networks("base")
    _, net = e31._frozen()
    assert base["early"]["sha256"] == hashlib.sha256(net).hexdigest()  # v15, the frozen net
    assert base["early"]["path"] == "experiments/023-self-taught-value/value_sweep15.bin"
    assert base["mid"]["path"] == "experiments/030-v29-search-taught/value_sweep8.bin"
    assert base["late"]["path"] == "experiments/031-v39-retuned-cap/value_sweep5.bin"
    for setting in ("c18_d18", "d3"):
        assert e41.networks(setting) == base
    v18 = e41.networks("v18")
    assert v18["early"]["path"] == "experiments/032-v18-search-taught/value_sweep9.bin"
    assert {k: v18[k] for k in ("mid", "late")} == {k: base[k] for k in ("mid", "late")}
    n18 = e41.networks("n18")
    assert n18["early"]["path"] == "experiments/036-20hz-full-reteach/stage2/value_sweep2.bin"
    assert {k: n18[k] for k in ("mid", "late")} == {k: base[k] for k in ("mid", "late")}
    n29 = e41.networks("n29")
    assert n29["mid"]["path"] == "experiments/036-20hz-full-reteach/stage3/value_sweep1.bin"
    assert {k: n29[k] for k in ("early", "late")} == {k: base[k] for k in ("early", "late")}
    for setting in e41.SETTINGS:
        for net in e41.networks(setting).values():
            assert e41.NETWORK_SHA256[net["path"]] == net["sha256"]


def test_a_network_that_is_not_its_pinned_file_stops(monkeypatch):
    monkeypatch.setitem(e41.NETWORK_SHA256, e41.N29, "0" * 64)
    e41.network_paths("n18")
    with pytest.raises(ValueError, match="pinned"):
        e41.network_paths("n29")


def test_game_passes_each_setting_to_the_native_game(monkeypatch):
    calls = []

    def fake(net, game, seed, **kw):
        calls.append((net, seed, kw))
        return {"inputs": b""}, None

    monkeypatch.setattr(native, "late_hybrid_game", fake)
    _, net = e31._frozen()
    read = lambda p: (runner.PROJECT_ROOT / p).read_bytes()  # noqa: E731
    late = e41.network_paths("base")["late"].read_bytes()
    mid = e41.network_paths("base")["mid"].read_bytes()
    for setting in e41.SETTINGS:
        e41._game(7, setting)
    for (early, seed, kw), setting in zip(calls, e41.SETTINGS):
        search = e41.search_of(setting)
        assert seed == 7
        assert early == {"v18": read(e41.V18), "n18": read(e41.N18),
                         "d3v18": read(e41.V18)}.get(setting, net)
        assert kw["mid"] == (read(e41.N29) if setting == "n29" else mid)
        assert kw["late"] == late
        assert (kw["late_from_lines"], kw["mid_from_lines"]) == (320, 230)
        assert {k: kw[k] for k in ("commit_level", "adjust_k", "adjust_max_level",
                                   "deep2_level", "deep2_k")} == \
            {k: search[k] for k in ("commit_level", "adjust_k", "adjust_max_level",
                                    "deep2_level", "deep2_k")}
        assert kw["deep3"] == (None if search["deep3"] is None else tuple(search["deep3"]))
        assert kw["explore"] == 0.0 and kw["switch_level"] == e28.NEVER
        assert kw["limits"].tap_interval == 2  # 30 Hz


def test_probe_a_is_035s_first_500():
    seeds = e41.probe_a()
    assert len(seeds) == 500 and seeds[:2] == [41904, 57415]
    assert e41.resolve_seeds(None) == (seeds, e35.SEEDS, "probe A")


# ---------------------------------------------------------------- play's refusals

LIB = {"path": "lib.so", "sha256": "L", "abi_version": 29}


def _versions(commit="c1", dirty=False):
    return {"engine": {"commit": "e1", "dirty": False},
            "fallgorithm": {"commit": commit, "dirty": dirty}}


def _ids(setting="c18_d18", **over):
    ids = {"agent": setting, "record_agent": "v39r", "tap_hz": 30,
           "search": {"commit_level": 18}, "networks": {"early": {"sha256": "n"}},
           "library": LIB, "versions": _versions(), "seeds_file": "s.json",
           "seeds_file_sha256": "s1", "seeds_list": "probe A"}
    return ids | over


def test_resume_refuses_another_setting_search_networks_or_run():
    out = e41.RUNS / "x.jsonl"
    done = [{"seed": 3} | _ids()]
    e41.require_resumable(done, _ids(), out)
    for other, name in ((_ids("d3"), "agent"), (_ids(seeds_file_sha256="s2"), "seeds file"),
                        (_ids(versions=_versions("c2")), "fallgorithm commit"),
                        (_ids(library=LIB | {"sha256": "L2"}), "library"),
                        (_ids(search={"commit_level": 29}), "search"),
                        (_ids(networks={"early": {"sha256": "m"}}), "networks"),
                        (_ids(seeds_list="file"), "seeds_list")):
        with pytest.raises(ValueError, match=name):
            e41.require_resumable(done, other, out)


def _play_setup(monkeypatch, versions):
    monkeypatch.setattr(e35, "library_record", lambda: LIB)
    monkeypatch.setattr(runner, "_record_versions", lambda: versions)
    monkeypatch.setattr(e41, "Pool", None)  # no game may start


def test_play_refuses_a_dirty_tree(tmp_path, monkeypatch):
    _play_setup(monkeypatch, _versions(dirty=True))
    monkeypatch.setattr(e39.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": ""})())
    with pytest.raises(ValueError, match="dirty"):
        e41.play("base", None, tmp_path / "out.jsonl", 1, limit=1)
    _play_setup(monkeypatch, _versions())
    monkeypatch.setattr(e39.subprocess, "run",
                        lambda *a, **k: type("R", (), {"stdout": " M src/x.py\n"})())
    with pytest.raises(ValueError, match="dirty"):
        e41.play("base", None, tmp_path / "out.jsonl", 1, limit=1)
    assert not (tmp_path / "out.jsonl").exists()


def test_play_refuses_to_resume_from_another_seeds_file(tmp_path, monkeypatch):
    _play_setup(monkeypatch, _versions())
    monkeypatch.setattr(e39.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": ""})())
    ids = e41.run_ids("base", e35.SEEDS, "probe A")
    out = tmp_path / "out.jsonl"
    row = {"seed": 3} | ids | {"seeds_file_sha256": "another"}
    out.write_text(json.dumps(row) + "\n")
    with pytest.raises(ValueError, match="seeds file"):
        e41.play("base", None, out, 1, limit=1)
    assert out.read_text() == json.dumps(row) + "\n"


def test_job_runs_the_tap_check_of_30_hz(monkeypatch):
    monkeypatch.setattr(e41.register, "checked_game",
                        lambda frozen, seed, play, agent: {"seed": seed, "agent": agent,
                                                           "inputs": "AA=="})
    seen = []
    monkeypatch.setattr(e39, "tap_check", lambda agent, inputs: seen.append(agent) or
                        {"tap_hz": 30, "passed": True})
    got = e41._job(("d3", 5))
    assert seen == ["v39r"] and got["agent"] == "d3" and got["tap_check"]["tap_hz"] == 30


def test_main_plays_a_setting_to_its_default_out(monkeypatch):
    calls = []
    monkeypatch.setattr(e41, "play", lambda *a: calls.append(a) or 0)
    assert e41.main(["play", "--setting", "v18", "--jobs", "3", "--limit", "4"]) == 0
    assert calls == [("v18", None, e41.RUNS / "v18.jsonl", 3, 4)]


# ---------------------------------------------------------------- the table

def _row(setting, seed, score, bands, clears, lines=None):
    """``clears``: band -> (single, double, triple, tetris)."""
    band_clears = {b: dict(zip(e39.CLEARS, clears.get(b, (0, 0, 0, 0)))) for b in e39.BANDS}
    total = sum(e39.CLEARS[c] * k for b in band_clears.values() for c, k in b.items())
    return {"seed": seed, "agent": setting, "record_agent": "v39r", "tap_hz": 30,
            "score": score, "lines": total if lines is None else lines,
            "bands": dict(zip(e39.BANDS, bands)), "band_clears": band_clears,
            "wall_seconds": 10.0, "search": {"s": setting}, "networks": {"n": 1},
            "versions": _versions(), "library": LIB, "seeds_file_sha256": "s1"}


def test_band_style_by_hand():
    rows = [_row("base", 1, 0, (1000, 500, 0, 0), {"18": (2, 0, 0, 2), "19-28": (0, 1, 0, 0)}),
            _row("base", 2, 0, (3000, 0, 0, 0), {"18": (0, 1, 0, 4)})]
    got = e41.band_style(rows)
    # 18: mean clears single 1, double 0.5, tetris 3 -> lines 1 + 1 + 12 = 14
    assert got["18"]["lines"] == 14
    assert got["18"]["tetris_share_of_lines"] == pytest.approx(12 / 14)
    assert got["18"]["points_per_line"] == pytest.approx(2000 / 14)
    assert got["19-28"]["lines"] == 1 and got["19-28"]["tetris_share_of_lines"] == 0
    assert got["19-28"]["points_per_line"] == 250
    assert got["29-38"]["tetris_share_of_lines"] is None
    assert got["29-38"]["points_per_line"] is None


def test_paired_against_base_on_the_same_seeds():
    base = {s: _row("base", s, sc, (sc, 0, 0, 0), {}, lines=10)
            for s, sc in ((1, 100), (2, 200), (3, 300))}
    arm = [_row("d3", 3, 330, (300, 30, 0, 0), {}, lines=12),
           _row("d3", 1, 90, (90, 0, 0, 0), {}, lines=10),
           _row("d3", 2, 260, (200, 60, 0, 0), {}, lines=11)]
    got = e41.paired(arm, base)
    assert got["score"]["mean"] == pytest.approx((30 - 10 + 60) / 3)
    assert got["lines"]["mean"] == pytest.approx(1)
    assert got["wins"] == {"higher": 2, "lower": 1, "equal": 0}
    assert got["bands"]["18"]["mean"] == pytest.approx(-10 / 3)
    assert got["bands"]["19-28"]["mean"] == pytest.approx(30)
    assert got["games"] == 3 and got["base_mean_same_seeds"] == 200
    assert got["score"]["ci95_low"] <= got["score"]["mean"] <= got["score"]["ci95_high"]
    assert got["score"]["rng_seed"] == e12.BOOTSTRAP_SEED
    assert got["mix"]["18"]["points_per_line"] is None  # no clears in these rows
    with pytest.raises(ValueError, match="no row"):
        e41.paired(arm + [_row("d3", 4, 1, (1, 0, 0, 0), {})], base)


def _write_rows(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


def test_table_groups_by_setting_and_pairs_against_base(tmp_path):
    base_rows = [_row("base", s, 100 * s, (100 * s, 0, 0, 0), {"18": (0, 0, 0, s)})
                 for s in (1, 2, 3, 4)]
    arm_rows = [_row("c18_d18", s, 100 * s + 50, (100 * s + 50, 0, 0, 0), {"18": (0, 0, 0, s)})
                for s in (4, 2, 3, 1)]
    a = _write_rows(tmp_path / "a.jsonl", base_rows)
    b = _write_rows(tmp_path / "b.jsonl", arm_rows)
    got = e41.table([b, a], tmp_path / "t.json")
    assert list(got["settings"]) == ["base", "c18_d18"]
    assert got["settings"]["base"]["summary"]["mean"] == 250
    assert "vs_base" not in got["settings"]["base"]
    vs = got["settings"]["c18_d18"]["vs_base"]
    assert vs["score"]["mean"] == 50 and vs["games"] == 4 and vs["base_mean_same_seeds"] == 250
    assert got["settings"]["c18_d18"]["band_style"]["18"]["tetris_share_of_lines"] == 1
    assert got["settings"]["c18_d18"]["band_style"]["18"]["points_per_line"] == \
        pytest.approx(300 / 10)
    # mix vs base: tetris share 1 - 1; points a line (300 - 250) / 10 (mean lines 4 x 2.5)
    mix = vs["mix"]["18"]
    assert mix["tetris_share_of_lines"] == 0
    assert mix["points_per_line"] == pytest.approx(50 / 10)
    assert mix["base_points_per_line"] == pytest.approx(250 / 10)
    assert json.loads((tmp_path / "t.json").read_text())["settings"]["base"]["summary"][
        "games"] == 4
    # a 50-point gain clears neither part of the bar's gain condition
    assert got["bar"]["arms"]["c18_d18"]["gain_at_least_15000"] is False
    assert not got["bar"]["arms"]["c18_d18"]["passed"]
    b.write_text(b.read_text() + json.dumps(arm_rows[0]) + "\n")
    with pytest.raises(ValueError, match="twice"):
        e41.table([a, b], tmp_path / "t.json")


def test_table_refuses_a_partial_set(tmp_path):
    base = _write_rows(tmp_path / "a.jsonl", [_row("base", s, 100, (100, 0, 0, 0), {})
                                              for s in (1, 2, 3, 4)])
    arm = _write_rows(tmp_path / "b.jsonl", [_row("d3", s, 100, (100, 0, 0, 0), {})
                                             for s in (2, 4)])
    with pytest.raises(ValueError, match="game counts.*base 4, d3 2"):
        e41.table([base, arm], tmp_path / "t.json")


@pytest.mark.parametrize("field, change", [
    ("fallgorithm commit", {"versions": _versions("c2")}),
    ("engine", {"versions": _versions() | {"engine": {"commit": "e2", "dirty": False}}}),
    ("library", {"library": LIB | {"sha256": "L2"}}),
    ("seeds_file_sha256", {"seeds_file_sha256": "s2"}),
])
def test_table_refuses_rows_of_another_commit_engine_library_or_seeds_file(
        tmp_path, field, change):
    base = _write_rows(tmp_path / "a.jsonl", [_row("base", s, 100, (100, 0, 0, 0), {})
                                              for s in (1, 2)])
    arm = _write_rows(tmp_path / "b.jsonl", [_row("n18", s, 100, (100, 0, 0, 0), {}) | change
                                             for s in (1, 2)])
    with pytest.raises(ValueError, match=f"differ in {field}") as raised:
        e41.table([base, arm], tmp_path / "t.json")
    assert "base:" in str(raised.value) and "n18:" in str(raised.value)
    # the library's path alone is where it was built, not which library it is
    moved = _write_rows(tmp_path / "c.jsonl", [_row("n18", s, 100, (100, 0, 0, 0), {})
                                               | {"library": LIB | {"path": "elsewhere.so"}}
                                               for s in (1, 2)])
    e41.table([base, moved], tmp_path / "t.json")


def test_bar_is_both_predeclared_conditions():
    def score(mean, low):
        return {"score": {"mean": mean, "ci95_low": low, "ci95_high": mean + 1}}
    assert e41.bar(score(15_000, 1))["passed"]
    got = e41.bar(score(14_999, 1))
    assert not got["passed"] and not got["gain_at_least_15000"] and got["interval_above_0"]
    got = e41.bar(score(20_000, 0))
    assert not got["passed"] and got["gain_at_least_15000"] and not got["interval_above_0"]


def _isolating_rows():
    """base 1000 a seed; c18_d18 +100 on base; d3 +100 on c18_d18; v18 -40 on c18_d18;
    n18 +20,000 on base."""
    rows = []
    for s in (1, 2, 3):
        b = 1000 * s
        for setting, score in (("base", b), ("c18_d18", b + 100), ("d3", b + 200),
                               ("v18", b + 60), ("n18", b + 20_000 + s)):
            rows.append(_row(setting, s, score, (score, 0, 0, 0), {}))
    return rows


def test_table_pairs_d3_and_v18_against_c18_d18(tmp_path):
    path = _write_rows(tmp_path / "rows.jsonl", _isolating_rows())
    got = e41.table([path], tmp_path / "t.json")["settings"]
    assert got["d3"]["vs_base"]["score"]["mean"] == 200
    assert got["d3"]["vs_c18_d18"]["score"]["mean"] == 100
    assert got["v18"]["vs_base"]["score"]["mean"] == 60
    assert got["v18"]["vs_c18_d18"]["score"]["mean"] == -40
    assert got["v18"]["vs_c18_d18"]["games"] == 3
    for setting in ("base", "c18_d18", "n18"):
        assert "vs_c18_d18" not in got[setting]


def test_main_table_reads_the_bar_from_base_pairs_only(tmp_path, capsys):
    path = _write_rows(tmp_path / "rows.jsonl", _isolating_rows())
    assert e41.main(["table", "--rows", str(path), "--out", str(tmp_path / "t.json")]) == 0
    out = capsys.readouterr().out
    bar_part = out[out.index("Bar, each arm vs base"):out.index("One change each")]
    one_change = out[out.index("One change each (not read for the bar):"):]
    for setting in ("c18_d18", "d3", "v18", "n18"):
        assert f"  {setting}: gain" in bar_part
    assert "vs c18_d18" not in bar_part
    assert ("  n18: gain +20,002, 95% (+20,001, +20,003); gain >= +15,000 pass, "
            "lower end > 0 pass -> PASS") in bar_part
    assert ("  d3: gain +200, 95% (+200, +200); gain >= +15,000 fail, lower end > 0 pass "
            "-> FAIL") in bar_part
    assert "  d3 vs c18_d18: 3 games, +100 (+100, +100), wins 3/0/0" in one_change
    assert "  v18 vs c18_d18: 3 games, -40 (-40, -40), wins 0/3/0" in one_change
    assert "base" not in one_change


def test_main_table_prints_the_gain_and_the_four_mix_numbers(tmp_path, capsys):
    rows = [_row("base", 1, 1200, (1200, 0, 0, 0), {"18": (0, 0, 0, 1)}),
            _row("n29", 1, 1300, (1200, 100, 0, 0), {"18": (0, 0, 0, 1), "19-28": (1, 0, 0, 0)})]
    path = tmp_path / "rows.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert e41.main(["table", "--rows", str(path), "--out", str(tmp_path / "x" / "t.json")]) == 0
    out = capsys.readouterr().out
    assert "base: 1 games, mean 1,200" in out and "vs base" not in out.split("\n")[0]
    assert "n29: 1 games, mean 1,300" in out and "vs base +100 (+100, +100)" in out
    assert "18: tetris 100.0%, 300 a line; 19-28: tetris 0.0%, 100 a line" in out
