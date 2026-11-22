"""Experiment 046: the wide third unknown piece (``d3w``) at 30 Hz, against ``d3v18``.

    python -m block_stack_ai.experiment046 gate [--games 28] [--jobs N]
    python -m block_stack_ai.experiment046 time [--jobs 28]
    python -m block_stack_ai.experiment046 play --setting d3w --jobs N [--seeds FILE] \
        [--out FILE] [--limit n]
    python -m block_stack_ai.experiment046 table --rows FILE --out FILE

040 measured ``d3w`` (the third unknown piece at the commit wider: ``deep3``
[29, 1000, 4 roots, k 4, k2 2], from level 29) at 20 Hz only. 046 asks the same one change
on the 30 Hz record agent, 041's ``d3v18``. Two settings (``SETTINGS``), networks unchanged:

* ``d3v18``: ``experiment041.search_of("d3v18")`` (commit and second unknown piece from
  level 18, k 4, adjust on the best 8 x 8 to level 28, ``deep3`` [29, 1000, 2, 2, 2]) and
  ``experiment041.network_paths("d3v18")`` (032's V18 below 230 lines, 030's V29 at 230-319,
  031b's V39' from 320, each checked against its pinned sha256);
* ``d3w``: the same with ``deep3`` [29, 1000, 4, 4, 2] (``D3W``). Full breadth from level
  29: no cut to 34-38 (predeclared.md). The native layer already has the option
  (NetSearcher::set_deep3); no native code changes.

Format: v39r's and d3v18's (30 Hz, 2-frame tap spacing, 300 ms reaction). ``_game`` is
``experiment041._game``'s ``native.late_hybrid_game`` call verbatim with the setting's
search, ``deep3`` passed as a tuple. ``_job`` is ``experiment041._job``'s
(``register.checked_game`` with ``experiment039.tap_check`` of the 30 Hz format and
``wall_seconds``); a row is ``experiment039.game_record`` with the ids of ``run_ids``
(agent the setting, ``record_agent`` v39r, ``tap_hz`` 30, search, networks, library,
versions, seeds file and its sha256, seed list) - 041's own row, so 046's rows pair with
041's stored probe B rows.

Seeds: probe B (``PROBE_B``: ``runs/041/probe_b_seeds.json``, sha256 pinned in
``PROBE_B_SHA256``), the 500 seeds 041's ``d3v18`` set was played on, read by
``experiment039.read_seeds`` with seed list "file" and the seeds file recorded as the
relative path, as 041 played them. The base is that set, ``BASE_ROWS``
(``runs/041/b_d3v18.jsonl``, sha256 pinned in ``BASE_ROWS_SHA256``, 500 ``d3v18`` rows on
probe B in some order): no new base game is played.

* ``gate``: ``d3v18`` on the first ``--games`` (28) probe B seeds through 046's own path
  (``_row_job``), each row compared with the stored ``d3v18`` row of that seed on every
  field the stored row holds except ``wall_seconds`` and ``decision_seconds``
  (``row_differences``). The stored file keeps no inputs, so the row (state hashes, score,
  lines, level, stopping reason, bands, clears, band clears, tap check, search, networks,
  seeds file and list) is the replay check. Two identity fields are compared in part:
  ``versions`` on the engine only, and ``library`` on its sha256 and ABI only. The
  fallgorithm commit differs by design (the base rows are commit 1e731b89, 046 plays on a
  later one) and the library path is only where the file was; the gate replaying the
  stored games on this commit is what licenses pairing across commits. Writes
  ``wiring_check.json``: games, matched_games, matched (28/28 only), per_game (seed,
  fields differing, score and stored score, game seconds), library, versions,
  wall_seconds.
* ``time``: ``d3w`` on the first 4 probe B seeds, 7 copies each (28 games, 040's timing),
  ``--jobs`` 28 processes by default. Rows to ``runs/046/timing-d3w.jsonl``; writes
  ``timing.json`` (search, seeds, jobs, seconds_a_game, mean_seconds_a_game, mean_score,
  mean_lines). A clean tree only. The timing decides the compute estimate, not the bar.
* ``play``: ``d3w`` (or ``d3v18``) once on each probe B seed (``--seeds`` another file,
  ``--limit n`` the first n), one row a game appended to ``--out`` (default
  ``runs/046/<setting>.jsonl``). A clean tree only (``experiment039.require_clean``); it
  resumes, skipping seeds already in ``--out`` and refusing a file of another setting,
  search, networks, seed list, seeds file (sha256), fallgorithm commit, library or engine
  (``experiment041.require_resumable``); and it refuses to play on an engine or library
  (sha256, ABI) the gate did not match 28/28 on (``require_gate``, as 040's).
* ``table``: the ``d3w`` rows paired by seed with the base rows (``experiment041.paired``:
  score, lines and points by band, each a mean difference with a 95% bootstrap interval of
  10,000 resamples, wins and the band mix); the bar (``experiment041.bar``: paired gain at
  least +15,000 and the interval's lower end above 0) on a complete set (all 500 probe B
  seeds) only - a partial set gets no bar line. For each set (the arm, and the base on the
  same seeds) ``experiment041.band_style`` and ``experiment040.report`` (deaths by band,
  P(320), P(39), tetrises and singles by band, seconds a game). Each set's fallgorithm
  commits, engine and library are recorded; the table refuses arm rows of another
  setting or record agent, rows that mix one run's identity, a seed twice, a seed outside
  probe B or starting from another state than the base row, and a pair whose engine or
  library (sha256, ABI) differ from each other or from ``wiring_check.json``. The
  fallgorithm commits differing is expected (see ``gate``).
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
from typing import Any, Callable

import numpy as np

from . import experiment013 as e13, experiment031 as e31, experiment039 as e39
from . import experiment040 as e40
from . import experiment041 as e41, native, register, runner

OUT = runner.PROJECT_ROOT / "experiments" / "046-wide-search-30hz"
WIRING = OUT / "wiring_check.json"
TIMING = OUT / "timing.json"
RUNS = runner.PROJECT_ROOT / "runs" / "046"
RECORD_AGENT = e41.RECORD_AGENT  # v39r: the 30 Hz / 300 ms format
BASE = "d3v18"
ARM = "d3w"
SETTINGS = (BASE, ARM)
D3W = [29, e40.NEVER, 4, 4, 2]  # 040's d3w, full breadth
PROBE_B = Path("runs") / "041" / "probe_b_seeds.json"
PROBE_B_SHA256 = "1025098a5c12f5c80c31451c41c1016f541fec2da0a6107dd991f8c101931533"
PROBE_B_GAMES = 500
BASE_ROWS = Path("runs") / "041" / "b_d3v18.jsonl"
BASE_ROWS_SHA256 = "a0d79335f1350d8a2fa528281c1faef600036996282faf7217ddeeb9cc9528d2"
GATE_GAMES = 28
TIMING_SEEDS = 4
TIMING_COPIES = 7  # 4 seeds x 7 copies = 28 games, 040's timing
BAR_GAIN = e41.BAR_GAIN  # +15,000
# stored row fields the gate does not compare: timings, and the identity fields compared
# in part (versions: the engine only; library: sha256 and ABI only)
GATE_SKIP = ("wall_seconds", "decision_seconds")
LIBRARY_KEYS = ("sha256", "abi_version")

_load, _write = e41._load, e41._write


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _abs(path: Path) -> Path:
    return path if path.is_absolute() else runner.PROJECT_ROOT / path


def _library_key(library: dict[str, Any] | None) -> dict[str, Any]:
    return {k: (library or {}).get(k) for k in LIBRARY_KEYS}


# ---------------------------------------------------------------- settings

def _known(setting: str) -> str:
    if setting not in SETTINGS:
        raise ValueError(f"setting must be one of {SETTINGS}, not {setting!r}")
    return setting


def search_of(setting: str) -> dict[str, Any]:
    """``d3v18``'s search (041's), and ``d3w``: the same with the wide ``deep3``."""
    search = e41.search_of(BASE)
    return search if _known(setting) == BASE else search | {"deep3": list(D3W)}


def network_paths(setting: str) -> dict[str, Path]:
    """041's ``d3v18`` networks for both settings, each checked against its pinned sha256."""
    _known(setting)
    return e41.network_paths(BASE)


