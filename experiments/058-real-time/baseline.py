"""The paused-clock games of the 20 seeds: the stored record games (041's d3v18 development
rows, 036's v36 development games), written as runs/058/paused.jsonl."""
import gzip, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
seeds = json.loads((ROOT / "experiments/register/seeds.json").read_text())["sets"]["development"][:20]
rows = []
d3 = {r["seed"]: r for r in map(json.loads, open(ROOT / "runs/041eval/development-d3v18.jsonl"))}
v36 = {e["seed"]: e["result"] for e in
       json.load(gzip.open(ROOT / "experiments/036-20hz-full-reteach/games/development-v36.json.gz"))["episodes"]}
for s in seeds:
    r = d3[s]; rows.append({"arm": "d3v18:paused:18", "seed": s, "score": r["score"], "lines": r["lines"],
                            "level": r["level"], "reason": r["stopping_reason"]})
    r = v36[s]; rows.append({"arm": "v36:paused:18", "seed": s, "score": r["score"], "lines": r["lines"],
                             "level": r["level"], "reason": r["stopping_reason"]})
(ROOT / "runs/058/paused.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
for arm in ("d3v18:paused:18", "v36:paused:18"):
    sc = [r["score"] for r in rows if r["arm"] == arm]
    print(arm, len(sc), sum(sc) / len(sc))
