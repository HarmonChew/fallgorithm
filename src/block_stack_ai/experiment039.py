"""Experiment 039 (PLAN.md section 4): the checks before the like-for-like comparison.

    python -m block_stack_ai.experiment039 free-states
    python -m block_stack_ai.experiment039 gate [--jobs N]
    python -m block_stack_ai.experiment039 timing [--jobs N]

* ``free-states``: how many of the 30,720 start states (seed-erased native initial states)
  are unused, under the register's rule (no ``experiments/*/seeds*.json`` holds a seed with
  that start state) and under 037's narrower rule (029's training list, the register's
  screening and development sets, 012's held-out seeds, 023's probe seeds). No game.
* ``gate``: the first 28 stored held-out games of each record agent re-run on this build,
  input for input: ``v36`` at 20 Hz (036's games) and ``v39r`` at 30 Hz (031b's games).
* ``timing``: seconds a game of each record agent on the first 4 of those stored held-out
  seeds, 4 processes (the replays must match too). No new seed is played.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from multiprocessing import Pool
from typing import Any

from . import experiment020 as e20, experiment023 as e23, experiment025 as e25
from . import experiment029 as e29, experiment031eval as e31eval, experiment035 as e35
from . import experiment036 as e36, experiment036eval as e36eval, register, runner

OUT = runner.PROJECT_ROOT / "experiments" / "039-comparison-betatetris"
COUNTS = OUT / "free_states.json"
WIRING = OUT / "wiring_check.json"
TIMING = OUT / "timing.json"
REPLAY_GAMES = 28
TIMING_GAMES = 4
STORED = {"v36": "experiments/036-20hz-full-reteach/games/heldout-v36.json.gz",
          "v39r": "experiments/031-v39-retuned-cap/games/heldout-v39r.json.gz"}

_load, _write = e36._load, e36._write


# ---------------------------------------------------------------- free start states

def free_states() -> dict[str, Any]:
    """Unused start states under the register's rule and under 037's rule."""
    identity = [e20._identity(seed) for seed in range(1 << 16)]
    every = set(identity)

    def states(seeds: Any) -> set[str]:
        return {identity[s] for s in seeds if 0 <= s <= 0xFFFF}

    files, used = register.used_seeds()
    per_file = {f: states(register._ints(_load(runner.PROJECT_ROOT / f))) for f in files}
    strict = states(used)
    sets = _load(register.SEEDS)["sets"]
    narrow = states(e29._seeds()["training_seeds"]) | states(sets["screening"]) \
        | states(sets["development"]) | states(e25._seeds("heldout")) \
        | states(_load(e23.SEEDS)["probe_seeds"])
    free_strict, free_narrow = every - strict, every - narrow
    result = {
        "start_states": len(every),
        "register_rule": {
            "rule": "no seed in any experiments/*/seeds*.json has the start state",
            "files": len(files), "used": len(strict), "free": len(free_strict),
            "free_seeds": [s for s in range(1 << 16) if identity[s] in free_strict]},
        "rule_037": {
            "rule": ("not in 029's training list, the register's screening or development "
                     "sets, 012's held-out seeds or 023's probe seeds"),
            "used": len(narrow), "free": len(free_narrow),
            "free_also_excluding_register_confirmation":
                len(free_narrow - states(sets["confirmation"])),
            "free_states_by_file": {f: len(free_narrow & s) for f, s in per_file.items()}},
        "states_by_file": {f: {"states": len(s),
                               "only_here": len(s - set().union(*(o for g, o in
                                                                  per_file.items() if g != f)))}
                           for f, s in per_file.items()},
        "versions": runner._record_versions()}
    _write(COUNTS, result)
    return result


# ---------------------------------------------------------------- the record agents

def _stored(agent: str) -> list[dict[str, Any]]:
    with gzip.open(runner.PROJECT_ROOT / STORED[agent], "rt", encoding="utf-8") as handle:
        record = json.load(handle)
    if record["seeds"] != e25._seeds("heldout"):
        raise ValueError(f"{STORED[agent]} is not 012's held-out seeds in order")
    return record["episodes"]


def _job(job: tuple[str, int]) -> dict[str, Any]:
    """One checked game of a record agent on its own format, with its wall time."""
    agent, seed = job
    tick = time.perf_counter()
    if agent == "v36":
        found = e36eval.v36()
        episode = e36._probe_job((seed, found["early"], found["mid"], "v36"))
    else:
        episode = e31eval.play_game((e31eval.chosen()["weights"], seed))
    return episode | {"wall_seconds": time.perf_counter() - tick}


def _replay(agent: str, games: int, jobs: int) -> dict[str, Any]:
    stored = _stored(agent)[:games]
    tick = time.perf_counter()
    with Pool(jobs) as pool:
        played = pool.map(_job, [(agent, e["seed"]) for e in stored], chunksize=1)
    wall = time.perf_counter() - tick
    bad = [e["seed"] for e, got in zip(stored, played) if got["inputs"] != e["inputs"]]
    return {"agent": agent, "stored": STORED[agent], "games": len(stored),
            "matched": len(stored) - len(bad), "mismatched_seeds": bad, "jobs": jobs,
            "wall_seconds": round(wall, 1),
            "per_game": [{"seed": g["seed"], "lines": g["result"]["lines"],
                          "score": g["result"]["score"],
                          "game_seconds": round(g["wall_seconds"], 1),
                          "decision_seconds": g["result"]["decision_seconds"],
                          "stored_decision_seconds": e["result"]["decision_seconds"]}
                         for e, g in zip(stored, played)]}


def gate(jobs: int) -> dict[str, Any]:
    parts = {agent: _replay(agent, REPLAY_GAMES, jobs) for agent in STORED}
    games = sum(p["games"] for p in parts.values())
    matched = sum(p["matched"] for p in parts.values())
    result = {"experiment": OUT.name, "games": games, "matched_games": matched,
              "matched": matched == games, "parts": parts,
              "library": e35.library_record(), "versions": runner._record_versions()}
    _write(WIRING, result)
    return result


def timing(jobs: int) -> dict[str, Any]:
    parts = {}
    for agent in STORED:
        part = _replay(agent, TIMING_GAMES, jobs)
        seconds = [g["game_seconds"] for g in part["per_game"]]
        parts[agent] = part | {"mean_game_seconds": round(sum(seconds) / len(seconds), 1)}
    result = {"experiment": OUT.name, "parts": parts, "library": e35.library_record(),
              "versions": runner._record_versions()}
    _write(TIMING, result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m block_stack_ai.experiment039")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("free-states", help="count the unused start states")
    for name, default in (("gate", 28), ("timing", TIMING_GAMES)):
        command = commands.add_parser(name)
        command.add_argument("--jobs", type=int, default=default)
    args = parser.parse_args(argv)
    if args.command == "free-states":
        found = free_states()
        print(json.dumps({k: {x: y for x, y in v.items() if x in ("used", "free")}
                          for k, v in found.items() if k.endswith("rule") or k == "rule_037"}))
    elif args.command == "gate":
        found = gate(args.jobs)
        print(f"gate: {found['matched_games']}/{found['games']} matched")
    else:
        found = timing(min(args.jobs, TIMING_GAMES))
        for agent, part in found["parts"].items():
            print(f"{agent}: {part['mean_game_seconds']} s a game, "
                  f"{part['matched']}/{part['games']} matched")
    return 0


if __name__ == "__main__":
    sys.exit(main())
