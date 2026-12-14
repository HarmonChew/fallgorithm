"""Recompute both means and bootstrap intervals from the public release."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/static/data"


def difference(scores, reference):
    """Preserve the sampling order and percentile indices of the published estimates."""
    rng = np.random.default_rng(12)
    draws = []
    for _ in range(10):
        ids = rng.integers(0, len(scores), (1000, len(scores)))
        ours = scores[ids].mean(axis=1)
        theirs = rng.normal(reference["mean"], reference["se"], 1000)
        draws.append(ours - theirs)
    ordered = np.sort(np.concatenate(draws))
    return [scores.mean() - reference["mean"], ordered[250], ordered[9749]]


def check():
    reference = json.loads((ROOT / "bench/betatetris-18f.json").read_text())["settings"]
    heldout = json.loads((ROOT / "bench/heldout.json").read_text())
    summary = json.loads((DATA / "summary.json").read_text())["comparison"]
    comparison_seeds = None
    for hz, agent, record, comparison in [
        (20, "20hz", 1915044, (1928637, 48795, 36860, 60725)),
        (30, "30hz", 2567392, (2580785, 118546, 103835, 132829)),
    ]:
        history = heldout[agent]
        if len(history) != 1000 or len({game["seed"] for game in history}) != 1000:
            raise ValueError(f"{agent}: invalid held-out records")
        if round(sum(g["score"] for g in history) / 1000) != record:
            raise ValueError(f"{agent}: held-out mean changed")
        with (DATA / f"comparison-{hz}hz.csv").open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        seeds = [int(r["seed"]) for r in rows]
        if len(set(seeds)) != 2000 or len(rows) != 2000:
            raise ValueError(f"{agent}: expected 2,000 distinct games")
        if comparison_seeds is not None and comparison_seeds != seeds:
            raise ValueError("comparison seed lists differ")
        comparison_seeds = seeds
        for r in rows:
            if sum(int(r[f"points_{b}"]) for b in ("18", "19-28", "29-38", "39+")) != int(r["score"]):
                raise ValueError(f"{agent} seed {r['seed']}: band totals differ from score")
            lines = sum(i * int(r[k]) for i, k in enumerate(("singles", "doubles", "triples", "tetrises"), 1))
            if lines != int(r["lines"]):
                raise ValueError(f"{agent} seed {r['seed']}: clear counts differ from lines")
        scores = np.array([int(r["score"]) for r in rows], np.float64)
        key = f"{hz}hz/normal/high"
        best = max(v["mean"] for k, v in reference.items() if k.startswith(f"{hz}hz/"))
        if best != reference[key]["mean"]:
            raise ValueError(f"{key}: no longer the highest average")
        measured = [scores.mean(), *difference(scores, reference[key])]
        if tuple(round(x) for x in measured) != comparison:
            raise ValueError(f"{agent}: paper values differ from {measured}")
        figure = summary[str(hz)]
        observed = figure["summary"]
        opponent = figure["versus"][key]
        for band in ("18", "19-28", "29-38", "39+"):
            mean = sum(int(r[f"points_{band}"]) for r in rows) / len(rows)
            np.testing.assert_allclose(observed["bands"][band], mean)
            np.testing.assert_allclose(opponent["bands"][band], reference[key]["bands"][band])
        for percentile in (1, 5, 10, 50, 90, 99):
            name = f"p{percentile}"
            np.testing.assert_allclose(observed[name], np.percentile(scores, percentile))
            np.testing.assert_allclose(opponent[name], reference[key][name])
        for limit, field in ((330, "reach_level_39"), (430, "reach_430")):
            rate = sum(int(r["lines"]) >= limit for r in rows) / len(rows)
            np.testing.assert_allclose(figure[field], rate)
        gap = opponent["difference"]
        np.testing.assert_allclose(measured, [figure["summary"]["mean"], gap["mean"],
                                              gap["ci95_low"], gap["ci95_high"]], rtol=0, atol=1e-6)
        print(f"{agent} mean {measured[0]:,.0f}, lead {measured[1]:+,.0f} "
              f"(95% interval {measured[2]:+,.0f} to {measured[3]:+,.0f})")


if __name__ == "__main__":
    check()
