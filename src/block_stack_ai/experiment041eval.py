"""Experiment 041's record attempt at 30 Hz: ``d3v18`` against 031b's stored ``v39r`` games.

    python -m block_stack_ai.experiment041eval gate [--jobs N]
    python -m block_stack_ai.experiment041eval develop [--jobs N]
    python -m block_stack_ai.experiment041eval heldout [--jobs N]
    python -m block_stack_ai.experiment041eval summarize STAGE

PLAN.md section 6, step 2: "Record attempt as 035b: gate, development, held-out against
``v39r``'s stored games". Only ``d3v18`` (``experiment041.SETTINGS``) is played; it is paired
by seed with the standing 30 Hz record agent's stored games of the same set:

* development: ``experiments/031-v39-retuned-cap/games/development-v39r.json.gz`` (the
  register's 500 development seeds);
* held-out: ``experiments/031-v39-retuned-cap/games/heldout-v39r.json.gz`` (012's 1,000).

The seed list of a stage is the stored games file's own ``seeds`` (in its order), checked
equal to its episodes' seeds, to the stage's list (``experiment025._seeds``: the register's
development set, 012's held-out seeds), and to the 500 / 1,000 games and v39r mean score of
031b's ``development.json`` / ``heldout.json``. No seed list is written here.

* ``gate``: the first 28 stored held-out ``v39r`` games re-played with ``base`` through this
  module's own game and row (``_row_job``, the path ``develop`` and ``heldout`` play
  ``d3v18`` through): the inputs and every row field a replay fixes (``ROW_FIELDS``: start
  state, both state hashes, score, lines, level, stopping reason, points and clears by band,
  the 30 Hz tap check) must equal the stored game's, row built the same way from its own
  statistics. Writes ``record_gate.json``; ``develop`` and ``heldout`` refuse to start
  unless it matched 28/28 on this library (sha256 and ABI) and engine.
* ``develop`` / ``heldout``: ``d3v18`` on the stage's seeds, one ``experiment041`` row a game
  (``experiment039.game_record``: ``agent`` d3v18, ``record_agent`` v39r, search, networks,
  library, versions, ``seeds_file`` the stored games file and its sha256, ``seeds_list`` the
  stage), appended to ``runs/041eval/<stage>-d3v18.jsonl`` as each game finishes. A clean
  tree is required; a re-run resumes, and refuses a file of another setting, search,
  networks, stage, games file, commit, library or engine, or a row whose seed or start state
  the stored games do not have. ``heldout`` needs development summarized complete and kept.
* ``summarize STAGE``: the rows (partial or complete) paired by seed against the stored
  ``v39r`` games: ``experiment012.paired`` (95% bootstrap interval, 10,000 resamples, RNG
  seed 12), printed. When every seed is played the verdict is applied (``RULE``) and
  ``record_<stage>.json`` is written; a partial set gets no verdict and no file.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

from . import experiment012 as e12, experiment025 as e25
from . import experiment039 as e39, experiment041 as e41, native, runner

OUT = e41.OUT
GATE = OUT / "record_gate.json"
RUNS = runner.PROJECT_ROOT / "runs" / "041eval"
SETTING, BASE = "d3v18", "base"
RECORD_AGENT = e41.RECORD_AGENT  # v39r
STAGES = ("development", "heldout")
GATE_GAMES = 28
MIN_EFFECT = e41.BAR_GAIN  # +15,000
V39R = Path("experiments") / "031-v39-retuned-cap"
STORED = {stage: V39R / "games" / f"{stage}-v39r.json.gz" for stage in STAGES}
STORED_SUMMARY = {stage: V39R / f"{stage}.json" for stage in STAGES}
# the row fields a replay fixes: the gate requires each equal to the stored game's
ROW_FIELDS = ("seed", "start_state", "initial_state_hash", "final_state_hash", "score",
              "lines", "level", "stopping_reason", "bands", "clears", "band_clears",
              "tap_check")
RULE = ("Mean final score of d3v18 minus 031b's stored v39r games on the same seeds, paired "
        "by seed, 95% bootstrap interval of experiment012.paired (10,000 resamples, RNG seed "
        "12), both at 30 Hz / 300 ms. Development (the register's 500): kept if the paired "
        "mean is +15,000 or more and the interval's lower end is above 0. Held-out (012's "
        "1,000): a new 30 Hz record if the interval's lower end is above 0. Both only after "
        "the gate matched (28/28 stored held-out v39r games replayed by base through this "
        "module's game and row, same inputs and row fields) on the games' library and "
        "engine.")

_load, _write = e41._load, e41._write


def _abs(rel: Path) -> Path:
    return runner.PROJECT_ROOT / rel


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows_path(stage: str) -> Path:
    return RUNS / f"{stage}-{SETTING}.jsonl"


def result_path(stage: str) -> Path:
    return OUT / f"record_{stage}.json"


def _stage(stage: str) -> str:
    if stage not in STAGES:
        raise ValueError(f"stage must be one of {STAGES}, not {stage!r}")
    return stage


# ---------------------------------------------------------------- v39r's stored games

def stored(stage: str) -> tuple[list[int], dict[int, dict[str, Any]]]:
    """The stage's seeds (the stored games file's own list, in order) and v39r's stored
    episode by seed, after checking the file against the stage's seeds and 031b's summary."""
    path = _abs(STORED[_stage(stage)])
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        record = json.load(handle)
    seeds, episodes = record["seeds"], record["episodes"]
    if record["arm"] != RECORD_AGENT or record["set"] != stage:
        raise ValueError(f"{STORED[stage]} is not v39r's {stage} games")
    if [e["seed"] for e in episodes] != seeds or len(set(seeds)) != len(seeds):
        raise ValueError(f"{STORED[stage]}: the episodes are not its seed list, once each")
    if any(e["agent"] != RECORD_AGENT for e in episodes):
        raise ValueError(f"{STORED[stage]}: an episode is not v39r's")
    if seeds != e25._seeds(stage):
        raise ValueError(f"{STORED[stage]} is not the {stage} seeds in order")
    summary = _load(_abs(STORED_SUMMARY[stage]))
    mean = float(np.mean([e["result"]["score"] for e in episodes]))
    if (summary["arm"] != RECORD_AGENT or summary["games"] != len(seeds)
            or abs(summary["summary"][RECORD_AGENT]["mean_score"] - mean) > 0.01):
        raise ValueError(f"{STORED[stage]} does not hold the games {STORED_SUMMARY[stage]} "
                         "summarizes")
    return seeds, {e["seed"]: e for e in episodes}


def stored_row(episode: dict[str, Any]) -> dict[str, Any]:
    """A stored v39r game as a row (``experiment039.game_record`` on its own statistics and
    the 30 Hz tap check of its own inputs): the fields ``ROW_FIELDS`` names."""
    check = e39.tap_check(RECORD_AGENT, base64.b64decode(episode["inputs"]))
    row = e39.game_record(episode | {"tap_check": check, "wall_seconds": 0.0},
                          e39.e20._identity(episode["seed"]), {})
    return {k: row[k] for k in ROW_FIELDS}


# ---------------------------------------------------------------- one game

def run_ids(setting: str, stage: str) -> dict[str, Any]:
    """``experiment041.run_ids`` with the stage's stored games file as the seeds file."""
    path = STORED[_stage(stage)]
    return e41.run_ids(setting, _abs(path), stage) | {"seeds_file": str(path)}


