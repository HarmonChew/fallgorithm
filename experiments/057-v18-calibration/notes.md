# 057 · V18 replay audit and guarded frontier screen

**057 closes at the score gate.** The [finished screen](#finished-screen)
ran on 100 probe A games, paired with `v36`. It came to −18,035
points/game (95% −97,772 to +58,621), against a +15,000 bar. Survival met
both bars exactly: 98 games reached 230 lines and 91 reached 320, the same
as the control. Time passed at 137.6 s/game. On the 76 games after the
pilot the difference was −4,861 (post hoc). Within its ±5,700-point bound,
the spatial correction comes out near neutral. V18 multi-band retraining
does not start.

**The guarded screen stopped at its pilot:** 22 of 24 guarded games
reached 130 lines against 24 of 24 for `v36` (stop rule: trail by two).
Two early collapses drove a −59,753 points/game paired difference; the
other 22 pairs gained +93,498 (diagnostic, post hoc).

**The [collapse trace](#collapse-trace) found no guard failure.** Both
games turned on one guard change at a native near-tie (`v36`'s margin
≤ 390 and ≤ 821 points), with every admitted backup above 1.15M points.
The change moved the next spawns, so the piece sequence diverged. `v36`'s
own rule played every remaining move and lost. The guard never admitted a
leaf with a backup below 100,000 points in either game.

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

## Collapse trace

**The guard did not admit a near-dead board in either collapse.** In
both games it never admitted a leaf whose native backup `B` was below
100,000 points. In the last six decisions before each top-out it admitted
none. Each game was lost after one change at a native near-tie on a healthy
board. That change shifted the next spawns by a few frames, so the piece
sequence diverged within two pieces. `v36`'s own rule played every later
move and lost.

| | Seed 19431 | Seed 42641 |
|---|---:|---:|
| Frontier batches (decisions) | 277 | 544 |
| Decisions the guard changed | 7, all adjusts | 9 (3 commits, 6 adjusts) |
| First changed batch | 1 (piece 0) | 33 (piece 16) |
| Last branch to reach 130 lines: guarded through batch, result | 236: 335 lines, 2,039,320 | 241: 317 lines, 1,804,200 |
| Decisive batch | 237: adjust, piece 118 | 242: adjust, piece 121 |
| Lines and stack height there | 39, 12 | 38, 14 |
| Leaves admitted there; lowest admitted `B` | 64 of 64; 1,185,950 | 61 of 64; 1,153,576 |
| Smallest share of the admitted correction that changes the pick | 0.104 | 0.148 |
| Bound on `v36`'s own margin there | ≤ 390 points | ≤ 821 points |
| Guard changes after the decisive batch | none | one commit, same outcome |
| Pieces from the decisive batch to top-out | 31 | 176 |

Batch numbers are zero-indexed and count both commit and adjust frontiers.
"Branch after `k`" uses the guarded game through batch `k` and native
shallow values from batch `k + 1`, which is `v36`'s rule. Each branch is one
deterministic game. On 19431, every branch through batch 236 reached
333–340 lines, and every branch from 237 ended exactly like the guarded
game. On 42641, every branch through 241 reached 317–335 lines, and every
branch from 242 ended exactly like the guarded game. The margin bound is
the share that changes the pick times the spread of admitted corrections
in that batch. Native root values there were about 1.2M points.

**The small-`B` hypothesis is refuted for these games.** At both decisive
decisions, suppressing corrections on admitted leaves at or below the
10th, 25th, 50th or 75th percentile of `B` did not restore `v36`'s pick.
Only suppressing all of them did. The first changed batch behaved the same
way on 19431. On 42641 it reverted once the lowest quarter was suppressed,
but that change did not decide the game.

**Diverging piece sequences followed, then `v36` lost** (post hoc, from
[collapse-sequences.json](collapse-sequences.json)). Inputs first differed
18 frames after each decisive spawn, and the next piece types differed two
pieces later (pieces 120 and 123).

- **19431:** the guarded game drew no I piece for 17 pieces while its
  stack rose from 12 to 17 rows; the native branch drew one four pieces in.
- **42641:** the guarded game recovered to an 8-row stack at 47 lines, then
  topped out 176 pieces later at 105 lines.

This does not show the guard is harmless. Each changed decision re-rolls
the rest of the game. These two games show where the rolls went, not
whether the guard's choices leave boards more fragile on average. Only more
games can measure that.
`v36` ended below 130 lines in 3 of its 500 stored probe A games. At that
rate, two or more such games among 24 happen about 1% of the time. The trace
retains the GPU points of every batch, so its CPU stages reproduce without a
GPU.

### How the trace ran

The [trace plan](trace-plan.md) was committed at `8e75f21` before any
trace code. The [trace](collapse_trace.py) ran clean at `066dbda` with
Block Stack `4d46782`, native library `90d2e688` (ABI 32) and 28 CPU
workers, in 18 minutes.

- On the idle `GPU-952f24f9`, the unmodified production worker reproduced
  both pilot games input for input. Their batch and board counts matched
  the archive: 277 / 24,136 and 544 / 46,029.
- Seed 19431, with native shallow values on every leaf, reproduced the
  stored `v36` game exactly (1,964,360 at 339 lines).
- Keeping the recorded points only on leaves the trace scored as admitted
  replayed both guarded games exactly. Its `B` and `d` therefore match the
  native guard wherever they matter.
- The first changed batch on 19431 is the opening adjust. That is where
  its inputs first differ from `v36`'s, at frame 21.

Retained: [collapse-trace.json.gz](collapse-trace.json.gz) (per-batch
summaries, branches, attribution, provenance) and
[collapse-trace-batches.npz](collapse-trace-batches.npz) (every batch's
compact boards and GPU points).

```sh
CUDA_VISIBLE_DEVICES=GPU-952f24f9-5e4e-ac09-d7cd-bb96364ad3b1 \
  .venv/bin/python experiments/057-v18-calibration/collapse_trace.py --out runs/057/trace.json
.venv/bin/python experiments/057-v18-calibration/collapse_sequences.py \
  --trace runs/057/trace.json --out runs/057/sequences.json
```

The trace reuses `runs/057/trace-batches.npz` when its batch counts match
the archive. To rerun without a GPU, copy the retained batches there.
[collapse_sequences.py](collapse_sequences.py) ran at `9ab5ea5`.

### After the trace

The trace gave no reason to change the guard. Neither collapse depended
on low-`B` leaves, and no guard change affected the final 31 or 176
pieces. A small-`B` guard would not have changed either game. The open
question was how often guarded games collapse. The lead therefore decided
to finish the predeclared screen, overriding the pilot stop after it had
fired. No bar moved, and all 100 games count, including the two
collapses ([continuation predeclaration](predeclared-continuation.md),
committed alone at `2699130`).

## Finished screen

**The full screen failed its score gate and passed the rest.** The run
continued past the fired pilot stop.

| 100 paired games, probe A positions 5–104 | Guarded | `v36` | Bar | Gate |
|---|---:|---:|---:|---|
| Mean score | 1,920,776 | 1,938,812 | | |
| Paired difference, points/game | −18,035 | | ≥ +15,000 | fail |
| Paired 95% interval | −97,772 to +58,621 | | above 0 | fail |
| Reached 230 lines | 98 | 98 | ≥ 98 | pass |
| Reached 320 lines | 91 | 91 | ≥ 91 | pass |
| Mean seconds/game | 137.6 | | ≤ 350 | pass |

The guarded agent scored higher in 54 pairs and lower in 46. Mean lines
were −3.16 (95% −13.95 to +6.96).

All 76 continuation games reached 230 lines, against 75 of the same
seeds for `v36`. The guarded agent's lowest was exactly 230 lines; the
control's lowest was 89. No further collapse occurred. That fits the trace's
reading of the two pilot losses as sequence luck after near-tie changes.

Post hoc splits are diagnostic only (simple percentile bootstrap, seed
12, so the intervals differ slightly from the gate's):

| Subset | Mean difference | About 95% |
|---|---:|---:|
| 76 continuation games | −4,861 | −79,150 to +74,548 |
| 98 games without the two collapses | +17,219 | −43,667 to +81,523 |
| 24 pilot games | −59,753 | −303,347 to +132,303 |

The pilot survivors' +93,498 did not hold up on new positions: on the
continuation the guarded agent scored higher in 39 of 76 pairs. A
correction capped at 5,700 points changes about 2% of decisions (7 of
277 and 9 of 544 in the traced games). Each changed decision re-rolls the
rest of the game. The screen cannot tell that apart from `v36`.

### How it ran

`finish` in the [057 module](../../src/block_stack_ai/experiment057_frontier.py)
ran clean at `bd3baf8`, after check 1 passed again there with the same
result ([check-finish.json](check-finish.json): 4 of 4 native picks,
16 of 16 boards filtered, all 448 admitted, 28 of 28 wiring games exact).
It used the pilot's idle `GPU-952f24f9` and 24 CPU workers, and took
477 s for the 76 games. The library was `90d2e688` (ABI 32, byte-identical
to the pilot's) with Block Stack `4d46782`. The [screen record](screen.json)
and [all 100 games](games.json.gz) are retained. `verify` recomputed every
gate from the archive and replayed all 100 games.

```sh
.venv/bin/python -m block_stack_ai.experiment057_frontier check
CUDA_VISIBLE_DEVICES=GPU-952f24f9-5e4e-ac09-d7cd-bb96364ad3b1 \
  .venv/bin/python -m block_stack_ai.experiment057_frontier finish
.venv/bin/python -m block_stack_ai.experiment057_frontier verify
```

Tests: 12 passed across 057, 056b frontier, spatial net and NNUE,
including two native integration games.

## What follows

057 closes and V18 multi-band retraining does not start. The 056b
checkpoint has three outcomes so far. Applied in full, it lost
−1.9M points/game. Capped at ±5,700 points, it comes out about neutral.
Its offline agreement gate (+5.75 pp over the NNUE) did not turn into
points in play. Probe A positions 5–104 are spent for this candidate.

This was the roadmap's last regular phase. Phase 6 (058, the tablebase)
starts only after Phases 1–5 set new records, and none did. The next step
is a re-plan, recorded in PLAN.md.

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
