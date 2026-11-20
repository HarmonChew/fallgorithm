"""Experiment 040 (PLAN.md section 6, step 3): wider and selective search at 230-319, 20 Hz.

    python -m block_stack_ai.experiment040 arms
    python -m block_stack_ai.experiment040 check [--games N] [--jobs N]
    python -m block_stack_ai.experiment040 time [--jobs N]
    python -m block_stack_ai.experiment040 play --setting {d3w,d3e} --jobs N [--out FILE] [--limit n]
    python -m block_stack_ai.experiment040 table --rows FILE... --out FILE

Every setting is the 20 Hz / 300 ms record agent ``v36`` (036: stage 2's network below 230
lines, stage 3's at 230-319, 031b's V39' from 320; 035's search: deep commit and second
unknown piece from level 18, k 4, adjust on the best 8 x 8 to level 28, third unknown piece
[29, 1000, 2 roots, k 2, k2 2]) with one change (``ARMS``), networks frozen:

* ``d3w``: the third unknown piece wider: 4 roots, k 4, k2 2, from level 29
  (``deep3`` [29, 1000, 4, 4, 2]). Existing native option (NetSearcher::set_deep3).
* ``d3e``: the third unknown piece from level 18 instead of 29, narrow as 035's
  (``deep3`` [18, 1000, 2, 2, 2]). Existing native option.
* ``d4x``: a fourth unknown piece, only at danger decisions at 230-329. Needs native code
  that does not exist: resolving it raises ``NativeCodeRequired``.
* ``safe``: at danger decisions a placement after which some next piece has no reachable
  place loses that piece's share of the value. Needs native code: ``NativeCodeRequired``.

``base`` is ``v36`` itself; it is never played for the bar: each arm is paired by seed with
``v36``'s stored probe A games (``BASE_GAMES``, 038's checked copy of 036's
``stage3-sweep1-A``; sha256 pinned). The timing rule (PLAN; predeclared.md) decides what
``d3w`` and ``d3e`` play: ``time`` plays each playable arm on the first 4 probe A seeds and
writes ``timing.json``; an arm over ``SLOW_SECONDS`` (350 s a game) is cut (``d3w`` to
levels 34-38, ``D3W_CUT``, timed in turn) or dropped (``d3e``). ``play`` resolves ``d3w`` and
``d3e`` through ``timing.json`` and refuses without it.

* ``arms``: print the registry (setting, change, native options or why it cannot play).
* ``check``: the gate: the first ``--games`` (28) stored probe A ``v36`` games re-played by
  ``base`` through this module's game and row (``_row_job``); the inputs and every row field
  a replay fixes (``ROW_FIELDS``) must equal the stored game's row. Writes
  ``wiring_check.json``; ``play`` and ``table`` refuse rows of a library or engine it did not
  match 28/28 on.
* ``time``: the 4-seed timing above (rows to ``runs/040/timing-<label>.jsonl``). Clean tree.
* ``play``: a playable arm on probe A (``--seeds`` another file), one row a game:
  ``experiment039.game_record`` (clears and band clears, the 20 Hz tap check, versions,
  library, seeds file and its sha256) with ``agent`` the setting, ``record_agent`` v36,
  ``search`` and ``networks``. Clean tree; resumes, refusing a file of another run.
* ``table``: each arm's rows paired by seed with ``v36``'s stored probe A games
  (``experiment041.paired``: score, lines and points by band with 95% bootstrap intervals,
  10,000 resamples), the bar (``experiment041.bar``: +15,000 and the lower end above 0) on a
  complete set only, and the report PLAN step 3 names (``report``): deaths before 230 / at
  230-319 / at 320-329, P(320), P(39), Tetrises, singles and Tetris share by band, points by
  band, seconds a game.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import json
import sys
import time
from dataclasses import dataclass
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

from . import experiment033 as e33, experiment036 as e36, experiment036eval as e36eval
from . import experiment035 as e35, experiment039 as e39, experiment041 as e41
from . import native, runner

OUT = runner.PROJECT_ROOT / "experiments" / "040-wide-search"
WIRING = OUT / "wiring_check.json"
TIMING = OUT / "timing.json"
RUNS = runner.PROJECT_ROOT / "runs" / "040"
RECORD_AGENT = "v36"
BASE = "base"
BASE_GAMES = Path("experiments") / "038-level39-20hz" / "games" / "v36-A.json.gz"
BASE_GAMES_SHA256 = "a23096817be65b4ec76e08848e484c815591aab001cf461578b6f5b4f039c93b"
NEVER = e36.NEVER  # 1000: to the end of the game
D3W_FULL = [29, NEVER, 4, 4, 2]
D3W_CUT = [34, 38, 4, 4, 2]  # PLAN: d3w over 350 s a game is cut to levels 34-38
D3E = [18, NEVER, 2, 2, 2]
SLOW_SECONDS = 350.0
TIMING_GAMES = 4
GATE_GAMES = 28
BAR_GAIN = e41.BAR_GAIN  # +15,000
BANDS = e39.BANDS
DEATH_BANDS = {"before 230": (0, 230), "230-319": (230, 320), "320-329": (320, 330),
               "330+": (330, 10**9)}
ROW_FIELDS = ("seed", "start_state", "initial_state_hash", "final_state_hash", "score",
              "lines", "level", "stopping_reason", "bands", "clears", "band_clears",
              "tap_check")

_load, _write = e41._load, e41._write


class NativeCodeRequired(ValueError):
    """An arm that needs a native search change this build does not have."""


@dataclass(frozen=True)
class Arm:
    change: str
    deep3: list[int] | None = None  # the planned deep3 (before the timing rule)
    native: str | None = None  # why it cannot play: the native code it needs


ARMS: dict[str, Arm] = {
    "d3w": Arm("third unknown piece wider: 4 roots, k 4, k2 2, from level 29", D3W_FULL),
    "d3e": Arm("third unknown piece from level 18 instead of 29, narrow (2 roots, k 2, k2 2)",
               D3E),
    "d4x": Arm("a fourth unknown piece, only at danger decisions at 230-329",
               native="NetSearcher has no fourth unknown piece (only backup3) and no danger "
                      "test (max height >= 9 or I drought >= 8) to gate a search change on"),
    "safe": Arm("no extra depth: at danger decisions a placement after which some next piece "
                "has no reachable place loses that piece's share of the value",
                native="NetSearcher has no per-piece reachability penalty and no danger "
                       "test to gate it on"),
}
SETTINGS = (BASE, *ARMS)
PLAYABLE = tuple(s for s in SETTINGS if s == BASE or ARMS[s].native is None)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _abs(rel: Path | str) -> Path:
    return runner.PROJECT_ROOT / rel


# ---------------------------------------------------------------- settings

def _known(setting: str) -> str:
    if setting not in SETTINGS:
        raise ValueError(f"setting must be one of {SETTINGS}, not {setting!r}")
    if setting != BASE and ARMS[setting].native:
        raise NativeCodeRequired(
            f"{setting} ({ARMS[setting].change}) needs native code that is not written: "
            f"{ARMS[setting].native}. It is declared here so the experiment lists it; it "
            "cannot play until the native change is built, reviewed and wiring-checked "
            "(notes.md)")
    return setting


def timed_deep3(setting: str) -> list[int]:
    """``d3w``'s or ``d3e``'s deep3 as ``time`` decided it (``timing.json``)."""
    if not TIMING.exists():
        raise ValueError(f"{TIMING} is missing: run time first (PLAN: time each arm first)")
    decision = _load(TIMING)["decision"].get(setting)
    if decision is None:
        raise ValueError(f"{TIMING} has no decision for {setting}")
    if decision["dropped"]:
        raise ValueError(f"{setting} was dropped by the timing rule: {decision['reason']}")
    allowed = {"d3w": (D3W_FULL, D3W_CUT), "d3e": (D3E,)}[setting]
    if decision["deep3"] not in allowed:
        raise ValueError(f"{TIMING} names another {setting} setting: {decision['deep3']}")
    return decision["deep3"]


def search_of(setting: str, timed: bool = True) -> dict[str, Any]:
    """The native search arguments of ``setting``: v36's search (035's, as 036 played it)
    with the arm's deep3. ``timed`` False is the planned setting, before the timing rule."""
    base = e36.search()
    if _known(setting) == BASE:
        return dict(base)
    deep3 = timed_deep3(setting) if timed else list(ARMS[setting].deep3)
    return dict(base) | {"deep3": deep3}


