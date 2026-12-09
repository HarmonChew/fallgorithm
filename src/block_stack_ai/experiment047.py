"""Experiment 047: v36 with 030's V29 as its 230-319 network, 20 Hz / 300 ms, probe A.

    python -m block_stack_ai.experiment047 gate [--games 28] [--jobs N]
    python -m block_stack_ai.experiment047 time [--jobs 28]
    python -m block_stack_ai.experiment047 play --setting v29 --jobs N [--out FILE] [--limit n]
    python -m block_stack_ai.experiment047 table --rows FILE --out FILE

The question: v36 (the 20 Hz record agent) and d3v18 share the search; only the 230-319
network differs. Does v36 with 030's V29 (``V29``, ``value_sweep8.bin``, sha256 pinned in
``V29_SHA256``) in place of 036 stage 3's ``value_sweep1.bin`` score more at 20 Hz / 300 ms?
One change (``SETTINGS``), everything else frozen:

* ``base``: ``v36`` exactly as 040's ``base`` plays it: ``experiment036eval.v36()``'s three
  networks (036 stage 2's below 230 lines, stage 3's at 230-319, 031b's V39' from 320, shas
  checked against 036's decision), ``experiment036.search()`` (035's search), 033's frozen
  game, params, caps and limits, the 20 Hz format. Never played for the bar: it is v36's
  stored probe A games (``BASE_GAMES``, 038's copy, sha256 pinned, checked by
  ``experiment040.stored``: agent v36, v36's search, 20 Hz / 300 ms, probe A in order).
* ``v29``: the same game with only the mid (230-319) network path replaced by ``V29``; the
  file's sha256 is checked against ``V29_SHA256`` before every game and every row, and a
  game refuses to start on another file.

Both settings go through one game (``_game(seed, setting)``: 040's ``_game`` with the mid
network a parameter of the setting).

* ``gate``: the first ``--games`` (28) stored probe A v36 games re-played by ``base`` through
  this module's game and row (``_row_job``); the inputs (input for input) and every row field
  the stored record holds (``ROW_FIELDS``: all but ``wall_seconds`` and
  ``decision_seconds``) must equal the stored game's. Writes ``wiring_check.json`` (games,
  matched_games, matched, per_game, library, versions). ``play`` and ``table`` refuse rows of
  a native library (sha256, ABI) or engine the gate did not match ``GATE_GAMES``/28 on.
* ``time``: ``v29`` on the first ``TIMING_SEEDS`` (4) probe A seeds, ``TIMING_COPIES`` (7)
  copies each, 28 games (``--jobs`` 28 by default); rows to ``runs/047/timing-v29.jsonl``,
  ``timing.json`` with search, seeds, jobs, seconds_a_game, mean_seconds_a_game, mean_score,
  mean_lines. Clean tree only. Timing decides nothing: it says what the 500 games cost.
* ``play``: ``v29`` on probe A (``experiment036.probe_seeds("A")``), one row a game:
  ``experiment039.game_record`` with ``agent`` the setting, ``record_agent`` v36,
  ``tap_hz`` 20, ``search``, ``networks`` (path and sha256 by role), ``library``,
  ``versions``, ``seeds_file`` (036's ``seeds.json``), its sha256 and ``seeds_list``
  "probe A". Default out ``runs/047/v29.jsonl``. Resumable: seeds already in the file are
  skipped; a file of another setting, search, networks, seed list, seeds file, commit,
  library or engine is refused (``experiment041.require_resumable``). Refuses a library or
  engine the gate did not match 28/28 (``require_gate``) and a dirty tree
  (``experiment039.require_clean``). ``base`` is not played.
* ``table``: the ``v29`` rows (checked by ``check_rows``: one run, v29's networks and v36's
  search, each seed once, every seed a stored probe A game from the same start state) paired
  by seed with the stored v36 games (``experiment041.paired``: score, lines and points by
  band, each a mean difference with a 95% bootstrap interval, 10,000 resamples; wins; the
  band mix minus v36's on the same seeds), ``experiment041.band_style`` for both sets (points,
  clears, tetris share of lines and points per line by band), ``experiment040.report`` for
  both, and the bar below. Writes the JSON and prints 040's one-line summary, then the bar.

The bar (predeclared here; ``BAR_GAIN``, ``BAR_SHARE``): v29 passes only if both
(a) the paired mean score gain over v36's stored games on the same seeds is at least
+25,000, and (b) the 29-38 tetris share of lines (4 x mean tetrises / mean lines, 041's
band_style) is up at least +0.05 on v36's on the same seeds. Each part is printed with its
number and pass/fail; the verdict is read only on the complete probe A set (500 games), a
partial set is printed as partial.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

from . import experiment033 as e33, experiment035 as e35, experiment036 as e36
from . import experiment036eval as e36eval, experiment039 as e39
from . import experiment040 as e40, experiment041 as e41, native, runner

OUT = runner.PROJECT_ROOT / "experiments" / "047-20hz-mid-swap"
WIRING = OUT / "wiring_check.json"
TIMING = OUT / "timing.json"
RUNS = runner.PROJECT_ROOT / "runs" / "047"
RECORD_AGENT = "v36"
BASE, ARM = "base", "v29"
SETTINGS = (BASE, ARM)
V29 = "experiments/030-v29-search-taught/value_sweep8.bin"  # 030's V29
V29_SHA256 = "6d6883a4f2e6db8bc65f98e6fab4ab84b4fb389425bedf3010b35f94eb523239"
BASE_GAMES = e40.BASE_GAMES  # 038's checked copy of v36's probe A games
BASE_GAMES_SHA256 = "a23096817be65b4ec76e08848e484c815591aab001cf461578b6f5b4f039c93b"
NEVER = e36.NEVER
GATE_GAMES = 28
TIMING_SEEDS = 4
TIMING_COPIES = 7  # 4 seeds x 7 = 28 games, one a process at --jobs 28
# The bar: (a) paired mean gain >= +25,000 and (b) the 29-38 tetris share of lines up at
# least +0.05, both against v36's stored probe A games on the same seeds
BAR_GAIN = 25_000
BAR_SHARE = 0.05
SHARE_BAND = "29-38"
BANDS = e39.BANDS
ROLES = ("early", "mid", "late")
ROW_FIELDS = ("seed", "start_state", "initial_state_hash", "final_state_hash", "score",
              "lines", "level", "stopping_reason", "bands", "clears", "band_clears",
              "tap_check")

_load, _write = e39._load, e39._write

if e40.BASE_GAMES_SHA256 != BASE_GAMES_SHA256:  # 040's stored() checks this very file
    raise ImportError("experiment040's stored v36 games are not the file 047 pins")


def _abs(rel: Path | str) -> Path:
    return runner.PROJECT_ROOT / rel


# ---------------------------------------------------------------- settings

def _known(setting: str) -> str:
    if setting not in SETTINGS:
        raise ValueError(f"setting must be one of {SETTINGS}, not {setting!r}")
    return setting


def search_of(setting: str) -> dict[str, Any]:
    """v36's search (035's, as 036 played it) for both settings."""
    _known(setting)
    return dict(e36.search())


def network_paths(setting: str) -> dict[str, str]:
    """The three networks of ``setting`` (paths relative to the project): v36's, checked
    against 036's decision; ``v29`` with the mid one replaced by 030's V29, its sha256
    checked against ``V29_SHA256``."""
    agent = e36eval.v36()
    paths = {role: agent[role] for role in ROLES}
    if _known(setting) == ARM:
        if e36._sha(_abs(V29)) != V29_SHA256:
            raise ValueError(f"{V29} is not the pinned file (030's V29, sha256 "
                             f"{V29_SHA256})")
        paths["mid"] = V29
    return paths


def networks(setting: str) -> dict[str, dict[str, str]]:
    """Path and sha256 by role (the row's ``networks``)."""
    return {role: {"path": path, "sha256": e36._sha(_abs(path))}
            for role, path in network_paths(setting).items()}


def _game(seed: int, setting: str, *, frontier: native.FrontierValues | None = None,
          frontier_guard: tuple[float, float] | None = None) -> dict[str, Any]:
    """040's game (``experiment036._game``'s arguments) with ``setting``'s networks."""
    paths, search, (frozen, _) = network_paths(setting), search_of(setting), e33._frozen()
    options = {} if frontier is None else {"frontier": frontier}
    if frontier_guard is not None:
        options["frontier_guard"] = frontier_guard
    played, _ = native.late_hybrid_game(
        e36._bytes(paths["early"]), frozen["game"], seed, late=e36._bytes(paths["late"]),
        late_from_lines=e36.LATE_FROM, mid=e36._bytes(paths["mid"]),
        mid_from_lines=e36.MID_FROM, commit_level=search["commit_level"],
        adjust_k=search["adjust_k"], adjust_max_level=search["adjust_max_level"],
        deep2_level=search["deep2_level"], deep2_k=search["deep2_k"], switch_level=NEVER,
        line_cap=frozen["line_cap"], frame_cap=frozen["frame_cap"],
        limits=e36.e13._limits(frozen), params=native.params(frozen["params"]), explore=0.0,
        explore_from_lines=0, explore_to_lines=0, explore_seed=seed,
        deep3=tuple(search["deep3"]), **options)
    return played


def _job(job: tuple[str, int]) -> dict[str, Any]:
    """One checked game (``experiment033.checked_game``: the engine replay and the 20 Hz
    tap spacing) with its wall time and 039's tap check."""
    setting, seed = job
    tick = time.perf_counter()
    episode = e33.checked_game(e33._frozen()[0], seed, lambda: _game(seed, setting),
                               agent=setting)
    check = e39.tap_check(RECORD_AGENT, base64.b64decode(episode["inputs"]))
    return episode | {"wall_seconds": time.perf_counter() - tick, "tap_check": check}


def _row_job(job: tuple[str, int, str, dict[str, Any]]) -> dict[str, Any]:
    """One game as its row (``experiment039.game_record`` with ``ids``), inputs beside it."""
    setting, seed, state, ids = job
    if ids["agent"] != setting or ids["networks"] != networks(setting):
        raise ValueError(f"seed {seed}: the run ids are not {setting}'s")
    episode = _job((setting, seed))
    return {"row": e39.game_record(episode, state, ids), "inputs": episode["inputs"]}


# ---------------------------------------------------------------- v36's stored games

def probe_a() -> list[int]:
    return e36.probe_seeds("A")


def stored() -> dict[int, dict[str, Any]]:
    """v36's stored probe A episodes by seed (``experiment040.stored``: pinned sha256, v36's
    networks and search, 20 Hz / 300 ms, probe A in order)."""
    return e40.stored()


def stored_row(episode: dict[str, Any], start_state: str | None) -> dict[str, Any]:
    return e40.stored_row(episode, start_state)


# ---------------------------------------------------------------- runs and rows

def run_ids(setting: str, seeds_path: Path, seeds_list: str) -> dict[str, Any]:
    return {"agent": setting, "record_agent": RECORD_AGENT,
            "tap_hz": e39.HZ[RECORD_AGENT], "search": search_of(setting),
            "networks": networks(setting), "library": e35.library_record(),
            "versions": runner._record_versions(), "seeds_file": str(seeds_path),
            "seeds_file_sha256": e36._sha(seeds_path), "seeds_list": seeds_list}


def check_rows(rows: list[dict[str, Any]], episodes: dict[int, dict[str, Any]],
               where: str) -> None:
    """Rows that pair with the stored games: one run (agent, search, networks, seed list,
    seeds file, commit, library, engine), the agent ``v29`` with v29's networks and v36's
    search, each seed once, every seed and start state one of the stored games'."""
    if not rows:
        raise ValueError(f"{where}: no rows")
    keys = {k: (lambda r, k=k: r.get(k)) for k in
            ("agent", "record_agent", "tap_hz", "search", "networks", "seeds_list",
             "seeds_file_sha256")} | \
        {k: (lambda r, k=k: e41._identity(r)[k])
         for k in ("fallgorithm commit", "engine", "library")}
    for name, key in keys.items():
        if len({json.dumps(key(r), sort_keys=True) for r in rows}) != 1:
            raise ValueError(f"{where}: the rows mix {name}: one row file holds one run")
    first = rows[0]
    if first.get("record_agent") != RECORD_AGENT or first.get("tap_hz") != e39.HZ[RECORD_AGENT]:
        raise ValueError(f"{where}: not experiment047 rows (record_agent v36 at 20 Hz)")
    if first["agent"] != ARM:
        raise ValueError(f"{where}: the rows are {first['agent']!r}, not {ARM!r}")
    if first["networks"] != networks(ARM):
        raise ValueError(f"{where}: the rows' networks are not v29's (v36 with 030's V29)")
    if first["search"] != search_of(ARM):
        raise ValueError(f"{where}: the rows' search is not v36's")
    found = [r["seed"] for r in rows]
    if len(set(found)) != len(found):
        raise ValueError(f"{where}: a seed is in the rows twice")
    unpaired = [s for s in found if s not in episodes]
    if unpaired:
        raise ValueError(f"{where}: {len(unpaired)} rows have no stored v36 game to pair "
                         f"with (first {unpaired[:5]})")
    moved = [r["seed"] for r in rows
             if r["initial_state_hash"] != episodes[r["seed"]]["initial_state_hash"]]
    if moved:
        raise ValueError(f"{where}: {len(moved)} rows start from another state than the "
                         f"stored game of their seed (first {moved[:5]})")


# ---------------------------------------------------------------- the gate

def gate(games: int, jobs: int) -> dict[str, Any]:
    """Write WIRING: does ``base`` through ``_row_job`` replay the first ``games`` stored
    probe A v36 games, inputs and row fields?"""
    episodes = stored()
    seeds = probe_a()[:games]
    ids = run_ids(BASE, _abs(BASE_GAMES), "probe A")
    states = {s: e39.e20._identity(s) for s in seeds}
    tick = time.perf_counter()
    with Pool(jobs) as pool:
        played = pool.map(_row_job, [(BASE, s, states[s], ids) for s in seeds], chunksize=1)
    per_game = []
    for seed, got in zip(seeds, played):
        want, row = stored_row(episodes[seed], states[seed]), got["row"]
        per_game.append({"seed": seed,
                         "inputs_match": got["inputs"] == episodes[seed]["inputs"],
                         "fields_differing": [k for k in ROW_FIELDS if row[k] != want[k]],
                         "score": row["score"], "stored_score": want["score"],
                         "game_seconds": row["wall_seconds"]})
    matched = sum(p["inputs_match"] and not p["fields_differing"] for p in per_game)
    result = {"experiment": OUT.name, "setting": BASE, "search": ids["search"],
              "networks": ids["networks"], "stored": str(BASE_GAMES),
              "row_fields": list(ROW_FIELDS), "games": len(seeds), "matched_games": matched,
              "matched": matched == len(seeds) == GATE_GAMES, "jobs": jobs,
              "wall_seconds": round(time.perf_counter() - tick, 1), "per_game": per_game,
              "library": ids["library"], "versions": ids["versions"]}
    _write(WIRING, result)
    return result


def require_gate(library: dict[str, Any], engine: dict[str, Any]) -> None:
    """The gate matched 28/28 on this library (sha256, ABI) and engine."""
    found = _load(WIRING) if WIRING.exists() else {}
    if not found.get("matched") or found.get("matched_games") != GATE_GAMES:
        raise ValueError(f"{WIRING} is missing or did not match {GATE_GAMES}/{GATE_GAMES}: "
                         "run gate")
    key = lambda lib: {k: lib.get(k) for k in ("sha256", "abi_version")}  # noqa: E731
    if key(found["library"]) != key(library):
        raise ValueError(f"{WIRING} was matched on another native library: run gate")
    if found["versions"]["engine"] != engine:
        raise ValueError(f"{WIRING} was matched on another engine: run gate")


# ---------------------------------------------------------------- timing

def timing_seeds() -> list[int]:
    """The first 4 probe A seeds, 7 copies each (28 games)."""
    return [s for s in probe_a()[:TIMING_SEEDS] for _ in range(TIMING_COPIES)]


def timing(jobs: int) -> dict[str, Any]:
    """``v29`` on ``timing_seeds()``; rows to RUNS/timing-v29.jsonl, writes TIMING."""
    ids = run_ids(ARM, e36.SEEDS, "timing (probe A, first 4, 7 copies)")
    e39.require_clean(ids["versions"])
    seeds = timing_seeds()
    states = {s: e39.e20._identity(s) for s in set(seeds)}
    out = RUNS / f"timing-{ARM}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    tick = time.perf_counter()
    with Pool(jobs) as pool:
        got = pool.map(_row_job, [(ARM, s, states[s], ids) for s in seeds], chunksize=1)
    rows = [g["row"] for g in got]
    out.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows),
                   encoding="utf-8")
    seconds = [r["wall_seconds"] for r in rows]
    result = {"experiment": OUT.name, "setting": ARM, "search": ids["search"],
              "networks": ids["networks"], "seeds": seeds, "jobs": jobs, "rows": str(out),
              "games": len(rows), "seconds_a_game": seconds,
              "mean_seconds_a_game": float(np.mean(seconds)),
              "mean_score": float(np.mean([r["score"] for r in rows])),
              "mean_lines": float(np.mean([r["lines"] for r in rows])),
              "wall_seconds": round(time.perf_counter() - tick, 1),
              "library": ids["library"], "versions": ids["versions"]}
    _write(TIMING, result)
    return result


