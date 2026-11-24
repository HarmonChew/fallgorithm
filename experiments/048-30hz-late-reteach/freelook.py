"""Free look for 048 before any training or game (no games played, CPUs only).

Question: under 041's search at 30 Hz the agent plays V39' from 320 lines, and 050 showed the
39+ Tetris mix is supply-limited (98.8% of offered Tetrises are taken, ready-well rate flat),
so what could a re-teach of V39' (048) fix? One thing only: a *value error* that changes what
the search prefers at 320+. The cheapest place to look for one is the board shape 050's own
declines showed - a tall middle (columns 3-6) with the well in column 0 - and the question is
whether V39' prices a rising middle as if it were safe.

Method, on 031's 500 stored 30 Hz development games (replayed input for input, no new games):
a decision is one piece's spawn with 320+ lines already cleared. At each, read the board the
agent sees (visible field, hidden rows erased), its heights, its max over columns 3-6
("middle height"), and V39' (031's value_sweep5.bin) plain network value of that board
(native.net_values, points). The realised value is the game's points after that spawn
(final score - score at the spawn). Then compare the prediction error
(predicted - realised, points) on high-middle boards (middle height >= 14) against low-middle
boards at the SAME line count, so the comparison is not a stage effect: per exact line count
the difference of the two group means, weighted by min(n_high, n_low), with a 95% interval
from a bootstrap over games (2,000 resamples, seed 20261124). Positive = V39' overvalues the
rising middle.

The gate, fixed here before the run (this file's commit is the record):
- RUN 048 (aimed at the 320+ rows, V39' first) if the matched-line bias is at least 23,000
  points a board - 5% of 049's mean 460,637 points after 330, the scale of remaining value at
  320+ - with a 95% interval above 0, AND high-middle boards are at least 25% of the 320+
  decisions (so the wrong rows are common enough to teach on).
- CLOSE 048 UNRUN if the interval spans 0 or the point estimate is under 23,000: then no
  measurable value error of this kind exists to fix, 044 D is already negative on exactly the
  "teach from our own deeper search" question at 20 Hz, and 12-15 h is not justified. The
  result goes to the owner as a structural bet instead.

Secondary reads, reported beside it and not part of the gate: the same difference on games
that reach the 430 cap only (survival conditioned away), the raw group means, per-20-line band,
the Pearson correlation of predicted with realised inside each band, and the overall bias.

Run from the repository root:
  PYTHONPATH=src .venv/bin/python experiments/048-30hz-late-reteach/freelook.py out.json.gz [--limit N] [--jobs N]
"""
import base64
import gzip
import json
import statistics as st
import sys
from multiprocessing import Pool

import numpy as np

from block_stack_ai import experiment031 as e31, experiment033 as e33, experiment035 as e35
from block_stack_ai import native, wellplan
from block_stack_ai.engine import create_game
from block_stack_ai.heuristic import HIDDEN_ROWS
from block_stack_ai.pathaware import grid_columns
from block_stack_ai.pieces import PIECES

GAMES = "experiments/031-v39-retuned-cap/games/development-v39r.json.gz"
NET = "experiments/031-v39-retuned-cap/value_sweep5.bin"   # V39', 031's chosen sweep 5
FROM = 320
MIDDLE = (3, 4, 5, 6)
HIGH = 14
GATE_BIAS, GATE_SHARE, SEED, RESAMPLES = 23_000.0, 0.25, 20261124, 2_000


def _config():
    frozen, _ = e33._frozen_30()
    return {"game": frozen["game"], "line_cap": frozen["line_cap"],
            "start_level": frozen["game"]["start_level"],
            "double_killscreen": frozen["game"]["ruleset"].endswith("double_killscreen")}


_NET = {}


def _net():
    if "bytes" not in _NET:
        _NET["bytes"] = open(NET, "rb").read()
    return _NET["bytes"]


def _row(columns, lines, drought, last):
    out = np.zeros(native.DUMP_STRIDE, np.int32)
    out[:native.WIDTH] = [c >> HIDDEN_ROWS for c in columns]
    out[native.WIDTH], out[native.WIDTH + 2], out[native.WIDTH + 3] = lines, drought, last
    return out