def networks(setting: str) -> dict[str, dict[str, str]]:
    _known(setting)
    return e41.networks(BASE)


def _game(seed: int, setting: str) -> dict[str, Any]:
    """``experiment041._game``'s native call with ``setting``'s search."""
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
    """``experiment041._job`` with 046's game: one checked game, its wall time and the
    30 Hz tap check (a game that fails it raises)."""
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


def _row_job(job: tuple[str, int, str, dict[str, Any]]) -> dict[str, Any]:
    """One game as its row (``experiment039.game_record`` with ``ids``)."""
    setting, seed, state, ids = job
    return e39.game_record(_job((setting, seed)), state, ids)


def _map(fn: Callable[[Any], Any], items: list[Any], jobs: int) -> list[Any]:
    with Pool(jobs) as pool:
        return pool.map(fn, items, chunksize=1)


# ---------------------------------------------------------------- seeds and base rows

def probe_b() -> list[int]:
    """041's probe B seeds, the pinned file."""
    path = _abs(PROBE_B)
    if _sha(path) != PROBE_B_SHA256:
        raise ValueError(f"{PROBE_B} is not the pinned probe B file")
    seeds = e39.read_seeds(path)
    if len(seeds) != PROBE_B_GAMES:
        raise ValueError(f"{PROBE_B} does not hold {PROBE_B_GAMES} seeds")
    return seeds


