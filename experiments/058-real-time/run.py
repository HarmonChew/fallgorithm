"""Experiment 058: play the record agents with the clock running (native/realtime.cpp).

    python experiments/058-real-time/run.py OUT.jsonl ARM [ARM ...] --games N --jobs J

Each ARM is format:clock:reaction:slow, e.g. d3v18:running:18:1. Seeds are the first N
of the register's development set. Rows already in OUT are skipped, so a stopped run
can be resumed.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BINARY = ROOT / ".build/realtime/fallgorithm_realtime"
NETS = ROOT.parent / "block-stack-arena/public/ai"
INTERVAL = {"d3v18": 2, "v36": 3}  # 30 Hz, 20 Hz


def seeds(n: int) -> list[int]:
    sets = json.loads((ROOT / "experiments/register/seeds.json").read_text())["sets"]
    return sets["development"][:n]


def play(arm: str, seed: int) -> dict:
    netset, clock, reaction, slow = arm.split(":")
    out = subprocess.run([str(BINARY), str(NETS), netset, str(seed), str(INTERVAL[netset]),
                          reaction, "3", clock, slow], check=True, capture_output=True, text=True)
    return {"arm": arm} | json.loads(out.stdout)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("arms", nargs="+")
    parser.add_argument("--games", type=int, default=20)
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    out = Path(args.out)
    done = set()
    if out.exists():
        done = {(r["arm"], r["seed"]) for r in map(json.loads, out.read_text().splitlines())}
    jobs = [(a, s) for s in seeds(args.games) for a in args.arms if (a, s) not in done]
    with ThreadPoolExecutor(args.jobs) as pool, out.open("a") as f:
        for future in as_completed([pool.submit(play, *job) for job in jobs]):
            row = future.result()
            f.write(json.dumps(row) + "\n")
            f.flush()
            print(row["arm"], row["seed"], row["score"], row["lines"], row["reason"], flush=True)


if __name__ == "__main__":
    main()
