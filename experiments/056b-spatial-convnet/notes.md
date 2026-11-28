# 056b · Spatial V18 offline gate

Try one spatial value evaluator for 20 Hz / 300 ms expectimax. The
[predeclared protocol](predeclared.md) fixes 5,033 teacher matches out of
6,000 as the threshold for integrating the model and probing it in games.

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
.venv/bin/python -m block_stack_ai.experiment056b verify
```

The verifier recomputes the decision gate and paired statistics from
the retained boards and checks the output hashes. Training and the
conditional game probe were pending at preparation time.