def job(a):
    seed, inputs = a
    cfg = _config()
    count, spawns = -1, []
    with create_game(**cfg["game"], seed=seed) as game:
        state = game.state
        for mask in inputs:
            if state.phase == "active" and state.piece_count != count:
                count = state.piece_count
                if state.lines >= FROM:
                    spawns.append({"columns": grid_columns(wellplan.visible_grid(state.board)),
                                   "piece": state.current_piece, "lines": state.lines,
                                   "drought": state.stats.current_i_drought,
                                   "score": state.score})
            state, _ = game.step(mask)
        final = {"lines": state.lines, "score": state.score}
    rows = []
    if spawns:
        buf = b"".join(_row(s["columns"], s["lines"], s["drought"],
                            PIECES.index(s["piece"])).tobytes() for s in spawns)
        values = native.net_values(_net(), buf, line_cap=cfg["line_cap"],
                                   start_level=cfg["start_level"])
        for s, v in zip(spawns, values):
            h = e35._heights(s["columns"])
            rows.append([s["lines"], max(h[c] for c in MIDDLE), float(v),
                         float(final["score"] - s["score"]), float(max(h)), float(sum(h))])
    return {"seed": seed, "lines": final["lines"], "score": final["score"], "rows": rows}


def matched(lines, high, err, cap):
    """Per exact line count, mean error of high minus low, weighted by min(n_high, n_low)."""
    lh, eh = lines[high], err[high]
    ll, el = lines[~high], err[~high]
    nh = np.bincount(lh.astype(int), minlength=cap).astype(float)
    nl = np.bincount(ll.astype(int), minlength=cap).astype(float)
    sh = np.bincount(lh.astype(int), weights=eh, minlength=cap)
    sl = np.bincount(ll.astype(int), weights=el, minlength=cap)
    ok = (nh > 0) & (nl > 0)
    if not ok.any():
        return float("nan"), 0
    w = np.minimum(nh, nl)[ok]
    d = sh[ok] / nh[ok] - sl[ok] / nl[ok]
    return float((w * d).sum() / w.sum()), int(ok.sum())


def load(args, limit, jobs):
    eps = json.load(gzip.open(GAMES, "rt"))["episodes"]
    if limit:
        eps = eps[:limit]
    with Pool(jobs) as p:
        res = p.map(job, [(int(e["seed"]), base64.b64decode(e["inputs"])) for e in eps],
                    chunksize=1)
    if args:
        json.dump(res, gzip.open(args[0], "wt"))
    return res


def report(res):
    cap = _config()["line_cap"]
    n = len(res)
    games = [g for g in res if g["rows"]]
    capped = [g for g in games if g["lines"] >= cap]
    all_rows = [r for g in games for r in g["rows"]]
    lines = np.array([r[0] for r in all_rows], float)
    mid = np.array([r[1] for r in all_rows], float)
    pred = np.array([r[2] for r in all_rows])
    real = np.array([r[3] for r in all_rows])
    high, err = mid >= HIGH, pred - real
    print(f"games {n} | reach 320 {len(games)} | at cap {len(capped)} "
          f"| decisions from 320 {len(all_rows)} ({len(all_rows) / n:.1f} a game)")
    print(f"high middle (max height of columns 3-6 >= {HIGH}): {int(high.sum())} "
          f"({high.mean():.3f} of decisions); games with any: "
          f"{sum(1 for g in games if any(r[1] >= HIGH for r in g['rows']))}")
    print(f"\nmean predicted {pred.mean():.0f} | mean realised {real.mean():.0f} "
          f"| mean bias {err.mean():+.0f}")
    for name, mask in (("high", high), ("low", ~high)):
        print(f"  {name:4s}: {int(mask.sum()):6d} | predicted {pred[mask].mean():8.0f} "
              f"| realised {real[mask].mean():8.0f} | bias {err[mask].mean():+8.0f}")
    d, nb = matched(lines, high, err, cap)
    print(f"\nmatched-line bias (high minus low), min-weighted over {nb} line counts: "
          f"{d:+.0f} points a board")
    return cap, games, capped, all_rows, lines, high, err, pred, real


