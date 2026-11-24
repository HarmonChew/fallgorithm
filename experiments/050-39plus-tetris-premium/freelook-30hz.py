"""Free look for 050: at 30 Hz from 330 lines, how often is a four-line clear reachable at a
spawn, and how often does the played agent decline one? 031's 500 stored development games
replayed input for input; no games played, no net, no ranking.

A decision is one piece's spawn (its first active frame) with 330+ lines already cleared.
Reachable placements are the search's own reach from the spawn at the 30 Hz tap interval
(2 frames): ``native.reachable`` with the level's gravity rows. A placement is a four-line
clear if ``native.settle`` reports 4 rows cleared. The played placement is the reachable
option whose settled visible board equals the board at the next spawn (none for a game's
last piece).

Run from the repository root:
  PYTHONPATH=src .venv/bin/python experiments/050-39plus-tetris-premium/freelook-30hz.py out.json.gz [--limit N]
"""
import base64, gzip, json, statistics as st, sys
from collections import Counter, defaultdict
from multiprocessing import Pool

from block_stack_ai import experiment033 as e33, native, wellplan
from block_stack_ai.engine import create_game
from block_stack_ai.pathaware import _VISIBLE_MASK as VISIBLE, grid_columns
from block_stack_ai.pieces import PIECES

GAMES = "experiments/031-v39-retuned-cap/games/development-v39r.json.gz"
FROM, CAP, INTERVAL = 330, 430, 2


def _cfg():
    frozen, _ = e33._frozen_30()
    g = frozen["game"]
    return {"game": g, "start_level": g["start_level"], "ruleset": g["ruleset"]}


def job(a):
    seed, inputs = a
    cfg = _cfg()
    count, decs = -1, []
    with create_game(**cfg["game"], seed=seed) as game:
        state = game.state
        for mask in inputs:
            if state.phase == "active" and state.piece_count != count:
                count = state.piece_count
                if state.lines >= FROM:
                    decs.append({"columns": grid_columns(wellplan.visible_grid(state.board)),
                                 "piece": state.current_piece, "lines": state.lines})
            state, _ = game.step(mask)
        final = {"lines": state.lines, "score": state.score}
    rows = []
    for j, d in enumerate(decs):
        level = native.level_for_lines(d["lines"], cfg["start_level"])
        period, grav = native.gravity(level, cfg["ruleset"])
        opts = native.reachable(d["columns"], d["piece"], native.Flight(), period=period,
                                rows=grav, interval=INTERVAL)
        settled = [native.settle(d["columns"], d["piece"], p[0], p[1], p[2]) for p in opts]
        vis = [tuple(c & VISIBLE for c in cols) for cols, _ in settled]
        played, seen = None, None
        if j + 1 < len(decs):
            seen = tuple(c & VISIBLE for c in decs[j + 1]["columns"])
            played = next((c for v, (_, c) in zip(vis, settled) if v == seen), None)
        iopts = native.reachable(d["columns"], "I", native.Flight(), period=period,
                                 rows=grav, interval=INTERVAL)
        i4 = any(native.settle(d["columns"], "I", p[0], p[1], p[2])[1] == 4 for p in iopts)
        rows.append({"lines": d["lines"], "piece": d["piece"], "level": level,
                     "well_ready": i4,
                     "reachable": len(settled),
                     "reach4": any(c == 4 for _, c in settled),
                     "tetris_here": any(v == seen and c == 4 for v, (_, c) in zip(vis, settled))
                     if seen else None,
                     "played": played, "known": seen is not None,
                     "reward": native.clear_reward(4, d["lines"], cfg["start_level"])})
    return {"seed": seed, "lines": final["lines"], "score": final["score"], "rows": rows}


