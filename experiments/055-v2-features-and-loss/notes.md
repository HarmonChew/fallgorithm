# 055 Step 3.0: FeatureSet V2 and Training V2 fail the offline gate, so 055 closes unrun

The protocol and gate were fixed in [predeclared.md](predeclared.md) at `e3a5a76`, before any
code, label or fit. The gate arm `feat_v2_rank` (V2 inputs, residual HL-Gauss and sibling-ranking
KL) gained **+1.37 points** of one-piece agreement with `d3_18` over the legacy control. The bar
was +2.0 at p < 10⁻⁶, and the measured p was 0.007. The arm did **not** reduce the holey-board
risk bias (42.536 against 41.243). Only the band test passed. No games were played and no native
code changed. Step 3.1 is not started.

## Gate (`feat_v2_rank` against `legacy_ctrl`, paired on 044's 6,000 votes)

| test | bar | measured | pass |
|---|---|---|---|
| 1a. pooled agreement gain | ≥ +2.0 pts (≥ 120 matches) | **+1.37 pts** (+82 matches: 4,983 vs 4,901), 95% [+0.40, +2.33] | no |
| 1b. exact McNemar | p < 10⁻⁶ | p = 0.00696 (492 rank-only vs 410 control-only) | no |
| 1c. each round positive | rounds 3, 4, 5 > 0 | +28 / +29 / +25 matches | yes |
| 2a. risk bias (042's metric) | ≤ 50% of the control's in magnitude (≤ 20.622) | 42.536 against 41.243 (+3.1%) | no |
| 2b. garbage-board gap | ≥ −3.000 | −3.104 | no |
| 3. band invariance | both bands > 0 | 0–129: +60 (+1.71 pts, 95% [+0.40, +2.99]); 130–229: +22 (+0.89 pts, 95% [−0.56, +2.34]) | yes |

**Verdict: fail.** Gates 1 and 2 fail.

## All arms (agreement with `d3_18`'s choice, 6,000 votes)

Each gain is against `legacy_ctrl`. The 95% interval is a paired bootstrap over votes (10,000
resamples, `default_rng(55)`). p is the exact two-sided McNemar.

| arm | inputs → output | init / fit | matches | gain (pts) | 95% interval | p | by round (matches) | stored-choice matches |
|---|---|---|---:|---:|---|---|---|---:|
| `legacy_ctrl` | 231 → 1, MSE | warm (v36's V18), 1,093 steps at 3e-4 | 4,901 (81.68%) | | | | 1,636 / 1,662 / 1,603 | 4,405 |
| `feat_v2_mse` | 336 → 1, residual MSE | scratch, 2,915 steps at 1e-3 | 4,598 | −5.05 | [−6.15, −3.95] | 7.0e-19 | 1,529 / 1,578 / 1,491 | 4,134 |
| `feat_v2_hlgauss` | 336 → 51, residual HL-Gauss | scratch, 2,915 at 1e-3 | 4,514 | −6.45 | [−7.60, −5.30] | 1.2e-27 | 1,516 / 1,536 / 1,462 | 4,042 |
| **`feat_v2_rank`** | 336 → 51, HL-Gauss + 2.0 × rank KL | scratch, 2,915 at 1e-3 | **4,983** | **+1.37** | **[+0.40, +2.33]** | **0.0070** | 1,664 / 1,691 / 1,628 | 4,399 |
| `legacy_scratch` (diagnostic) | 231 → 1, MSE | scratch, 2,915 at 1e-3 | 4,156 | −12.42 | [−13.57, −11.25] | 3.6e-95 | 1,378 / 1,419 / 1,359 | 3,772 |

Two more measures per arm:

* **Calibration** uses round 3 below 130 lines: 67,117 boards, 1,584 with 10+ holes, 54,601
  with none.
* **The guard** is the one-piece agreement with v36's V18 on 042's 3,000 fixed boards. It
  is reported, not gating.

| arm | risk bias | garbage gap | guard |
|---|---:|---:|---:|
| `legacy_ctrl` | 41.243 | −4.356 | 88.00% |
| `feat_v2_mse` | 43.260 | −2.306 | 70.26% |
| `feat_v2_hlgauss` | 41.386 | −4.215 | 68.77% |
| `feat_v2_rank` | 42.536 | −3.104 | 79.22% |
| `legacy_scratch` | 42.887 | −2.675 | 67.60% |

## What the arms say (reading, not gate)

* **The ranking loss carries the gain.** Adding sibling-ranking KL to the same V2 HL-Gauss arm
  adds 469 matches (4,514 → 4,983). It is the only change that moved a from-scratch net past
  the warm-started control. It fell short of the bar, and its 130–229 band interval includes 0.
* **The V2 inputs help like for like but not against the control.** Against a legacy net
  fitted the same way (`legacy_scratch`, from scratch, same steps and lr), V2 with plain MSE
  agrees on 442 more votes (4,598 against 4,156). The warm start is worth more than that:
  `legacy_ctrl` beats `legacy_scratch` by 745. The gate compares the V2 arms with the network
  that actually plays, so this initialisation gap counts against them by design. That was
  declared in section 6 of the protocol.
* **HL-Gauss alone hurts** (−84 matches against residual MSE).
* **Calibration does not move.** Every arm keeps a risk bias of 41–43 Tetrises. That is what
  042 B found: the bias is in 036's backup targets, which every arm fits, and changing inputs
  or loss shape does not remove it. The sibling Q-values come from a deeper teacher on the same
  network family and do not fix it either.
* **The ranking arm is also further from v36's V18** (guard 79.2% against 88.0%), so its choices
  are not a refinement of the current network's.

## Checks (preconditions P1–P6, all passed before the gate was read)

* **P1.** Every input sha matched section 1 (full shas for rounds 0–5 and every network; native
  ABI 29 `67d501e3…`; engine `4d46782` clean; torch 2.14.0+cu130, numpy 2.5.4).
* **P2.** `join_targets` passed on all 1,492,687 rows (448,387 played and 1,044,300 children),
  and every played row's round equals `played_origin`'s.
* **P3.** `d3_18` was recomputed on the 6,000 votes. The first-1,000 self-check reproduced 044
  step 0a (197 / 185 / 217). No vote lacked a choice, and the full-round disagreement with the
  stored choice equals 044 step 0b's (407 / 373 / 434). The recomputed choices are cached in
  `runs/055/votes-d3_18.npz` (sha `a24b8304…`).
* **P4.** The control reproduced 044's exactly: **4,901 / 6,000 (81.68%)**, 1,636 / 1,662 /
  1,603. Its exported weights are byte-identical to `044-deep-targets/step0b-1494152-control.bin`
  (sha `315e358f…`).
* **P5.** The Python one-piece path (native reach order, `clear_reward`, child drought
  `next_drought(parent, piece)`, first maximum) equals the native choices on **6,000 / 6,000**
  votes with the control's weights, and also with `legacy_scratch`'s. Native and torch values
  differ by at most 3.4e-5 Tetrises.
* **P6.** Siblings: 30,000 decisions (10,000 a round, interleaved; the pilot projected 73.4 min,
  so no cut). The rebuilt `d3_18` cascade equals `net_commit` on **29,999 / 30,000**. The one
  mismatch, decision 29746, is a hidden-row board (see the review below). The commit's Q equals 044's stored deep value on **30,000 /
  30,000** (max |diff| 7.1e-15 Tetrises). 23.2 roots a decision on average (694,872 usable
  roots, maximum 56). One decision had a single root and was dropped from the loss. The
  all-root argmax differs from the commit on 210 decisions (0.70%), of which 0.22% of all
  decisions are outside the teacher's shortlist. Exact ties at the maximum occur in 0.08%.
* **Calibration harness.** The control's risk bias and garbage gap computed here equal
  `experiment037`'s own functions (41.243 and −4.356).
* **Evidence.** `report.py` re-derives every count, discordant pair, McNemar p, bootstrap
  interval and gate-1/3 flag from `votes.npz`, checks the file's sha and its 6,000 votes, and
  matches `result.json` (exit 0). Gate 2 is checked from the recorded calibration values; the
  independent review below recomputed it from the saved weights.

## Independent review (Fable 5.2, read-only, 2026-11-27)

**Phase 1, on the code at `bea0ab7` before the run.** Nothing blocking.

* A loop implementation written from section 4 alone matched `features_v2` exactly (max
  difference 0.0) on 2,983 real boards.
* 044's original `round_votes`, run with no cache, reproduced the cached `d3_18` choices on
  6,000 / 6,000 votes.
* The cascade was checked against `netsearch.hpp` `deep2_commit`.
* Five hardening findings were applied before the full run (`ba3f5d3`): P3's full-round counts,
  P6 recomputed from arrays, full round shas, and the vote sha and counts checked in
  `report.py`.

**Phase 2, on the outputs.** The verdict **stands**.

* **Siblings.** The reviewer's own code re-derived the sample (30,000 / 30,000 cache rows).
  Decision boards, pieces and droughts all match the parts. The value join was re-checked
  directly against 044's npz, and 120 random decisions were re-run natively, matching roots,
  Q, rewards and commit 120 / 120.
* **Votes.** All five arms' choices, recomputed from the saved `.bin` and `.pt` files, equal
  `votes.npz` on 6,000 / 6,000. McNemar and bootstrap match on all 24 cells.
* **Calibration.** Risk bias and garbage gap, recomputed from the saved weights for all five
  arms, match to three decimals.
* **The one cascade mismatch** (decision 29746, cache row 270,892, round 1) is neither a tie nor
  a float effect. The board is nearly topped out (heights 17–18), and 5 of its 11 roots leave
  cells in the hidden rows. 044's `_settled_row` stores visible rows only, so the rebuilt
  cascade values those children on truncated boards while `net_commit` sees the full columns.
  044's targets carry the same truncation. In a 6,000-decision subsample, 2 decisions and 4 of
  138,853 roots had hidden-row cells, so the effect on the ranking loss is negligible.
* **Is the fail an artefact?** No evidence of one. The ranking loss did train. On the training
  sibling groups, top-1 agreement with the teacher's commit is:
  * `feat_v2_rank` 85.5%;
  * `legacy_ctrl` 81.2%;
  * `feat_v2_mse` 76.9%;
  * `feat_v2_hlgauss` 76.3%;
  * `legacy_scratch` 69.9%.

  The rank arm's mean KL is 0.055, against the control's 0.169. Its gain over the control is
  +4.3 points in sample and shrinks to +1.37 across the round boundary. That is the same
  pattern 037, 040, 042 B and 044 D found.
* **Not verifiable.** That the five-arm run executed exactly `ba3f5d3`'s bytes (the record says
  `bea0ab7`, dirty). The lead checked that the sources were last modified at 00:06, before the
  run at 00:37, and committed them unchanged.

The reviewer's scripts are in `runs/055/review/` (not tracked).

## Deviations and readings (all fixed before any real fit)

1. **Reach ceiling (section 4).** Read literally, "settle on the full-row flat board" clears the
   full rows, so every column's ceiling is 18. The code takes the placement set from the native
   reach on the full-row flat board and reads the occupied columns from the piece's cells
   (settled on an empty board; occupancy depends only on orientation and x). That is the
   section's stated intent. `result.json` records `literal_table_is_all_18: true`. The table
   used:

   | level | ceiling, columns 0–9 |
   |---|---|
   | 18 | 15 16 17 18 18 18 18 18 17 16 |
   | 19–28 | 14 15 17 18 18 18 18 18 17 15 |
   | 29 | 9 12 15 18 18 18 18 18 15 12 |
2. **Bootstrap generator.** Each arm-versus-control comparison and each measure (primary,
   secondary) uses a fresh `default_rng(55)`, drawn in the declared order: pooled, rounds 3–5,
   then bands. The protocol fixed the order but not how one generator is shared across arms.
   Intervals are not gating, and `report.py` uses the same reading.
3. **`legacy_scratch` normalisation.** It uses `experiment020`'s 200,000-row sample rule, drawn
   from a separate `torch.Generator(226)`, so that the global seed is still set immediately
   before the model, as F2 requires. It keeps PyTorch's default output bias (052 filled it with
   the target mean). This is a diagnostic arm only.
