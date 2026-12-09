"""Post hoc, after the collapse trace: the piece sequence after each decisive decision.

    .venv/bin/python experiments/057-v18-calibration/collapse_sequences.py \\
        --trace runs/057/trace.json --out runs/057/sequences.json

For each game, play the guarded game up to its decisive batch, then use v36's rule from
that batch on. That is the trace's last branch to reach 130 lines. Compare it with the
guarded game piece by piece. Uses the trace's GPU cache, CPU only.
"""

import argparse
import base64
import json
from pathlib import Path
import sys

DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(DIRECTORY))
import collapse_trace as t  # noqa: E402

PIECES_AFTER = 40


def compare(seed: int, decisive: int, archived: dict) -> dict:
    guarded = base64.b64decode(archived["inputs"])

    def native_from_decisive(i, compact):
        return t.recorded_points(seed, i, compact) if i < decisive else t.shallow(compact)

    played, _ = t.play(seed, native_from_decisive)
    alternative = played["inputs"]
    ours, theirs = t.pieces_of(seed, guarded), t.pieces_of(seed, alternative)
    piece = t.label_batches(t._batches[seed], ours)[decisive]["piece"]
    window = range(piece, min(piece + PIECES_AFTER, len(ours), len(theirs)))
    sequence = {"guarded": "".join(ours[j]["piece"] for j in window),
                "native": "".join(theirs[j]["piece"] for j in window)}
    return {"seed": seed, "decisive_batch": decisive, "decisive_piece": piece,
            "native_branch": {"score": played["score"], "lines": played["lines"]},
            "first_input_difference_frame":
                next(i for i, (a, b) in enumerate(zip(guarded, alternative)) if a != b),
            "first_piece_difference": next(
                (j for j in window if ours[j]["piece"] != theirs[j]["piece"]), None),
            "sequence": sequence,
            "i_pieces_in_next_30": {k: v[:30].count("I") for k, v in sequence.items()},
            "pieces": [{"piece": j, "guarded": {k: ours[j][k] for k in
                                                ("piece", "frame", "lines", "max_height")},
                        "native": {k: theirs[j][k] for k in
                                   ("piece", "frame", "lines", "max_height")}}
                       for j in window]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    trace = json.loads(args.trace.read_text(encoding="utf-8"))
    t.init_worker()
    archived = t.pilot_games()
    found = [compare(g["seed"], g["transitions"][-1], archived[g["seed"]])
             for g in trace["games"]]
    record = {"versions": t.offline.runner._record_versions(),
              "trace_sha256": t.g57.sha(args.trace), "cache_sha256": t.g57.sha(t.CACHE),
              "games": found}
    args.out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    for game in found:
        print(game["seed"], game["native_branch"], game["first_piece_difference"],
              game["i_pieces_in_next_30"], game["sequence"], flush=True)
