"""Experiment 040 free look (PLAN.md, Step 3): no games played.

Reads ``v36``'s stored held-out games (012's 1,000 seeds,
``experiments/036-20hz-full-reteach/games/heldout-v36.json.gz``) as data and replays their
stored inputs on the engine, then measures:

1. **Danger share at 230-319.** A decision is one piece's spawn (its first active frame), in
   the band of the lines at that spawn (039's convention: 29-38 = 230-329; this part takes
   230-319, and 230-329 as well since ``d4x`` acts there). A decision is *danger* if the
   board's max height is ``DANGER_HEIGHT`` or more, or the I drought is ``DANGER_DROUGHT`` or
   more. Max height: the tallest of the ten columns, in visible rows (top filled cell, holes
   below it count), read from the engine's board at the spawn, before the piece is placed
   (``wellplan.visible_grid`` -> ``pathaware.grid_columns`` -> ``experiment035._heights``, as
   037's and 038's free looks). Drought: the engine's ``stats.current_i_drought`` at the
   spawn (pieces since the last I, the current piece counted; equal to the agent's commit
   drought).
2. **Deaths at 230-319 and 320-329** (by the game's final lines), and for each the last
   decision at which another of the search's own top 8 placements (not the one played)
   would have left every next piece a place to go, counted in pieces before the death
   piece (the last piece spawned; 0 = the death piece itself).

   *The search's top 8:* the commit search's own first ranking at that spawn (preview not
   known, the same as ``v36`` at 230-329: commit at level 18+), every placement reachable
   from the spawn at the 20 Hz tap interval, valued by points + ``NetSearcher::backup``
   (expectimax over the next piece of the band's network: V29@20 below 320 lines, V39'
   from 320), via ``native.backup_values``; the 8 highest. The played placement is the one
   whose settled board equals the board at the next spawn (none for the death piece).

   *Every next piece a place to go:* the 7 next pieces are the seven piece types (the
   engine's piece RNG advances every frame, so an alternative placement changes which
   pieces actually follow; the stored sequence does not carry over). After the alternative,
   each of the seven has at least one placement reachable from its spawn at the level the
   alternative leaves (the search's own reach, ``backup``'s children: lines -1 = none).
   A stricter check (two pieces: every first piece has a placement after which every second
   piece still has a place) is reported beside it.

3. **The gate** (PLAN, fixed): fewer than a third of the deaths with such a decision within
   ``GATE_PIECES`` pieces of the death -> the native arms (``d4x``, ``safe``) are dropped.

Run from the repository root (at most 2 processes)::

    PYTHONPATH=src BLOCK_STACK_ROOT=../block-stack .venv/bin/python \
        experiments/040-wide-search-230-319/free_look.py [--jobs 2] [--limit N]
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import json
import statistics as st
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

from block_stack_ai import experiment033 as e33, experiment035 as e35, native, wellplan
from block_stack_ai.engine import create_game
from block_stack_ai.heuristic import HIDDEN_ROWS, board_grid
from block_stack_ai.pathaware import _VISIBLE_MASK as VISIBLE, grid_columns
from block_stack_ai.pieces import PIECES

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
GAMES = "experiments/036-20hz-full-reteach/games/heldout-v36.json.gz"
OUT = HERE / "free_look.json"

DANGER_HEIGHT, DANGER_DROUGHT = 9, 8
BAND = (230, 320)          # the danger share's band (lines at the spawn)
D4X_BAND = (230, 330)      # where d4x would act
DEATH_BANDS = {"230-319": (230, 320), "320-329": (320, 330)}
MID_FROM, LATE_FROM = 230, 320
TOP = 8
GATE_PIECES = 4
LOOKBACK = 60              # pieces before the death searched for a decision
TAP_INTERVAL = 3           # 20 Hz
assert tuple(native.PIECES) == tuple(PIECES)


def _config() -> dict[str, Any]:
    frozen, _ = e33._frozen()
    return {"game": frozen["game"], "line_cap": frozen["line_cap"],
            "start_level": frozen["game"]["start_level"],
            "double_killscreen": frozen["game"]["ruleset"].endswith("double_killscreen")}


_NETS: dict[str, bytes] = {}


def _net(lines: int, agent: dict[str, Any]) -> bytes:
    key = "late" if lines >= LATE_FROM else "mid" if lines >= MID_FROM else "early"
    if key not in _NETS:
        _NETS[key] = (ROOT / agent[key]).read_bytes()
    return _NETS[key]


def _row(columns: tuple[int, ...], lines: int, drought: int, last: int) -> np.ndarray:
    out = np.zeros(native.DUMP_STRIDE, np.int32)
    out[:native.WIDTH] = [c >> HIDDEN_ROWS for c in columns]
    out[native.WIDTH], out[native.WIDTH + 2], out[native.WIDTH + 3] = lines, drought, last
    return out


def replay(seed: int, inputs: bytes, cfg: dict[str, Any], keep_from: int | None) -> dict[str, Any]:
    """Every spawn's (lines, max height, drought); with ``keep_from`` (a piece count) the
    boards of the spawns from there on, for part 2: ``columns`` as the agent sees them
    (visible field, hidden rows erased) and ``full`` with the engine's two hidden rows."""
    spawns, kept, count = [], [], -1
    with create_game(**cfg["game"], seed=seed) as game:
        state = game.state
        for mask in inputs:
            if state.phase == "active" and state.piece_count != count:
                count = state.piece_count
                cols = grid_columns(wellplan.visible_grid(state.board))
                h = e35._heights(cols)
                drought = state.stats.current_i_drought
                spawns.append((state.lines, max(h), drought))
                if keep_from is not None and len(spawns) - 1 >= keep_from:
                    full = grid_columns(board_grid(state.board, state.hidden_rows))
                    kept.append({"index": len(spawns) - 1, "columns": cols, "full": full,
                                 "piece": state.current_piece, "lines": state.lines,
                                 "level": state.level, "drought": drought})
            state, _ = game.step(mask)
        final = {"lines": state.lines, "score": state.score, "phase": state.phase}
    return {"spawns": spawns, "kept": kept, "final": final}