def networks() -> dict[str, dict[str, str]]:
    """v36's three networks (every setting's), their shas checked against 036's decision."""
    agent = e36eval.v36()
    return {role: {"path": agent[role], "sha256": sha}
            for role, sha in zip(("early", "mid", "late"), agent["shas"])}


def _game(seed: int, search: dict[str, Any]) -> dict[str, Any]:
    """v36's game (``experiment036._game``'s arguments, v36's networks) with ``search``."""
    agent, (frozen, _) = e36eval.v36(), e33._frozen()
    played, _ = native.late_hybrid_game(
        e36._bytes(agent["early"]), frozen["game"], seed, late=e36._bytes(agent["late"]),
        late_from_lines=e36.LATE_FROM, mid=e36._bytes(agent["mid"]),
        mid_from_lines=e36.MID_FROM, commit_level=search["commit_level"],
        adjust_k=search["adjust_k"], adjust_max_level=search["adjust_max_level"],
        deep2_level=search["deep2_level"], deep2_k=search["deep2_k"], switch_level=NEVER,
        line_cap=frozen["line_cap"], frame_cap=frozen["frame_cap"],
        limits=e36.e13._limits(frozen), params=native.params(frozen["params"]), explore=0.0,
        explore_from_lines=0, explore_to_lines=0, explore_seed=seed,
        deep3=tuple(search["deep3"]))
    return played


