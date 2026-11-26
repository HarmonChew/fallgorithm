"""Audit of the roadmap's second claim: that the value features' hardcoded well_column = 9
( native/board.hpp:23 ) is "broken" where the agent actually plays a well elsewhere.

The 18 board features the value net sees (native/value.hpp) are computed about column 9:
  f[9]  well depth     = max(0, min(heights[0..8]) - heights[9])
  f[10] well reserve   = rows a vertical I in column 9 would clear now
  f[11] the well column's height
and field_features excludes column 9 from holes, aggregate height and bumpiness.
If the agent's real well sits in another column at 320+, those three features are about a
column nobody is playing, and the net is told there is no well while there is one.

Method (no games played; 031's 500 stored 30 Hz games and 038's 500 stored 20 Hz probe A
games replayed input for input). At every spawn with `lines >= LO` for each band: compute
each column's height from the visible field (hidden rows erased, as the net's inputs are),
the well depth of each column c as max(0, min(h[l], h[r]) - h[c]) with walls at height 20,
and record (a) the argmax column, (b) the depth of column 9, (c) the deepest depth.

This file's commit is its declaration. No bar gates anything here: the numbers only price
whether repointing the well features is worth a code change, and are reported as measured.

Run from the repository root:
  PYTHONPATH=src .venv/bin/python experiments/audit-roadmap-next-gen/well_column.py out.json.gz
"""
import base64
import gzip
import json
import statistics as st
import sys
from collections import Counter
from multiprocessing import Pool

from block_stack_ai import experiment033 as e33, experiment035 as e35
from block_stack_ai.engine import create_game
from block_stack_ai.pathaware import grid_columns
from block_stack_ai import wellplan

GAMES_30 = "experiments/031-v39-retuned-cap/games/development-v39r.json.gz"
GAMES_20 = "experiments/038-level39-20hz/games/v36-A.json.gz"
LO_BANDS = (320, 340, 380, 400)


def depths(h):
    """Well depth per column: how far it sits below its lower wall, walls = 20."""
    out = []
    for c in range(10):
        left = h[c - 1] if c > 0 else 20
        right = h[c + 1] if c < 9 else 20
        out.append(max(0, min(left, right) - h[c]))
    return out


def job(a):
    seed, inputs, hz = a
    frozen, _ = (e33._frozen_30() if hz == 30 else e33._frozen())
    count, rows = -1, []
    with create_game(**frozen["game"], seed=seed) as game:
        state = game.state
        for mask in inputs:
            if state.phase == "active" and state.piece_count != count:
                count = state.piece_count
                if state.lines >= min(LO_BANDS):
                    h = e35._heights(grid_columns(wellplan.visible_grid(state.board)))
                    rows.append([int(state.lines), list(h)])
            state, _ = game.step(mask)
    return {"seed": seed, "rows": rows}


def analyse(res, label):
    print(f"\n=== {label} ===")
    for lo in LO_BANDS:
        rows = [r for x in res for r in x["rows"] if r[0] >= lo]
        if not rows:
            continue
        arg, d9, best = Counter(), [], []
        for _, h in rows:
            d = depths(h)
            arg[max(range(10), key=lambda c: d[c]) if max(d) > 0 else -1] += 1
            d9.append(d[9])
            best.append(max(d))
        n = len(rows)
        c9 = arg[9] / n * 100
        top = arg.most_common(3)
        print(f"{lo}+: {n:6d} decisions | deepest well is col 9 in {c9:5.1f}% "
              f"| mean depth col9 {st.mean(d9):.2f} vs deepest {st.mean(best):.2f}")
        print(f"     where the deepest well is: "
              + ", ".join(f"col{c} {v/n*100:.1f}%" for c, v in top))
        # how often col 9 is the deepest by a margin
        gap = [d9[i] - max(depths(h)[c] for c in range(9)) for i, (_, h) in enumerate(rows)]
        print(f"     col9 depth minus the deepest other column: mean {st.mean(gap):+.2f} "
              f"| col9 is equal-or-deeper in {sum(1 for g in gap if g >= 0)/n*100:.1f}%")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else None
    both = {}
    for path, hz, label in ((GAMES_30, 30, "30 Hz d3v18 (031 development, 500 games)"),
                            (GAMES_20, 20, "20 Hz v36 (038 probe A, 500 games)")):
        eps = json.load(gzip.open(path, "rt"))["episodes"]
        with Pool(28) as p:
            res = p.map(job, [(int(e["seed"]), base64.b64decode(e["inputs"]), hz)
                              for e in eps], chunksize=4)
        both[label] = res
        analyse(res, label)
    if out:
        json.dump(both, gzip.open(out, "wt"))
