"""Experiment 045 free look: 040's `safe` arm on v36's probe A games (no games played).

Replays ``v36``'s stored probe A inputs (500 games, seeds 14,200-14,699,
``experiments/038-level39-20hz/games/v36-A.json.gz``) and measures, at the danger decisions
of PLAN step 3 (max height >= 9 or I-drought >= 8) in 230-329 lines, what the `safe` rule
would have changed and what it would have cost. Definitions and the bar are fixed in
``predeclared.md`` before the run; this module implements them and nothing else.

The search's own top 8 and its values come from 040's free look (``_reach``, ``_has_place``,
``_after``, ``_ranking``, ``_config``); the replay and the rule's checks are here.

    PYTHONPATH=src BLOCK_STACK_ROOT=../block-stack .venv/bin/python \
        experiments/045-safe-free-look/free_look.py [--jobs N] [--limit N]
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import importlib.util
import json
import statistics as st
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

from block_stack_ai import experiment035 as e35, native, wellplan
from block_stack_ai.engine import create_game
from block_stack_ai.heuristic import board_grid
from block_stack_ai.pathaware import _VISIBLE_MASK as VISIBLE, grid_columns
from block_stack_ai.pieces import PIECES

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
GAMES = "experiments/038-level39-20hz/games/v36-A.json.gz"
LATE = "experiments/031-v39-retuned-cap/value_sweep5.bin"
OUT = HERE / "free_look.json"

BAND = (230, 330)          # where the rule acts (PLAN step 3: the d4x / safe band)
KEEP_FROM = BAND[0] - 30   # spawns kept from here on (the band plus a margin below it)
DANGER_HEIGHT, DANGER_DROUGHT = 9, 8
TOP = 8
EARLY_PIECES = 3           # a death counts only from a firing this many pieces before it
LOOKBACK = 160            # pieces kept before a death: the band is ~100 lines
TAP_INTERVAL = 3           # 20 Hz
DEATH_BANDS = {"230-319": (230, 320), "320-329": (320, 330)}
ASSET_320 = 420_000        # points one saved death is worth (the consult's figure)
BAR = 15_000               # net points a game needed to build `safe`


def _m040():
    path = ROOT / "experiments/040-wide-search-230-319/free_look.py"
    spec = importlib.util.spec_from_file_location("free_look_040", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FL = _m040()


def replay(seed: int, inputs: bytes, cfg: dict[str, Any]) -> dict[str, Any]:
    """Every spawn from KEEP_FROM lines on: the agent's board (visible field, hidden rows
    erased), the engine's full board, the piece, lines, drought and max height."""
    spawns, count = [], -1
    with create_game(**cfg["game"], seed=seed) as game:
        state = game.state
        for mask in inputs:
            if state.phase == "active" and state.piece_count != count:
                count = state.piece_count
                if state.lines >= KEEP_FROM:
                    cols = grid_columns(wellplan.visible_grid(state.board))
                    spawns.append({"lines": state.lines, "piece": state.current_piece,
                                   "drought": state.stats.current_i_drought,
                                   "height": max(e35._heights(cols)), "columns": cols,
                                   "full": grid_columns(board_grid(state.board,
                                                                   state.hidden_rows))})
            state, _ = game.step(mask)
        final = {"lines": state.lines, "score": state.score, "phase": state.phase,
                 "pieces": state.piece_count}
    return {"spawns": spawns, "final": final}


def failing(columns: tuple[int, ...], lines: int, cfg: dict[str, Any]) -> list[str]:
    """The piece types with no placement reachable from their spawn on this board: what the
    `safe` rule measures after a placement."""
    return [piece for piece in PIECES if not FL._reach(columns, piece, lines, cfg)]


def alive_two(columns: tuple[int, ...], lines: int, cfg: dict[str, Any]) -> bool:
    """040's two-ply check: every piece type has a place, and one after which every piece
    type again has a place."""
    return FL._has_place(columns, lines, cfg, 2)


