"""Experiment 041 (PLAN.md section 6, step 2): 035's deeper search at 30 Hz, networks unchanged.

    python -m block_stack_ai.experiment041 check [--games N] [--jobs N]
    python -m block_stack_ai.experiment041 play --setting {base,c18_d18,d3,v18,n18,n29} \
        [--seeds FILE] --jobs N [--out FILE] [--limit n]
    python -m block_stack_ai.experiment041 table --rows FILE... --out FILE

Every setting is the 30 Hz / 300 ms record agent ``v39r`` (031b: 023's v15 below 230 lines,
030's V29 at 230-319, 031b's V39' from 320; 18 frames reaction, 2-frame tap spacing) with one
setting (``SETTINGS``: a search change, a network change, or both):

* ``base``: ``v39r`` exactly as stored: 027's search (deep commit and second unknown piece,
  k 4, from level 29 only; adjust on the best 8 x 8 to level 28; no third unknown piece),
  checked against the constants ``v39r`` was played with (``experiment035.base_search``);
* ``c18_d18``: the deep commit and the second unknown piece from level 18 (035's arm);
* ``d3``: ``c18_d18`` plus a third unknown piece at the commit from level 29 with 035's
  setting (``experiment035.d3_setting``: [29, 1000, 2 roots, k 2, k2 2]);
* ``v18``: ``c18_d18`` with 032's V18 (032's ``value_sweep9.bin``) below 230 lines in place
  of v15;
* ``n18``: ``base``'s search with 036's ``stage2/value_sweep2.bin`` (v36's network below 230
  lines) in place of v15; one change from ``base``;
* ``n29``: ``base``'s search with 036's ``stage3/value_sweep1.bin`` (v36's network at
  230-319) in place of 030's V29; one change from ``base``.

``n18`` and ``n29`` ask whether 039's 30 Hz clear-mix gap is the early and mid networks
rather than the search (the two record agents share only the 320+ network). Every network
file is checked against its pinned sha256 (``NETWORK_SHA256``) before a game.

The engine's search defaults are not changed: a setting only passes other arguments to
``native.late_hybrid_game`` (``deep3`` None is fn_late_hybrid_game, the function v39r was
played with).

* ``check``: the first ``--games`` (default 28) of 031b's stored held-out ``v39r`` games
  re-played with ``base``, input for input, score and lines (``wiring_check.json``).
* ``play``: each seed played once by one setting, through ``experiment039``'s record and
  checks: the rows are ``experiment039.game_record``'s (clears and band_clears by band,
  tap_check of the 30 Hz format, versions, library, seeds_file and its sha256) with
  ``agent`` the setting's name, plus ``record_agent`` ``v39r``, ``search`` and ``networks``
  (path and sha256 of each). ``--seeds`` defaults to probe A (035's ``seeds.json``
  ``probe_seeds``, first 500 = 036's probe A, ``seeds_list`` "probe A"); a given file is
  read by ``experiment039.read_seeds``. ``play`` refuses a dirty tree; re-running skips the
  seeds already in ``--out`` and refuses a file of another setting, search, networks, seed
  list, seeds file (sha256), fallgorithm commit, library or engine.
* ``table``: per setting the summary of ``experiment039.summary`` (games, mean, sd, se,
  percentiles, lines, reach 130/230/330, mean points by band, wall seconds), and per band
  (18, 19-28, 29-38, 39+) the tetris share of lines (4 x mean tetrises / mean lines) and
  points per line (mean points / mean lines), as 039's ``clear_mix.py``; then every
  setting other than ``base`` paired by seed against ``base``'s rows on the same seeds:
  score, lines and points by band, each a mean difference with a 95% bootstrap interval
  (``experiment009.bootstrap_mean_ci`` through ``experiment012.paired``'s seed, 10,000
  resamples), wins / losses / ties, and the band mix (tetris share of lines, points per
  line) minus base's on the same seeds. ``d3`` and ``v18`` are also paired the same way
  against ``c18_d18`` (``ISOLATING``: one change each, since against base each carries
  c18_d18's search change too); those pairs are printed under their own heading and are not
  read for the bar. predeclared.md's bar is applied to each arm's base pair only: gain at
  least +15,000 and the 95% interval's lower end above 0, each printed pass/fail. The table
  stops on a setting with a seed that ``base`` has no row for, on rows that differ in
  fallgorithm commit, engine, library (sha256, ABI) or seeds file sha256 (the field and the
  values are named), on settings of different game counts (a partial set), and on a
  setting whose rows mix search, networks or tap_hz. The printed table gives each setting's
  paired gain and its four mix numbers (tetris share of lines and points per line at 18 and
  19-28), then the bar lines, then the one-change pairs.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

from . import experiment009 as e9, experiment012 as e12, experiment013 as e13
from . import experiment029 as e29
from . import experiment031 as e31, experiment031eval as e31eval, experiment035 as e35
from . import experiment036 as e36, experiment039 as e39, native, register, runner

OUT = runner.PROJECT_ROOT / "experiments" / "041-30hz-deeper-search"
WIRING = OUT / "wiring_check.json"
RUNS = runner.PROJECT_ROOT / "runs" / "041"
RECORD_AGENT = "v39r"
BASE = "base"
PROBE_A = 500  # 035's first 500 probe seeds = 036's probe A
PROBE_SEEDS = e35.SEEDS
V18 = e36.V18_032  # 032's V18 (value_sweep9.bin)
C18_D18 = {"commit_level": 18, "deep2_level": 18}
N18 = "experiments/036-20hz-full-reteach/stage2/value_sweep2.bin"  # v36's below 230
N29 = "experiments/036-20hz-full-reteach/stage3/value_sweep1.bin"  # v36's at 230-319
SETTINGS = ("base", "c18_d18", "d3", "v18", "n18", "n29", "d3v18")
# setting -> (search changes on base's, network overrides by role)
CHANGES: dict[str, tuple[dict[str, Any], dict[str, str]]] = {
    "base": ({}, {}),
    "c18_d18": (C18_D18, {}),
    "d3": (C18_D18 | {"deep3": "035"}, {}),  # 035's d3 setting, read by experiment035
    "v18": (C18_D18, {"early": V18}),
    "n18": ({}, {"early": N18}),
    "n29": ({}, {"mid": N29}),
    # every 041 arm that gained on probe A, together: 035's projection from 18 and
    # third unknown piece from 29, 032's V18 below 230. Probe B only (PLAN section 6).
    "d3v18": (C18_D18 | {"deep3": "035"}, {"early": V18}),
}
NETWORK_SHA256 = {
    "experiments/023-self-taught-value/value_sweep15.bin":
        "8281b013eedffb9115f4d4043d6d04ff617c9d778a632526c737035d27b359f6",  # v15
    "experiments/030-v29-search-taught/value_sweep8.bin":
        "6d6883a4f2e6db8bc65f98e6fab4ab84b4fb389425bedf3010b35f94eb523239",  # 030's V29
    "experiments/031-v39-retuned-cap/value_sweep5.bin":
        "7c18dacf375b7e9d0541cf03b2d043c7e0d6112b19c20dbcada82271661599f5",  # 031b's V39'
    V18: "33fc13e7ce19e9e7c0a666fff7fb2571f2df0d540d2a951b900cdb62f9ca36ef",
    N18: "ee9162c2de132cf7574e4181270ae7f49c9e00ea1bfa01eaa4402b27d409d580",
    N29: "43dc7d40328e760b43a3e4e0d648d3f498672bd9809c7e6a797d87ea83e4d166",
}
REPLAY_GAMES = 28
BANDS = e39.BANDS
CLEAR_LINES = e39.CLEARS
PROGRESS_EVERY = e39.PROGRESS_EVERY
MIX = ("tetris_share_of_lines", "points_per_line")
MIX_BANDS = ("18", "19-28")  # the four mix numbers the table prints
# predeclared.md's bar, against base only: paired mean gain >= +15,000 and the 95%
# bootstrap interval's lower end above 0
BAR_GAIN = 15_000
# setting -> the setting it differs from by one change (d3: deep3; v18: the network below
# 230); reported beside the base pairs, never read for the bar
ISOLATING = {"d3": "c18_d18", "v18": "c18_d18"}

_load, _write = e13._load, e13._write


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rel(path: Path) -> str:
    return str(path.resolve().relative_to(runner.PROJECT_ROOT))


# ---------------------------------------------------------------- settings

def search_of(setting: str) -> dict[str, Any]:
    """The native search arguments of ``setting``."""
    if setting not in SETTINGS:
        raise ValueError(f"setting must be one of {SETTINGS}, not {setting!r}")
    search = e35.base_search() | CHANGES[setting][0]  # base: checked against e28's constants
    if search["deep3"] == "035":
        search["deep3"] = e35.d3_setting()
    return search


def network_paths(setting: str) -> dict[str, Path]:
    """The three networks of ``setting`` (v39r's, with the setting's overrides), each
    checked against its pinned sha256."""
    if setting not in SETTINGS:
        raise ValueError(f"setting must be one of {SETTINGS}, not {setting!r}")
    paths = {"early": e29._v15_path(), "mid": e31.v29_path(),
             "late": e31eval.chosen()["path"]} \
        | {role: runner.PROJECT_ROOT / p for role, p in CHANGES[setting][1].items()}
    for role, path in paths.items():
        pinned = NETWORK_SHA256.get(_rel(path))
        if pinned is None or _sha(path) != pinned:
            raise ValueError(f"{setting}'s {role} network {_rel(path)} is not the pinned file")
    return paths


def networks(setting: str) -> dict[str, dict[str, str]]:
    return {k: {"path": _rel(p), "sha256": _sha(p)} for k, p in network_paths(setting).items()}


def _game(seed: int, setting: str) -> dict[str, Any]:
    """v39r's game (``experiment031._game`` with no exploration) under ``setting``."""
    frozen, _ = e31._frozen()
    paths = network_paths(setting)
    search = search_of(setting)
    deep3 = search["deep3"]
    played, _ = native.late_hybrid_game(
        paths["early"].read_bytes(), frozen["game"], seed, late=paths["late"].read_bytes(),
        late_from_lines=e31.LATE_FROM, mid=paths["mid"].read_bytes(),
        mid_from_lines=e31.MID_FROM, commit_level=search["commit_level"],
        adjust_k=search["adjust_k"], adjust_max_level=search["adjust_max_level"],
        deep2_level=search["deep2_level"], deep2_k=search["deep2_k"], switch_level=e31.NEVER,
        line_cap=frozen["line_cap"], frame_cap=frozen["frame_cap"],
        limits=e13._limits(frozen), params=native.params(frozen["params"]), explore=0.0,
        explore_from_lines=e31.EXPLORE_FROM, explore_to_lines=e31.EXPLORE_TO,
        explore_seed=seed, deep3=None if deep3 is None else tuple(deep3))
    return played


