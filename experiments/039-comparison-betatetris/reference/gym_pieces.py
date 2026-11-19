"""Piece statistics of TetrisGYM's seeded RNG (betatetris-tablebase python/evaluate.py
RNGGym, copied) on BetaTetris's 5,001 seeds, against the ideal NES transition chain
(kTransitionProb in src/game.h). No game is played.

    python3 -I gym_pieces.py <short-stats.zip> <out.json>
"""
import csv, io, json, random, sys, zipfile

PIECES = 1100  # more than any 430-line game uses (1,075 + the board)


class RNGGym:
    def __init__(self, seed):
        self.prev = -1
        self.seed = (seed >> 8) & 0xffff
        self.cnt = seed & 0xff
        self.iters = self.cnt >> 4
        if self.iters == 0:
            self.iters = 16
        self.iters += 3

    def advance(self):
        bit = ((self.seed >> 1) ^ (self.seed >> 9)) & 1
        self.seed = (self.seed >> 1) | (bit << 15)

    def spawn(self):
        for _ in range(self.iters):
            self.advance()
        self.cnt = (self.cnt + 1) & 255
        ind = ((self.seed >> 8) + self.cnt) & 7
        if ind == 7 or ind == self.prev:
            self.advance()
            ind = (((self.seed >> 8) & 7) + [2, 7, 8, 10, 11, 14, 18, 0][self.prev]) % 7
        self.prev = ind
        return ind


# T J Z O S L I, rows current, columns next (src/game.h kTransitionProbInt)
MARKOV = [[1, 5, 6, 5, 5, 5, 5], [6, 1, 5, 5, 5, 5, 5], [5, 6, 1, 5, 5, 5, 5],
          [5, 5, 5, 2, 5, 5, 5], [5, 5, 5, 5, 2, 5, 5], [6, 5, 5, 5, 5, 1, 5],
          [5, 5, 5, 5, 6, 5, 1]]
I = 6


def stats(sequences):
    n = sum(len(s) for s in sequences)
    i_share = sum(s.count(I) for s in sequences) / n
    gaps, longest = [], []
    for s in sequences:
        last, worst = -1, 0
        for k, p in enumerate(s):
            if p == I:
                gaps.append(k - last - 1)
                worst = max(worst, k - last - 1)
                last = k
        longest.append(max(worst, len(s) - last - 1))
    repeats = sum(a == b for s in sequences for a, b in zip(s, s[1:])) / (n - len(sequences))
    longest.sort()
    return {"sequences": len(sequences), "pieces_each": len(sequences[0]),
            "i_share": i_share, "repeat_share": repeats,
            "i_gaps_13_or_more_per_1000_pieces": 1000 * sum(g >= 13 for g in gaps) / n,
            "i_gaps_20_or_more_per_1000_pieces": 1000 * sum(g >= 20 for g in gaps) / n,
            "longest_i_gap_mean": sum(longest) / len(longest),
            "longest_i_gap_p50": longest[len(longest) // 2],
            "longest_i_gap_p99": longest[int(0.99 * len(longest))]}


def main(zip_path, out_path):
    with zipfile.ZipFile(zip_path) as z:
        rows = list(csv.reader(io.TextIOWrapper(z.open("normal/20hz-18-high.csv"), encoding="ascii")))
    seeds = [int(r[0]) for r in rows]
    gym = []
    for seed in seeds:
        rng = RNGGym(seed)
        gym.append([rng.spawn() for _ in range(PIECES)])
    r = random.Random(39)
    markov = []
    for _ in seeds:
        p, seq = r.randrange(7), []
        for _ in range(PIECES):
            seq.append(p)
            p = r.choices(range(7), weights=MARKOV[p])[0]
        markov.append(seq)
    out = {"gym_on_betatetris_seeds": stats(gym), "ideal_nes_chain_simulated": stats(markov),
           "iters_per_piece_counts": {k: sum(1 for s in seeds if (((s & 0xff) >> 4) or 16) + 3 == k)
                                      for k in range(4, 20)}}
    with open(out_path, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