def _reach(columns: tuple[int, ...], piece: str, lines: int, cfg: dict[str, Any]) -> list:
    level = native.level_for_lines(lines, cfg["start_level"])
    period, rows = native.gravity(level, cfg["game"]["ruleset"])
    return native.reachable(columns, piece, native.Flight(), period=period, rows=rows,
                            interval=TAP_INTERVAL)


def _has_place(columns: tuple[int, ...], lines: int, cfg: dict[str, Any], plies: int) -> bool:
    """Every piece type has a placement reachable from its spawn on this (full) board; with
    ``plies`` 2, one after which every piece type again has one."""
    for piece in PIECES:
        found = _reach(columns, piece, lines, cfg)
        if plies > 1:
            found = [p for p in found if _has_place(*_after(columns, piece, p, lines), cfg, plies - 1)]
        if not found:
            return False
    return True


def _after(columns: tuple[int, ...], piece: str, placement: tuple, lines: int) -> tuple:
    cols, cleared = native.settle(columns, piece, placement[0], placement[1], placement[2])
    return cols, lines + cleared


def _ranking(cfg: dict[str, Any], agent: dict[str, Any], d: dict[str, Any]) -> list[dict]:
    """The commit search's first ranking at the spawn, as the agent sees the board: every
    placement reachable from the spawn, points + backup, highest first (the first of equal
    totals keeps the enumeration order, the search's rule)."""
    placements = _reach(d["columns"], d["piece"], d["lines"], cfg)
    if not placements:
        return []
    last = PIECES.index(d["piece"])
    found = []
    for p in placements:
        cols, cleared = native.settle(d["columns"], d["piece"], p[0], p[1], p[2])
        found.append({"placement": tuple(p[:3]), "columns": cols, "cleared": cleared,
                      "lines": d["lines"] + cleared})
    rowbytes = b"".join(_row(o["columns"], o["lines"], d["drought"], last).tobytes()
                        for o in found)
    values, _ = native.backup_values(_net(d["lines"], agent), rowbytes,
                                     line_cap=cfg["line_cap"], start_level=cfg["start_level"],
                                     double_killscreen=cfg["double_killscreen"],
                                     tap_interval=TAP_INTERVAL)
    for o, v in zip(found, values):
        o["total"] = native.clear_reward(o["cleared"], o["lines"], cfg["start_level"]) + v
    order = sorted(range(len(found)), key=lambda i: -found[i]["total"])
    return [found[i] for i in order]


