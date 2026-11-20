# Experiment 044 option D · step 0b protocol (fixed before the run)

PLAN.md section 6, step 4, option D: teach the below-230 value network (V18 at 20 Hz)
from our own deeper search instead of 036's targets. Step 0a ([step0a.md](step0a.md))
measured the teacher and its cost; this file fixes step 0b's rows, targets, fit, votes and
bars before any step-0b fit is run. The bars are the owner's (2026-11-21, PLAN.md section 6
D status paragraph): the plan's stored-choice bar is reported, the decision is on agreement
with the teacher's own choice.

## Rows

* **Source:** 036 stage 2 sweep 3's cached target set, `runs/036-data/stage2/targets3.npz`
  (rounds 0-2; loaded through `experiment042.training_targets`, which checks 036's cache
  key; never rebuilt): 448,387 played rows (kind 0), 1,044,300 children below 230 (kind 1),
  1,465 children at 230 or more (kind 2).
* **Sample:** **240,000 rows**, drawn uniformly without replacement from the 1,492,687
  kind-0 and kind-1 rows with numpy `default_rng(45)` (`experiment044.sample_rows`). Kind 2
  is V29's hand-over band (valued by stage 1's V29), not V18's targets, and is never drawn.
  Played and child rows are reported separately (about 30% / 70% of the draw).
* **Each row's round** is reconstructed, not assumed: the played rows are the parts'
  below-230 boards in part order; the children are rebuilt by redoing 036's child draw
  (`experiment042.CHILD_SEED`, a third of the played boards) and one-piece children under
  v36's V18, and every reconstructed board must equal the cache's (checked on all
  1,494,152 rows, else the run stops). Rounds 3-5 are not in the target set and the sample
  refuses any row outside rounds 0-2.

## Targets (the teacher: `d3_18`, exactly step 0a's `arms()["d3_18"]`)

Search: commit_level 18, deep2_level 18, deep2_k 4, deep3 [18, 1000, 2, 2, 2] (third unknown
piece from level 18); values by backup3 k 2, k2 2. Each row is relabelled with **the network
that played its round**:

