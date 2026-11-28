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

The 5,830-step fit took **283.961 seconds** on the RTX 3090 on
2026-11-28. Preparation, fit, voting and verification took about
**5 minutes 12 seconds** after the watcher selected the card. The fit
record names clean fallgorithm producer `2815985` and the native vote
path used ABI 32. The [retained result](result.json) includes the fit,
input and output hashes and the full paired statistics.

This qualifies the existing checkpoint for the shortlisted V18
frontier timing pilot and the conditional 500-game probe against
`v36`.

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
