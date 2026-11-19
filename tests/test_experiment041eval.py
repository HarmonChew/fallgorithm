"""Experiment 041's record attempt: stored-game pairing, the gate, refusals and the summary.

No game is played: the gate's games are the stored ones handed back, and the start-state
identity is stubbed so the engine is not needed.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from block_stack_ai import experiment012 as e12, experiment025 as e25, experiment035 as e35
from block_stack_ai import experiment039 as e39, experiment041 as e41
from block_stack_ai import experiment041eval as m, runner

LIB = {"path": "lib.so", "sha256": "L", "abi_version": 29}
ENGINE = {"commit": "e1", "dirty": False}


def _versions(commit="c1"):
    return {"engine": ENGINE, "fallgorithm": {"commit": commit, "dirty": False}}


class InlinePool:
    """multiprocessing.Pool's surface, run in this process."""

    def __init__(self, jobs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def map(self, fn, jobs, chunksize=1):
        return [fn(j) for j in jobs]

    imap_unordered = map


@pytest.fixture
def setup(monkeypatch, tmp_path):
    monkeypatch.setattr(e35, "library_record", lambda: LIB)
    monkeypatch.setattr(runner, "_record_versions", lambda: _versions())
    monkeypatch.setattr(e39.e20, "_identity", lambda seed: f"state-{seed}")
    monkeypatch.setattr(e39.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": ""})())
    monkeypatch.setattr(m, "OUT", tmp_path)
    monkeypatch.setattr(m, "GATE", tmp_path / "record_gate.json")
    monkeypatch.setattr(m, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(m, "Pool", None)  # no game may start unless a test says so
    return tmp_path


def _gate_file(path, **over):
    found = {"matched": True, "matched_games": 28, "games": 28, "library": LIB,
             "versions": _versions("c0")} | over
    path.write_text(json.dumps(found))


def _rows(stage, seeds, delta, **over):
    """d3v18 rows on ``seeds``: the stored game's score plus ``delta[i]``."""
    _, episodes = m.stored(stage)
    ids = m.run_ids(m.SETTING, stage)
    return [{"seed": s, "score": episodes[s]["result"]["score"] + d,
             "lines": episodes[s]["result"]["lines"],
             "initial_state_hash": episodes[s]["initial_state_hash"], "wall_seconds": 100.0}
            | ids | over for s, d in zip(seeds, delta)]


def _write_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


# ---------------------------------------------------------------- stored games

def test_stored_seeds_are_the_stage_lists_from_031b_s_games():
    for stage, n in (("development", 500), ("heldout", 1000)):
        seeds, episodes = m.stored(stage)
        assert len(seeds) == n == len(episodes) and seeds == e25._seeds(stage)
        assert list(episodes) == seeds
    assert m.stored("development")[0][:2] == [46312, 18110]
    assert m.stored("heldout")[0][:2] == [61737, 24534]
    with pytest.raises(ValueError, match="stage"):
        m.stored("screening")


def test_stored_refuses_another_seed_list_or_summary(monkeypatch, tmp_path):
    real = e25._seeds
    monkeypatch.setattr(e25, "_seeds", lambda stage: list(reversed(real(stage))))
    with pytest.raises(ValueError, match="seeds in order"):
        m.stored("development")
    monkeypatch.setattr(e25, "_seeds", real)
    summary = json.loads((runner.PROJECT_ROOT / m.STORED_SUMMARY["development"]).read_text())
    summary["summary"]["v39r"]["mean_score"] += 1
    other = tmp_path / "development.json"
    other.write_text(json.dumps(summary))
    monkeypatch.setitem(m.STORED_SUMMARY, "development", other)
    with pytest.raises(ValueError, match="summarizes"):
        m.stored("development")


def test_run_ids_name_the_stored_games_file_and_the_stage(setup):
    ids = m.run_ids("d3v18", "heldout")
    assert ids["agent"] == "d3v18" and ids["record_agent"] == "v39r"
    assert ids["search"] == e41.search_of("d3v18") and ids["networks"] == e41.networks("d3v18")
    assert ids["seeds_file"] == "experiments/031-v39-retuned-cap/games/heldout-v39r.json.gz"
    assert ids["seeds_list"] == "heldout" and len(ids["seeds_file_sha256"]) == 64


# ---------------------------------------------------------------- the gate

def _replay_stored(monkeypatch, change=lambda e: e):
    _, episodes = m.stored("heldout")

    def job(arg):
        setting, seed = arg
        assert setting == "base"
        episode = change(json.loads(json.dumps(episodes[seed])))
        check = e39.tap_check("v39r", __import__("base64").b64decode(episode["inputs"]))
        return episode | {"tap_check": check, "wall_seconds": 1.0}

    monkeypatch.setattr(e41, "_job", job)
    monkeypatch.setattr(m, "Pool", InlinePool)


def test_gate_matches_the_stored_games_through_the_row_path(setup, monkeypatch):
    _replay_stored(monkeypatch)
    found = m.gate(4)
    assert found["games"] == 28 and found["matched_games"] == 28 and found["matched"]
    assert found["setting"] == "base" and found["search"] == e41.search_of("base")
    assert found["per_game"][0]["seed"] == m.stored("heldout")[0][0]
    assert json.loads(m.GATE.read_text())["matched"] is True


def test_gate_fails_on_other_inputs_or_row_fields(setup, monkeypatch):
    seeds = m.stored("heldout")[0]

    def change(episode):
        if episode["seed"] == seeds[0]:
            episode["result"]["final_state_hash"] = "other"
        if episode["seed"] == seeds[1]:
            episode["inputs"] = "AAAA" + episode["inputs"][4:].replace("A", "B", 1)
        return episode

    _replay_stored(monkeypatch, change)
    found = m.gate(4)
    assert found["matched_games"] == 26 and not found["matched"]
    assert found["per_game"][0]["fields_differing"] == ["final_state_hash"]
    assert found["per_game"][1]["inputs_match"] is False


def test_require_gate(setup):
    with pytest.raises(ValueError, match="missing"):
        m.require_gate(LIB, ENGINE)
    _gate_file(m.GATE, matched=False, matched_games=27)
    with pytest.raises(ValueError, match="did not match"):
        m.require_gate(LIB, ENGINE)
    _gate_file(m.GATE)
    m.require_gate(LIB | {"path": "elsewhere.so"}, ENGINE)  # same build, other checkout
    with pytest.raises(ValueError, match="library"):
        m.require_gate(LIB | {"sha256": "L2"}, ENGINE)
    with pytest.raises(ValueError, match="engine"):
        m.require_gate(LIB, ENGINE | {"commit": "e2"})


# ---------------------------------------------------------------- play's refusals

def test_play_refuses_without_a_matched_gate(setup):
    with pytest.raises(ValueError, match="run gate"):
        m.play("development", 1)
    assert not m.rows_path("development").exists()


def test_heldout_needs_development_kept(setup):
    _gate_file(m.GATE)
    with pytest.raises(ValueError, match="missing"):
        m.play("heldout", 1)
    m.result_path("development").write_text(json.dumps({"kept": False}))
    with pytest.raises(ValueError, match="did not keep"):
        m.play("heldout", 1)


def test_play_refuses_to_resume_another_run(setup):
    _gate_file(m.GATE)
    seeds = m.stored("development")[0]
    out = m.rows_path("development")
    for rows, match in ((_rows("development", seeds[:1], [0], agent="d3"), "agent"),
                        (_rows("heldout", m.stored("heldout")[0][:1], [0]), "seeds file"),
                        (_rows("development", seeds[:1], [0], versions=_versions("c9")),
                         "fallgorithm commit"),
                        (_rows("development", seeds[:1], [0]), "")):
        if not match:  # a seed the stored games do not have
            rows, match = [rows[0] | {"seed": next(s for s in range(1 << 16)
                                                   if s not in seeds)}], "pair"
        _write_rows(out, rows)
        with pytest.raises(ValueError, match=match):
            m.play("development", 1)


def test_play_writes_one_row_a_game_and_resumes(setup, monkeypatch):
    _gate_file(m.GATE)
    seeds, episodes = m.stored("development")
    played = []

    def row_job(job):
        setting, seed, state, ids = job
        played.append(seed)
        return {"row": _rows("development", [seed], [5])[0] | {"start_state": state},
                "inputs": ""}

    monkeypatch.setattr(m, "_row_job", row_job)
    monkeypatch.setattr(m, "Pool", InlinePool)
    assert m.play("development", 2, limit=3) == 3
    assert m.play("development", 2, limit=4) == 1
    assert played == seeds[:4]
    rows = e39.read_records(m.rows_path("development"))
    assert [r["seed"] for r in rows] == seeds[:4] and all(r["agent"] == "d3v18" for r in rows)


# ---------------------------------------------------------------- summarize

def test_summarize_pairs_partial_rows_by_seed_without_a_verdict(setup, capsys):
    _gate_file(m.GATE)
    seeds, episodes = m.stored("development")
    delta = [30_000, -10_000, 25_000]
    rows = _rows("development", seeds[:3], delta)
    _write_rows(m.rows_path("development"), list(reversed(rows)))
    found = m.summarize("development")
    assert found["games"] == 3 and found["stage_games"] == 500 and not found["complete"]
    assert "kept" not in found and not m.result_path("development").exists()
    score = found["paired_vs_v39r"]["score"]
    assert score["mean"] == pytest.approx(np.mean(delta))
    base = [{"seed": s, "score": episodes[s]["result"]["score"],
             "lines": episodes[s]["result"]["lines"]} for s in seeds[:3]]
    assert found["paired_vs_v39r"] == e12.paired(rows, base)
    assert score["resamples"] == 10_000 and score["rng_seed"] == 12
    assert found["paired_vs_v39r"]["wins"] == {"higher": 2, "lower": 1, "equal": 0}
    assert m.main(["summarize", "development"]) == 0
    line = capsys.readouterr().out
    assert "3/500 games" in line and "paired +15,000 (95%" in line and "partial" in line


def test_summarize_refuses_rows_it_cannot_pair(setup):
    _gate_file(m.GATE)
    seeds = m.stored("development")[0]
    path = m.rows_path("development")
    rows = _rows("development", seeds[:2], [0, 0])
    stray = dict(rows[0], seed=next(s for s in range(1 << 16) if s not in seeds))
    for bad, match in ((rows + [stray], "no stored v39r game"),
                       (rows + [rows[0]], "twice"),
                       ([rows[0], rows[1] | {"versions": _versions("c2")}], "mix"),
                       ([r | {"agent": "d3"} for r in rows], "agent"),
                       ([r | {"search": e41.search_of("base")} for r in rows], "search"),
                       ([r | {"networks": e41.networks("d3")} for r in rows], "networks"),
                       ([rows[0] | {"initial_state_hash": "x"}], "start")):
        _write_rows(path, bad)
        with pytest.raises(ValueError, match=match):
            m.summarize("development")
    _write_rows(path, rows)
    _gate_file(m.GATE, library=LIB | {"sha256": "other"})
    with pytest.raises(ValueError, match="library"):
        m.summarize("development")


def test_summarize_applies_the_rule_to_a_complete_set(setup, monkeypatch):
    _gate_file(m.GATE)
    seeds, episodes = m.stored("development")
    few = seeds[:6]
    monkeypatch.setattr(m, "stored", lambda stage: (few, {s: episodes[s] for s in few}))
    _write_rows(m.rows_path("development"),
                _rows("development", few, [20_000, 22_000, 18_000, 21_000, 19_000, 20_000]))
    found = m.summarize("development")
    assert found["complete"] and found["kept"] is True
    assert json.loads(m.result_path("development").read_text())["kept"] is True
    _write_rows(m.rows_path("development"),
                _rows("development", few, [9_000, 11_000, 10_000, 9_500, 10_500, 10_000]))
    assert m.summarize("development")["kept"] is False


def test_verdict_is_the_predeclared_rule():
    assert m.verdict("development", {"mean": 15_000, "ci95_low": 1}) == {"kept": True}
    assert m.verdict("development", {"mean": 14_999, "ci95_low": 1}) == {"kept": False}
    assert m.verdict("development", {"mean": 90_000, "ci95_low": 0}) == {"kept": False}
    assert m.verdict("heldout", {"mean": 1_000, "ci95_low": 0.5}) == {"passed": True}
    assert m.verdict("heldout", {"mean": 90_000, "ci95_low": -1}) == {"passed": False}
    assert m.MIN_EFFECT == 15_000


def test_main_develop_plays_then_summarizes(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(m, "play", lambda stage, jobs: calls.append((stage, jobs)))
    monkeypatch.setattr(m, "summarize", lambda stage: calls.append(stage) or "s")
    monkeypatch.setattr(m, "_line", lambda found: "line")
    assert m.main(["develop", "--jobs", "7"]) == 0
    assert m.main(["heldout"]) == 0
    assert calls == [("development", 7), "development", ("heldout", 28), "heldout"]