def run_ids(setting: str, seeds_path: Path, seeds_list: str = "file") -> dict[str, Any]:
    """041's run ids with 046's search and networks; ``seeds_file`` as given (041 recorded
    probe B as the relative ``runs/041/probe_b_seeds.json``)."""
    return {"agent": _known(setting), "record_agent": RECORD_AGENT,
            "tap_hz": e39.HZ[RECORD_AGENT], "search": search_of(setting),
            "networks": networks(setting), "library": e41.e35.library_record(),
            "versions": runner._record_versions(), "seeds_file": str(seeds_path),
            "seeds_file_sha256": _sha(_abs(seeds_path)), "seeds_list": seeds_list}


def base_rows() -> dict[int, dict[str, Any]]:
    """041's stored probe B ``d3v18`` rows by seed, after checking the file: its pinned
    sha256, one row a probe B seed, all ``d3v18`` of v39r with 046's ``d3v18`` search and
    networks."""
    path = _abs(BASE_ROWS)
    if _sha(path) != BASE_ROWS_SHA256:
        raise ValueError(f"{BASE_ROWS} is not the pinned file")
    rows = e39.read_records(path)
    by_seed = {r["seed"]: r for r in rows}
    if len(by_seed) != len(rows) or sorted(by_seed) != sorted(probe_b()):
        raise ValueError(f"{BASE_ROWS} does not hold probe B once a seed")
    for r in rows:
        if (r["agent"], r["record_agent"]) != (BASE, RECORD_AGENT) \
                or r["search"] != search_of(BASE) or r["networks"] != networks(BASE):
            raise ValueError(f"{BASE_ROWS}: seed {r['seed']} is not 041's d3v18")
    return by_seed


# ---------------------------------------------------------------- the gate

def row_differences(row: dict[str, Any], stored: dict[str, Any]) -> list[str]:
    """The fields of ``stored`` that ``row`` does not reproduce: every field but
    ``GATE_SKIP``, ``versions`` on the engine only and ``library`` on sha256 and ABI."""
    differ = []
    for key, want in stored.items():
        if key in GATE_SKIP:
            continue
        got = row.get(key)
        if key == "versions":
            same = (got or {}).get("engine") == want.get("engine")
        elif key == "library":
            same = _library_key(got) == _library_key(want)
        else:
            same = got == want
        if not same:
            differ.append(key)
    return differ


def gate(games: int, jobs: int) -> dict[str, Any]:
    """Write WIRING: does ``d3v18`` through ``_row_job`` reproduce the first ``games``
    stored probe B rows?"""
    stored = base_rows()
    seeds = probe_b()[:games]
    ids = run_ids(BASE, PROBE_B)
    states = {s: e39.e20._identity(s) for s in seeds}
    tick = time.perf_counter()
    played = _map(_row_job, [(BASE, s, states[s], ids) for s in seeds], jobs)
    per_game = []
    for seed, row in zip(seeds, played):
        want = stored[seed]
        per_game.append({"seed": seed, "fields_differing": row_differences(row, want),
                         "score": row["score"], "stored_score": want["score"],
                         "game_seconds": row["wall_seconds"]})
    matched = sum(not p["fields_differing"] for p in per_game)
    result = {"experiment": OUT.name, "setting": BASE, "search": ids["search"],
              "networks": ids["networks"], "stored": str(BASE_ROWS),
              "skipped_fields": list(GATE_SKIP),
              "partial_fields": {"versions": "engine only",
                                 "library": "sha256 and abi_version only"},
              "games": len(seeds), "matched_games": matched,
              "matched": matched == len(seeds) == GATE_GAMES, "jobs": jobs,
              "wall_seconds": round(time.perf_counter() - tick, 1), "per_game": per_game,
              "library": ids["library"], "versions": ids["versions"]}
    WIRING.parent.mkdir(parents=True, exist_ok=True)
    _write(WIRING, result)
    return result


