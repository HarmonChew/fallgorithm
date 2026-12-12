"""Experiment 058's table: each clock-running arm against the paused record games on the
same seeds (paired by seed, 95% bootstrap interval, 10,000 resamples, RNG seed 58).

    python experiments/058-real-time/analyse.py runs/058 > experiments/058-real-time/result.json
"""
import json
import random
import sys
from pathlib import Path

runs = Path(sys.argv[1])
rows = []
for name in ("paused.jsonl", "games.jsonl", "games-browser.jsonl"):
    path = runs / name
    if path.exists():
        rows += [json.loads(line) for line in path.read_text().splitlines()]


def arm_key(r):
    return r["arm"] if r["arm"].count(":") == 3 else r["arm"] + ":0"


by_arm: dict[str, dict[int, dict]] = {}
for r in rows:
    by_arm.setdefault(arm_key(r), {})[r["seed"]] = r


def ci(diffs):
    rng = random.Random(58)
    n = len(diffs)
    means = sorted(sum(rng.choice(diffs) for _ in range(n)) / n for _ in range(10_000))
    return round(means[249]), round(means[9_749])


out = {"experiment": "058-real-time", "arms": {}}
for arm, games in sorted(by_arm.items()):
    netset, clock, reaction, slow = arm.split(":")
    base = by_arm[f"{netset}:paused:18:0"]
    seeds = sorted(games)
    scores = [games[s]["score"] for s in seeds]
    entry = {
        "games": len(seeds),
        "mean_score": round(sum(scores) / len(scores)),
        "mean_lines": round(sum(games[s]["lines"] for s in seeds) / len(seeds), 1),
        "reached_cap": sum(games[s]["lines"] >= 430 for s in seeds),
    }
    if clock == "running":
        diffs = [games[s]["score"] - base[s]["score"] for s in seeds]
        entry["vs_paused"] = {"mean": round(sum(diffs) / len(diffs)), "ci95": ci(diffs),
                              "higher": sum(d > 0 for d in diffs), "lower": sum(d < 0 for d in diffs)}
        bands = {}
        for b in ("18", "19-28", "29-38", "39+"):
            tot = {k: sum(games[s]["bands"][b][k] for s in seeds) for k in
                   ("pieces", "searches", "late_commits", "idle_frames", "adjusts", "adjusts_dropped")}
            if not tot["pieces"]:
                continue
            ms = sum(games[s]["bands"][b]["ms_mean"] * games[s]["bands"][b]["searches"] for s in seeds)
            react = sum(games[s]["bands"][b]["reaction_frames_mean"] * games[s]["bands"][b]["adjusts"]
                        for s in seeds)
            bands[b] = {
                "pieces": tot["pieces"],
                "search_ms_mean": round(ms / max(1, tot["searches"]), 1),
                "late_commit_share": round(tot["late_commits"] / tot["pieces"], 3),
                "idle_frames_per_late_commit": round(tot["idle_frames"] / max(1, tot["late_commits"]), 1),
                "adjust_applied_share": round(tot["adjusts"] / tot["pieces"], 3),
                "adjust_dropped_share": round(tot["adjusts_dropped"] / tot["pieces"], 3),
                "preview_used_at_frame_mean": round(react / max(1, tot["adjusts"]), 1),
            }
        entry["bands"] = bands
    out["arms"][arm] = entry
print(json.dumps(out, indent=1))
