# Fallgorithm

Fallgorithm is an AI for classic NES Tetris. It works out where a piece can land under a tap limit, looks ahead up to three unknown pieces and uses small neural networks to estimate future points. It runs on one CPU core per game.

[Read the interactive paper](https://harmonchew.github.io/fallgorithm/) · [Read the PDF](docs/Fallgorithm.pdf) · [Play or watch live](https://block-stack-web.harmonchew.dev/) · [Reproduce the results](REPRODUCE.md) · [Research archive](https://github.com/HarmonChew/fallgorithm-research)

## Results

Each agent played 2,000 comparison games. Most of the advantage came from level 29 onward, when pieces fall at least one row per frame.

| Agent | Scores | Mean score | BetaTetris Normal/high | Difference with 95% interval |
|---|---|---:|---:|---:|
| Fallgorithm 20Hz | [CSV](docs/static/data/comparison-20hz.csv) | 1,928,637 | 1,879,842 | +48,795 (+36,860 to +60,725) |
| Fallgorithm 30Hz | [CSV](docs/static/data/comparison-30hz.csv) | 2,580,785 | 2,462,239 | +118,546 (+103,835 to +132,829) |

Both agents start at level 18. They must wait about 300 ms before using the preview of the next piece. Gravity doubles at level 39 and play stops at 430 or more lines. The benchmark pauses the clock while the agent thinks. BetaTetris v1.0.0 used 5,001 games per setting with a different randomizer and slightly different input rules. Those differences could affect the scores.

On a separate set of 1,000 held-out games, Fallgorithm 20Hz averaged **1,915,044** and Fallgorithm 30Hz averaged **2,567,392**. The [verification records](bench/verification.json) cover the first 28 games per agent.

## Watch a game

Open [Live AI in Block Stack Arena](https://block-stack-web.harmonchew.dev/) to adjust tapping, reaction time and search depth while the agent plays. To compare both agents on the same starting seed locally, serve the paper and open [Watch a game](http://127.0.0.1:8000/#watch-the-agents-play).

```sh
python3 -m http.server --bind 127.0.0.1 -d docs 8000
```

## Run a game on CPU

From a fresh checkout of this repository on Linux, use Python 3.12+, Git, CMake 3.20+ and a C++20 compiler. The five network files are included. The commands below put the pinned game engine in a separate directory inside the ignored build folder.

```sh
sha256sum -c SHA256SUMS
git clone https://github.com/HarmonChew/block-stack.git .build/block-stack
git -C .build/block-stack checkout --detach 4d467820deb842bad3a1310b24fcfe9947f80292
BLOCK_STACK_ROOT="$PWD/.build/block-stack" python3 scripts/build_native.py
python3 fallgorithm.py play 20hz 61737
```

The example prints the final score, lines, state hashes and controller input digest. On the verified build, seed 61737 scores **1,651,380** over **331 lines**. A game typically takes several minutes. Use `python3 fallgorithm.py play 30hz 10636` for a 30 Hz game.

## Explore the method

- [Reachability](native/reach.hpp) finds every legal placement and the controller inputs that reach it.
- [Search](native/netsearch.hpp) uses the probabilities of future pieces to rank moves. Only the strongest candidates get the deepest search.
- [Training](training/README.md) teaches a network to estimate future points from the agent's own search. The agents use separate early and middle networks and share the late network.
- [Provenance](PROVENANCE.md) maps the released networks, replays and measurements to their sources.

## License and citation

Original code is licensed under [Apache 2.0](LICENSE). The original paper, Fallgorithm game data and weights are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [credits and third-party terms](NOTICE.md) and [citation metadata](CITATION.cff).