def _job(job: tuple[str, int, dict[str, Any]]) -> dict[str, Any]:
    """One checked game (``experiment033.checked_game``: the engine replay and the 20 Hz
    tap spacing) with its wall time and 039's tap check."""
    label, seed, search = job
    tick = time.perf_counter()
    episode = e33.checked_game(e33._frozen()[0], seed, lambda: _game(seed, search),
                               agent=label)
    check = e39.tap_check(RECORD_AGENT, base64.b64decode(episode["inputs"]))
    return episode | {"wall_seconds": time.perf_counter() - tick, "tap_check": check}


def _row_job(job: tuple[str, int, str, dict[str, Any]]) -> dict[str, Any]:
    """One game as its row (``experiment039.game_record`` with ``ids``), inputs beside it."""
    label, seed, state, ids = job
    episode = _job((label, seed, ids["search"]))
    return {"row": e39.game_record(episode, state, ids), "inputs": episode["inputs"]}


# ---------------------------------------------------------------- v36's stored games

def probe_a() -> list[int]:
    return e36.probe_seeds("A")


def stored() -> dict[int, dict[str, Any]]:
    """v36's stored probe A episodes by seed, after checking the file: its pinned sha256,
    v36's networks and search, the 20 Hz format, probe A in order."""
    path = _abs(BASE_GAMES)
    if _sha(path) != BASE_GAMES_SHA256:
        raise ValueError(f"{BASE_GAMES} is not the pinned file")
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        record = json.load(handle)
    agent = e36eval.v36()
    if record["agent"] != {"early": agent["early"], "mid": agent["mid"]} \
            or record["search"] != e36.search():
        raise ValueError(f"{BASE_GAMES} was not played by v36")
    if record["format"] != {"tap_hz": e39.HZ[RECORD_AGENT], "reaction_ms": 300}:
        raise ValueError(f"{BASE_GAMES} is not in the 20 Hz / 300 ms format")
    seeds = [e["seed"] for e in record["episodes"]]
    if seeds != record["seeds"] or seeds != probe_a():
        raise ValueError(f"{BASE_GAMES} does not cover probe A in order")
    return {e["seed"]: e for e in record["episodes"]}