# ---------------------------------------------------------------- play

def default_out(setting: str) -> Path:
    return RUNS / f"{setting}.jsonl"


def play(setting: str, out: Path, jobs: int, limit: int | None = None) -> int:
    """Play each probe A seed once with ``v29`` (resuming from ``out``)."""
    if _known(setting) == BASE:
        raise ValueError("base is v36's stored probe A games: it is not played (gate "
                         "replays it)")
    seeds = probe_a()
    if limit is not None:
        seeds = seeds[:limit]
    ids = run_ids(setting, e36.SEEDS, "probe A")
    require_gate(ids["library"], ids["versions"]["engine"])
    e39.require_clean(ids["versions"])
    done = e39.read_records(out)
    e41.require_resumable(done, ids, out)
    have = {r["seed"] for r in done}
    todo = [(setting, s, e39.e20._identity(s), ids) for s in seeds if s not in have]
    print(f"play {setting}: {len(have)} games already in {out}, {len(todo)} to play",
          flush=True)
    scores = [r["score"] for r in done]
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and out.read_bytes()[-1:] not in (b"", b"\n"):
        with out.open("a", encoding="utf-8") as handle:  # end a cut-off last line
            handle.write("\n")
    tick, played = time.perf_counter(), 0
    with out.open("a", encoding="utf-8") as handle, Pool(jobs) as pool:
        for got in pool.imap_unordered(_row_job, todo, chunksize=1):
            handle.write(json.dumps(got["row"], separators=(",", ":")) + "\n")
            handle.flush()
            played += 1
            scores.append(got["row"]["score"])
            if played % e41.PROGRESS_EVERY == 0 or played == len(todo):
                rate = played / (time.perf_counter() - tick) * 60
                print(f"play {setting}: {len(scores)}/{len(have) + len(todo)} done, mean "
                      f"{sum(scores) / len(scores):,.0f}, {rate:.2f} games/min", flush=True)
    return played


