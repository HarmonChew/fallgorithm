"""Free look for 049: at 30 Hz, does column 0's lead over the well convert into lines and
points after 330 lines? 031's 500 stored development games replayed; no games played.

This repeats 038's free look (experiments/038-level39-20hz/freelook/entry_columns.py) on
30 Hz games, where a game that reaches 330 lines has ~77 lines left instead of ~3.

Run from the repository root:
  PYTHONPATH=src .venv/bin/python experiments/049-30hz-lead-bonus/freelook-30hz.py out.json.gz
"""
import base64, gzip, json, statistics as st, sys
from collections import Counter, defaultdict
from multiprocessing import Pool

from block_stack_ai import experiment033 as e33, experiment035 as e35, wellplan
from block_stack_ai.engine import create_game
from block_stack_ai.pathaware import grid_columns

GAMES = "experiments/031-v39-retuned-cap/games/development-v39r.json.gz"
ENTRIES = (("e300", 300), ("e315", 315), ("e320", 320), ("e330", 330), ("e400", 400))
CAP = 430


def job(a):
    seed, inputs = a
    frozen = e33._frozen()[0]
    count, snaps, last, clears, points = -1, {}, None, Counter(), Counter()
    with create_game(**frozen["game"], seed=seed) as game:
        state = game.state
        before, before_score = state.lines, state.score
        for mask in inputs:
            if state.phase == "active" and state.piece_count != count:
                count = state.piece_count
                if state.lines > before and before >= 330:
                    clears[state.lines - before] += 1
                    points[state.lines - before] += state.score - before_score
                before, before_score = state.lines, state.score
                h = e35._heights(grid_columns(wellplan.visible_grid(state.board)))
                for key, lo in ENTRIES:
                    if key not in snaps and state.lines >= lo:
                        snaps[key] = {"h": list(h), "score": state.score, "lines": state.lines}
                last = (list(h), state.stats.current_i_drought)
            state, _ = game.step(mask)
        if state.lines > before and before >= 330:
            clears[state.lines - before] += 1
            points[state.lines - before] += state.score - before_score
        return {"seed": seed, "lines": state.lines, "score": state.score, "snaps": snaps,
                "last": last, "clears39": dict(clears), "points39": dict(points)}


def heights(rows):
    return " ".join(f"{sum(h[c] for h in rows) / len(rows):.1f}" for c in range(10))


def lead_of(h):
    return h[0] - sum(h[1:]) / 9


def slope(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else float("nan")


if __name__ == "__main__":
    eps = json.load(gzip.open(GAMES, "rt"))["episodes"]
    with Pool(28) as p_:
        res = p_.map(job, [(int(e["seed"]), base64.b64decode(e["inputs"])) for e in eps], chunksize=4)
    json.dump(res, gzip.open(sys.argv[1], "wt"))

    print(f"games {len(res)} | mean score {st.mean(r['score'] for r in res):.1f} "
          f"| mean lines {st.mean(r['lines'] for r in res):.2f} "
          f"| reach 330 {sum(1 for r in res if r['lines'] >= 330)} "
          f"| at cap {sum(1 for r in res if r['lines'] >= CAP)}")
    for key, lo in ENTRIES:
        hs = [r["snaps"][key]["h"] for r in res if key in r["snaps"]]
        print(f"{key}: {len(hs)} games | mean heights {heights(hs)} "
              f"| mean lead {st.mean(lead_of(h) for h in hs):+.2f}")

    r39 = [r for r in res if r["lines"] >= 330]
    after = [min(r["lines"], CAP) - 330 for r in r39]
    pts = [r["score"] - r["snaps"]["e330"]["score"] for r in r39]
    clears = Counter()
    for r in r39:
        clears.update({int(k): v for k, v in r["clears39"].items()})
    print(f"\nreach 330: {len(r39)} | lines after 330 mean {st.mean(after):.2f} "
          f"median {st.median(after)} max {max(after)} | points after 330 mean {st.mean(pts):.0f}")
    print(f"clears by size at 39+: {dict(sorted(clears.items()))} "
          f"| Tetris share of lines {clears[4] * 4 / sum(k * v for k, v in clears.items()):.3f}")

    print("\nlead -> lines after 330 / points after 330, fitted at each entry")
    for key, lo in ENTRIES:
        sub = [r for r in r39 if key in r["snaps"]]
        lead = [lead_of(r["snaps"][key]["h"]) for r in sub]
        la = [min(r["lines"], CAP) - 330 for r in sub]
        pa = [r["score"] - r["snaps"]["e330"]["score"] for r in sub]
        print(f"  {key}: n {len(sub)} mean lead {st.mean(lead):+.2f} "
              f"| slope lines/row {slope(lead, la):+.3f} | slope points/row {slope(lead, pa):+.0f} "
              f"| r(lines) {st.correlation(lead, la):+.3f} r(points) {st.correlation(lead, pa):+.3f}")

    lead = [lead_of(r["snaps"]["e330"]["h"]) for r in r39]
    by = defaultdict(list)
    for d, a, q in zip(lead, after, pts):
        by[max(-3, min(4, round(d)))].append((a, q, abs(d - round(d))))
    print("\nlead at 330 (rounded, clamped) -> games, lines after 330, points after 330")
    for d in sorted(by):
        v = by[d]
        print(f"  {d:+d}: {len(v):4d} games | {st.mean(x[0] for x in v):.2f} lines "
              f"| {st.mean(x[1] for x in v):.0f} points")

    s, sp = slope(lead, after), slope(lead, pts)
    print(f"\nWHAT A ROW OF LEAD IS WORTH AT 30 Hz (fitted on {len(r39)} games reaching 330):")
    for rows in (1.0, 1.3, 3.0):
        print(f"  {rows} rows = {rows * s:+.2f} lines and {rows * sp:+.0f} points a game")
    print(f"  mean lead at 330 today: {st.mean(lead):+.2f} rows")
