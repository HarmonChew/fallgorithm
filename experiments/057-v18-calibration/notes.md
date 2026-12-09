# 057 · V18 replay audit and guarded frontier screen

**The guarded screen stopped at its pilot:** 22 of 24 guarded games
reached 130 lines against 24 of 24 for `v36` (stop rule: trail by two).
Two early collapses drove a −59,753 points/game paired difference; the
other 22 pairs gained +93,498 (diagnostic, post hoc).

**The replay audit reproduced 056b’s opening and identified a value-scale
failure.** On a board where none of the seven possible next pieces had a
legal move, the original correction raised the zero native backup to
**1,229,621 points**. The resulting score can make a failing branch
competitive with a playable board.

## Opening decisions

The [audit plan](audit-plan.md) fixed the four timing-pilot seeds from
probe A. Both archived episodes on each seed replayed with their recorded
outcomes. Feeding native V18 scores through the frontier callback
reproduced the first 256 `v36` inputs on each seed. Feeding the spatial
checkpoint through the production worker reproduced all 256 archived
GPU inputs on each seed. The CPU worker and offline scorer gave identical
point values on all 448 opening afterstates.

| Seed | First unequal input frame | `v36` best root’s lead over spatial pick | Spatial pick’s lead after correction |
|---|---:|---:|---:|
| 41904 | 3 | 540 | 2,272 |
| 57415 | 3 | 2,961 | 50 |
| 42011 | 0 | 2,567 | 2,362 |
| 24811 | 3 | 2,961 | 50 |

Frames are zero-indexed. Every difference came from the opening commit,
before the preview became visible. Replaying with only the initial
correction suppressed restored `v36`’s first 18 input frames for all four
seeds. The two J-piece openings had identical frontier values.

## Near top-out

On the last four spawn boards from each archived spatial game, the native
backup had a median of 13,753 points. Adding `spatial − native` raised the
median to 1,147,961 points. None of those replays scored after any of the
16 sampled boards. In seed 24811’s final spawn at frame 1761, the spatial
value was 1,130,570 and the native shallow value was −99,051 points, so the
correction by itself added 1,229,621 points despite a zero native backup.
These spawn boards are diagnostic samples from the archived trajectories.

The checkpoint adds a learned residual to a per-line mean. Its lowest
HL-Gauss bin centre is −29.559 level-18 Tetrises. At zero lines, that
puts a hard floor of **647,646 points** on the output. The head cannot
represent a zero continuation there. The offline agreement gate measured
relative choices on its stored boards and did not exercise this failure.

## Guarded screen: stopped at the pilot

**The guarded correction stopped on its survival rule after 24 games.**
22 guarded games reached 130 lines against 24 for the paired `v36`
games. The protocol stops when the candidate trails by two or more, so
the remaining 76 games were not played. Timing passed at 143.0 s/game,
against a 350 s bar. GPU waits took 4.2% of game time.

| Pilot, 24 paired games | Guarded | `v36` |
|---|---:|---:|
| Reached 130 lines | 22 | 24 |
| Reached 230 lines | 22 | 23 |
| Reached 320 lines | 21 | 21 |
| Mean score | 1,854,446 | 1,914,199 |

The paired difference was −59,753 points/game (95% −309,285 to
+135,127; 10,000 resamples, seed 12). Two early losses account for the
whole deficit:

| Seed | Guarded | `v36` |
|---:|---:|---:|
| 19431 | 214,700 at 44 lines | 1,964,360 at 339 lines |
| 42641 | 304,000 at 105 lines | 2,045,380 at 329 lines |

The other 22 pairs gained +93,498 points/game (median +85,750; 15 of
22 higher; 95% +6,527 to +190,751). That subset was chosen after seeing
the outcome. It is diagnostic only and does not count toward the gate.
It suggests the bounded spatial term helps when the game survives. The
guard did not prevent two collapses well below 130 lines. Neither
collapse has been traced.

### How it ran

The [guarded path](../../src/block_stack_ai/experiment057_frontier.py) adds
`NetSearcher::set_frontier_guard` and `fn_guarded_frontier_game` to the
native library. Each frontier leaf keeps its native one-unknown-piece
backup `B`, without the clear reward. Where `B > 0` and
`|spatial − shallow| ≤ 22,800`, the leaf adds a quarter of the
difference; every other leaf keeps its native score. 056b's unguarded
call is unchanged. The ABI stays 32; the new symbol is optional.

[Check 1](check.json) and the pilot ran on `bf6340d`, clean:

- Recomputed from the retained audit rows, the guard admitted all 448
  opening afterstates. It recovered all four native opening picks and
  filtered all 16 near-top-out boards.
- Played through the native guarded path with the production worker on
  CPU, all four traced openings matched `v36`'s first 18 input frames.
  Three matched all 256 audited frames; seed 24811 first differed at
  frame 251. Each first batch reproduced the audit's 112 boards and
  point values exactly.
- With weight 0, all 28 wiring seeds reproduced the stored `v36` inputs
  and results exactly.

The pilot ran on the RTX 3090 Ti `GPU-952f24f9`, idle at start, with 24
CPU workers. All 24 [pilot games](pilot-games.json.gz) replay-verified.
Probe A positions 5–28 are now spent for screening. Positions 29–104
were not played.

```sh
.venv/bin/python -m block_stack_ai.experiment057_frontier check
CUDA_VISIBLE_DEVICES=GPU-952f24f9-5e4e-ac09-d7cd-bb96364ad3b1 \
  .venv/bin/python -m block_stack_ai.experiment057_frontier run
.venv/bin/python -m block_stack_ai.experiment057_frontier verify
```

Tests: 11 passed across 057, 056b frontier, spatial net and NNUE,
including two native integration games. The guarded path with every
value filtered replayed `v36` exactly.

## What follows

057 closes without a pass, so V18 multi-band retraining does not start.
The cheapest informative step is to trace the two early collapses with the
existing audit tooling. The trace should find the first commit where the
guarded pick differs from `v36` and show whether it came from admitted
leaves with a positive but small `B`. Any new guard needs its own
predeclaration and fresh probe A positions (29 onward).

## Reproduction and checks

The [audit result](result.json) retains compact boards, scores, frame
masks and input hashes. It was produced on fallgorithm `af6342e`, Block
Stack `4d46782` and native ABI 32. Both GPUs were occupied. The audit
used the production worker on CPU with float32 inference. The archived
GPU inputs matched over the audited prefixes. Per-board CUDA FP16 values
were unavailable for direct numeric comparison.

```sh
mkdir -p runs/057
CUDA_VISIBLE_DEVICES='' .venv/bin/python experiments/057-v18-calibration/audit.py --out runs/057/audit-cpu.json
OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 .venv/bin/python -m pytest -q tests/test_spatial_net.py tests/test_experiment056b_frontier.py tests/test_nnue.py
.venv/bin/python -m block_stack_ai.experiment056b_frontier verify
```

Six relevant tests passed, including the native frontier integration
check. The 056b verifier replayed 24 timing games and 500 probe games.
The CLI doctor check passed and Experiment 000 replayed its 31 frames to
hash `41dfca77676d6d79`.
