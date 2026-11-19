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
