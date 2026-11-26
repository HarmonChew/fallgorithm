"""Audit of the roadmap's '0.95% of 320+ boards show hidden rows' claim.

See predeclared.md in this folder: the gate and its three outcomes were fixed before this
file existed. 031's 500 stored 30 Hz development games replayed input for input; no games
played. A decision is a piece spawn with >= 320 lines cleared.

Run from the repository root:
  PYTHONPATH=src .venv/bin/python experiments/audit-roadmap-next-gen/hidden_share.py out.json.gz
"""
import base64
import gzip
import json
import statistics as st
import sys
from collections import Counter
from multiprocessing import Pool

from block_stack_ai import experiment033 as e33
from block_stack_ai.engine import create_game

GAMES = "experiments/031-v39-retuned-cap/games/development-v39r.json.gz"
FROM, CAP = 320, 430


def job(a):
    seed, inputs = a
    frozen, _ = e33._frozen_30()
    count, decisions, pieces_here = -1, [], 0
    with create_game(**frozen["game"], seed=seed) as game:
        state = game.state
        for mask in inputs:
            if state.phase == "active" and state.piece_count != count:
                count = state.piece_count
                pieces_here += 1
                if state.lines >= FROM:
                    cells = sum(int(c) for row in state.hidden_rows for c in row)
                    decisions.append({"lines": int(state.lines), "cells": cells,
                                      "piece": pieces_here})
            state, _ = game.step(mask)
        final = {"lines": int(state.lines), "score": int(state.score),
                 "pieces": pieces_here}
    for d in decisions:
        d["survive"] = final["pieces"] - d["piece"]
    return {"seed": seed, "final": final, "decisions": decisions}


if __name__ == "__main__":
    eps = json.load(gzip.open(GAMES, "rt"))["episodes"]
    with Pool(28) as p:
        res = p.map(job, [(int(e["seed"]), base64.b64decode(e["inputs"])) for e in eps],
                    chunksize=4)
    json.dump(res, gzip.open(sys.argv[1], "wt"))

    rows = [d for r in res for d in r["decisions"]]
    nz = [d for d in rows if d["cells"] > 0]
    reach = [r for r in res if r["decisions"]]
    games_with = [r for r in reach if any(d["cells"] > 0 for d in r["decisions"])]

    print(f"games {len(res)} | reaching 320 {len(reach)} | decisions at 320+ {len(rows)}")
    print(f"hidden rows non-empty: {len(nz)} decisions = {len(nz)/len(rows)*100:.2f}%"
          f"  (roadmap says 0.95%)")
    print(f"games with at least one: {len(games_with)} of {len(reach)} "
          f"({len(games_with)/max(1,len(reach))*100:.1f}%)")

    print("\nby line band:")
    for lo in (320, 340, 360, 380, 400, 420):
        sub = [d for d in rows if lo <= d["lines"] < lo + 20]
        subnz = [d for d in sub if d["cells"] > 0]
        if sub:
            print(f"  {lo}-{lo+19}: {len(sub):6d} decisions | {len(subnz):4d} non-empty "
                  f"= {len(subnz)/len(sub)*100:5.2f}%")

    if nz:
        surv = [d["survive"] for d in nz]
        print(f"\nsurvival from a non-empty decision (pieces): mean {st.mean(surv):.1f} "
              f"median {st.median(surv)} | within 5 pieces "
              f"{sum(1 for s in surv if s <= 5)/len(surv)*100:.1f}%  (roadmap says 95%)")
        print(f"filled cells when non-empty: "
              f"{dict(sorted(Counter(d['cells'] for d in nz).items()))}")
        print(f"lines at a non-empty decision: mean {st.mean(d['lines'] for d in nz):.0f}")

    last = [r["decisions"][-1] for r in reach if r["decisions"]]
    lz = [d for d in last if d["cells"] > 0]
    print(f"\nfinal decision of a game: {len(lz)} of {len(last)} non-empty "
          f"= {len(lz)/max(1,len(last))*100:.2f}%")

    share = len(nz) / len(rows) * 100
    verdict = ("roadmap's number stands; the premise is thin" if share <= 2
               else "roadmap's number is wrong by an order; premise survives" if share >= 10
               else "thin-to-moderate: lean on neither")
    print(f"\nPREDECLARED READING: share {share:.2f}% -> {verdict}")