def _job(job: tuple[str, int]) -> dict[str, Any]:
    """One checked game (``register.checked_game``) with its wall time and the 30 Hz
    tap-spacing check of ``experiment039.tap_check`` (a game that fails it raises)."""
    setting, seed = job
    tick = time.perf_counter()
    frozen, _ = e31._frozen()
    episode = register.checked_game(frozen, seed, lambda: _game(seed, setting), agent=setting)
    try:
        check = e39.tap_check(RECORD_AGENT, base64.b64decode(episode["inputs"]))
    except ValueError as problem:
        raise ValueError(f"{setting} seed {seed}: the 30 Hz tap spacing fails: "
                         f"{problem}") from problem
    return episode | {"wall_seconds": time.perf_counter() - tick, "tap_check": check}


# ---------------------------------------------------------------- the wiring check

def check(games: int, jobs: int) -> dict[str, Any]:
    """``base`` replays the first ``games`` stored held-out ``v39r`` games input for input."""
    stored = e39._stored(RECORD_AGENT)[:games]
    tick = time.perf_counter()
    with Pool(jobs) as pool:
        played = pool.map(_job, [(BASE, e["seed"]) for e in stored], chunksize=1)
    per_game = [{"seed": e["seed"], "inputs_match": g["inputs"] == e["inputs"],
                 "score": g["result"]["score"], "stored_score": e["result"]["score"],
                 "lines": g["result"]["lines"], "stored_lines": e["result"]["lines"],
                 "game_seconds": round(g["wall_seconds"], 1)}
                for e, g in zip(stored, played)]
    matched = sum(p["inputs_match"] and p["score"] == p["stored_score"]
                  and p["lines"] == p["stored_lines"] for p in per_game)
    result = {"experiment": OUT.name, "setting": BASE, "search": search_of(BASE),
              "networks": networks(BASE), "stored": e39.STORED[RECORD_AGENT],
              "games": len(stored), "matched_games": matched, "matched": matched == len(stored),
              "jobs": jobs, "wall_seconds": round(time.perf_counter() - tick, 1),
              "per_game": per_game, "library": e35.library_record(),
              "versions": runner._record_versions()}
    WIRING.parent.mkdir(parents=True, exist_ok=True)
    _write(WIRING, result)
    return result