def require_gate(library: dict[str, Any], engine: dict[str, Any], where: str = "") -> None:
    """The gate matched 28/28 on this library (sha256, ABI) and engine."""
    found = _load(WIRING) if WIRING.exists() else {}
    if not found.get("matched") or found.get("matched_games") != GATE_GAMES:
        raise ValueError(f"{WIRING} is missing or did not match {GATE_GAMES}/{GATE_GAMES}: "
                         "run gate")
    if _library_key(found["library"]) != _library_key(library):
        raise ValueError(f"{where}library {_library_key(library)} is not the one {WIRING} "
                         f"was matched on ({_library_key(found['library'])})")
    if found["versions"]["engine"] != engine:
        raise ValueError(f"{where}engine {engine} is not the one {WIRING} was matched on "
                         f"({found['versions']['engine']})")


# ---------------------------------------------------------------- timing

def timing(jobs: int) -> dict[str, Any]:
    """``d3w`` on the first 4 probe B seeds, 7 copies each; writes TIMING."""
    ids = run_ids(ARM, PROBE_B, "timing (probe B, first 4, 7 copies)")
    e39.require_clean(ids["versions"])
    seeds = probe_b()[:TIMING_SEEDS]
    states = {s: e39.e20._identity(s) for s in seeds}
    tick = time.perf_counter()
    rows = _map(_row_job, [(ARM, s, states[s], ids) for s in seeds
                           for _ in range(TIMING_COPIES)], jobs)
    out = RUNS / f"timing-{ARM}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows),
                   encoding="utf-8")
    seconds = [r["wall_seconds"] for r in rows]
    result = {"experiment": OUT.name, "setting": ARM, "search": ids["search"],
              "seeds": seeds, "copies": TIMING_COPIES, "games": len(rows), "jobs": jobs,
              "rows": str(out),
              "seconds_a_game": seconds, "mean_seconds_a_game": float(np.mean(seconds)),
              "mean_score": float(np.mean([r["score"] for r in rows])),
              "mean_lines": float(np.mean([r["lines"] for r in rows])),
              "wall_seconds": round(time.perf_counter() - tick, 1),
              "library": ids["library"], "versions": ids["versions"]}
    TIMING.parent.mkdir(parents=True, exist_ok=True)
    _write(TIMING, result)
    return result


# ---------------------------------------------------------------- play

def default_out(setting: str) -> Path:
    return RUNS / f"{setting}.jsonl"


def play(setting: str, out: Path, jobs: int, seeds_file: Path | None = None,
         limit: int | None = None) -> int:
    """Play each probe B seed once with ``setting`` (resuming from ``out``); returns games
    played."""
    if seeds_file is None:
        seeds, seeds_path = probe_b(), PROBE_B
    else:
        seeds, seeds_path = e39.read_seeds(seeds_file), seeds_file
    if limit is not None:
        seeds = seeds[:limit]
    ids = run_ids(setting, seeds_path)
    require_gate(ids["library"], ids["versions"]["engine"])
    e39.require_clean(ids["versions"])
    done = e39.read_records(out)
    e41.require_resumable(done, ids, out)
    have = {r["seed"] for r in done}
    states = {s: e39.e20._identity(s) for s in seeds}
    if len(set(states.values())) != len(states):
        raise ValueError(f"{seeds_path}: two listed seeds have the same start state")
    todo = [(setting, s, states[s], ids) for s in seeds if s not in have]
    print(f"play {setting}: {len(have)} games already in {out}, {len(todo)} to play",
          flush=True)
    scores = [r["score"] for r in done]
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and out.read_bytes()[-1:] not in (b"", b"\n"):
        with out.open("a", encoding="utf-8") as handle:  # end a cut-off last line
            handle.write("\n")
    tick, played = time.perf_counter(), 0
    with out.open("a", encoding="utf-8") as handle, Pool(jobs) as pool:
        for row in pool.imap_unordered(_row_job, todo, chunksize=1):
            handle.write(json.dumps(row, separators=(",", ":")) + "\n")
            handle.flush()
            played += 1
            scores.append(row["score"])
            if played % e41.PROGRESS_EVERY == 0 or played == len(todo):
                rate = played / (time.perf_counter() - tick) * 60
                print(f"play {setting}: {len(scores)}/{len(have) + len(todo)} done, mean "
                      f"{sum(scores) / len(scores):,.0f}, {rate:.2f} games/min", flush=True)
    return played