4. **Provenance.** The sibling run (23:21–00:37) started before the code was committed. It ran
   `experiment055.py` as committed at `bea0ab7`, with the file unchanged since 23:20:54.
   `ba3f5d3` adds only a `pos >= 0` assertion. The five-arm run (00:37–00:39) ran from a
   working tree whose only changes against `bea0ab7` are the review's hardening fixes, committed
   unchanged as `ba3f5d3`. `result.json` therefore records `bea0ab7` as dirty.

## Code, commands and timings

* **Code.** `src/block_stack_ai/features_v2.py` (V2, Python only), `experiment055.py` (sibling
  generator and CLI), `experiment055_fit.py` (arms, votes, calibration, gate), `report.py`, and
  `tests/test_features_v2.py`, `tests/test_experiment055_{fit,siblings}.py` (49 tests). Commits:
  `bea0ab7`, then `ba3f5d3`.
* **Machine.** CPU only. Both GPUs were busy with other projects. The load average was 25–34
  during the run, from other projects sharing the CPU.

```sh
repo=/home/harmon-chew/projects/code/fallgorithm
cd "$repo"
export PYTHONPATH=src CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 \
  BLOCK_STACK_ROOT=/home/harmon-chew/projects/code/block-stack \
  FALLGORITHM_NATIVE_LIB="$repo/.build/native/libfallgorithm_native.so"
.venv/bin/python -m block_stack_ai.experiment055 siblings --jobs 24   # 4,550 s wall
.venv/bin/python -m block_stack_ai.experiment055 run --jobs 24        # 133.5 s wall
.venv/bin/python experiments/055-v2-features-and-loss/report.py       # exit 0
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_features_v2.py \
  tests/test_experiment055_fit.py tests/test_experiment055_siblings.py  # 49 passed
```

