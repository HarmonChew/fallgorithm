"""Gate one Experiment 039 comparison row set.

Every row must carry the committed seeds file's sha256, a clean committed fallgorithm
and engine, the format's tap interval with the spacing check passed, and clear counts
that weight back to `lines` both overall and per band. Prints the mean and every
rejected row; exits 1 if any row is rejected.

usage: gate_comparison.py <jsonl> <20|30>
"""
import json
import statistics
import sys

# sha256 of experiments/register/comparison-seeds.json (commit 6ac7b02)
SEEDS_SHA = "cdf86c0ab54435a52f73a34ec94577dc678da723f41038115c778c9305fe89a8"
INTERVAL = {20: 3, 30: 2}
WEIGHT = {"single": 1, "double": 2, "triple": 3, "tetris": 4}


def weighted(clears):
    return sum(WEIGHT[k] * v for k, v in clears.items())


def gate(path, hz):
    with open(path) as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    rejected = []
    for row in rows:
        why = []
        if row["seeds_file_sha256"] != SEEDS_SHA:
            why.append("seeds %s" % row["seeds_file_sha256"][:8])
        for name in ("fallgorithm", "engine"):
            v = row["versions"][name]
            if v["dirty"] or v.get("kind") != "committed":
                why.append("%s %s dirty=%s" % (name, v["commit"][:7], v["dirty"]))
        if row["tap_hz"] != hz:
            why.append("tap_hz %s" % row["tap_hz"])
        check = row["tap_check"]
        if not check.get("passed") or check.get("interval_frames") != INTERVAL[hz]:
            why.append("tap_check %s" % check)
        if weighted(row["clears"]) != row["lines"]:
            why.append("clears %d != lines %d" % (weighted(row["clears"]), row["lines"]))
        band = sum(weighted(c) for c in row["band_clears"].values())
        if band != row["lines"]:
            why.append("band_clears %d != lines %d" % (band, row["lines"]))
        if why:
            rejected.append((row["seed"], why))
    scores = [r["score"] for r in rows]
    print(path)
    print("  rows %d  mean %s  sd %s  min %d  max %d"
          % (len(rows), format(statistics.mean(scores), ",.0f"),
             format(statistics.pstdev(scores), ",.0f"), min(scores), max(scores)))
    print("  fallgorithm %s  engine %s  library %s  tap_hz %s"
          % (sorted({r["versions"]["fallgorithm"]["commit"][:7] for r in rows}),
             sorted({r["versions"]["engine"]["commit"][:7] for r in rows}),
             sorted({json.dumps(r["library"], sort_keys=True) for r in rows}),
             sorted({r["tap_hz"] for r in rows})))
    print("  rejected %d" % len(rejected))
    for seed, why in rejected[:10]:
        print("    seed %s: %s" % (seed, "; ".join(why)))
    return not rejected


if __name__ == "__main__":
    sys.exit(0 if gate(sys.argv[1], int(sys.argv[2])) else 1)