def stored_row(episode: dict[str, Any], start_state: str | None) -> dict[str, Any]:
    """A stored v36 game as a row: ``experiment039.game_record`` on its own statistics and
    the 20 Hz tap check of its own inputs (``ROW_FIELDS`` and ``wall_seconds`` 0).
    ``start_state`` is the engine's (``experiment020._identity``) where the engine is needed
    for it (the gate); the table pairs on seed and initial state hash and passes None."""
    check = e39.tap_check(RECORD_AGENT, base64.b64decode(episode["inputs"]))
    return e39.game_record(episode | {"tap_check": check, "wall_seconds": 0.0},
                           start_state, {})


# ---------------------------------------------------------------- runs and rows

def run_ids(setting: str, search: dict[str, Any], seeds_path: Path,
            seeds_list: str) -> dict[str, Any]:
    return {"agent": setting, "record_agent": RECORD_AGENT,
            "tap_hz": e39.HZ[RECORD_AGENT], "search": search, "networks": networks(),
            "library": e35.library_record(), "versions": runner._record_versions(),
            "seeds_file": str(seeds_path), "seeds_file_sha256": _sha(seeds_path),
            "seeds_list": seeds_list}


def check_rows(rows: list[dict[str, Any]], episodes: dict[int, dict[str, Any]],
               where: str) -> None:
    """Rows that pair with the stored games: one run (agent, search, networks, seed list,
    seeds file, commit, library, engine), each seed once, every seed and start state one of
    the stored games', the agent a playable arm of v36."""
    if not rows:
        return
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
        raise ValueError(f"{where}: not experiment040 rows (record_agent v36 at 20 Hz)")
    _known(first["agent"])
    if first["networks"] != networks():
        raise ValueError(f"{where}: the rows' networks are not v36's")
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
    ids = run_ids(BASE, search_of(BASE), _abs(BASE_GAMES), "probe A")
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
                         "run check")
    key = lambda lib: {k: lib.get(k) for k in ("sha256", "abi_version")}  # noqa: E731
    if key(found["library"]) != key(library):
        raise ValueError(f"{WIRING} was matched on another native library: run check")
    if found["versions"]["engine"] != engine:
        raise ValueError(f"{WIRING} was matched on another engine: run check")


# ---------------------------------------------------------------- timing

def _time_one(label: str, search: dict[str, Any], seeds: list[int], states: dict[int, str],
              jobs: int) -> dict[str, Any]:
    ids = run_ids(label, search, e36.SEEDS, "timing (probe A, first 4)")
    out = RUNS / f"timing-{label}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    tick = time.perf_counter()
    with Pool(jobs) as pool:
        got = pool.map(_row_job, [(label, s, states[s], ids) for s in seeds], chunksize=1)
    rows = [g["row"] for g in got]
    out.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows),
                   encoding="utf-8")
    seconds = [r["wall_seconds"] for r in rows]
    return {"search": search, "rows": str(out), "games": len(rows),
            "seconds_a_game": seconds, "mean_seconds_a_game": float(np.mean(seconds)),
            "mean_score": float(np.mean([r["score"] for r in rows])),
            "wall_seconds": round(time.perf_counter() - tick, 1)}