def _keeps(cfg: dict[str, Any], d: dict[str, Any], option: dict[str, Any], plies: int) -> bool:
    """The alternative, played on the real board (hidden rows included), fits (it is
    reachable there too) and leaves every next piece type a place (``plies`` deep)."""
    if option["placement"] not in {tuple(p[:3]) for p in _reach(d["full"], d["piece"], d["lines"], cfg)}:
        return False
    return _has_place(*_after(d["full"], d["piece"], option["placement"], d["lines"]), cfg, plies)


def autopsy(cfg: dict[str, Any], agent: dict[str, Any], kept: list[dict]) -> dict[str, Any]:
    """Walk back from the death piece to the last decision with a qualifying top-8
    alternative (one ply, and separately two plies)."""
    death = kept[-1]["index"]
    last = kept[-1]
    out: dict[str, Any] = {"death_piece": death, "one_ply": None, "two_ply": None,
                           "played_rank": [],
                           # model check: the death piece should have no reachable placement
                           "death_piece_reachable": len(_reach(last["full"], last["piece"],
                                                               last["lines"], cfg))}
    for j in range(len(kept) - 1, -1, -1):
        d = kept[j]
        options = _ranking(cfg, agent, d)
        back = death - d["index"]
        played = None
        if j + 1 < len(kept):
            seen = tuple(c & VISIBLE for c in kept[j + 1]["columns"])
            played = next((i for i, o in enumerate(options)
                           if tuple(c & VISIBLE for c in o["columns"]) == seen), None)
            # the played placement's rank in the commit ranking (None: not one reachable
            # from the spawn in the reach model)
            out["played_rank"].append(played)
        alts = [o for i, o in enumerate(options[:TOP]) if i != played]
        if out["one_ply"] is None and any(_keeps(cfg, d, o, 1) for o in alts):
            out["one_ply"] = {"pieces_before": back, "lines": d["lines"],
                              "reachable": len(options)}
        if out["two_ply"] is None and any(_keeps(cfg, d, o, 2) for o in alts):
            out["two_ply"] = {"pieces_before": back, "lines": d["lines"]}
        if out["one_ply"] is not None and out["two_ply"] is not None:
            break
    return out


def job(task: tuple[int, str, dict[str, Any]]) -> dict[str, Any]:
    seed, b64, meta = task
    cfg = _config()
    inputs = base64.b64decode(b64)
    keep_from = None
    if meta["dies"]:
        keep_from = max(0, meta["pieces"] - LOOKBACK - 2)
    t0 = time.perf_counter()
    r = replay(seed, inputs, cfg, keep_from)
    t1 = time.perf_counter()
    band = [s for s in r["spawns"] if BAND[0] <= s[0] < BAND[1]]
    wide = [s for s in r["spawns"] if D4X_BAND[0] <= s[0] < D4X_BAND[1]]

    def danger(s):
        return s[1] >= DANGER_HEIGHT or s[2] >= DANGER_DROUGHT

    out = {"seed": seed, "lines": r["final"]["lines"], "score": r["final"]["score"],
           "phase": r["final"]["phase"],
           "decisions_230_319": len(band), "danger_230_319": sum(map(danger, band)),
           "danger_height_230_319": sum(s[1] >= DANGER_HEIGHT for s in band),
           "danger_drought_230_319": sum(s[2] >= DANGER_DROUGHT for s in band),
           "decisions_230_329": len(wide), "danger_230_329": sum(map(danger, wide)),
           "replay_seconds": round(t1 - t0, 2)}
    if meta["dies"]:
        out["autopsy"] = autopsy(cfg, meta["agent"], r["kept"])
        out["autopsy_seconds"] = round(time.perf_counter() - t1, 2)
    return out


