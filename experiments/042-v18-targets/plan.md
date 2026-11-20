# Experiment 042 option B · V18 targets, step 0 (draft)

Can a different target for played boards reduce V18's tendency to overvalue
holey boards while preserving its one-piece choices? This is the offline test
in [PLAN.md §6 B](../../PLAN.md). It uses stored Experiment 036 stage 2 rounds
and the existing native library on CPU. The owner runs step 0 after reviewing
the draft. No games are required.

Fit a fresh baseline using 036's recipe and three candidates from `v36`'s V18.

1. Use the actual remaining score for played boards with at least 10 holes
   below 130 lines. Keep the baseline targets elsewhere.
2. Use the mean final score of games sharing the board's first two placed
   pieces, less the score already earned. For earlier boards, use the
   available shorter prefix.
3. Use lambda 1.0 for played boards with the usual handover at 230 lines and
   triple the fit epochs.

A candidate passes only if its absolute risk bias on a later round is at most
one third of the freshly fitted baseline's, its one-piece choices agree with
`v36`'s V18 at least 86% of the time on the 3,000 fixed boards, and its garbage
gap is at least −3.0 level-18 Tetrises. The threshold stays fixed. The
[protocol](predeclared.md) specifies the board sets, seeds, and commands.

Run `python -m block_stack_ai.experiment042 step0 --jobs 2` with the environment
in the protocol. Estimated wall time on this workstation is 2–5 minutes with
036's verified target cache. Rebuilding the backups from the stored boards
using the existing library would take roughly 4–6 hours under the two-process
limit.