def timing_decision(timed: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """PLAN's rule on the 4-seed means: d3w over 350 s is cut to 34-38 (dropped if the cut
    is over 350 s too); d3e over 350 s is dropped."""
    slow = lambda label: timed[label]["mean_seconds_a_game"] > SLOW_SECONDS  # noqa: E731
    decision: dict[str, dict[str, Any]] = {}
    if not slow("d3w"):
        decision["d3w"] = {"deep3": D3W_FULL, "dropped": False, "reason": "full: under 350 s"}
    elif "d3w_cut" in timed and not slow("d3w_cut"):
        decision["d3w"] = {"deep3": D3W_CUT, "dropped": False,
                           "reason": "full over 350 s: cut to levels 34-38"}
    else:
        decision["d3w"] = {"deep3": None, "dropped": True,
                           "reason": "full and cut (34-38) both over 350 s"}
    decision["d3e"] = ({"deep3": None, "dropped": True, "reason": "over 350 s"} if slow("d3e")
                       else {"deep3": D3E, "dropped": False, "reason": "under 350 s"})
    return decision


def timing(jobs: int) -> dict[str, Any]:
    """``base``, ``d3w`` (and ``d3w`` cut if the full one is slow) and ``d3e`` on the first 4
    probe A seeds, one process a game by default; writes TIMING with the rule's decision."""
    versions = runner._record_versions()
    e39.require_clean(versions)
    seeds = probe_a()[:TIMING_GAMES]
    states = {s: e39.e20._identity(s) for s in seeds}
    timed = {label: _time_one(label, search_of(label, timed=False), seeds, states, jobs)
             for label in PLAYABLE}
    if timed["d3w"]["mean_seconds_a_game"] > SLOW_SECONDS:
        timed["d3w_cut"] = _time_one("d3w_cut", search_of(BASE) | {"deep3": D3W_CUT},
                                     seeds, states, jobs)
    result = {"experiment": OUT.name, "seeds": seeds, "jobs": jobs,
              "rule": f"over {SLOW_SECONDS:.0f} s a game (4-seed mean): d3w cut to levels "
                      "34-38 (dropped if still over), d3e dropped; d4x and safe need native "
                      "code and are not timed here",
              "timed": timed, "decision": timing_decision(timed),
              "library": e35.library_record(), "versions": versions}
    _write(TIMING, result)
    return result


# ---------------------------------------------------------------- play

def default_out(setting: str) -> Path:
    return RUNS / f"{setting}.jsonl"


def play(setting: str, out: Path, jobs: int, seeds_file: Path | None = None,
         limit: int | None = None) -> int:
    """Play each probe A seed once with a playable arm (resuming from ``out``)."""
    if _known(setting) == BASE:
        raise ValueError("base is v36's stored probe A games: it is not played (check "
                         "replays it)")
    search = search_of(setting)
    if seeds_file is None:
        seeds, seeds_path, seeds_list = probe_a(), e36.SEEDS, "probe A"
    else:
        seeds, seeds_path, seeds_list = e39.read_seeds(seeds_file), seeds_file, "file"
    if limit is not None:
        seeds = seeds[:limit]
    ids = run_ids(setting, search, seeds_path, seeds_list)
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

def report(records: list[dict[str, Any]]) -> dict[str, Any]:
    """PLAN step 3's report list for one set of rows."""
    n = len(records)
    deaths = {name: sum(r["stopping_reason"] == "game_over" and lo <= r["lines"] < hi
                        for r in records) for name, (lo, hi) in DEATH_BANDS.items()}
    style = e41.band_style(records)
    return {"games": n, "deaths": deaths,
            "other_endings": n - sum(deaths.values()),
            "p320": sum(r["lines"] >= 320 for r in records) / n,
            "p39": sum(r["level"] >= 39 for r in records) / n,
            "tetrises": sum(r["clears"]["tetris"] for r in records) / n,
            "singles": sum(r["clears"]["single"] for r in records) / n,
            "by_band": {b: {"points": style[b]["points"],
                            "tetrises": style[b]["clears"]["tetris"],
                            "singles": style[b]["clears"]["single"],
                            "tetris_share_of_lines": style[b]["tetris_share_of_lines"]}
                        for b in BANDS},
            "seconds_a_game": float(np.mean([r["wall_seconds"] for r in records]))}


def table(rows: list[Path], out: Path) -> dict[str, Any]:
    """Each arm's rows paired with v36's stored probe A games, the report, and the bar on
    complete sets."""
    episodes = stored()
    by_setting: dict[str, list[dict[str, Any]]] = {}
    for path in rows:
        found = e39.read_records(path)
        check_rows(found, episodes, str(path))
        if found:
            if found[0]["agent"] in by_setting:
                raise ValueError(f"{found[0]['agent']} has two row files")
            by_setting[found[0]["agent"]] = found
    base_rows = {s: stored_row(e, None) for s, e in episodes.items()}
    for found in by_setting.values():
        require_gate(found[0]["library"], found[0]["versions"]["engine"])
    seeds = probe_a()
    result: dict[str, Any] = {
        "experiment": OUT.name, "rows": [str(p) for p in rows], "base": str(BASE_GAMES),
        "bar": {"rule": (f"predeclared.md: against v36's stored probe A games, paired mean "
                         f"gain >= +{BAR_GAIN:,} and the 95% interval's lower end above 0; "
                         "complete sets only"), "arms": {}},
        "base_report": report(list(base_rows.values())), "settings": {}}
    for setting, found in by_setting.items():
        found = sorted(found, key=lambda r: seeds.index(r["seed"]))
        part = {"search": found[0]["search"], "complete": len(found) == len(seeds),
                "report": report(found),
                "base_report_same_seeds": report([base_rows[r["seed"]] for r in found]),
                "vs_base": e41.paired(found, base_rows)}
        if part["complete"]:
            result["bar"]["arms"][setting] = e41.bar(part["vs_base"])
        result["settings"][setting] = part
    passed = [s for s, b in result["bar"]["arms"].items() if b["passed"]]
    result["next"] = ("two or more arms gain: the combined setting plays probe B once"
                      if len(passed) >= 2 else
                      f"{passed[0]} gains: it is the setting for the record attempt"
                      if passed else "no complete arm gains (yet)")
    out.parent.mkdir(parents=True, exist_ok=True)
    _write(out, result)
    return result


# ---------------------------------------------------------------- main

def _arms_lines() -> list[str]:
    lines = []
    for setting, arm in ARMS.items():
        state = (f"playable, deep3 {arm.deep3} (native option set_deep3)" if arm.native is None
                 else f"NOT playable: needs native code ({arm.native})")
        lines.append(f"{setting}: {arm.change}; {state}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m block_stack_ai.experiment040")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("arms", help="the arms, and which can play")
    checker = commands.add_parser("check", help="the gate: base replays v36's stored games")
    checker.add_argument("--games", type=int, default=GATE_GAMES)
    checker.add_argument("--jobs", type=int, default=GATE_GAMES)
    timer = commands.add_parser("time", help="each playable arm on 4 probe A seeds")
    timer.add_argument("--jobs", type=int, default=TIMING_GAMES)
    player = commands.add_parser("play", help="a playable arm on probe A")
    player.add_argument("--setting", choices=[s for s in SETTINGS if s != BASE],
                        required=True)
    player.add_argument("--seeds", type=Path, help="default: probe A (036's)")
    player.add_argument("--jobs", type=int, required=True)
    player.add_argument("--out", type=Path, help="default: runs/040/SETTING.jsonl")
    player.add_argument("--limit", type=int)
    tabler = commands.add_parser("table", help="arms paired with v36's stored probe A games")
    tabler.add_argument("--rows", type=Path, nargs="+", required=True)
    tabler.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "arms":
            print("\n".join(_arms_lines()))
        elif args.command == "check":
            found = gate(args.games, min(args.jobs, args.games))
            print(f"check: {found['matched_games']}/{found['games']} matched")
            return 0 if found["matched"] else 1
        elif args.command == "time":
            found = timing(args.jobs)
            for label, part in found["timed"].items():
                print(f"{label}: {part['mean_seconds_a_game']:.0f} s a game "
                      f"({part['games']} games), mean {part['mean_score']:,.0f}")
            for setting, d in found["decision"].items():
                print(f"{setting}: {'dropped' if d['dropped'] else d['deep3']} ({d['reason']})")
        elif args.command == "play":
            play(args.setting, args.out or default_out(args.setting), args.jobs, args.seeds,
                 args.limit)
        else:
            found = table(args.rows, args.out)
            for setting, part in found["settings"].items():
                pair, mine = part["vs_base"], part["report"]
                print(f"{setting}: {pair['games']} games, vs v36 {e41._gain(pair['score'])}; "
                      f"deaths {mine['deaths']}; P(320) {mine['p320']:.3f}, P(39) "
                      f"{mine['p39']:.3f}; {mine['seconds_a_game']:.0f} s a game"
                      + ("" if part["complete"] else " (partial: no verdict)"))
            for setting, b in found["bar"]["arms"].items():
                print(f"bar {setting}: {'PASS' if b['passed'] else 'FAIL'}")
            print(found["next"])
    except (native.NativeError, OSError, KeyError, ValueError, json.JSONDecodeError) as error:
        print(f"{args.command} failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