# ---------------------------------------------------------------- play

def probe_a() -> list[int]:
    """035's first 500 probe seeds, checked to be 036's probe A."""
    seeds = e35._seeds()[:PROBE_A]
    if _load(e36.SEEDS)["probe"]["A"] != seeds:
        raise ValueError("035's first 500 probe seeds are not 036's probe A")
    return seeds


def resolve_seeds(seeds_file: Path | None) -> tuple[list[int], Path, str]:
    """The seeds to play, the file they come from and the list's name."""
    if seeds_file is None:
        return probe_a(), PROBE_SEEDS, "probe A"
    return e39.read_seeds(seeds_file), seeds_file, "file"


def run_ids(setting: str, seeds_path: Path, seeds_list: str) -> dict[str, Any]:
    return {"agent": setting, "record_agent": RECORD_AGENT,
            "tap_hz": e39.HZ[RECORD_AGENT], "search": search_of(setting),
            "networks": networks(setting), "library": e35.library_record(),
            "versions": runner._record_versions(), "seeds_file": str(seeds_path),
            "seeds_file_sha256": _sha(seeds_path), "seeds_list": seeds_list}


def require_resumable(done: list[dict[str, Any]], ids: dict[str, Any], out: Path) -> None:
    """039's resume check (setting, seeds file, commit, library, engine), then the same
    search, networks and seed list."""
    e39.require_resumable(done, ids, out)
    for record in done:
        differ = [k for k in ("search", "networks", "seeds_list") if record.get(k) != ids[k]]
        if differ:
            raise ValueError(f"{out} holds a game (seed {record.get('seed')}) of another "
                             f"{', '.join(differ)}: it cannot be resumed by this run")


