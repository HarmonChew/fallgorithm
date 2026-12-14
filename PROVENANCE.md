# Release provenance

The public names describe each agent’s tap limit. The identifiers below connect the five released files to their original training and measurement records. The research archive is pinned to [87487f0](https://github.com/HarmonChew/fallgorithm-research/tree/87487f0ac20403bc07066af93dce0b8bf9b3763d).

| Release name | Runner | Research identifier | Training records |
|---|---|---|---|
| Fallgorithm 20Hz | `20hz` | `v36` | [Early and middle](https://github.com/HarmonChew/fallgorithm-research/tree/87487f0ac20403bc07066af93dce0b8bf9b3763d/experiments/036-20hz-full-reteach), stage 2 sweep 2 and stage 3 sweep 1 |
| Fallgorithm 30Hz | `30hz` | `d3v18` | [Early](https://github.com/HarmonChew/fallgorithm-research/tree/87487f0ac20403bc07066af93dce0b8bf9b3763d/experiments/032-v18-search-taught), sweep 9, and [middle](https://github.com/HarmonChew/fallgorithm-research/tree/87487f0ac20403bc07066af93dce0b8bf9b3763d/experiments/030-v29-search-taught), sweep 8 |

Both use the [same late network](https://github.com/HarmonChew/fallgorithm-research/tree/87487f0ac20403bc07066af93dce0b8bf9b3763d/experiments/031-v39-retuned-cap), sweep 5. The five SHA-256 hashes in [training records](training/sweeps.json) identify the original binary files regardless of their release names. Some training runs used modified working trees. The final weights and outcomes are verifiable. Byte-identical retraining from scratch is not guaranteed.

## Evaluation

The [held-out outcomes](bench/heldout.json) follow the original 1,000-seed order. [Verification](bench/verification.json) covers the first 28 seeds per agent. Only the original 20 Hz records included controller inputs for the entire set. The 30 Hz input digests in the verification file come from recomputing the games.

The two [comparison CSVs](docs/static/data/) contain 2,000 games each. The [figure data](docs/static/data/summary.json) retains the final comparison, including the shares of lines cleared four at a time by level. The original benchmark and per-level statistics come from [BetaTetris](https://betatetris.github.io/btpg/stats/) and its [recorded derivation](https://github.com/HarmonChew/fallgorithm-research/tree/87487f0ac20403bc07066af93dce0b8bf9b3763d/experiments/039-comparison-betatetris/reference). The [research archive](https://github.com/HarmonChew/fallgorithm-research) contains the detailed data pipeline.

## Replay selection

Both [replay inputs](docs/static/data/games.json) come from [Block Stack Arena](https://github.com/HarmonChew/block-stack-web/tree/3e646dbc78be9e8b7133541a87ae4d198e6f4680/public/bots/18). Across the 100 seeds common to the Master and Fallgorithm recordings at level 18, seed 58643 minimizes the sum of the absolute distances from the 20 Hz and 30 Hz comparison means. The timing of inputs affects later pieces. These two illustrative games do not establish the benchmark averages.