def _row_job(job: tuple[str, int, str, dict[str, Any]]) -> dict[str, Any]:
    """One game of ``setting`` (``experiment041._job``: checked, tap-checked) as its row,
    with the game's inputs beside it for the gate."""
    setting, seed, state, ids = job
    episode = e41._job((setting, seed))
    return {"row": e39.game_record(episode, state, ids), "inputs": episode["inputs"]}


# ---------------------------------------------------------------- the gate

def _library_key(library: dict[str, Any]) -> dict[str, Any]:
    """What makes two libraries the same build (its path is only where it was)."""
    return {k: library.get(k) for k in ("sha256", "abi_version")}


def gate(jobs: int) -> dict[str, Any]:
    """Write GATE: does ``base`` through ``_row_job`` replay the first 28 stored held-out
    v39r games, inputs and row fields?"""
    seeds, episodes = stored("heldout")
    seeds = seeds[:GATE_GAMES]
    ids = run_ids(BASE, "heldout")
    tick = time.perf_counter()
    with Pool(jobs) as pool:
        played = pool.map(_row_job, [(BASE, s, e39.e20._identity(s), ids) for s in seeds],
                          chunksize=1)
    per_game = []
    for seed, got in zip(seeds, played):
        want, row = stored_row(episodes[seed]), got["row"]
        differ = [k for k in ROW_FIELDS if row[k] != want[k]]
        per_game.append({"seed": seed, "inputs_match": got["inputs"] == episodes[seed]["inputs"],
                         "fields_differing": differ, "score": row["score"],
                         "stored_score": want["score"], "lines": row["lines"],
                         "stored_lines": want["lines"],
                         "game_seconds": row["wall_seconds"]})
    matched = sum(p["inputs_match"] and not p["fields_differing"] for p in per_game)
    result = {"experiment": OUT.name, "purpose": "record attempt gate (experiment041eval)",
              "setting": BASE, "search": ids["search"], "networks": ids["networks"],
              "stored": str(STORED["heldout"]), "row_fields": list(ROW_FIELDS),
              "games": len(seeds), "matched_games": matched,
              "matched": matched == len(seeds) == GATE_GAMES, "jobs": jobs,
              "wall_seconds": round(time.perf_counter() - tick, 1), "per_game": per_game,
              "library": ids["library"], "versions": ids["versions"]}
    _write(GATE, result)
    return result