def _summary(xs: list[int]) -> dict[str, Any]:
    if not xs:
        return {"n": 0}
    q = np.percentile(xs, [10, 25, 50, 75, 90])
    return {"n": len(xs), "mean": round(st.mean(xs), 2), "p10": float(q[0]), "p25": float(q[1]),
            "median": float(q[2]), "p75": float(q[3]), "p90": float(q[4]), "max": max(xs)}


def summarize(record: dict[str, Any], results: list[dict[str, Any]]) -> dict[str, Any]:
    reached = [r for r in results if r["decisions_230_319"] > 0]
    dec = sum(r["decisions_230_319"] for r in results)
    dan = sum(r["danger_230_319"] for r in results)
    dec2 = sum(r["decisions_230_329"] for r in results)
    dan2 = sum(r["danger_230_329"] for r in results)
    per_game = [r["danger_230_319"] / r["decisions_230_319"] for r in reached]
    deaths = {name: [r for r in results if lo <= r["lines"] < hi]
              for name, (lo, hi) in DEATH_BANDS.items()}
    dying = [r for name in DEATH_BANDS for r in deaths[name]]

    def gate_part(key: str) -> dict[str, Any]:
        found = [r["autopsy"][key] for r in dying]
        back = [f["pieces_before"] for f in found if f is not None]
        within = sum(1 for b in back if b <= GATE_PIECES)
        return {"pieces_before": [None if f is None else f["pieces_before"] for f in found],
                "seeds": [r["seed"] for r in dying],
                "found_within_lookback": len(back), "none_within_lookback": len(found) - len(back),
                "summary_of_found": _summary(back),
                "histogram": {str(k): back.count(k) for k in sorted(set(back))},
                "within_0": sum(1 for b in back if b <= 0),
                "within_2": sum(1 for b in back if b <= 2),
                "within_4": within, "deaths": len(dying), "fraction_within_4": round(within / len(dying), 4),
                "fraction_any": round(len(back) / len(dying), 4),
                "by_band_within_4": {name: sum(1 for r in deaths[name] if r["autopsy"][key] and
                                               r["autopsy"][key]["pieces_before"] <= GATE_PIECES)
                                     for name in DEATH_BANDS}}

    one, two = gate_part("one_ply"), gate_part("two_ply")
    played = [x for r in dying for x in r["autopsy"]["played_rank"]]
    gate_pass = one["fraction_within_4"] >= 1 / 3
    return {
        "source": {"games": GAMES, "sha256": record["sha256"], "arm": "v36", "set": "heldout",
                   "episodes": len(results), "engine": record["versions"]["engine"],
                   "agent": record["agent"], "search": record["search"]},
        "definitions": {
            "decision": "one piece's spawn (first active frame); band by the lines at the spawn",
            "max_height": "tallest of the ten columns in visible rows (top filled cell), read from "
                          "the engine board at the spawn before the piece is placed "
                          "(wellplan.visible_grid -> pathaware.grid_columns -> experiment035._heights)",
            "drought": "engine stats.current_i_drought at the spawn (pieces since the last I, "
                       "the current piece counted)",
            "danger": f"max_height >= {DANGER_HEIGHT} or drought >= {DANGER_DROUGHT}",
            "death": "game's final lines in 230-319 or 320-329; the death piece is the last piece spawned",
            "top8": "commit search's first ranking at the spawn: every placement reachable from the "
                    "spawn at 20 Hz (tap interval 3), points + NetSearcher::backup under the band's "
                    "network (V29@20 at 230-319, V39' from 320), 8 highest; the played placement "
                    "(settled board = next spawn's board) excluded",
            "every_next_piece_a_place": "after the alternative, each of the 7 piece types has a "
                                        "placement reachable from its spawn (backup's children); "
                                        "the piece RNG advances every frame, so the stored next "
                                        "pieces do not carry over to an alternative",
            "two_ply": "stricter: every first piece type has a reachable placement after which "
                       "every second piece type has a reachable placement",
            "pieces_before": f"death piece index minus the decision's piece index (0 = the death "
                             f"piece's own decision); searched {LOOKBACK} pieces back",
        },
        "danger_230_319": {
            "decisions": dec, "danger": dan, "share": round(dan / dec, 4),
            "by_height": sum(r["danger_height_230_319"] for r in results),
            "by_drought": sum(r["danger_drought_230_319"] for r in results),
            "games_reaching_230": len(reached),
            "decisions_per_game_reaching": round(dec / len(reached), 2),
            "danger_per_game_reaching": round(dan / len(reached), 2),
            "danger_per_game_all_1000": round(dan / len(results), 2),
            "per_game_share": _summary([round(x, 4) for x in per_game]),
            "per_game_danger_count": _summary([r["danger_230_319"] for r in reached]),
        },
        "danger_230_329": {"decisions": dec2, "danger": dan2, "share": round(dan2 / dec2, 4),
                           "danger_per_game_all_1000": round(dan2 / len(results), 2)},
        "deaths": {"230-319": len(deaths["230-319"]), "320-329": len(deaths["320-329"]),
                   "total": len(dying)},
        "model_check": {
            "deaths_where_the_death_piece_had_a_reachable_placement":
                sum(1 for r in dying if r["autopsy"]["death_piece_reachable"] > 0),
            "games_not_ending_in_game_over": sum(1 for r in dying if r["phase"] != "game_over")},
        "played_rank_in_commit_ranking": {
            "decisions_walked": len(played),
            "in_top8": sum(1 for x in played if x is not None and x < TOP),
            "first": sum(1 for x in played if x == 0),
            "not_matched": sum(1 for x in played if x is None)},
        "one_ply": one,
        "two_ply": two,
        "gate": {"rule": "fewer than a third of the deaths with such a decision within 4 pieces "
                         "-> d4x and safe dropped, only the no-code arms (d3w, d3e) run",
                 "measure": "one_ply", "fraction_within_4": one["fraction_within_4"],
                 "threshold": round(1 / 3, 4),
                 "verdict": "native arms kept (d4x, safe may run)" if gate_pass else
                            "native arms dropped (only d3w, d3e run)",
                 "two_ply_fraction_within_4": two["fraction_within_4"]},
        "per_game": [{k: r[k] for k in ("seed", "lines", "decisions_230_319", "danger_230_319")}
                     for r in results],
        "deaths_detail": [{"seed": r["seed"], "lines": r["lines"],
                           "one_ply": r["autopsy"]["one_ply"], "two_ply": r["autopsy"]["two_ply"]}
                          for r in dying],
        "seconds": {"replay": round(sum(r["replay_seconds"] for r in results), 1),
                    "autopsy": round(sum(r.get("autopsy_seconds", 0) for r in dying), 1)},
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--limit", type=int, default=None, help="first N games only (timing)")
    p.add_argument("--dying-only", action="store_true", help="timing: only dying games")
    p.add_argument("--out", type=Path, default=OUT)
    a = p.parse_args(argv)
    path = ROOT / GAMES
    raw = path.read_bytes()
    record = json.loads(gzip.decompress(raw))
    record["sha256"] = hashlib.sha256(raw).hexdigest()
    agent = record["agent"]
    tasks = []
    for e in record["episodes"]:
        lines = e["result"]["lines"]
        dies = any(lo <= lines < hi for lo, hi in DEATH_BANDS.values()) and \
            e["result"]["stopping_reason"] == "game_over"
        tasks.append((int(e["seed"]), e["inputs"],
                      {"dies": dies, "pieces": e["result"]["pieces"], "agent": agent}))
    if a.dying_only:
        tasks = [t for t in tasks if t[2]["dies"]]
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
            print(json.dumps({k: v for k, v in r.items()}, default=str)[:600])
        print(f"{len(results)} games in {time.time() - t0:.1f} s", file=sys.stderr)
        return 0
    out = summarize(record, results)
    out["seconds"]["wall"] = round(time.time() - t0, 1)
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("danger_230_319", "deaths", "gate")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
