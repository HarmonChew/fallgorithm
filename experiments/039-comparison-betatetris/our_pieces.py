"""Piece statistics of the stored held-out record games (replayed on the engine, no agent),
with reference/gym_pieces.py's measures. Games differ in length, so compare the shares and
the rates per 1,000 pieces, not the longest gap. Run from the repo root:

    PYTHONPATH=src .venv/bin/python experiments/039-comparison-betatetris/our_pieces.py \
        experiments/039-comparison-betatetris/our-pieces.json
"""
import base64, gzip, json, sys
from multiprocessing import Pool
sys.path.insert(0, "experiments/039-comparison-betatetris/reference")
from block_stack_ai.engine import create_game
from block_stack_ai import experiment033 as e33, experiment029 as e29
import gym_pieces
ORDER = "TJZOSLI"

def seq(job):
    game, seed, inputs = job
    out, count = [], -1
    with create_game(**game, seed=seed) as g:
        state = g.state
        for mask in base64.b64decode(inputs):
            if state.phase == "active" and state.piece_count != count:
                count = state.piece_count
                out.append(ORDER.index(state.current_piece))
            state, _ = g.step(mask)
    return out

if __name__ == "__main__":
    res = {}
    for name, path, game in (("v36", "experiments/036-20hz-full-reteach/games/heldout-v36.json.gz", e33._frozen()[0]["game"]),
                             ("v39r", "experiments/031-v39-retuned-cap/games/heldout-v39r.json.gz", e29._frozen()[0]["game"])):
        eps = json.load(gzip.open(path, "rt"))["episodes"]
        with Pool(8) as p:
            seqs = p.map(seq, [(game, e["seed"], e["inputs"]) for e in eps])
        n = min(len(s) for s in seqs)
        full = gym_pieces.stats(seqs)  # unequal lengths: shares and rates per 1000 pieces still valid
        res[name] = {"game": game, "pieces_min": n, "pieces_total": sum(map(len, seqs)), "stats": full}
        print(name, json.dumps(res[name]))
    json.dump(res, open(sys.argv[1], "w"), indent=1)