# ---------------------------------------------------------------- the table

def bar(vs_base: dict[str, Any]) -> dict[str, Any]:
    """The bar on v29's pairing with v36: (a) paired mean gain >= BAR_GAIN, (b) the 29-38
    tetris share of lines up at least BAR_SHARE; both parts and the verdict."""
    gain = vs_base["score"]["mean"]
    share = vs_base["mix"][SHARE_BAND]["tetris_share_of_lines"]
    gain_ok = bool(gain >= BAR_GAIN)
    share_ok = bool(share is not None and share >= BAR_SHARE)
    return {"gain": gain, "ci95_low": vs_base["score"]["ci95_low"],
            "ci95_high": vs_base["score"]["ci95_high"], "gain_ok": gain_ok,
            "share_change": share, "share_ok": share_ok, "passed": gain_ok and share_ok}


def _mix(style: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {b: {k: style[b][k] for k in e41.MIX} for b in BANDS}


def table(rows: Path, out: Path) -> dict[str, Any]:
    """v29's rows paired by seed with v36's stored probe A games, both sets' band mix and
    report, and the bar (a verdict on the complete set only)."""
    episodes = stored()
    found = e39.read_records(rows)
    check_rows(found, episodes, str(rows))
    require_gate(found[0]["library"], found[0]["versions"]["engine"])
    seeds = probe_a()
    found = sorted(found, key=lambda r: seeds.index(r["seed"]))
    base_rows = {s: stored_row(e, None) for s, e in episodes.items()}
    same = [base_rows[r["seed"]] for r in found]
    vs_base = e41.paired(found, base_rows)
    complete = len(found) == len(seeds)
    mine_style, base_style = e41.band_style(found), e41.band_style(same)
    result = {
        "experiment": OUT.name, "rows": str(rows), "base": str(BASE_GAMES), "setting": ARM,
        "search": found[0]["search"], "networks": found[0]["networks"],
        "games": len(found), "complete": complete,
        "interval": ("v29 minus v36's stored game on the same seed; 95% bootstrap interval "
                     "of experiment009.bootstrap_mean_ci (experiment012.paired's seed, "
                     "10,000 resamples)"),
        "vs_base": vs_base,
        "band_style": {ARM: mine_style, "v36_same_seeds": base_style},
        "mix": {ARM: _mix(mine_style), "v36_same_seeds": _mix(base_style)},
        "report": e40.report(found), "base_report_same_seeds": e40.report(same),
        "bar": {"rule": (f"paired mean gain >= +{BAR_GAIN:,} and the {SHARE_BAND} tetris "
                         f"share of lines up at least +{BAR_SHARE:.2f}, against v36's stored "
                         "probe A games on the same seeds; complete set only"),
                **bar(vs_base)}}
    out.parent.mkdir(parents=True, exist_ok=True)
    _write(out, result)
    return result


# ---------------------------------------------------------------- main

def _ok(passed: bool) -> str:
    return "pass" if passed else "fail"


def _table_lines(found: dict[str, Any]) -> list[str]:
    pair, mine, b = found["vs_base"], found["report"], found["bar"]
    share = "-" if b["share_change"] is None else f"{b['share_change']:+.3f}"
    lines = [f"{ARM}: {pair['games']} games, vs v36 {e41._gain(pair['score'])}; "
             f"deaths {mine['deaths']}; P(320) {mine['p320']:.3f}, P(39) "
             f"{mine['p39']:.3f}; {mine['seconds_a_game']:.0f} s a game"
             + ("" if found["complete"] else " (partial: no verdict)"),
             f"bar (a) gain {b['gain']:+,.0f} >= +{BAR_GAIN:,}: {_ok(b['gain_ok'])}",
             f"bar (b) {SHARE_BAND} tetris share {share} >= +{BAR_SHARE:.2f}: "
             f"{_ok(b['share_ok'])}"]
    if found["complete"]:
        lines.append(f"bar {ARM}: {'PASS' if b['passed'] else 'FAIL'}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m block_stack_ai.experiment047")
    commands = parser.add_subparsers(dest="command", required=True)
    gater = commands.add_parser("gate", help="base replays v36's stored probe A games")
    gater.add_argument("--games", type=int, default=GATE_GAMES)
    gater.add_argument("--jobs", type=int, default=GATE_GAMES)
    timer = commands.add_parser("time", help="v29 on 4 probe A seeds x 7 copies")
    timer.add_argument("--jobs", type=int, default=TIMING_SEEDS * TIMING_COPIES)
    player = commands.add_parser("play", help="v29 on probe A")
    player.add_argument("--setting", choices=[ARM], required=True)
    player.add_argument("--jobs", type=int, required=True)
    player.add_argument("--out", type=Path, help="default: runs/047/v29.jsonl")
    player.add_argument("--limit", type=int)
    tabler = commands.add_parser("table", help="v29 paired with v36's stored probe A games")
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
            print(f"{ARM}: {found['mean_seconds_a_game']:.0f} s a game ({found['games']} "
                  f"games), mean {found['mean_score']:,.0f}, {found['mean_lines']:.0f} lines")
        elif args.command == "play":
            play(args.setting, args.out or default_out(args.setting), args.jobs, args.limit)
        else:
            print("\n".join(_table_lines(table(args.rows, args.out))))
    except (native.NativeError, OSError, KeyError, ValueError, json.JSONDecodeError) as error:
        print(f"{args.command} failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