def _play_job(job: tuple[str, int, str]) -> tuple[dict[str, Any], str]:
    setting, seed, state = job
    return _job((setting, seed)), state


def default_out(setting: str) -> Path:
    return RUNS / f"{setting}.jsonl"


def play(setting: str, seeds_file: Path | None, out: Path, jobs: int,
         limit: int | None = None) -> int:
    """Play each seed once with ``setting`` (resuming from ``out``); returns games played."""
    seeds, seeds_path, seeds_list = resolve_seeds(seeds_file)
    if limit is not None:
        seeds = seeds[:limit]
    states = {seed: e39.e20._identity(seed) for seed in seeds}
    if len(set(states.values())) != len(states):
        raise ValueError(f"{seeds_path}: two listed seeds have the same start state")
    ids = run_ids(setting, seeds_path, seeds_list)
    e39.require_clean(ids["versions"])
    done = e39.read_records(out)
    require_resumable(done, ids, out)
    have = {r["seed"] for r in done}
    todo = [(setting, seed, states[seed]) for seed in seeds if seed not in have]
    print(f"play {setting}: {len(have)} games already in {out}, {len(todo)} to play",
          flush=True)
    scores = [r["score"] for r in done]
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and out.read_bytes()[-1:] not in (b"", b"\n"):
        with out.open("a", encoding="utf-8") as handle:  # end a cut-off last line
            handle.write("\n")
    tick, played = time.perf_counter(), 0
    with out.open("a", encoding="utf-8") as handle, Pool(jobs) as pool:
        for episode, state in pool.imap_unordered(_play_job, todo, chunksize=1):
            record = e39.game_record(episode, state, ids)
            handle.write(json.dumps(record, separators=(",", ":")) + "\n")
            handle.flush()
            played += 1
            scores.append(record["score"])
            if played % PROGRESS_EVERY == 0 or played == len(todo):
                rate = played / (time.perf_counter() - tick) * 60
                print(f"play {setting}: {len(scores)}/{len(have) + len(todo)} done, mean "
                      f"{sum(scores) / len(scores):,.0f}, {rate:.2f} games/min", flush=True)
    return played