Timings:

* **Siblings:** 4,550 s wall on 24 threads (pilot 88 s for the first 600 decisions; about
  2.2 s a decision on one core).
* **Votes:** reused from the `d3_18` cache after re-verification, 13.5 s. Computing them
  uncached took 629 s on 4 threads during development.
* **Fits:** control 10.8 s, `feat_v2_mse` 14.4 s, `feat_v2_hlgauss` 15.9 s, `feat_v2_rank`
  23.7 s, `legacy_scratch` 13.0 s.
* **V2 features:** 1.49 M fitting rows in 6.8 s and 0.69 M sibling boards in 3.2 s.
* **Total:** about 78 minutes of wall time, inside the 3-hour budget.

**Final losses** (last logged step):

| arm | final loss |
|---|---|
| control | MSE 0.2647, equal to 044's |
| `feat_v2_mse` | 0.322 |
| `feat_v2_hlgauss` | cross-entropy 1.355 |
| `feat_v2_rank` | 1.523 (value 1.390, rank 0.067) |
| `legacy_scratch` | 0.303 |

## Files

Tracked here:

* `result.json` holds identities, settings, preconditions, `B`, the ceiling table, fit logs,
  all statistics, calibration, the guard, the gate and timings.
* `votes.npz` holds the per-vote evidence (sha `97831e6e…`): for each vote, the round, parent
  index and lines, the piece, the `d3_18` board, the stored board, every arm's chosen board, and
  the match flags.
