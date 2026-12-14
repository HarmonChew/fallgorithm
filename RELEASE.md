# Fallgorithm v1.0

The final release includes both agents, five small networks, a CPU runner, training and evaluation tools, all 4,000 comparison scores and an interactive paper with a side-by-side replay.

- Fallgorithm 20Hz averaged **1,928,637 points**, 48,795 above BetaTetris Normal/high.
- Fallgorithm 30Hz averaged **2,580,785 points**, 118,546 above the same setting at 30 Hz.

The game clock pauses during search. Both agents wait 18 frames to use the next-piece preview. The projects used independent game samples and slightly different input rules and piece generators.

[Read the paper](https://harmonchew.github.io/fallgorithm/) · [Play live](https://block-stack-web.harmonchew.dev/) · [Run the checks](REPRODUCE.md) · [Research archive](https://github.com/HarmonChew/fallgorithm-research)

Download `Fallgorithm.pdf` for print or open `Fallgorithm.html` in a recent browser for offline reading. The paper includes interactive charts, score downloads and recorded games. Live play and links to external sources need an internet connection.
