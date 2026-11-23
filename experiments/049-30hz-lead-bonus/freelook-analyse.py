"""Analysis for 049's free look: reads freelook-30hz.json.gz, prints every figure in
freelook.md with 95% bootstrap intervals (seed 20261123, 4,000 resamples). No games played.
  .venv/bin/python experiments/049-30hz-lead-bonus/freelook-analyse.py
"""
import gzip, json, random, statistics as st
from collections import Counter

CAP = 430
SRC = "experiments/049-30hz-lead-bonus/freelook-30hz.json.gz"


def lead_of(h):
    return h[0] - sum(h[1:]) / 9


def slope(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else float("nan")


def boot(xs, ys, n=4000, seed=20261123):
    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        pick = [rnd.randrange(len(xs)) for _ in xs]
        out.append(slope([xs[j] for j in pick], [ys[j] for j in pick]))
    out.sort()
    return out[int(0.025 * n)], out[int(0.975 * n)]


res = json.load(gzip.open(SRC, "rt"))
print(f"games {len(res)} | mean score {st.mean(r['score'] for r in res):.1f} "
      f"| mean lines {st.mean(r['lines'] for r in res):.2f} "
      f"| reach 330 {sum(r['lines'] >= 330 for r in res)} | at cap {sum(r['lines'] >= CAP for r in res)}")

r39 = [r for r in res if r["lines"] >= 330]
after = [min(r["lines"], CAP) - 330 for r in r39]
pts = [r["score"] - r["snaps"]["e330"]["score"] for r in r39]
clears = Counter()
for r in r39:
    clears.update({int(k): v for k, v in r["clears39"].items()})
lines39 = sum(k * v for k, v in clears.items())
print(f"reach 330 {len(r39)} | lines after 330 mean {st.mean(after):.2f} median {st.median(after)} "
      f"max {max(after)} | points after 330 mean {st.mean(pts):.0f}")
print(f"points/line 39+ {st.mean(pts) / st.mean(after):.0f} | clears at 39+ {dict(sorted(clears.items()))} "
      f"| Tetris share of lines {clears[4] * 4 / lines39:.3f}")

lead330 = [lead_of(r["snaps"]["e330"]["h"]) for r in r39]
s_l, s_p = slope(lead330, after), slope(lead330, pts)
lo_l, hi_l = boot(lead330, after)
lo_p, hi_p = boot(lead330, pts)
print(f"mean lead at 330 {st.mean(lead330):+.2f} rows")
print(f"slope at e330: lines/row {s_l:+.3f} (95% {lo_l:+.3f}..{hi_l:+.3f}) "
      f"| points/row {s_p:+.0f} (95% {lo_p:+.0f}..{hi_p:+.0f}) "
      f"| r(lines) {st.correlation(lead330, after):+.3f} r(points) {st.correlation(lead330, pts):+.3f}")
print(f"censored at cap {sum(r['lines'] >= CAP for r in r39) / len(r39):.1%} of the 330 games")

both = [r for r in r39 if "e400" in r["snaps"]]
if both:
    d = [lead_of(r["snaps"]["e400"]["h"]) - lead_of(r["snaps"]["e330"]["h"]) for r in both]
    print(f"alive at 330 and 400: {len(both)} | lead "
          f"{st.mean(lead_of(r['snaps']['e330']['h']) for r in both):+.2f} -> "
          f"{st.mean(lead_of(r['snaps']['e400']['h']) for r in both):+.2f} "
          f"| mean change {st.mean(d):+.2f}")

dead = [r for r in res if r["lines"] < CAP]
print(f"deaths {len(dead)} | before 330 {sum(r['lines'] < 330 for r in dead)} "
      f"| 400-429 {sum(400 <= r['lines'] < 430 for r in dead)}")
d40 = [r for r in dead if 400 <= r["lines"] < 430]
lowcol = [min(r["last"][0]) for r in d40]
print(f"deaths 400-429: {len(d40)} | min column <=2 rows {sum(v <= 2 for v in lowcol) / len(d40):.1%} "
      f"| <=3 {sum(v <= 3 for v in lowcol) / len(d40):.1%} "
      f"| argmin column {dict(sorted(Counter(r['last'][0].index(min(r['last'][0])) for r in d40).items()))}")
print("mean heights at those deaths: " + " ".join(f"{st.mean(r['last'][0][c] for r in d40):.1f}" for c in range(10)))

# censoring check: does the 100-line ceiling hide a conversion among the games that survive?
live = [r for r in r39 if r["lines"] >= CAP]
dying = [r for r in r39 if r["lines"] < CAP]
print(f"\nlead at 330, games at cap {len(live)} vs dying {len(dying)}: "
      f"{st.mean(lead_of(r['snaps']['e330']['h']) for r in live):+.2f} vs "
      f"{st.mean(lead_of(r['snaps']['e330']['h']) for r in dying):+.2f} rows")
ld = [lead_of(r["snaps"]["e330"]["h"]) for r in dying]
ad = [r["lines"] - 330 for r in dying]
pd_ = [r["score"] - r["snaps"]["e330"]["score"] for r in dying]
lo2, hi2 = boot(ld, ad)
lo3, hi3 = boot(ld, pd_)
print(f"dying games only ({len(dying)}): lines/row {slope(ld, ad):+.3f} (95% {lo2:+.3f}..{hi2:+.3f}) "
      f"| points/row {slope(ld, pd_):+.0f} (95% {lo3:+.0f}..{hi3:+.0f})")
print(f"038's causal factor at 20 Hz (0.8 lines a row) at 30 Hz's 5,693 pts/line: "
      f"{0.8 * 5693:+.0f} points a row")

# the well's shape at 330 vs 400: does the hole survive to where the deaths are?
for key in ("e300", "e315", "e320", "e330", "e400"):
    sub = [r["snaps"][key]["h"] for r in res if key in r["snaps"]]
    depth = [h[0] - (h[1] + h[2]) / 2 for h in sub]
    print(f"{key}: n {len(sub)} heights " + " ".join(f"{st.mean(h[c] for h in sub):4.1f}" for c in range(10))
          + f" | col0 depth vs cols 1-2 {st.mean(depth):+.2f} | share depth >=4 {sum(d >= 4 for d in depth) / len(depth):.1%}")
d40h = [r["last"][0] for r in d40]
dep40 = [h[0] - (h[1] + h[2]) / 2 for h in d40h]
print(f"deaths 400-429: col0 depth vs cols 1-2 {st.mean(dep40):+.2f} | share >=4 {sum(d >= 4 for d in dep40) / len(dep40):.1%}")

# ---- pricing: what one row of lead is worth at 30 Hz, by four readings ----
P20_AFTER330 = 5175 / 2.97          # 038's v36: points a line after 330 at 20 Hz
P30_AFTER330 = st.mean(pts) / st.mean(after)
CAUSAL_LINES = (3.86 - 2.97) / 1.30  # 038 t315_a: lines after 330 per row, causal
print(f"\npoints a line after 330: 20 Hz {P20_AFTER330:.0f} | 30 Hz {P30_AFTER330:.0f} "
      f"(ratio {P30_AFTER330 / P20_AFTER330:.2f})")
print(f"038's causal conversion in lines: {CAUSAL_LINES:+.3f} lines a row (t315_a, 20 Hz)")
readings = {
    "A all 486 games, correlational": s_p,
    "B dying games only, correlational": slope([lead_of(r["snaps"]["e330"]["h"]) for r in dying],
                                               [r["score"] - r["snaps"]["e330"]["score"] for r in dying]),
    "C 038's causal lines x 30 Hz pts/line": CAUSAL_LINES * P30_AFTER330,
    "D 038's causal points a row, rescaled": 3000 / 1.30 * P30_AFTER330 / P20_AFTER330,
}
ARMS = (("t315_a", 1.30, 13800), ("t300_a", 2.40, 50800))
print("\nnet points a game = rows built x value of a row - cost before 330 (20 Hz costs)")
print(f"{'reading':42s} {'pts/row':>9s} {'rows for +15k':>14s} " + " ".join(f"{a:>9s}" for a, _, _ in ARMS))
for name, v in readings.items():
    print(f"{name:42s} {v:+9.0f} {15000 / v:14.2f} " + " ".join(f"{rows * v - cost:+9.0f}" for _, rows, cost in ARMS))