* `legacy_ctrl.bin` and `legacy_scratch.bin` are native exports.
* `feat_v2_{mse,hlgauss,rank}.pt` are torch state dicts with `B` and the normalisation.

Kept out of Git, under `runs/055/`:

* `siblings.npz` (sha `d4fb57dc10e665bc79b8b141b0b66048e214086da1c34bfca5a8766b02c73191`, about
  0.7 M sibling Q-values), with `siblings.json`;
* `votes-d3_18.npz`;
* `siblings.log` and `run.log`.

## What this closes and what it does not

* **Closed.** The Step 3.0 gate. On 044's benchmark, FeatureSet V2 with Training V2, fitted
  offline from scratch on rounds 0–2, does not beat the warm-started 036 recipe by 2 points of
  agreement with `d3_18`, and does not halve the risk bias. By the roadmap's rule, Track A
  (`V39_v2`, 30 Hz 320+) and Track B are not started.
* **Not tested.**
  * The ranking loss on the *legacy* inputs.
  * A warm-started V2 net, which is impossible as specified because the input layer differs.
  * The roadmap's clean-exploration fixes (trace cutting, Boltzmann exploration), which need
    new games.
  * The 320+ band, where the column-2 well defect lives.
  * Larger sibling samples, or other α and τ (α was fixed at 2.0 with no ablation).

  The ranking-loss signal (+469 matches over the same arm without it) is the one positive
  finding here. It is recorded for the owner's re-planning, not queued.
