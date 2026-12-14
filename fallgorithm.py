"""Run the two final Fallgorithm agents and check recorded games."""
import argparse
import csv
import hashlib
import json
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from block_stack_ai import native
from block_stack_ai.native import Limits

CONFIG = json.loads((ROOT / "bench/settings.json").read_text())
AGENTS = CONFIG["agents"]


def check_taps(inputs, interval):
    """A new shift or rotation must respect its own release timer."""
    last = {3: -interval, 24: -interval}
    previous = 0
    for frame, mask in enumerate(inputs):
        for kind in last:
            if mask & ~previous & kind:
                if frame - last[kind] < interval:
                    raise ValueError(f"tap spacing violation at frame {frame}")
                last[kind] = frame
        previous = mask


def play(agent, seed):
    if not 0 <= seed <= 65535:
        raise ValueError("use a 16-bit seed")
    spec = AGENTS[agent]
    nets = {k: (ROOT / "weights" / v).read_bytes() for k, v in spec["weights"].items()}
    limits = Limits(tap_hz=spec["hz"], reaction_ms=300)
    result, _ = native.play_game(
        nets["early"], CONFIG["game"], seed, mid=nets["mid"], mid_from_lines=230,
        late=nets["late"], late_from_lines=320,
        line_cap=CONFIG["line_cap"], frame_cap=CONFIG["frame_cap"],
        limits=limits, explore_seed=seed,
        **CONFIG["search"])
    inputs = result.pop("inputs")
    check_taps(inputs, limits.tap_interval)
    return dict(agent=agent, seed=seed, inputs_sha256=hashlib.sha256(inputs).hexdigest(), **result)


def records(agent, dataset):
    if dataset == "heldout":
        return json.loads((ROOT / "bench/heldout.json").read_text())[agent]
    hz = AGENTS[agent]["hz"]
    path = ROOT / f"docs/static/data/comparison-{hz}hz.csv"
    with path.open(newline="") as handle:
        return [{k: int(row[k]) for k in ("seed", "score", "lines", "level")}
                | {"stopping_reason": row["stopping_reason"]} for row in csv.DictReader(handle)]


def differences(expected, actual):
    return {key: (value, actual.get(key)) for key, value in expected.items()
            if actual.get(key) != value}


def verify(agents, dataset, count, jobs):
    cases = []
    for agent in agents:
        rows = records(agent, dataset)
        if not 1 <= count <= len(rows) or len(set(r["seed"] for r in rows)) != len(rows):
            raise ValueError(f"need 1 to {len(rows)} unique {dataset} games per agent")
        cases.extend((agent, row) for row in rows[:count])
    scores = {agent: [] for agent in agents}
    failures = 0
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        tasks = {pool.submit(play, agent, row["seed"]): (agent, row) for agent, row in cases}
        for task in as_completed(tasks):
            agent, row = tasks[task]
            result = task.result()
            diff = differences(row, result)
            failures += bool(diff)
            scores[agent].append(result["score"])
            print(json.dumps(dict(result, differences=diff)), flush=True)
    for agent, values in scores.items():
        print(f"{agent}: {len(values)} games, mean {statistics.mean(values):,.2f}", file=sys.stderr)
    print(f"{len(cases) - failures}/{len(cases)} matched", file=sys.stderr)
    return int(failures != 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    one = commands.add_parser("play", help="play a headless game and print its result")
    one.add_argument("agent", choices=AGENTS)
    one.add_argument("seed", type=int)
    batch = commands.add_parser("verify", help="replay a prefix of a frozen seed list")
    batch.add_argument("--agent", choices=AGENTS)
    batch.add_argument("--dataset", choices=("heldout", "comparison"), default="heldout")
    batch.add_argument("--count", type=int, default=1, help="games per agent")
    batch.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    if args.action == "play":
        print(json.dumps(play(args.agent, args.seed), indent=2))
        return 0
    return verify([args.agent] if args.agent else list(AGENTS), args.dataset, args.count, args.jobs)


if __name__ == "__main__":
    raise SystemExit(main())
