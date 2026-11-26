"""053: play d3v18 on the first 200 probe B seeds to get their inputs (041's rows dropped them).

    PYTHONPATH=src .venv/bin/python experiments/053-reaction-commit/play30.py --jobs 20

Each game goes through experiment041._game(seed, "d3v18") on the current library and must end
on the score, lines and final state hash stored in runs/041/b_d3v18.jsonl (predeclared.md,
fidelity check 3). Inputs go to runs/053/d3v18-B.jsonl (one JSON row a game, base64 inputs).
"""
from __future__ import annotations

import argparse
import base64
import json
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs" / "053" / "d3v18-B.jsonl"
GAMES = 200


def seeds() -> list[int]:
    return json.loads((ROOT / "runs" / "041" / "probe_b_seeds.json").read_text())["seeds"][:GAMES]


def stored() -> dict[int, dict]:
    rows = [json.loads(l) for l in (ROOT / "runs" / "041" / "b_d3v18.jsonl").read_text().splitlines()]
    return {r["seed"]: r for r in rows}


def _play(seed: int) -> dict:
    from block_stack_ai import experiment041 as e41
    played = e41._game(seed, "d3v18")
    return {"seed": seed, "score": played["score"], "lines": played["lines"],
            "final_state_hash": played["final_state_hash"],
            "inputs": base64.b64encode(played["inputs"]).decode("ascii")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=20)
    a = ap.parse_args()
    ref = stored()
    done = set()
    if OUT.exists():
        done = {json.loads(l)["seed"] for l in OUT.read_text().splitlines()}
    todo = [s for s in seeds() if s not in done]
    with Pool(a.jobs) as pool, OUT.open("a") as out:
        for row in pool.imap_unordered(_play, todo):
            want = ref[row["seed"]]
            ok = (row["score"], row["lines"], row["final_state_hash"]) == \
                 (want["score"], want["lines"], want["final_state_hash"])
            row["matches_stored"] = ok
            out.write(json.dumps(row) + "\n")
            out.flush()
            print(row["seed"], row["score"], row["lines"], "ok" if ok else "MISMATCH", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
