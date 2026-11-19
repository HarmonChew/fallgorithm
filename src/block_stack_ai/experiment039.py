"""Experiment 039 (PLAN.md section 4): the checks before the like-for-like comparison.

    python -m block_stack_ai.experiment039 free-states
    python -m block_stack_ai.experiment039 gate [--jobs N]
    python -m block_stack_ai.experiment039 timing [--jobs N]
    python -m block_stack_ai.experiment039 play --agent {v36,v39r} --seeds FILE --jobs N \
        --out FILE [--limit n]
    python -m block_stack_ai.experiment039 table --ours FILE... --betatetris FILE --out FILE

* ``free-states``: how many of the 30,720 start states (seed-erased native initial states)
  are unused, under the register's rule (no ``experiments/*/seeds*.json`` holds a seed with
  that start state) and under 037's narrower rule (029's training list, the register's
  screening and development sets, 012's held-out seeds, 023's probe seeds). No game.
* ``gate``: the first 28 stored held-out games of each record agent re-run on this build,
  input for input: ``v36`` at 20 Hz (036's games) and ``v39r`` at 30 Hz (031b's games).
* ``timing``: seconds a game of each record agent on the first 4 of those stored held-out
  seeds, 4 processes (the replays must match too). No new seed is played.
* ``play``: each start state listed in ``--seeds`` played once by one record agent on its
  own format (``v36`` at 20 Hz, ``v39r`` at 30 Hz), through the gate's own game (``_job``:
  the same frozen agent, search, game setup and per-game checks). ``--seeds`` is a JSON
  list of seeds (ints), or an object holding one under ``pool_seeds`` (the key
  ``unseen_pool.py`` builds) or ``seeds``; it is played as given, in order (``--limit n``:
  the first n only). Two listed seeds with the same start state stop the run before any
  game. ``--out`` is JSONL, one record a game, appended as each game finishes (order is
  completion order, not list order): ``seed``, ``start_state``
  (``experiment020._identity``), ``initial_state_hash``, ``final_state_hash``, ``score``,
  ``lines``, ``level`` (the level the game ended at), ``stopping_reason``, ``bands``
  (points scored at levels 18 / 19-28 / 29-38 / 39+, by the level at the piece's spawn,
  018's bands), ``clears`` (line clears by type: single / double / triple / tetris) and
  ``band_clears`` (the same by band), both from the episode's own replay statistics and
  checked to sum to ``lines``, ``tap_check`` (the format's tap spacing, checked on every
  game of both agents: a game that fails it stops the run), ``wall_seconds``,
  ``decision_seconds``, ``agent``, ``tap_hz``, ``library`` and ``versions`` (as the gate
  records them), ``seeds_file`` and its sha256. No inputs are stored (to keep the file
  small); the state hashes let a later replay be checked. ``play`` refuses a dirty tree.
  Re-running skips seeds already in ``--out``; a file from another agent, seeds file
  (sha256), fallgorithm commit, library or engine stops the run. One progress line per 25
  finished games.
* ``table``: from ``play``'s records (any number of files, grouped by agent): games, mean,
  sd (ddof 1), se, percentiles 1/5/10/50/90/99 (numpy linear, as ``reference/derive.py``),
  mean lines, reach 130/230/330 (lines >= t), mean points by band, mean wall seconds; then
  for every BetaTetris setting of the agent's speed in ``--betatetris``
  (``reference/betatetris-18f.json``) the difference of means, ours minus theirs, with a
  95% interval (``bootstrap_vs_reference``: 10,000 resamples, RNG seed 12). The reference
  file holds each setting's mean and se but not its games, so the interval resamples our
  games as ``experiment036.bootstrap_difference`` does and draws their mean from a normal
  with their se (5,001 games: their mean's sampling distribution is normal to well within
  the interval's precision). Adapted from ``bootstrap_difference``, not a reuse of it.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import json
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

from . import experiment015 as e15, experiment020 as e20, experiment023 as e23
from . import experiment025 as e25, experiment029 as e29, experiment031eval as e31eval
from . import experiment033 as e33, experiment035 as e35
from . import experiment036 as e36, experiment036eval as e36eval, register, runner

OUT = runner.PROJECT_ROOT / "experiments" / "039-comparison-betatetris"
COUNTS = OUT / "free_states.json"
WIRING = OUT / "wiring_check.json"
TIMING = OUT / "timing.json"
HZ = {"v36": 20, "v39r": 30}
TAP_INTERVAL = {"v36": 3, "v39r": 2}  # frames between two presses of a kind: 60 / HZ
BANDS = ("18", "19-28", "29-38", "39+")
CLEARS = {"single": 1, "double": 2, "triple": 3, "tetris": 4}  # the clear types, by lines
ENGINE_CLEARS = {"single": "single", "double": "double", "triple": "triple",
                 "tetris": "four_line"}  # register.game_stats' names
PERCENTILES = (1, 5, 10, 50, 90, 99)
REACH = (130, 230, 330)
PROGRESS_EVERY = 25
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


def tap_check(agent: str, inputs: bytes) -> dict[str, Any]:
    """The agent's own format's tap spacing on a game's inputs (``experiment033.
    check_tap_spacing``, the check the gate's v36 games pass through): raises if two presses
    of a kind are closer than ``TAP_INTERVAL[agent]`` frames; else the passed check."""
    interval = TAP_INTERVAL[agent]
    if interval * HZ[agent] != 60:
        raise ValueError(f"{agent}: {HZ[agent]} Hz is not a tap interval of {interval} frames")
    presses = e33.check_tap_spacing(inputs, interval)
    return {"tap_hz": HZ[agent], "interval_frames": interval, "presses": presses,
            "passed": True}


def _job(job: tuple[str, int]) -> dict[str, Any]:
    """One checked game of a record agent on its own format, with its wall time and its
    tap-spacing check (a game that fails it raises)."""
    agent, seed = job
    tick = time.perf_counter()
    if agent == "v36":
        found = e36eval.v36()
        episode = e36._probe_job((seed, found["early"], found["mid"], "v36"))
    else:
        episode = e31eval.play_game((e31eval.chosen()["weights"], seed))
    try:
        check = tap_check(agent, base64.b64decode(episode["inputs"]))
    except ValueError as problem:
        raise ValueError(f"{agent} seed {seed}: the tap spacing of its format fails: "
                         f"{problem}") from problem
    return episode | {"wall_seconds": time.perf_counter() - tick, "tap_check": check}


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


# ---------------------------------------------------------------- play a seed list

def read_seeds(path: Path) -> list[int]:
    """The seeds a ``--seeds`` file lists, as given: a JSON list of ints, or an object with
    the list under ``pool_seeds`` or ``seeds``."""
    found = _load(path)
    if isinstance(found, dict):
        keys = [k for k in ("pool_seeds", "seeds") if k in found]
        if len(keys) != 1:
            raise ValueError(f"{path}: an object needs exactly one of pool_seeds, seeds")
        found = found[keys[0]]
    if not isinstance(found, list) or not all(type(s) is int and 0 <= s <= 0xFFFF
                                              for s in found):
        raise ValueError(f"{path}: not a list of 16-bit seeds")
    if len(set(found)) != len(found):
        raise ValueError(f"{path}: a seed is listed twice")
    return found


def band_clears(stats: dict[str, Any]) -> dict[str, dict[str, int]]:
    """Line clears by type in each band, from the episode's own replay statistics
    (``register.game_stats``' ``by_level``: a clear is counted at the level before it, which
    is the level at its piece's spawn, so the bands are 018's as ``bands`` is). No replay."""
    out = {b: dict.fromkeys(CLEARS, 0) for b in BANDS}
    for level, row in stats["by_level"].items():
        band = out[e15._band(int(level))]
        for clear, name in ENGINE_CLEARS.items():
            band[clear] += row[name]
    return out


def game_record(episode: dict[str, Any], start_state: str, ids: dict[str, Any]) -> dict[str, Any]:
    """One ``play`` record from a checked game (``_job``'s episode)."""
    result = episode["result"]
    bands = episode["stats"]["bands"]
    if sum(bands[b] for b in BANDS) != result["score"]:
        raise ValueError(f"seed {episode['seed']}: the bands do not sum to the score")
    by_band = band_clears(episode["stats"])
    clears = {c: sum(by_band[b][c] for b in BANDS) for c in CLEARS}
    totals = {c: sum(r[ENGINE_CLEARS[c]] for r in episode["stats"]["by_level"].values())
              for c in CLEARS}
    if clears != totals:
        raise ValueError(f"seed {episode['seed']}: the band clears do not sum to the totals "
                         "by type")
    if sum(CLEARS[c] * n for c, n in clears.items()) != result["lines"]:
        raise ValueError(f"seed {episode['seed']}: the clears do not sum to the lines")
    check = episode.get("tap_check")
    if not check or not check["passed"] or check["tap_hz"] != ids.get("tap_hz", check["tap_hz"]):
        raise ValueError(f"seed {episode['seed']}: no passed tap-spacing check of its format")
    return {"seed": episode["seed"], "start_state": start_state,
            "initial_state_hash": episode["initial_state_hash"],
            "final_state_hash": result["final_state_hash"],
            "score": result["score"], "lines": result["lines"], "level": result["level"],
            "stopping_reason": result["stopping_reason"],
            "bands": {b: bands[b] for b in BANDS},
            "clears": clears, "band_clears": by_band, "tap_check": check,
            "wall_seconds": round(episode["wall_seconds"], 1),
            "decision_seconds": result["decision_seconds"]} | ids


def read_records(path: Path) -> list[dict[str, Any]]:
    """``play``'s records in ``path`` (a cut-off last line is skipped)."""
    records = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").split("\n"):
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return records


def require_clean(versions: dict[str, Any]) -> None:
    """``play`` starts only from a committed tree: no uncommitted or untracked change
    (``git status --porcelain``), and the versions it records say ``dirty`` false."""
    found = subprocess.run(["git", "status", "--porcelain"], cwd=runner.PROJECT_ROOT,
                           capture_output=True, text=True, check=True).stdout
    if found.strip() or versions["fallgorithm"]["dirty"] is not False:
        raise ValueError("the fallgorithm tree is dirty (uncommitted changes): commit before "
                         "playing, so every game names the code that played it")


def require_resumable(done: list[dict[str, Any]], ids: dict[str, Any], out: Path) -> None:
    """A resumed run continues only the same run: every existing record of the same agent,
    seeds file (by sha256), fallgorithm commit, library and engine."""
    keys = {"agent": lambda r: r["agent"],
            "seeds file sha256": lambda r: r.get("seeds_file_sha256"),
            "fallgorithm commit": lambda r: r["versions"]["fallgorithm"]["commit"],
            "library": lambda r: r["library"],
            "engine": lambda r: r["versions"]["engine"]}
    for record in done:
        differ = [name for name, key in keys.items() if key(record) != key(ids)]
        if differ:
            raise ValueError(f"{out} holds a game (seed {record.get('seed')}) of another "
                             f"{', '.join(differ)}: it cannot be resumed by this run; move it "
                             "away or play to another --out")


def _play_job(job: tuple[str, int, str]) -> tuple[dict[str, Any], str]:
    agent, seed, state = job
    return _job((agent, seed)), state


def play(agent: str, seeds_file: Path, out: Path, jobs: int, limit: int | None = None) -> int:
    """Play each listed start state once (resuming from ``out``); returns games played."""
    if agent not in STORED:
        raise ValueError(f"agent must be one of {tuple(STORED)}")
    seeds = read_seeds(seeds_file)
    if limit is not None:
        seeds = seeds[:limit]
    states = {seed: e20._identity(seed) for seed in seeds}
    if len(set(states.values())) != len(states):
        raise ValueError(f"{seeds_file}: two listed seeds have the same start state")
    ids = {"agent": agent, "tap_hz": HZ[agent], "library": e35.library_record(),
           "versions": runner._record_versions(),
           "seeds_file": str(seeds_file),
           "seeds_file_sha256": hashlib.sha256(seeds_file.read_bytes()).hexdigest()}
    require_clean(ids["versions"])
    done = read_records(out)
    require_resumable(done, ids, out)
    have = {r["seed"] for r in done}
    todo = [(agent, seed, states[seed]) for seed in seeds if seed not in have]
    print(f"play {agent}: {len(have)} games already in {out}, {len(todo)} to play",
          flush=True)
    scores = [r["score"] for r in done]
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and out.read_bytes()[-1:] not in (b"", b"\n"):
        with out.open("a", encoding="utf-8") as handle:  # end a cut-off last line
            handle.write("\n")
    tick, played = time.perf_counter(), 0
    with out.open("a", encoding="utf-8") as handle, Pool(jobs) as pool:
        for episode, state in pool.imap_unordered(_play_job, todo, chunksize=1):
            record = game_record(episode, state, ids)
            handle.write(json.dumps(record, separators=(",", ":")) + "\n")
            handle.flush()
            played += 1
            scores.append(record["score"])
            if played % PROGRESS_EVERY == 0 or played == len(todo):
                rate = played / (time.perf_counter() - tick) * 60
                print(f"play {agent}: {len(scores)}/{len(have) + len(todo)} done, mean "
                      f"{sum(scores) / len(scores):,.0f}, {rate:.2f} games/min", flush=True)
    return played


# ---------------------------------------------------------------- the table

def bootstrap_vs_reference(mine: Any, ref_mean: float, ref_se: float,
                           resamples: int = e36.RESAMPLES,
                           seed: int = e36.RNG_SEED) -> dict[str, float]:
    """Mean of ``mine`` minus a reference mean known only by its mean and standard error,
    with a 95% percentile interval: ``mine`` resampled as in
    ``experiment036.bootstrap_difference``, the reference mean drawn from N(mean, se)."""
    mine = np.asarray(mine, np.float64)
    rng = np.random.default_rng(seed)
    boot = np.empty(resamples)
    for start in range(0, resamples, 1000):  # bounded memory
        n = min(1000, resamples - start)
        boot[start:start + n] = (mine[rng.integers(0, len(mine), (n, len(mine)))].mean(1)
                                 - rng.normal(ref_mean, ref_se, n))
    boot.sort()
    return {"mean": float(mine.mean() - ref_mean),
            "ci95_low": float(boot[int(0.025 * resamples)]),
            "ci95_high": float(boot[int(0.975 * resamples) - 1]),
            "resamples": resamples, "rng_seed": seed}


def summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Our side of the table, computed as ``reference/derive.py`` computes theirs."""
    score = np.array([r["score"] for r in records], np.float64)
    lines = np.array([r["lines"] for r in records], np.float64)
    sd = float(score.std(ddof=1)) if len(score) > 1 else 0.0
    return {"games": len(records), "mean": float(score.mean()), "sd": sd,
            "se": sd / len(score) ** 0.5} \
        | {f"p{p}": float(np.percentile(score, p)) for p in PERCENTILES} \
        | {"lines_mean": float(lines.mean())} \
        | {f"reach_{t}": float((lines >= t).mean()) for t in REACH} \
        | {"bands": {b: float(np.mean([r["bands"][b] for r in records])) for b in BANDS},
           "wall_seconds_mean": float(np.mean([r["wall_seconds"] for r in records]))}


def table(ours: list[Path], betatetris: Path, out: Path) -> dict[str, Any]:
    """Our records against every BetaTetris setting of the same speed."""
    by_agent: dict[str, dict[int, dict[str, Any]]] = {}
    for path in ours:
        for record in read_records(path):
            games = by_agent.setdefault(record["agent"], {})
            if record["seed"] in games:
                raise ValueError(f"{record['agent']} seed {record['seed']} is in the records "
                                 "twice")
            games[record["seed"]] = record
    reference = _load(betatetris)
    result: dict[str, Any] = {
        "experiment": OUT.name, "ours": [str(p) for p in ours], "betatetris": str(betatetris),
        "betatetris_sha256": hashlib.sha256(betatetris.read_bytes()).hexdigest(),
        "interval": ("ours minus theirs; 95% percentile interval, 10,000 resamples, RNG seed "
                     "12: our games resampled, their mean drawn from N(mean, se) "
                     "(bootstrap_vs_reference)"),
        "agents": {}}
    for agent, games in sorted(by_agent.items()):
        records = [games[s] for s in sorted(games)]
        hz = {r["tap_hz"] for r in records}
        if len(hz) != 1:
            raise ValueError(f"{agent}'s records mix tap speeds {sorted(hz)}")
        speed = f"{hz.pop()}hz/"
        mine = summary(records)
        score = [r["score"] for r in records]
        versus = {}
        for name, theirs in reference["settings"].items():
            if name.startswith(speed):
                versus[name] = {"their_mean": theirs["mean"], "their_se": theirs["se"]} \
                    | bootstrap_vs_reference(score, theirs["mean"], theirs["se"]) \
                    | {"bands": {b: mine["bands"][b] - theirs["bands"][b] for b in BANDS}}
        result["agents"][agent] = {"summary": mine, "versus": versus}
    _write(out, result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m block_stack_ai.experiment039")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("free-states", help="count the unused start states")
    for name, default in (("gate", 28), ("timing", TIMING_GAMES)):
        command = commands.add_parser(name)
        command.add_argument("--jobs", type=int, default=default)
    player = commands.add_parser("play", help="play a seed list once with a record agent")
    player.add_argument("--agent", choices=tuple(STORED), required=True)
    player.add_argument("--seeds", type=Path, required=True)
    player.add_argument("--jobs", type=int, required=True)
    player.add_argument("--out", type=Path, required=True)
    player.add_argument("--limit", type=int)
    tabler = commands.add_parser("table", help="our records against BetaTetris")
    tabler.add_argument("--ours", type=Path, nargs="+", required=True)
    tabler.add_argument("--betatetris", type=Path, required=True)
    tabler.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "play":
        play(args.agent, args.seeds, args.out, args.jobs, args.limit)
    elif args.command == "table":
        found = table(args.ours, args.betatetris, args.out)
        for agent, part in found["agents"].items():
            mine = part["summary"]
            print(f"{agent}: {mine['games']} games, mean {mine['mean']:,.0f} "
                  f"(sd {mine['sd']:,.0f})")
            for name, diff in part["versus"].items():
                print(f"  vs {name}: {diff['mean']:+,.0f} "
                      f"({diff['ci95_low']:+,.0f}, {diff['ci95_high']:+,.0f})")
    elif args.command == "free-states":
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