def require_gate(library: dict[str, Any], engine: dict[str, Any]) -> None:
    """The gate matched 28/28 on this library (sha256, ABI) and engine."""
    found = _load(GATE) if GATE.exists() else {}
    if not found.get("matched") or found.get("matched_games") != GATE_GAMES:
        raise ValueError(f"{GATE} is missing or did not match {GATE_GAMES}/{GATE_GAMES}: "
                         "run gate")
    if _library_key(found["library"]) != _library_key(library):
        raise ValueError(f"{GATE} was matched on another native library: run gate")
    if found["versions"]["engine"] != engine:
        raise ValueError(f"{GATE} was matched on another engine: run gate")


# ---------------------------------------------------------------- the stages

def _require_development_kept() -> None:
    path = result_path("development")
    if not path.exists():
        raise ValueError(f"{path} is missing: summarize a complete development set first")
    if not _load(path)["kept"]:
        raise ValueError("development did not keep d3v18: there is no held-out run")


def check_rows(rows: list[dict[str, Any]], stage: str, seeds: list[int],
               episodes: dict[int, dict[str, Any]]) -> None:
    """Rows that can be paired: d3v18's, of one search, networks, stage, games file, commit,
    library and engine, each seed once, every seed and start state one of the stored games."""
    if not rows:
        return
    keys = {"agent": lambda r: r.get("agent"), "record_agent": lambda r: r.get("record_agent"),
            "seeds_list": lambda r: r.get("seeds_list"), "tap_hz": lambda r: r.get("tap_hz"),
            "seeds_file_sha256": lambda r: r.get("seeds_file_sha256"),
            "search": lambda r: r.get("search"), "networks": lambda r: r.get("networks"),
            **{k: (lambda r, k=k: e41._identity(r)[k])
               for k in ("fallgorithm commit", "engine", "library")}}
    for name, key in keys.items():
        if len({json.dumps(key(r), sort_keys=True) for r in rows}) != 1:
            raise ValueError(f"the {stage} rows mix {name}: one row file holds one run")
    first = rows[0]
    want = {"agent": SETTING, "record_agent": RECORD_AGENT, "seeds_list": stage,
            "seeds_file_sha256": _sha(_abs(STORED[stage])),
            "search": e41.search_of(SETTING), "networks": e41.networks(SETTING)}
    differ = [k for k, v in want.items() if first.get(k) != v]
    if differ:
        raise ValueError(f"the {stage} rows are not d3v18 on v39r's stored {stage} games "
                         f"({', '.join(differ)} differ)")
    found = [r["seed"] for r in rows]
    if len(set(found)) != len(found):
        raise ValueError(f"a seed is in the {stage} rows twice")
    unpaired = [s for s in found if s not in episodes]
    if unpaired:
        raise ValueError(f"{len(unpaired)} {stage} rows have no stored v39r game to pair "
                         f"with (first {unpaired[:5]})")
    moved = [r["seed"] for r in rows
             if r["initial_state_hash"] != episodes[r["seed"]]["initial_state_hash"]]
    if moved:
        raise ValueError(f"{len(moved)} {stage} rows start from another state than the "
                         f"stored game of their seed (first {moved[:5]})")


def play(stage: str, jobs: int, out: Path | None = None, limit: int | None = None) -> int:
    """Play d3v18 on the stage's seeds (resuming from ``out``); returns games played."""
    _stage(stage)
    out = out or rows_path(stage)
    seeds, episodes = stored(stage)
    if limit is not None:
        seeds = seeds[:limit]
    ids = run_ids(SETTING, stage)
    require_gate(ids["library"], ids["versions"]["engine"])
    if stage == "heldout":
        _require_development_kept()
    e39.require_clean(ids["versions"])
    done = e39.read_records(out)
    e41.require_resumable(done, ids, out)
    check_rows(done, stage, seeds, episodes)
    have = {r["seed"] for r in done}
    todo = [(SETTING, s, e39.e20._identity(s), ids) for s in seeds if s not in have]
    print(f"{stage} {SETTING}: {len(have)} games already in {out}, {len(todo)} to play",
          flush=True)
    gains = [r["score"] - episodes[r["seed"]]["result"]["score"] for r in done]
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and out.read_bytes()[-1:] not in (b"", b"\n"):
        with out.open("a", encoding="utf-8") as handle:  # end a cut-off last line
            handle.write("\n")
    tick, played = time.perf_counter(), 0
    with out.open("a", encoding="utf-8") as handle, Pool(jobs) as pool:
        for got in pool.imap_unordered(_row_job, todo, chunksize=1):
            row = got["row"]
            if row["initial_state_hash"] != episodes[row["seed"]]["initial_state_hash"]:
                raise ValueError(f"seed {row['seed']}: another start state than the stored "
                                 "v39r game's (stopped before writing it)")
            handle.write(json.dumps(row, separators=(",", ":")) + "\n")
            handle.flush()
            played += 1
            gains.append(row["score"] - episodes[row["seed"]]["result"]["score"])
            if played % e41.PROGRESS_EVERY == 0 or played == len(todo):
                rate = played / (time.perf_counter() - tick) * 60
                print(f"{stage} {SETTING}: {len(gains)}/{len(seeds)} done, mean paired "
                      f"{sum(gains) / len(gains):+,.0f}, {rate:.2f} games/min", flush=True)
    return played


