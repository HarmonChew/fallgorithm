# 056b · Spatial V18 offline gate

Try one spatial value evaluator for 20 Hz / 300 ms expectimax. The
[predeclared protocol](predeclared.md) fixes 5,033 teacher matches out of
6,000 as the threshold for integrating the model and probing it in games.

## Offline result

**The spatial net passed with 5,228 / 6,000 teacher matches (87.13%).**
It gained agreement in every held-out round and both V18 line bands.
Intervals are paired bootstraps over the same votes.

| Comparator | Matches / 6,000 | Spatial gain (percentage points) | 95% interval |
|---|---:|---:|---:|
| 056a CPU NNUE | 4,883 | +5.75 | +4.83 to +6.65 |
| 044 float32 control | 4,901 | +5.45 | +4.48 to +6.42 |
| 055 ranking arm | 4,983 | +4.08 | +3.28 to +4.93 |

| Slice | Spatial matches | Gain vs 056a NNUE | Gain vs float32 control | Gain vs 055 ranking arm |
|---|---:|---:|---:|---:|
| Round 3 | 1,745 / 2,000 | +6.00 [4.45, 7.65] | +5.45 [3.85, 7.00] | +4.05 [2.70, 5.40] |
| Round 4 | 1,778 / 2,000 | +5.70 [4.10, 7.30] | +5.80 [4.10, 7.55] | +4.35 [2.90, 5.85] |
| Round 5 | 1,705 / 2,000 | +5.55 [3.95, 7.15] | +5.10 [3.30, 6.85] | +3.85 [2.35, 5.35] |
| 0–129 lines | 3,057 / 3,516 | +5.72 [4.49, 6.91] | +6.00 [4.72, 7.25] | +4.29 [3.21, 5.38] |
| 130–229 lines | 2,171 / 2,484 | +5.80 [4.39, 7.17] | +4.67 [3.14, 6.20] | +3.78 [2.50, 5.07] |

Each gain is in percentage points with a paired 95% interval. Round 5 had
the lowest absolute spatial agreement (85.25%), but the gain over each
comparator remained positive. Agreement was similar across line bands
(86.95% and 87.40%). Against the float32 control, the point estimate was
larger at 0–129 lines and the two intervals overlap. The gate measures
the teacher's local choices. The paired games measure downstream score,
including the boards and survival handed to V29.

The 5,830-step fit took **283.961 seconds** on the RTX 3090 on
2026-11-28. Preparation, fit, voting and verification took about
**5 minutes 12 seconds** after the watcher selected the card. The fit
record names clean fallgorithm producer `2815985` and the native vote
path used ABI 32. The [retained result](result.json) includes the fit,
input and output hashes and the full paired statistics.

The [frontier predeclaration](predeclared-frontier.md) fixes the online use
of this checkpoint. At commit it corrects the backed-up scores of the
first unknown piece's shortlisted afterstates. At adjust it corrects the
shortlisted current/preview pairs. Both paths use the spatial value minus
the native value at that afterstate, preserving the deeper native backup.

## Preparation

The 055 cache join reproduced 1,492,687 value rows and 30,000 sibling
decisions, with the same single cascade mismatch documented in 055.
Native reach enumerated 139,701 afterstates over the 6,000 decisions.
The shared scorer reproduced all the native float32 control's choices.
The frozen comparison counts were 4,883 for 056a's NNUE, 4,901 for the
float32 control, and 4,983 for 055's ranking arm.

Fifty-four unit checks and seven native integration checks passed on
Block Stack `4d467820deb842bad3a1310b24fcfe9947f80292`. The CLI
connection run replayed 31 frames with final hash `41dfca77676d6d79`.

## Run

Use the original 036, 044 and 055 caches named by the protocol and the
native build for the recorded engine. Set `CUDA_VISIBLE_DEVICES` to the
UUID of one idle GPU before `run`. The output directory defaults to
`runs/056b`.

```sh
.venv/bin/python -m block_stack_ai.experiment056b prepare
.venv/bin/python -m block_stack_ai.experiment056b run --device cuda:0
.venv/bin/python -m block_stack_ai.experiment056b verify --out experiments/056b-spatial-convnet
```

The verifier recomputes the decision gate and paired statistics from
the retained boards and checks the output hashes. An independent
invocation after the run reproduced the service's verdict.

## Frontier timing and probe A

The new native build reproduced all 28 stored `v36` games input for
input (1,077,238 frames), with matching replay counters and state hashes.
The check ran in 183.7 seconds on fallgorithm `3e3cbcc` and Block Stack
`4d46782`. A separate native-prior test fed the original float32 values
through the batch interface and reproduced the full game. The 500 probe
A seeds have distinct native start states and zero overlap with the 500
development, 1,000 held-out and 2,000 comparison states.
[Wiring evidence](frontier-wiring.json)

<!-- 056b-frontier status -->
**2026-11-29.** The 24-game pilot on the NVIDIA GeForce RTX 3090 Ti averaged **3.9 s/game**. The 500 replay-verified probe A pairs averaged **-1,895,993 points/game** (paired 95% interval -1,918,955 to -1,871,653) at **6.8 s/game**. The spatial mean was 38,867 against 1,934,860 for `v36`. The probe missed the gate. Level-synchronous search remains gated by the probe result.

[Timing result](frontier-timing.json) · [Timing inputs](frontier-timing-games.json.gz) · [Production wiring](frontier-wiring-production.json) [Paired result](frontier-probe.json) · [Probe inputs](frontier-probe-games.json.gz)
<!-- /056b-frontier status -->

Run stages with the retained checkpoint and a clean checkout. Set
`CUDA_VISIBLE_DEVICES` to the idle card's UUID for `time` and `probe`.
The run commands write to `runs/056b/`. Replay verification defaults to
the retained experiment directory.

```sh
.venv/bin/python -m block_stack_ai.experiment056b_frontier wiring
.venv/bin/python -m block_stack_ai.experiment056b_frontier time
.venv/bin/python -m block_stack_ai.experiment056b_frontier probe
.venv/bin/python -m block_stack_ai.experiment056b_frontier verify --out runs/056b
```
