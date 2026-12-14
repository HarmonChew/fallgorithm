# Reproduce Fallgorithm

Choose the check that answers your question. Replaying a saved input stream verifies the game engine. Running an agent recomputes its decisions. Calculating scores from the retained games checks the statistics without spending days on inference.

## 1. Check the files and replays

Use a clean release checkout on Linux. From the repository root, run the following with Python 3.12 or later, GNU coreutils and Node.js 24.

```sh
sha256sum -c SHA256SUMS
sha256sum -c bench/verified-sources.sha256
python3 -m unittest discover -s tests
node docs/static/js/check-games.mjs
```

Expect two replay matches on seed 58643. Fallgorithm 20Hz finishes with 1,909,760 points and 337 lines. Fallgorithm 30Hz finishes with 2,545,640 points and 409 lines. Each match checks the recorded score, lines, frame count and final state hash. The bundled WebAssembly engine comes from Block Stack at `4d46782`.

## 2. Recalculate the reported differences

```sh
python3 -m venv .venv
.venv/bin/python -m pip install numpy==2.5.4
.venv/bin/python scripts/check_results.py
```

The script checks the held-out averages against [the original outcomes](bench/heldout.json) and reads the 4,000 comparison games from [the paper's CSV files](docs/static/data/). It verifies each game's clear counts and score totals. The highest average for each tap limit in [the reference table](bench/betatetris-18f.json) is Normal/high.

For each of 10,000 trials, the script samples 2,000 Fallgorithm scores with replacement. It subtracts an independent draw from a normal distribution centered on the BetaTetris mean using its standard error. It reports the central 95% of those differences using the published percentile indices and random seed 12. The expected leads are +48,795 and +118,546 points.

The reference games and Fallgorithm games are independent. The intervals describe sampling variation. They cannot correct for differences in piece generation or movement rules.

## 3. Rerun the agents

Follow the [CPU build instructions](README.md#run-a-game-on-cpu) first. The Python runner uses only the standard library. It links the Block Stack core directly through the C++ library. A GPU and the engine's separate Python package are unnecessary for inference.

```sh
# One held-out game per agent
python3 fallgorithm.py verify

# First 28 per agent, four CPU workers
python3 fallgorithm.py verify --count 28 --jobs 4 > verification.jsonl

# Full held-out set, then the comparison set
python3 fallgorithm.py verify --count 1000 --jobs 4 > heldout.jsonl
python3 fallgorithm.py verify --dataset comparison --count 2000 --jobs 4 > comparison.jsonl
```

Add `--agent 20hz` or `--agent 30hz` to select one format. Counts are per agent. The program prints one JSON object per game in completion order and exits with an error if a recorded field differs. Match games by agent and seed. At the original measured speeds the full comparison takes about 260 CPU-hours.

For the held-out set, the runner compares score, lines, level, stopping reason and final state hash. Only the 20 Hz records include original input digests. [The release check](bench/verification.json) also records newly generated digests for 30 Hz. The comparison CSVs support checks of score, lines, level and stopping reason. They contain no hashes.

The native build uses host-specific vector instructions. Compiler and CPU differences can change floating-point rounding, which can change a close move and the rest of the game. Record the compiler, engine revision, processor and first affected seed when investigating a mismatch. Keep the reference data unchanged.

## 4. Rebuild the publication

Run the following from the release root to produce an offline interactive HTML file. The generator uses Marked to render the article, embeds Bulma, the figures, engine, controller streams and CSVs, and needs no server afterwards.

```sh
npm install --prefix .build/paper --ignore-scripts --no-save marked@12.0.2 bulma@0.9.4
NODE_PATH="$PWD/.build/paper/node_modules" node scripts/standalone.cjs .build/Fallgorithm.html
```

The [provenance guide](PROVENANCE.md) describes the source measurements and the selection of the two games. The [training guide](training/README.md) shows how to fit a candidate from a released network.