# ---------------------------------------------------------------- the table

def band_style(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Per band: mean points, mean lines, mean clears by type, tetris share of lines (4 x
    mean tetrises / mean lines) and points per line (mean points / mean lines); means over
    every game (a game that never reaches a band adds 0), as 039's clear_mix.py."""
    n = len(records)
    out = {}
    for band in BANDS:
        clears = {c: sum(r["band_clears"][band][c] for r in records) / n for c in CLEAR_LINES}
        lines = sum(CLEAR_LINES[c] * k for c, k in clears.items())
        points = sum(r["bands"][band] for r in records) / n
        out[band] = {"points": points, "lines": lines, "clears": clears,
                     "tetris_share_of_lines": 4 * clears["tetris"] / lines if lines else None,
                     "points_per_line": points / lines if lines else None}
    return out


def paired(records: list[dict[str, Any]], base: dict[int, dict[str, Any]]) -> dict[str, Any]:
    """``records`` minus ``base``'s rows of the same seeds: score and lines through
    ``experiment012.paired`` (95% bootstrap interval, wins), points by band likewise."""
    missing = [r["seed"] for r in records if r["seed"] not in base]
    if missing:
        raise ValueError(f"base has no row for {len(missing)} seeds (first {missing[:5]})")
    mine = sorted(records, key=lambda r: r["seed"])
    theirs = [base[r["seed"]] for r in mine]
    found = e12.paired(mine, theirs)
    found["bands"] = {b: e9.bootstrap_mean_ci([m["bands"][b] - t["bands"][b]
                                               for m, t in zip(mine, theirs)],
                                              seed=e12.BOOTSTRAP_SEED) for b in BANDS}
    found["games"] = len(mine)
    found["base_mean_same_seeds"] = float(np.mean([t["score"] for t in theirs]))
    style, base_style = band_style(mine), band_style(theirs)
    found["mix"] = {b: {k: (None if style[b][k] is None or base_style[b][k] is None
                            else style[b][k] - base_style[b][k])
                        for k in MIX} | {f"base_{k}": base_style[b][k] for k in MIX}
                    for b in BANDS}
    return found


def _identity(record: dict[str, Any]) -> dict[str, str]:
    """What every row of one table must share: the fallgorithm commit, the engine, the
    native library (sha256 and ABI; its path is only where it was) and the seeds file."""
    versions, library = record["versions"], record.get("library") or {}
    return {"fallgorithm commit": versions["fallgorithm"]["commit"],
            "engine": json.dumps(versions["engine"], sort_keys=True),
            "library": json.dumps({k: library.get(k) for k in ("sha256", "abi_version")},
                                  sort_keys=True),
            "seeds_file_sha256": str(record.get("seeds_file_sha256"))}


def require_comparable(by_setting: dict[str, dict[int, dict[str, Any]]]) -> None:
    """Refuse rows that cannot be paired: settings of different fallgorithm commit, engine,
    library or seeds file (each named, with the values by setting), or of different game
    counts (a partial set)."""
    for field in ("fallgorithm commit", "engine", "library", "seeds_file_sha256"):
        found = {setting: sorted({_identity(r)[field] for r in games.values()})
                 for setting, games in by_setting.items()}
        if len({v for values in found.values() for v in values}) > 1:
            raise ValueError(f"the rows differ in {field}: "
                             + "; ".join(f"{s}: {', '.join(v)}" for s, v in found.items()))
    counts = {setting: len(games) for setting, games in by_setting.items()}
    if len(set(counts.values())) > 1:
        raise ValueError("the settings have different game counts (a partial set?): "
                         + ", ".join(f"{s} {n}" for s, n in counts.items()))


def bar(vs_base: dict[str, Any]) -> dict[str, Any]:
    """predeclared.md's bar on one arm's pairing against base: both conditions and the
    verdict."""
    score = vs_base["score"]
    gain_ok = score["mean"] >= BAR_GAIN
    low_ok = score["ci95_low"] > 0
    return {"gain": score["mean"], "ci95_low": score["ci95_low"],
            "ci95_high": score["ci95_high"], "gain_at_least_15000": gain_ok,
            "interval_above_0": low_ok, "passed": gain_ok and low_ok}


def table(rows: list[Path], out: Path) -> dict[str, Any]:
    """Every setting's summary and band style; each non-base setting paired by seed against
    base (with predeclared.md's bar), and d3 and v18 also against c18_d18 (``ISOLATING``)."""
    by_setting: dict[str, dict[int, dict[str, Any]]] = {}
    for path in rows:
        for record in e39.read_records(path):
            if record.get("record_agent") != RECORD_AGENT:
                raise ValueError(f"{path}: a row (seed {record.get('seed')}) is not an "
                                 "experiment041 row")
            games = by_setting.setdefault(record["agent"], {})
            if record["seed"] in games:
                raise ValueError(f"{record['agent']} seed {record['seed']} is in the rows twice")
            games[record["seed"]] = record
    require_comparable(by_setting)
    result: dict[str, Any] = {
        "experiment": OUT.name, "rows": [str(p) for p in rows],
        "interval": ("setting minus base on the same seeds; 95% bootstrap interval of "
                     "experiment009.bootstrap_mean_ci (experiment012.paired's seed)"),
        "bar": {"rule": (f"predeclared.md: against base, paired mean gain >= +{BAR_GAIN:,} "
                         "and the 95% interval's lower end above 0"), "arms": {}},
        "settings": {}}
    for setting in sorted(by_setting, key=lambda s: (SETTINGS.index(s)
                                                     if s in SETTINGS else len(SETTINGS), s)):
        records = [by_setting[setting][s] for s in sorted(by_setting[setting])]
        for key in ("search", "networks", "tap_hz"):
            if len({json.dumps(r[key], sort_keys=True) for r in records}) != 1:
                raise ValueError(f"{setting}'s rows mix {key}")
        part = {"summary": e39.summary(records), "band_style": band_style(records),
                "search": records[0]["search"], "networks": records[0]["networks"],
                "commits": sorted({r["versions"]["fallgorithm"]["commit"] for r in records})}
        if setting != BASE and BASE in by_setting:
            part["vs_base"] = paired(records, by_setting[BASE])
            result["bar"]["arms"][setting] = bar(part["vs_base"])
        other = ISOLATING.get(setting)
        if other in by_setting:
            part[f"vs_{other}"] = paired(records, by_setting[other])
        result["settings"][setting] = part
    out.parent.mkdir(parents=True, exist_ok=True)
    _write(out, result)
    return result


# ---------------------------------------------------------------- main

def _pct(x: float | None) -> str:
    return "-" if x is None else f"{100 * x:.1f}%"


def _num(x: float | None) -> str:
    return "-" if x is None else f"{x:,.0f}"


def _gain(score: dict[str, Any]) -> str:
    return f"{score['mean']:+,.0f} ({score['ci95_low']:+,.0f}, {score['ci95_high']:+,.0f})"


def _ok(passed: bool) -> str:
    return "pass" if passed else "fail"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m block_stack_ai.experiment041")
    commands = parser.add_subparsers(dest="command", required=True)
    checker = commands.add_parser("check", help="base replays v39r's stored games")
    checker.add_argument("--games", type=int, default=REPLAY_GAMES)
    checker.add_argument("--jobs", type=int, default=REPLAY_GAMES)
    player = commands.add_parser("play", help="play a seed list once with a setting")
    player.add_argument("--setting", "--agent", dest="setting", choices=SETTINGS,
                        required=True)
    player.add_argument("--seeds", type=Path, help="default: probe A (035's first 500)")
    player.add_argument("--jobs", type=int, required=True)
    player.add_argument("--out", type=Path, help="default: runs/041/SETTING.jsonl")
    player.add_argument("--limit", type=int)
    tabler = commands.add_parser("table", help="settings, each paired against base with the "
                                 "bar, and d3 and v18 against c18_d18")
    tabler.add_argument("--rows", type=Path, nargs="+", required=True)
    tabler.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "check":
        found = check(args.games, min(args.jobs, args.games))
        print(f"check: {found['matched_games']}/{found['games']} matched")
        return 0 if found["matched"] else 1
    if args.command == "play":
        play(args.setting, args.seeds, args.out or default_out(args.setting), args.jobs,
             args.limit)
        return 0
    found = table(args.rows, args.out)
    for setting, part in found["settings"].items():
        mine = part["summary"]
        line = (f"{setting}: {mine['games']} games, mean {mine['mean']:,.0f} "
                f"(sd {mine['sd']:,.0f}), {mine['wall_seconds_mean']:.0f} s a game")
        if "vs_base" in part:
            line += f"; vs base {_gain(part['vs_base']['score'])}"
        style = part["band_style"]
        line += "".join(f"; {b}: tetris {_pct(style[b]['tetris_share_of_lines'])}, "
                        f"{_num(style[b]['points_per_line'])} a line" for b in MIX_BANDS)
        print(line)
    if found["bar"]["arms"]:
        print(f"\nBar, each arm vs base ({found['bar']['rule']}):")
        for setting, b in found["bar"]["arms"].items():
            print(f"  {setting}: gain {b['gain']:+,.0f}, 95% ({b['ci95_low']:+,.0f}, "
                  f"{b['ci95_high']:+,.0f}); gain >= +{BAR_GAIN:,} "
                  f"{_ok(b['gain_at_least_15000'])}, lower end > 0 "
                  f"{_ok(b['interval_above_0'])} -> {'PASS' if b['passed'] else 'FAIL'}")
    isolating = [(s, o) for s, o in ISOLATING.items()
                 if f"vs_{o}" in found["settings"].get(s, {})]
    if isolating:
        print("\nOne change each (not read for the bar):")
        for setting, other in isolating:
            pair = found["settings"][setting][f"vs_{other}"]
            print(f"  {setting} vs {other}: {pair['games']} games, "
                  f"{_gain(pair['score'])}, wins {pair['wins']['higher']}"
                  f"/{pair['wins']['lower']}/{pair['wins']['equal']} (higher/lower/equal)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