# ---------------------------------------------------------------- the table

def _set_identity(rows: list[dict[str, Any]], where: str) -> dict[str, Any]:
    """One set's commits, engine and library; refuses a set that mixes engine, library,
    search, networks, tap_hz or seeds file."""
    for name, key in (("engine", lambda r: r["versions"]["engine"]),
                      ("library", lambda r: _library_key(r.get("library"))),
                      ("search", lambda r: r.get("search")),
                      ("networks", lambda r: r.get("networks")),
                      ("tap_hz", lambda r: r.get("tap_hz")),
                      ("seeds file sha256", lambda r: r.get("seeds_file_sha256"))):
        if len({json.dumps(key(r), sort_keys=True) for r in rows}) != 1:
            raise ValueError(f"{where}: the rows mix {name}")
    return {"commits": sorted({r["versions"]["fallgorithm"]["commit"] for r in rows}),
            "engine": rows[0]["versions"]["engine"],
            "library": _library_key(rows[0].get("library"))}


def check_arm_rows(rows: list[dict[str, Any]], base: dict[int, dict[str, Any]],
                   where: str) -> None:
    """Rows that pair with the base: ``d3w`` rows of v39r with d3w's search and networks,
    each seed once, every seed a base seed starting from the base row's state."""
    if not rows:
        raise ValueError(f"{where}: no rows")
    for r in rows:
        if (r.get("agent"), r.get("record_agent")) != (ARM, RECORD_AGENT):
            raise ValueError(f"{where}: seed {r.get('seed')} is a row of "
                             f"{r.get('agent')}/{r.get('record_agent')}, not {ARM}/"
                             f"{RECORD_AGENT}")
    if rows[0]["search"] != search_of(ARM) or rows[0]["networks"] != networks(ARM):
        raise ValueError(f"{where}: the rows' search or networks are not {ARM}'s")
    found = [r["seed"] for r in rows]
    if len(set(found)) != len(found):
        twice = sorted({s for s in found if found.count(s) > 1})
        raise ValueError(f"{where}: a seed is in the rows twice ({twice[:5]})")
    unpaired = [s for s in found if s not in base]
    if unpaired:
        raise ValueError(f"{where}: {len(unpaired)} rows have no base row (first "
                         f"{unpaired[:5]})")
    moved = [r["seed"] for r in rows
             if r["initial_state_hash"] != base[r["seed"]]["initial_state_hash"]]
    if moved:
        raise ValueError(f"{where}: {len(moved)} rows start from another state than the "
                         f"base row of their seed (first {moved[:5]})")


def compare(rows: list[dict[str, Any]], base: dict[int, dict[str, Any]],
            seeds: list[int], where: str = "rows") -> dict[str, Any]:
    """The table's numbers for one arm row set against the base rows: checks, the pair,
    the bar on a complete set, band styles and reports."""
    check_arm_rows(rows, base, where)
    same = [base[r["seed"]] for r in rows]
    arm_id, base_id = _set_identity(rows, where), _set_identity(same, "base rows")
    for field in ("engine", "library"):
        if arm_id[field] != base_id[field]:
            raise ValueError(f"the arm and base rows differ in {field}: {where} "
                             f"{arm_id[field]}, base {base_id[field]}")
    require_gate(rows[0]["library"], arm_id["engine"], f"{where}: ")
    order = {s: i for i, s in enumerate(seeds)}
    rows = sorted(rows, key=lambda r: order[r["seed"]])
    complete = len(rows) == len(seeds)
    pair = e41.paired(rows, base)
    return {"games": len(rows), "complete": complete,
            "search": rows[0]["search"], "networks": rows[0]["networks"],
            "identity": {"arm": arm_id, "base": base_id},
            "vs_base": pair, "bar": e41.bar(pair) if complete else None,
            "band_style": e41.band_style(rows),
            "base_band_style_same_seeds": e41.band_style([base[r["seed"]] for r in rows]),
            "report": e40.report(rows),
            "base_report_same_seeds": e40.report([base[r["seed"]] for r in rows])}