def boot(games, cap):
    per = [(np.array(g["rows"], float)[:, 0], np.array(g["rows"], float)[:, 1] >= HIGH,
            np.array(g["rows"], float)[:, 2] - np.array(g["rows"], float)[:, 3]) for g in games]
    rng = np.random.default_rng(SEED)
    vals = []
    for _ in range(RESAMPLES):
        pick = rng.integers(0, len(per), len(per))
        L = np.concatenate([per[i][0] for i in pick])
        H = np.concatenate([per[i][1] for i in pick])
        E = np.concatenate([per[i][2] for i in pick])
        vals.append(matched(L, H, E, cap)[0])
    v = np.array([b for b in vals if np.isfinite(b)])
    return np.percentile(v, [2.5, 97.5]), len(v)


def capped_read(capped, cap):
    rows = [r for g in capped for r in g["rows"]]
    if not rows:
        print("  no capped games")
        return
    L = np.array([r[0] for r in rows], float)
    H = np.array([r[1] for r in rows], float) >= HIGH
    E = np.array([r[2] - r[3] for r in rows])
    P = np.array([r[2] for r in rows])
    R = np.array([r[3] for r in rows])
    d, nb = matched(L, H, E, cap)
    print(f"  capped games only ({len(capped)} games, {len(rows)} decisions): "
          f"matched bias {d:+.0f} over {nb} line counts; high share {H.mean():.3f}")
    print(f"    bias high {np.mean((P - R)[H]):+.0f} | low {np.mean((P - R)[~H]):+.0f} "
          f"| predicted {P.mean():.0f} realised {R.mean():.0f}")


def bands_read(lines, high, err, pred, real):
    print("\nband | decisions | high share | predicted | realised | bias high | bias low "
          "| corr(pred,real)")
    for b in sorted({int(L // 20 * 20) for L in lines}):
        m = (lines >= b) & (lines < b + 20)
        mh, ml = m & high, m & ~high
        cor = np.corrcoef(pred[m], real[m])[0, 1] if m.sum() > 2 else float("nan")
        lo = np.mean(err[ml]) if ml.any() else float("nan")
        print(f" {b}-{b + 19}: {int(m.sum()):6d} | {high[m].mean():.3f} | "
              f"{pred[m].mean():8.0f} | {real[m].mean():8.0f} | "
              f"{np.mean(err[mh]):+8.0f} ({int(mh.sum()):5d}) | {lo:+8.0f} "
              f"({int(ml.sum()):5d}) | {cor:+.3f}")


def main():
    argv = sys.argv[1:]
    out = [a for a in argv if not a.startswith("--")]
    limit = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else None
    jobs = int(argv[argv.index("--jobs") + 1]) if "--jobs" in argv else 20
    res = load(out, limit, jobs)
    cap, games, capped, all_rows, lines, high, err, pred, real = report(res)
    print()
    (lo, hi), nn = boot(games, cap)
    print(f"  95% bootstrap (games, {RESAMPLES}, seed {SEED}): {lo:+.0f} .. {hi:+.0f} "
          f"(n {nn})")
    print(f"  raw (unmatched) difference: {err[high].mean() - err[~high].mean():+.0f}")
    d, _ = matched(lines, high, err, cap)
    capped_read(capped, cap)
    bands_read(lines, high, err, pred, real)
    print()
    print(f"mean max height {st.mean(r[4] for r in all_rows):.1f} "
          f"| mean sum of heights {st.mean(r[5] for r in all_rows):.1f}")
    print()
    share = float(high.mean())
    run = d >= GATE_BIAS and lo > 0 and share >= GATE_SHARE
    print(f"GATE: bias {d:+.0f} (needs >= {GATE_BIAS:,.0f} and 95% low > 0); "
          f"high share {share:.3f} (needs >= {GATE_SHARE}); "
          f"=> {'RUN 048' if run else 'CLOSE 048 UNRUN'}")


if __name__ == "__main__":
    main()