def _visible(cols) -> tuple[int, ...]:
    return tuple(c & VISIBLE for c in cols)


def decisions(cfg: dict[str, Any], agent: dict[str, Any], spawns: list[dict], death: int | None
              ) -> dict[str, Any]:
    """Every danger decision in the band of one game: what the played placement leaves dead
    and what the best safe top-8 alternative would have cost."""
    out = {"in_band": 0, "danger": 0, "ranked": 0, "played_unmatched": 0, "no_safe_alt": 0,
           "played_leaves_dead": 0, "firings": []}
    for j, d in enumerate(spawns):
        if not (BAND[0] <= d["lines"] < BAND[1]):
            continue
        out["in_band"] += 1
        if not (d["height"] >= DANGER_HEIGHT or d["drought"] >= DANGER_DROUGHT):
            continue
        out["danger"] += 1
        options = FL._ranking(cfg, agent, d)
        if not options:
            continue
        out["ranked"] += 1
        played = 0
        if j + 1 < len(spawns):
            seen = _visible(spawns[j + 1]["columns"])
            found = next((i for i, o in enumerate(options) if _visible(o["columns"]) == seen),
                         None)
            if found is None:
                out["played_unmatched"] += 1
            else:
                played = found
        here = options[played]
        dead = failing(here["columns"], here["lines"], cfg)
        if not dead:
            continue
        out["played_leaves_dead"] += 1
        safe = [o for i, o in enumerate(options[:TOP]) if i != played
                and not failing(o["columns"], o["lines"], cfg)]
        if not safe:
            out["no_safe_alt"] += 1
            continue
        best = max(safe, key=lambda o: o["total"])
        two = max((o for o in safe if alive_two(o["columns"], o["lines"], cfg)),
                  key=lambda o: o["total"], default=None)
        out["firings"].append({
            "pieces_before": None if death is None else death - j,
            "lines": d["lines"], "height": d["height"], "drought": d["drought"],
            "dead": dead, "played_rank": played, "reachable": len(options),
            "raw_gap": here["total"] - best["total"],
            "give_up": max(0.0, here["total"] - best["total"]),
            "give_up_two": None if two is None else max(0.0, here["total"] - two["total"])})
    return out


def job(task: tuple[int, str, dict[str, Any]]) -> dict[str, Any]:
    seed, b64, meta = task
    cfg = FL._config()
    t0 = time.perf_counter()
    r = replay(seed, base64.b64decode(b64), cfg)
    t1 = time.perf_counter()
    spawns = r["spawns"]
    keeping = any(0 <= i < len(spawns) and BAND[0] <= s["lines"] < BAND[1]
                  for i, s in enumerate(spawns))
    dying = meta["dies"] and bool(spawns) and spawns[-1]["lines"] < BAND[1]
    death = None
    if dying:
        spawns = spawns[-LOOKBACK:]
        death = len(spawns) - 1  # the death piece: the last one spawned
    out = {"seed": seed, "lines": r["final"]["lines"], "score": r["final"]["score"],
           "stored_lines": meta["stored_lines"],
           "phase": r["final"]["phase"], "pieces": r["final"]["pieces"],
           "dies": dying, "replay_seconds": round(t1 - t0, 2)}
    if not spawns:
        out["decisions"] = None
        return out
    d = decisions(cfg, meta["agent"], spawns, death)
    out["decisions"] = d
    out["seconds"] = round(time.perf_counter() - t0, 2)
    return out


def _summary(xs: list[float]) -> dict[str, Any]:
    if not xs:
        return {"n": 0}
    q = np.percentile(xs, [10, 25, 50, 75, 90])
    return {"n": len(xs), "mean": round(st.mean(xs), 2), "median": round(float(q[2]), 2),
            "p10": round(float(q[0]), 2), "p90": round(float(q[4]), 2),
            "max": round(max(xs), 2), "sum": round(sum(xs), 2)}