| round | played by (below 230) | file |
|---|---|---|
| 0 | stage 2's warm start, stage 1's agent: 032's V18 sweep 9 (`warm_start.json`, `round0.json` agents) | `experiments/032-v18-search-taught/value_sweep9.bin` |
| 1 | stage 2 sweep 1 | `experiments/036-20hz-full-reteach/stage2/value_sweep1.bin` |
| 2 | stage 2 sweep 2 (v36's V18) | `experiments/036-20hz-full-reteach/stage2/value_sweep2.bin` |

* **Played row:** `d3_18`'s commit on the row's board for the piece the game placed next
  (the next board's `last`, with that board's drought); the target is the chosen child's
  clear points + its backup3, in Tetrises at 18 (the points are included so the target is
  on the same scale as 036's, which values the board before the placement). A played row
  that ends its game, or whose next piece has no reachable placement, takes its own
  backup3 (counted separately in the record).
* **Child row:** its own backup3.
* Record: `deep-targets-240000.npz` (row indices, kind, round, deep value, the clear points
  and backup3 parts, 036's stored value, method, whether the deep choice is the board the
  game went on to, seconds a row, and the run's metadata).

## Fit (two arms, the only difference is the targets)

On the same 240,000 rows, both from v36's V18 (`stage2/value_sweep2.bin`, as 043's
baseline), 036's fit settings (Adam, one-cycle at lr 3e-4, batch 4,096, 3 epochs) and one
torch seed for both, 043's: `torch_seed + 100 x STAGE + SWEEP` = 23 + 200 + 3 = **226**:

* **control:** 036's stored targets on those rows (fitted here, 043's baseline not reused);
* **treatment:** the deep values on those rows.

3 epochs of 240,000 rows are 175 steps (036's full set took about 1,094); both arms get the
same steps, so the comparison is fair but neither arm is 036's network. No fit uses rounds
3-5.

## Votes

036 stage 2 rounds 3, 4 and 5, below 230: step 0a's sample (votes by 043's `search_pairs` /
`validate_pairs`, `default_rng(44)`, the first 2,000 validated votes a round in draw order;
**6,000 votes**). `step0a.json` keeps no per-board `d3_18` choice (only the first 50
differing rows a round), so `d3_18`'s choice is recomputed with each round's own network
(`value_sweep{3,4,5}.bin`); the run stops unless its first 1,000 boards a round reproduce
step 0a's `d3_18` disagreement count and first differing rows (197 / 185 / 217).

## Bars (per vote, paired control vs treatment; exact McNemar and a 2,000-resample paired bootstrap, numpy seed 43, as 043 step 0b)

1. **Primary (deciding):** the network's one-piece choice for the piece the search placed
   equals `d3_18`'s own choice on that board. **Pass:** treatment at least **2 percentage
   points** above control pooled over the 6,000 votes (exact counts: 100 x (treatment -
   control) >= 2 x 6,000, i.e. at least 120 more matches), **and no round with treatment
   below control**.
2. **Secondary (the plan's bar, reported):** agreement with the stored three-piece choice
   (the child board), treatment at least 2 points above control pooled. Step 0a puts a
   ceiling near 80% on it for any network taught by a preview-unknown teacher.
3. **Guard:** treatment's one-piece choices agree with v36's V18 on 042's 3,000 fixed boards
   at least **86%** of the time.

**Verdict:** primary and guard pass = **pass**; primary passes, guard fails = **marginal**
(not a pass); primary fails = **fail**.

## Smoke timings (`relabel --rows 200`, `step0b --rows 200`, one process each)

CPU, 2026-11-21, fallgorithm at this file's parent commit plus the step-0b code, native ABI
29. These are single-call seconds (one core each).

* **relabel, 200 rows, `--jobs 1`:** 48 played rows at **0.223 s a row** (a `d3_18` commit +
  one backup3) and 152 child rows at **0.0615 s a row** (one backup3). 68 s wall, of which
  48 s is loading the cache and reconstructing every row's round (the exact board check
  passed on all 1,494,152 rows). Every played row was searched (none ended its game); 44 of
  48 deep choices were the board the game went on to.
* **step0b, 200 rows, `--jobs 2`:** the two fits take under a second (3 steps: the batch is
  capped at the row count only when the sample is under one batch); `d3_18` on the 6,000
  votes took 634 s wall on 2 threads, **0.211 s a board**, and reproduced step 0a's first
  1,000 boards a round exactly (197 / 185 / 217 differing). 656 s wall in all. The paired
  tables, bars, guard and verdict computed end to end (the 200-row numbers mean nothing).
* **Estimate for 240,000 rows on 12 threads** (perfect sharing assumed; about 30% played):
  72,100 x 0.223 + 167,900 x 0.0615 = 26,400 core seconds = 7.3 core hours, about **0.6 wall
  hours**, plus about a minute of reconstruction. Step 0b at 240,000 rows adds the two fits
  (175 steps each, minutes on CPU) and the same ~11 min of votes on 2 threads.

## Commands

```sh
repo=/home/harmon-chew/projects/code/fallgorithm
cd "$repo"
export PYTHONPATH=src CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 \
  BLOCK_STACK_ROOT=/home/harmon-chew/projects/code/block-stack \
  FALLGORITHM_NATIVE_LIB="$repo/.build/native/libfallgorithm_native.so"
.venv/bin/python -m block_stack_ai.experiment044 relabel --rows 240000 --jobs 12
.venv/bin/python -m block_stack_ai.experiment044 step0b --rows 240000 --jobs 2
```

`relabel --jobs` is the number of threads calling the native library in one process (one
core each, as step 0a's `--jobs`); it prints progress every 5,000 rows.