def table(rows: Path, out: Path) -> dict[str, Any]:
    """``d3w``'s rows paired with 041's stored probe B ``d3v18`` rows; the bar on a complete
    set only."""
    part = compare(e39.read_records(rows), base_rows(), probe_b(), str(rows))
    result = {"experiment": OUT.name, "rows": str(rows), "base": str(BASE_ROWS),
              "setting": ARM, "base_setting": BASE,
              "interval": ("d3w minus d3v18 on the same seeds; 95% bootstrap interval of "
                           "experiment009.bootstrap_mean_ci (experiment012.paired's seed)"),
              "rule": (f"predeclared.md: paired mean gain >= +{BAR_GAIN:,} and the 95% "
                       "interval's lower end above 0; a complete probe B set only"),
              "pairing_licence": ("the fallgorithm commits differ by design; the gate "
                                  f"({WIRING.name}) replayed {GATE_GAMES} stored d3v18 rows "
                                  "on this engine and library")} | part
    out.parent.mkdir(parents=True, exist_ok=True)
    _write(out, result)
    return result


# ---------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m block_stack_ai.experiment046")
    commands = parser.add_subparsers(dest="command", required=True)
    gater = commands.add_parser("gate", help="d3v18 reproduces 041's stored probe B rows")
    gater.add_argument("--games", type=int, default=GATE_GAMES)
    gater.add_argument("--jobs", type=int, default=GATE_GAMES)
    timer = commands.add_parser("time", help="d3w on 4 probe B seeds x 7 copies")
    timer.add_argument("--jobs", type=int, default=TIMING_SEEDS * TIMING_COPIES)
    player = commands.add_parser("play", help="a setting once on each probe B seed")
    player.add_argument("--setting", choices=SETTINGS, required=True)
    player.add_argument("--seeds", type=Path, help=f"default: probe B ({PROBE_B})")
    player.add_argument("--jobs", type=int, required=True)
    player.add_argument("--out", type=Path, help="default: runs/046/SETTING.jsonl")
    player.add_argument("--limit", type=int)
    tabler = commands.add_parser("table", help="d3w paired with 041's probe B d3v18 rows")
    tabler.add_argument("--rows", type=Path, required=True)
    tabler.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "gate":
            found = gate(args.games, min(args.jobs, args.games))
            print(f"gate: {found['matched_games']}/{found['games']} matched")
            return 0 if found["matched"] else 1
        if args.command == "time":
            found = timing(args.jobs)
            print(f"time {ARM}: {found['mean_seconds_a_game']:.0f} s a game "
                  f"({found['games']} games), mean {found['mean_score']:,.0f}, "
                  f"{found['mean_lines']:.0f} lines")
        elif args.command == "play":
            play(args.setting, args.out or default_out(args.setting), args.jobs, args.seeds,
                 args.limit)
        else:
            found = table(args.rows, args.out)
            pair, mine = found["vs_base"], found["report"]
            print(f"{ARM}: {pair['games']} games, vs {BASE} {e41._gain(pair['score'])}, "
                  f"wins {pair['wins']['higher']}/{pair['wins']['lower']}/"
                  f"{pair['wins']['equal']}; deaths {mine['deaths']}; P(320) "
                  f"{mine['p320']:.3f}, P(39) {mine['p39']:.3f}; "
                  f"{mine['seconds_a_game']:.0f} s a game"
                  + ("" if found["complete"] else " (partial: no verdict)"))
            b = found["bar"]
            if b is not None:
                print(f"bar ({found['rule']}): gain {b['gain']:+,.0f}, 95% "
                      f"({b['ci95_low']:+,.0f}, {b['ci95_high']:+,.0f}); gain >= "
                      f"+{BAR_GAIN:,} {e41._ok(b['gain_at_least_15000'])}, lower end > 0 "
                      f"{e41._ok(b['interval_above_0'])} -> "
                      f"{'PASS' if b['passed'] else 'FAIL'}")
    except (native.NativeError, OSError, KeyError, ValueError, json.JSONDecodeError) as error:
        print(f"{args.command} failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