def verdict(stage: str, score: dict[str, float]) -> dict[str, bool]:
    """The predeclared rule for a stage, from the paired score's mean and interval."""
    if stage == "development":
        return {"kept": bool(score["mean"] >= MIN_EFFECT and score["ci95_low"] > 0)}
    return {"passed": bool(score["ci95_low"] > 0)}


def summarize(stage: str, rows_file: Path | None = None) -> dict[str, Any]:
    """The rows paired by seed against v39r's stored games; the verdict and
    ``record_<stage>.json`` only for a complete set."""
    _stage(stage)
    path = rows_file or rows_path(stage)
    rows = e39.read_records(path)
    if not rows:
        raise ValueError(f"{path} holds no rows: run {'develop' if stage == 'development' else stage}")
    seeds, episodes = stored(stage)
    check_rows(rows, stage, seeds, episodes)
    first = rows[0]
    require_gate(first["library"], first["versions"]["engine"])  # the rows' own build passed
    by_seed = {r["seed"]: r for r in rows}
    order = [s for s in seeds if s in by_seed]
    mine = [by_seed[s] for s in order]
    base = [{"seed": s, "score": episodes[s]["result"]["score"],
             "lines": episodes[s]["result"]["lines"]} for s in order]
    complete = len(order) == len(seeds)
    result = {"experiment": OUT.name, "stage": stage, "games": len(order),
              "stage_games": len(seeds), "complete": complete, "arm": SETTING,
              "base": f"{RECORD_AGENT} ({STORED[stage]})", "rows": str(path),
              "rule": RULE, "search": first["search"], "networks": first["networks"],
              "mean_score": float(np.mean([r["score"] for r in mine])),
              "base_mean_same_seeds": float(np.mean([b["score"] for b in base])),
              "seconds_per_game": float(np.mean([r["wall_seconds"] for r in mine])),
              "paired_vs_v39r": e12.paired(mine, base), "library": first["library"],
              "versions": first["versions"]}
    if complete:
        if stage == "heldout":
            _require_development_kept()
        result |= verdict(stage, result["paired_vs_v39r"]["score"])
        _write(result_path(stage), result)
    return result


def _line(result: dict[str, Any]) -> str:
    paired = result["paired_vs_v39r"]
    score, wins = paired["score"], paired["wins"]
    flag = ({k: result[k] for k in ("kept", "passed") if k in result} if result["complete"]
            else "partial: no verdict")
    return (f"{result['stage']}: {result['games']}/{result['stage_games']} games, {SETTING} "
            f"{result['mean_score']:,.0f} vs {RECORD_AGENT} {result['base_mean_same_seeds']:,.0f} "
            f"on the same seeds; paired {score['mean']:+,.0f} (95% {score['ci95_low']:+,.0f}, "
            f"{score['ci95_high']:+,.0f}), wins {wins['higher']}/{wins['lower']}/{wins['equal']}"
            f" (higher/lower/equal); {flag}; {result['seconds_per_game']:.0f} s a game")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m block_stack_ai.experiment041eval")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("gate", help="base replays 28 stored held-out v39r games")
    commands.add_parser("develop", help="d3v18 on the 500 development seeds")
    commands.add_parser("heldout", help="d3v18 on 012's 1,000 held-out seeds, if kept")
    commands.add_parser("summarize", help="pair a stage's rows with v39r's stored games") \
        .add_argument("stage", choices=STAGES)
    for name, sub in commands.choices.items():
        if name != "summarize":
            sub.add_argument("--jobs", type=int, default=GATE_GAMES)
    args = parser.parse_args(argv)
    try:
        if args.command == "gate":
            found = gate(min(args.jobs, GATE_GAMES))
            print(f"gate: {found['matched_games']}/{found['games']} matched")
            return 0 if found["matched"] else 1
        stage = {"develop": "development", "heldout": "heldout"}.get(args.command)
        if stage:
            play(stage, args.jobs)
        print(_line(summarize(stage or args.stage)))
    except (native.NativeError, OSError, KeyError, ValueError, json.JSONDecodeError) as error:
        print(f"{args.command} failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
