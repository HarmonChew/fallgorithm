# 057 · V18 replay audit

Trace Experiment 056b's failed 20 Hz frontier on the first four probe A
seeds, the same four used in its timing pilot. Use the retained `v36` and
GPU episodes and the pinned 056b checkpoint. The audit plays no scored
games and uses no development, held-out or comparison states.

1. Replay both retained episodes through Block Stack on each seed. Trace
   their first unequal input frame and the preceding commit or adjust
   decision. Use a cap of 256 frames, enough to inspect the opening.
2. Generate the same capped prefixes with the native frontier callback.
   Return native V18 points as a control, then return the retained spatial
   checkpoint's points through the production worker. Use CPU float32
   if the GPUs are occupied. Compare with the archived GPU inputs and
   record how long they agree. When an idle card is available, use CUDA
   FP16 through the unmodified worker for the precision comparison.
3. On the decisive frontier, compare the offline scorer (zero immediate
   reward) and worker values for identical compact boards. Record the
   spatial-minus-native correction, native backup spread, and the effect
   of suppressing only that correction on the first differing input.
   Retain the rows, values, input prefixes, and their provenance.

Also score the boards at the last four piece spawns of each retained GPU
game. Measure native backup, no-move probability on the next draw, and
the effect of the same additive correction on the board. This looks at
the value scale close to a known top-out.

Use the audit to predeclare a single-band paired check of the next V18
candidate. Full multi-band retraining requires gameplay evidence first.