def _early(r: dict, key: str | None) -> bool:
    for f in r["decisions"]["firings"]:
        if f["pieces_before"] is None or f["pieces_before"] < EARLY_PIECES:
            continue
        if key is None or f[key] is not None:
            return True
    return False


def _value(dying: list[dict], fired: list[dict], n: int, key: str, deaths: int) -> dict:
    give = [f[key] for f in fired if f[key] is not None]
    saved = deaths / n * ASSET_320
    cost = len(give) / n * (st.mean(give) if give else 0.0)
    return {"deaths_3_early": deaths, "given_up": _summary(give), "saved": round(saved, 1),
            "cost": round(cost, 1), "net": round(saved - cost, 1),
            "zero_cost_firings": sum(1 for g in give if g == 0)}


def summarize(record: dict[str, Any], results: list[dict[str, Any]]) -> dict[str, Any]:
    games = [r for r in results if r.get("decisions")]
    n = len(results)
    dec = sum(r["decisions"]["in_band"] for r in games)
    danger = sum(r["decisions"]["danger"] for r in games)
    fired = [f for r in games for f in r["decisions"]["firings"]]
    dying = [r for r in games if r["dies"]]
    one = _value(dying, fired, n, "give_up", sum(1 for r in dying if _early(r, None)))
    two = _value(dying, fired, n, "give_up_two",
                 sum(1 for r in dying if _early(r, "give_up_two")))
    one["verdict"] = "build safe" if one["net"] >= BAR else "do not build safe"
    two["verdict"] = ("two-ply sense clears the bar" if two["net"] >= BAR
                      else "two-ply sense below the bar")
    return {
        "source": {"games": GAMES, "sha256": record["sha256"], "episodes": n,
                   "agent": record["agent"], "search": record["search"],
                   "library_sha256": record["library"]["sha256"],
                   "library_abi": record["library"]["abi_version"],
                   "engine": record["versions"]["engine"]["commit"],
                   "fallgorithm": record["versions"]["fallgorithm"]["commit"]},
        "definitions": {
            "band": list(BAND),
            "danger": f"max_height >= {DANGER_HEIGHT} or drought >= {DANGER_DROUGHT}",
            "top8": "040 free_look._ranking (the commit search's first ranking: reach from the "
                    "spawn at 20 Hz, points + backup under V29@20 below 320 lines and V39' from "
                    "320), the 8 highest",
            "firing": "the played placement leaves some piece type with no placement reachable "
                      "from its spawn, and some top-8 alternative leaves all 7 with one",
            "gave_up": "the played placement's points + backup minus the best safe top-8 "
                       "alternative's",
            "two_ply": "the same, among safe alternatives that also leave every piece type a "
                       "place after one more piece (040's stricter sense)",
            "saved_death": f"{ASSET_320} points (a game that plays on from 230-329 to 330 lines "
                           f"at 036's rate)"},
        "danger_decisions": {"in_band": dec, "danger": danger,
                             "danger_share": round(danger / dec, 4) if dec else None,
                             "played_unmatched": sum(r["decisions"]["played_unmatched"]
                                                     for r in games),
                             "no_safe_alternative": sum(r["decisions"]["no_safe_alt"]
                                                        for r in games),
                             "played_leaves_dead": sum(r["decisions"]["played_leaves_dead"]
                                                       for r in games)},
        "firings": {"count": len(fired), "per_game": round(len(fired) / n, 2),
                    "pieces_before": {str(k): sum(1 for f in fired if f["pieces_before"] == k)
                                      for k in sorted({f["pieces_before"] for f in fired
                                                       if f["pieces_before"] is not None})},
                    "pieces_before_none": sum(1 for f in fired if f["pieces_before"] is None),
                    "per_danger_decision": round(len(fired) / danger, 4) if danger else None,
                    "dead_types": {p: sum(1 for f in fired if p in f["dead"]) for p in PIECES},
                    "played_rank": {str(k): sum(1 for f in fired if f["played_rank"] == k)
                                    for k in sorted({f["played_rank"] for f in fired})}},
        "deaths": {"dying": len(dying),
                   "with_a_firing": sum(1 for r in dying if r["decisions"]["firings"]),
                   "by_band": {name: sum(1 for r in dying if lo <= r["lines"] < hi)
                               for name, (lo, hi) in DEATH_BANDS.items()}},
        "ceiling": {
            "deaths_with_any_firing": sum(1 for r in games if r["decisions"]["firings"]),
            "all_firings_save": round(sum(1 for r in games if r["decisions"]["firings"])
                                      / n * ASSET_320, 1),
            "three_early_save": round(one["deaths_3_early"] / n * ASSET_320, 1),
            "note": "most a rule that only changes these firings can be worth a game, before "
                    "any cost and any Tetrises lost: a death with no firing cannot be saved "
                    "by this rule at all"},
        "value": {"one_ply": one, "two_ply": two, "bar": BAR},
        "per_game": [{"seed": r["seed"], "lines": r["lines"], "score": r["score"],
                      "dies": r["dies"], "in_band": r["decisions"]["in_band"],
                      "danger": r["decisions"]["danger"],
                      "firings": len(r["decisions"]["firings"])} for r in games],
        "replay_check": {"games": n, "lines_match_stored": sum(1 for r in results if r["lines"] == r["stored_lines"]),
                         "phase_game_over": sum(1 for r in results if r["phase"] == "game_over")},
        "seconds": {"shared": round(sum(r.get("seconds", 0) for r in results), 1)},
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--limit", type=int, default=None, help="first N games only (timing)")
    p.add_argument("--dying-only", action="store_true")
    p.add_argument("--out", type=Path, default=OUT)
    a = p.parse_args(argv)
    raw = (ROOT / GAMES).read_bytes()
    record = json.loads(gzip.decompress(raw))
    record["sha256"] = hashlib.sha256(raw).hexdigest()
    if record["agent"] != {"early": "experiments/036-20hz-full-reteach/stage2/value_sweep2.bin",
                           "mid": "experiments/036-20hz-full-reteach/stage3/value_sweep1.bin"}:
        raise SystemExit(f"probe A's agent is not v36: {record['agent']}")
    if hashlib.sha256((ROOT / LATE).read_bytes()).hexdigest() != \
            "7c18dacf375b7e9d0541cf03b2d043c7e0d6112b19c20dbcada82271661599f5":
        raise SystemExit("V39' (v36's 320+ net) changed")
    for role, want in (("early", "ee9162c2"), ("mid", "43dc7d40")):
        if hashlib.sha256((ROOT / record["agent"][role]).read_bytes()).hexdigest()[:8] != want:
            raise SystemExit(f"v36's {role} net changed")
    agent = record["agent"] | {"late": LATE}  # probe A's record predates the 320+ net
    tasks = []
    for e in record["episodes"]:
        lines = e["result"]["lines"]
        dies = e["result"]["stopping_reason"] == "game_over" and \
            any(lo <= lines < hi for lo, hi in DEATH_BANDS.values())
        tasks.append((int(e["seed"]), e["inputs"],
                      {"dies": dies, "agent": agent, "stored_lines": lines}))
    if a.dying_only:
        tasks = [t for t in tasks if t[2]["dies"]]
        print(f"{len(tasks)} dying games", file=sys.stderr)
    if a.limit:
        tasks = tasks[:a.limit]
    t0 = time.time()
    if a.jobs > 1:
        with Pool(a.jobs) as pool:
            results = pool.map(job, tasks, chunksize=1)
    else:
        results = [job(t) for t in tasks]
    if a.limit or a.dying_only:
        for r in results:
            print(json.dumps(r, default=str)[:800])
        print(f"{len(results)} games in {time.time() - t0:.1f} s", file=sys.stderr)
        return 0
    out = summarize(record, results)
    out["seconds"]["wall"] = round(time.time() - t0, 1)
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({"danger": out["danger_decisions"], "firings": out["firings"]["count"],
                      "deaths": out["deaths"], "value": out["value"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