def frac(num, den):
    return f"{num / den:.3f}" if den else "n/a"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    eps = json.load(gzip.open(GAMES, "rt"))["episodes"]
    if limit:
        eps = eps[:limit]
    with Pool(28) as p:
        res = p.map(job, [(int(e["seed"]), base64.b64decode(e["inputs"])) for e in eps],
                    chunksize=1)
    if args:
        json.dump(res, gzip.open(args[0], "wt"))
    n = len(res)
    rows = [r for g in res for r in g["rows"]]
    print(f"games {n} | mean lines {st.mean(g['lines'] for g in res):.2f} "
          f"| mean score {st.mean(g['score'] for g in res):.0f} "
          f"| reach 330 {sum(1 for g in res if g['lines'] >= 330)} "
          f"| at cap {sum(1 for g in res if g['lines'] >= CAP)}")
    print(f"decisions from 330 lines: {len(rows)} ({len(rows) / n:.1f} a game)")
    print("\npiece | spawns | mean reachable | reach4 | share | played known | took one")
    for piece in PIECES:
        sub = [r for r in rows if r["piece"] == piece]
        if not sub:
            continue
        r4 = [r for r in sub if r["reach4"]]
        kn = [r for r in r4 if r["known"] and r["played"] is not None]
        tk = [r for r in kn if r["played"] == 4]
        print(f"  {piece}: {len(sub):6d} | {st.mean(r['reachable'] for r in sub):6.1f} | "
              f"{len(r4):6d} | {frac(len(r4), len(sub))} | {len(kn):6d} | "
              f"{len(tk):5d} ({frac(len(tk), len(kn))})")

    kn = [r for r in rows if r["known"] and r["played"] is not None]
    r4 = [r for r in kn if r["reach4"]]
    took = [r for r in kn if r["played"] == 4]
    decl = [r for r in r4 if r["played"] != 4]
    print(f"\nwith the played placement identified: {len(kn)} of {len(rows)} decisions")
    print(f"  a four-line clear was reachable at {len(r4)} ({frac(len(r4), len(kn))})")
    print(f"  a four-line clear was played at {len(took)} ({len(took) / n:.2f} a game)")
    print(f"  reachable and DECLINED at {len(decl)} ({len(decl) / n:.2f} a game)")
    games_decl = [g for g in res if any(r["known"] and r["reach4"] and r["played"] != 4
                                        for r in g["rows"])]
    print(f"  games with at least one declined Tetris: {len(games_decl)} of {n}")
    print("  what was played instead: "
          f"{dict(sorted(Counter(r['played'] for r in decl).items()))}")
    print("  pieces that declined: "
          f"{dict(sorted(Counter(r['piece'] for r in decl).items()))}")
    print(f"  reward of a Tetris at those boards {st.mean(r['reward'] for r in decl):.0f} pts; "
          f"upper bound if every declined Tetris scored its own clear: "
          f"{sum(r['reward'] for r in decl) / n:.0f} pts a game")

    print("\nby band of lines at the spawn")
    bands = defaultdict(list)
    for r in kn:
        bands[min(CAP, r["lines"]) // 20 * 20].append(r)
    for b in sorted(bands):
        sub = bands[b]
        s4 = [r for r in sub if r["reach4"]]
        tk = [r for r in sub if r["played"] == 4]
        dc = [r for r in s4 if r["played"] != 4]
        print(f"  {b}-{b + 19}: {len(sub):6d} decisions | reach4 {len(s4):6d} "
              f"({frac(len(s4), len(sub))}) | played {len(tk):5d} | declined {len(dc):5d} "
              f"({len(dc) / n:.2f} a game)")

    well_summary(res)


def well_summary(res):
    n = len(res)
    rows = [r for g in res for r in g["rows"]]
    ready = [r for r in rows if r["well_ready"]]
    icase = [r for r in ready if r["piece"] == "I"]
    print("\na well one I away: a four-line clear reachable by an I from that board")
    print(f"  boards where it holds: {len(ready)} of {len(rows)} decisions "
          f"({len(ready) / len(rows):.3f}); an I is the piece at {len(icase)} of them")
    built = [r for r in rows if r["piece"] != "I"]
    print(f"  non-I spawns sitting on a ready well: {len([r for r in built if r['well_ready']])}"
          f" of {len(built)} ({len([r for r in built if r['well_ready']]) / len(built):.3f})")
    took = [r for r in icase if r["played"] == 4]
    print(f"  I on a ready well: {len(icase)} | played a Tetris {len(took)} "
          f"({len(took) / len(icase) if icase else float('nan'):.3f})")
    from collections import defaultdict as dd
    bands = dd(list)
    for r in rows:
        bands[min(CAP, r["lines"]) // 20 * 20].append(r)
    for b in sorted(bands):
        sub = bands[b]
        rd = [r for r in sub if r["well_ready"]]
        print(f"  {b}-{b + 19}: {len(rd):5d} of {len(sub):6d} ready ({len(rd) / len(sub):.3f})")


if __name__ == "__main__":
    main()
