# Experiment 042 option B · step 0 protocol (draft, before the run)

## Inputs and fits

Train on 036 stage 2 rounds 0–2 under `runs/036-data/stage2/`. Use 037's
`step0_parts("V18")` to exclude round 0's first 40 check seeds. Use the original
seed lists in `experiments/036-20hz-full-reteach/seeds.json` and draw no games or
game seeds. Initialize all four fits from
`experiments/036-20hz-full-reteach/stage2/value_sweep2.bin`.

Read `targets3.npz` if present and check its key against 036's sweep-3 key,
which covers its input rounds, previous network, handover network, tap
interval, depth, lambda and child share. If the cache is absent, use 037's
`build_targets` with 036 stage 2's inputs. Use 20 Hz backup2 with k=4 and
lambda 0.95 for the baseline played boards. The handover at 230 lines uses
backup2 from 036 stage 1's chosen V29
(`experiments/036-20hz-full-reteach/stage1/value_sweep7.bin`). Keep 036's
child targets in every fit. Their parent sample is drawn with probability
1/3 and NumPy seed 36203. Record the library used for the stored targets or
fallback and the library used for the choice check.

The three recipes in [plan.md](plan.md) apply only to played rows. The actual
outcome target is (final score − board score) / 22,800. For the prefix arm,
recover the beginning of each game's sequence from `last` in stored row
order, starting after the initial board. Pool the training games across
rounds, counting each game once per available prefix. At each board, use the
mean final score for its available prefix (zero, one or two placed pieces),
including its own game, and subtract its score so far. Candidate 3 uses the
existing handover-return helper at lambda 1.0 with 036's handover values.
This counts the points through handover plus the handover value for games
that reach 230, and the remaining score for games that end earlier.

Use the 036 fit settings from `experiments/023-self-taught-value/config.json`.
Use CPU, Adam with one-cycle peak learning rate 0.0003, batch size 4,096,
and torch seed 226 reset for each fit. Use three epochs for the baseline
and candidates 1–2, and nine for candidate 3.

## Fixed bar

All three conditions must hold for a candidate.

1. **Risk bias magnitude ≤ one third of baseline.** Test on 036 stage 2
   round 3 boards below 130 lines. Use 037's V18 evaluation. Compute value
   minus actual remaining score in level-18 Tetrises, then subtract the mean
   error on zero-hole boards from the mean error on boards with at least
   10 holes. Compare absolute biases using 037's three-decimal output.
2. **One-piece choice agreement ≥ 86%.** Reproduce 037's free-look
   `a2.py` sample. From the 40 round-0 check seeds, take the boards below
   230 and sample 3,000 without replacement using NumPy seed 1. Restore
   their stored row order. For each board and each of seven possible next
   pieces, compare the best resulting child against `v36`'s V18 using the
   existing native one-piece backup at 20 Hz. Pool over legal board/piece
   pairs, with one vote per pair and no piece-probability weights.
3. **Garbage gap ≥ −3.0 level-18 Tetrises.** Use 037's `garbage_boards`
   and `garbage_gap` on round 3 below 130 lines. In each 10-line bin with
   both groups, subtract the mean clean-board value from the mean value of
   boards with at least 10 holes. Average the bins with equal weight and
   apply the threshold to the helper's three-decimal output. The
   [037 free look](../037-longer-horizon-targets/freelook.md) quotes −3.0
   for 032 on a single line-0 board comparison. Record the round-3 gap of
   `experiments/032-v18-search-taught/value_sweep9.bin` for context and
   apply the fixed numeric threshold to the round-3 metric.

### Measured reference gaps (added before the run, 21 Nov)

The fixed −3.0 threshold came from 037's single line-0 board pair. Recomputed on
the round-3 metric this protocol applies, before any fit: `v36`'s V18 scores
−3.588 and 032's V18 −12.187. The primary bar stays exactly as written (−3.0),
and step 0 records both references in `reference_garbage_gap`. A candidate that
passes parts 1 and 2 and lands in [−3.588, −3.0) is no worse than its warm start
but under the plan's number: it is reported as marginal, with both reference
gaps, not as a pass.

All three operational checks use stored data and existing weights. The
one-piece reference choices are regenerated on the fixed boards. The
original single-board 032 comparison could only be reproduced with its
specific board pair.

## Commands

From the checkout containing the draft, point the command at the local
036 data and existing ABI-29 library. Run the link command in a separate
worktree that lacks `runs/036-data`. The primary checkout already has it.

```sh
repo=/home/harmon-chew/projects/code/fallgorithm
mkdir -p runs
ln -sT "$repo/runs/036-data" runs/036-data
```

Run the test and offline fit from the same checkout.

```sh
repo=/home/harmon-chew/projects/code/fallgorithm
PYTHONPATH=src CUDA_VISIBLE_DEVICES='' "$repo/.venv/bin/python" -m pytest -q tests/test_experiment042.py

PYTHONPATH=src CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  BLOCK_STACK_ROOT=/home/harmon-chew/projects/code/block-stack \
  FALLGORITHM_NATIVE_LIB="$repo/.build/native/libfallgorithm_native.so" \
  "$repo/.venv/bin/python" -m block_stack_ai.experiment042 step0 --jobs 2
```

The command fits sequentially with at most two CPU fit threads. The cache
fallback uses the parent and one worker process for native backups. Outputs
are the fitted weights and `experiments/042-v18-targets/step0.json` with
the input identities, timings, per-recipe metrics and passing recipes.
Estimated wall time is 2–5 minutes with the retained cache, or 4–6 hours
with one native backup worker. The estimate uses a small CPU training and
backup timing check. The full experiment has yet to run.
