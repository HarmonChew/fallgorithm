# Experiment 055 · Step 3.0: offline proof of concept for FeatureSet V2 and Training V2 (fixed before any code)

Roadmap: [ROADMAP-next-gen.md](../ROADMAP-next-gen.md), Phase 3 (renumbered 055), Step 3.0.
PLAN.md section 3 lists 055 as next after 054B closed unrun at `bccdade`. This file fixes the
inputs, rows, splits, teachers, sibling sample, value units, features, fits, votes and gate
**before** the evaluator is written, any sibling label is generated or any model is fitted.
No games are played and no native code changes. The 18 legacy features, `native/value.hpp`, the
231-input `ValueNetwork` and the production search are left untouched.

**The question.** Do the roadmap's new inputs (FeatureSet V2, 336 inputs) and new training
(Training V2: residual-over-par value, HL-Gauss value loss, sibling-ranking KL) teach V18 a
network whose one-piece choices agree with our deeper search (`d3_18`) at least 2 points more
often than 036's recipe does, while also halving its holey-board risk bias? This runs on the
exact benchmark where 044 D lost 1.38 points and 043 wide gained 0.50.

**Prior evidence, and why this is a new hypothesis.** 052 found that pointing V39′'s six
column-9 well features at the deepest well made held-out MSE 3.84% *worse* and commit ranking
worse (`052-well-column-repoint/freelook.md`). Its likely cause is a "deepest well" column that
jumps between boards. V2 is a different representation. It keeps every column symmetric
(per-column geometry for all ten columns) instead of repointing a fixed column. It adds a
best-well one-hot, surface differences, reach deficits and a line-count basis. It also changes
the target parameterisation and loss. Nothing in 052 predicts the sign of this test. 042 B,
044 D, 037 and 040 all failed to carry a teacher's choices across a round boundary on these
data, so the prior is against a pass.

## 1. Inputs (hash-pinned; the run stops on any mismatch)

| input | path | sha256 |
|---|---|---|
| 036 stage 2 sweep-3 target cache (rounds 0–2) | `runs/036-data/stage2/targets3.npz` | `929b37dfaa24dcbd4475c66a303556a79079a1524b766dcf7d3dd907cca175c9` |
| 044's deep relabel of every V18 row | `experiments/044-deep-targets/deep-targets-1494152.npz` | `ce02ffe0cb0e0504d6b11ac3274b44744dbd1c6352a3f37bcdeae5b82a8cbbd5` |
| round 0 / 1 / 2 parts | `runs/036-data/stage2/round{0,1,2}.npz` | `f9a31815…` / `8f037948…` / `1ea2b739…` |
| round 3 / 4 / 5 (votes, calibration) | `runs/036-data/stage2/round{3,4,5}.npz` | `344a8d09…` / `ae66240d…` / `7573866f…` |
| 044 step 0a record (vote self-check) | `experiments/044-deep-targets/step0a.json` | `7f897ab53da6b10b1e09756a447d612e93640d0477b94953e3197aae9992551e` |
| 044 step 0b record (control numbers) | `experiments/044-deep-targets/step0b-1494152.json` | `0edfeca90ec0e78cee0cfd0b6c921576d67bd40431eaa64b96952002efaf90b0` |
| 044's control weights (identity check only) | `experiments/044-deep-targets/step0b-1494152-control.bin` | `315e358fd0b320865547929605075fc274e19304d451e8a062ccdbfa44bd89c4` |
| fit settings | `experiments/023-self-taught-value/config.json` | `8e111aa563a0fa67ccf5c0ae73cda20f27b8ac7d53a253a6545ec242eb0b23f8` |
| native library (ABI 29, as 044) | `.build/native/libfallgorithm_native.so` | `67d501e301028a890c83891f1c00f973847f7f999204cf21deb3acd1d1ff7927` |

Engine `../block-stack` at `4d46782` (clean). torch 2.14.0+cu130, numpy 2.5.4, CPU only
(`CUDA_VISIBLE_DEVICES=''`). Full round shas are written into `result.json`. The run checks
the three part files listed in full there.

**Teacher networks (frozen, `d3_18`'s value network for each source round):**

| round | role | network | sha256 |
|---|---|---|---|
| 0 | training (siblings) | `experiments/032-v18-search-taught/value_sweep9.bin` | `33fc13e7ce19e9e7c0a666fff7fb2571f2df0d540d2a951b900cdb62f9ca36ef` |
| 1 | training (siblings) | `experiments/036-20hz-full-reteach/stage2/value_sweep1.bin` | `74790606cf9648c639af01a63c400a4a4d9719a5c67740ade0ea2f40cdf2edd1` |
| 2 | training (siblings) | `experiments/036-20hz-full-reteach/stage2/value_sweep2.bin` (v36's V18) | `ee9162c2de132cf7574e4181270ae7f49c9e00ea1bfa01eaa4402b27d409d580` |
| 3 | votes only | `experiments/036-20hz-full-reteach/stage2/value_sweep3.bin` | `942cde29ca9fe281c2b6e6a6d133971807dfad61c987b33aefe969757006fc2b` |
| 4 | votes only | `experiments/036-20hz-full-reteach/stage2/value_sweep4.bin` | `7f7310ecb4b5082d8f4072999289b48e6180e2f392306ea88772b0394a35da78` |
| 5 | votes only | `experiments/036-20hz-full-reteach/stage2/value_sweep5.bin` | `5da7ab4775a38abc8818275a50902b137c44a66bd0062ff74dfc80030fe4e13b` |

These are `experiment044.relabel_network` (rounds 0–2) and `experiment043.round_player`
(rounds 3–5), exactly as 044 used them.

`d3_18` is `experiment044.arms()["d3_18"]`: commit level 18, deep2 from 18 with k 4, deep3
`[18, 1000, 2, 2, 2]`, evaluator backup3 k 2 k2 2. It runs at 20 Hz (tap interval 3), line cap
430, start level 18, double killscreen.

## 2. Splits

* **Fitting rows (every arm):** the 1,492,687 rows of `deep-targets-1494152.npz`. These are
  rounds 0–2, kinds 0 and 1: 448,387 played and 1,044,300 children, joined to the cache by
  `experiment044.join_targets`, which checks kind and stored value row by row. Kind 2 (1,465
  hand-over rows) is excluded, as in 044. Every arm fits the same rows.
* **Votes (evaluation only):** 044's exact 6,000 votes. These are rounds 3, 4 and 5, the
  first 2,000 validated votes a round in `default_rng(44)` draw order, built by
  `experiment044.round_votes` (043's `search_pairs` / `validate_pairs`).
* **Calibration (evaluation only):** round 3 below 130 lines, as 042.
* **Rounds 3–5 never enter** fitting, the residual baseline, input normalisation, the sibling
  sample, or any setting. No setting in this file is chosen from any round-3–5 number. None
  of the roadmap's α ablation is run: α is fixed below, so no validation selection happens.

## 3. Value units and targets

Every value is in **Tetrises at level 18** (`experiment036.TETRIS_18`), which values the
board before the next placement, as 036's cache does.

* **Value target (every arm, identical):** 036's stored target `built["goal"]` on the fitting
  rows. The deep values in `deep-targets-1494152.npz` are used only for row joins and teacher
  checks, never as a value target. 044 already showed they lower agreement.
* **Residual baseline (V2 arms):** `B[L]` for `L = 0..229` is the mean stored target over the
  fitting rows with `lines == L`. It is unsmoothed, since every line count has at least 759
  rows. `B[L] = B[229]` for `L ≥ 230`, reached only by children that clear across 230. The
  network predicts `ΔV`, and `V(s) = B[lines(s)] + ΔV(s)`. Inspection before this file put
  98% of residual targets within ±2 Tetrises (1st–99th percentile −2.00 / +1.44, extremes
  −56.9 / +7.4).
* **Sibling Q (ranking arm only):** see section 5.

## 4. FeatureSet V2 (336 inputs, Python only for this step)

`src/block_stack_ai/features_v2.py` computes the features vectorised in numpy from cache rows
`(columns, lines, drought, last)`. No native twin is built for Step 3.0. The roadmap's
`features_v2.hpp` and its 1e-6 parity test belong to Step 3.1, and only if this gate passes.

**Board convention.** A stored column is a 20-bit visible mask, with bit 0 the **top** visible
row and no hidden-row bits (as 052 found). Write `filled(y, c)` with `y = 0` the bottom row:
`filled(y, c) = (columns[c] >> (19 − y)) & 1`. Column height `h[c]` is one more than the
highest filled `y`, or 0. Walls count as height 20.

| group | dim | definition |
|---|---:|---|
| cells | 200 | `filled(y, c)` at index `10·y + c` |
| per-column (×10, index `6·c + k`) | 60 | `k=0` `h[c]`; `k=1` `holes[c]` = empty cells with `y < h[c]`; `k=2` `hole_depth[c]` = filled cells above the column's lowest hole (0 without holes); `k=3` `col_trans[c]` = changes in `filled` along the sequence floor (filled), `y = 0..19`, ceiling (empty), 21 pairs; `k=4` `well_depth_at[c] = max(0, min(h[c−1], h[c+1]) − h[c])`, walls 20; `k=5` `well_reserve_at[c]` = rows `y ∈ [h[c], min(h[c]+3, 19)]` whose other nine cells are all filled (0–4; reach is ignored) |
| surface diffs | 18 | for `c = 0..8`, `d = h[c+1] − h[c]`: `clamp(d, −4, 4)` (9 inputs), then `|d|` (9) |
| globals | 16 | in this order: `total_holes`; `hole_rows` (rows with at least one hole); `total_hole_depth`; `agg_height_all`; `agg_height_ex_best_well`; `bumpiness_ex_best_well` (sum of `|d|` over pairs not touching `b`); `max_height`; `mid_max_height` (columns 3–6); `row_trans` (changes along each row `y < max_height` with walls filled, 11 pairs a row); `best_well_depth`; `best_well_reserve`; `pits_ex_best_well` (columns `c ≠ b` with `well_depth_at[c] ≥ 3`); rows with exactly 9 filled; rows with exactly 8 filled; `checkerboard_parity = Σ_filled (−1)^(y+c)`; `overhang_cells` (holes `(y, c)` with a neighbour column `c ± 1` of height `≤ y`) |
| best-well one-hot | 10 | `b = argmax_c well_depth_at[c]`, with the lowest `c` on ties. One-hot of `b`, all zero when `best_well_depth < 2`. When `best_well_depth < 2`, nothing is excluded from the `_ex_best_well` sums and `best_well_reserve = 0` |
| reach deficit | 10 | `max(0, h[c] − ceiling(c, level))`; see below |
| context | 22 | speed band one-hot by level (18 / 19–28 / 29–38 / 39+, 4); `(430 − lines)/100` (1); 8 triangular hats over `lines_left = 430 − lines` centred at knots 5, 10, 20, 40, 70, 110, 200, 300, each rising linearly from the knot below and falling to the knot above in the list 0, 5, 10, 20, 40, 70, 110, 200, 300, 430 (8); `drought/10` (1); `drought ≥ 12` (1); `last` one-hot in `native.PIECES` order, all zero if `last < 0` (7) |

`level = native.level_for_lines(lines, 18)`.

**Reach ceiling table.** This is computed once with the native reach (`native.reachable`, spawn
`Flight()`, the level's `native.gravity(level, double killscreen)`, interval 3) on synthetic
flat boards for every level 18–29. Those are the levels the rows, children and siblings
reach. For `h = 0..19`, the flat board fills every cell with `y < h` in all ten columns.
`ceiling(c, level)` is the largest `h` such that **each** of J, L, S, T and Z has a reachable
placement whose settled cells occupy column `c`. Column occupancy is found by `native.settle`
and comparing columns. The ceiling is −1 if even `h = 0` fails. The table is written into
`result.json`.

**Normalisation.** Each V2 input is standardised by the mean and standard deviation over the
1,492,687 fitting rows. A standard deviation below 1e-6 is replaced by 1. Legacy arms use their
existing `experiment020` normalisation (the warm start's folded weights for the control,
`experiment020`'s from-scratch rule for the diagnostic).

## 5. Sibling Q-values (genuine teacher values, training rounds only)

**Decision definition** (044's relabel definition). A played row (kind 0) at index `r` of its
part, followed in the same game by a row whose `last ≥ 0`, defines one decision:

* the board is row `r`;
* the piece is the following row's `last`;
* the drought is the following row's drought;
* the teacher is the source round's network (section 1).

**Eligible:** every such played row in rounds 0–2. Round membership comes from
`experiment044.played_origin`, and must equal the npz `round` field for every played row.

**Sample (deterministic):** for each round `k ∈ {0, 1, 2}`, the eligible rows are permuted by
`np.random.default_rng(55_000 + k)` and the first **10,000** are taken. This gives 30,000
decisions, processed in round-interleaved order: `k = 0, 1, 2`, then the next index.

**Siblings of a decision:**

1. List every root `native.reachable` returns at the spawn, in its order, at the board's level,
   for 20 Hz.
2. Settle each root (`native.settle`).
3. Value each root as `Q_i = clear_reward(cleared, lines + cleared, 18) + backup3(child_i)`, by
   `native.backup3_values` with k 2, k2 2 under the teacher. Here `child_i =
   experiment044._settled_row(board, lines + cleared, drought, piece)`, in Tetrises at 18.

This is the value `d3_18` gives each root at its final stage, computed for **all** legal
roots, not only its shortlist.

**Checks on every decision (logged per decision):**

* **Legal reach:** the roots come from the native reach, and the `net_commit` choice must be
  one of them.
* **Shortlist consistency:** rebuild `d3_18`'s cascade from the same root order:
  * stage 1: points + `backup` for every root, stable-sorted descending, keep 4;
  * stage 2: points + `backup2` k 4 on those, stable-sorted, keep 2;
  * stage 3: the first of the highest points + `backup3` wins.

  The result must equal `native.net_commit` under the teacher.
* **Value join:** the Q of the commit must equal the row's 044 `deep` value within 1e-6
  Tetrises, where its method is "searched".
* **Rewards:** `clear_reward` is recomputed for each root from `cleared`. Reports cover the
  share of decisions where the all-root argmax of Q differs from the commit (outside the
  shortlist) and the share with exact ties in Q.

**Timing budget.** A 15-decision timing check before this file measured about 1.9 s a
decision on one core (23.3 roots on average; the cascade matched `net_commit` 15/15 and the
commit's Q matched 044's `deep` exactly). 30,000 decisions project to about 40 minutes on 24
threads. The first 600 decisions of the order are a pilot, included in the sample. If the
pilot projects more than 90 minutes wall on 24 threads, the sample is cut to the largest
multiple of 3,000 decisions (a prefix of the interleaved order) that fits. That cut is made
and recorded before the rest runs, and no other cut is allowed.

Decisions with fewer than 2 roots are recorded and left out of the loss. Sibling records go to
`runs/055/siblings.npz` (not tracked), with the sha in `result.json`.

## 6. Arms (hidden widths fixed at 256-128)

| arm | inputs | output | value target and loss | init | fit |
|---|---:|---:|---|---|---|
| `legacy_ctrl` (control) | 231 (legacy) | 1 | stored target, MSE | warm start: v36's V18 (`stage2/value_sweep2.bin`) | **044's control exactly**: 036 settings (Adam, one-cycle peak 3e-4, batch 4,096, 3 epochs = 1,093 steps), torch seed 226, 2 torch threads, via `experiment023._fit` |
| `feat_v2_mse` | 336 | 1 | residual `y − B[L]`, MSE | from scratch | F2 |
| `feat_v2_hlgauss` | 336 | 51 | residual, HL-Gauss cross-entropy | from scratch | F2 |
| `feat_v2_rank` (**gate arm**) | 336 | 51 | residual HL-Gauss + α·sibling-ranking KL | from scratch | F2 |
| `legacy_scratch` (diagnostic, not gating) | 231 (legacy) | 1 | stored target, MSE | from scratch | F2 |

**F2 (all from-scratch arms).** This is 052's from-scratch precedent:

* `torch.manual_seed(226)` immediately before the model is built, with PyTorch default init;
* Adam with one-cycle at peak lr 1e-3;
* batch 4,096 value rows sampled with `torch.randint`;
* 8 epochs, so `8 × 1,492,687 // 4,096 = 2,915` steps;
* 8 torch threads, with the final weights used (no early stop and no checkpoint choice).

`legacy_scratch` isolates the initialisation and fit-length difference between `legacy_ctrl`
and the V2 arms. It is reported only.

**Declared differences from the control.** Inputs: 336 vs 231. Output: 1 or 51. Target: the
residual against `B` vs absolute. Init: from scratch vs warm start from a network already
trained on these rounds' predecessors. Fit: 2,915 steps at lr 1e-3 vs 1,093 steps at 3e-4.
Ranking arm only: additional sibling data from a deeper teacher (`d3_18`) than the value
targets (036's backup2 λ 0.95). The control is the one arm that can and must reproduce 044.

**HL-Gauss.**

* Support `ΔV ∈ [−30, +15]`, with K = 51 bins: edges `linspace(−30, 15, 52)`, width 45/51,
  centres at mid-edges.
* σ = 0.75 × width. The target is clipped to the support, and the bin probabilities are the
  normal CDF differences over the edges, renormalised to sum 1.
* Loss: cross-entropy against those probabilities.
* Readout: `ΔV = Σ_k softmax(ℓ)_k · centre_k`.

The support is the roadmap's. 0.021% of residual targets fall outside it and are clipped.

**Sibling-ranking KL.**

* Teacher: `p*_i = softmax(Q_i / τ)`. Network: `p̂_i = softmax((r_i + V_θ(child_i)) / τ)`,
  with `V_θ = B[L] + ΔV_θ` and `τ = 0.20` Tetrises.
* `L_rank = mean_g KL(p*_g ‖ p̂_g)`, over 64 decision groups a step, drawn uniformly with
  replacement by `torch.randint` from the usable groups.
* Total: `L = L_HL + α·L_rank` with α = 2.0, fixed (the roadmap's starting value, with no
  ablation).

## 7. Votes and the one-piece choice

For each vote, `d3_18`'s choice is recomputed by `experiment044.round_votes` with the round's
own network. The run **stops** unless the first 1,000 boards a round reproduce step 0a's
disagreement counts and first differing rows (197 / 185 / 217).

An arm's choice on a vote is its one-piece choice for the placed piece (the child's `last`) on
the parent board. That is the first reachable placement with the highest `clear_reward + V`,
with the child valued at `(lines after, the vote child's drought, last = piece)`. A vote
matches when that board (columns and lines) equals `d3_18`'s board.

* `legacy_ctrl`'s official choices are `experiment042.one_piece_choices` (native), exactly
  as 044.
* Every arm is also evaluated by one Python path: enumerate with `native.reachable`, settle,
  reward, value, first-max in enumeration order. Legacy weights are valued by
  `native.net_values` and V2 weights by torch float32.

## 8. Preconditions (checked before any gate is read; any failure stops the run and the gate is not evaluated)

* **P1.** Every sha in section 1 matches.
* **P2.** `join_targets` passes on all 1,492,687 rows. Each played row's npz `round` equals
  `played_origin`'s.
* **P3.** The `round_votes` self-check passes on rounds 3, 4 and 5. No vote lacks a `d3_18`
  choice beyond 044's count.
* **P4.** `legacy_ctrl` reproduces 044's control: **4,901 / 6,000 (81.68%)** pooled, and
  1,636 / 1,662 / 1,603 in rounds 3 / 4 / 5. Whether its exported sha equals
  `step0b-1494152-control.bin`'s is reported but does not decide P4.
* **P5.** The Python one-piece path with `legacy_ctrl`'s weights equals the native choices on
  **6,000 / 6,000** votes. This verifies reach order, rewards, drought/last handling and tie
  order for the path the V2 arms use.
* **P6.** Sibling checks. The cascade equals `net_commit` on at least 99.5% of sampled
  decisions, and every mismatch is listed. The value join holds on 100% of searched decisions.

## 9. The gate (all must pass; arm `feat_v2_rank` against `legacy_ctrl`, paired on the same 6,000 votes)

1. **Agreement with `d3_18`.** All three of:
   * pooled gain ≥ **+2.0 percentage points**, that is, at least 120 more matches;
   * exact two-sided McNemar **p < 10⁻⁶** on the discordant pairs;
   * a **positive** gain (more matches) in each of rounds 3, 4 and 5.
2. **Calibration (042's metric).** Both of:
   * **Risk bias.** It uses `experiment037`'s definition: on round 3 below 130 lines, the
     error is V minus actual remaining score `(final − score)/TETRIS_18`, and the bias is the
     mean error on boards with 10+ holes (stored feature 0) minus the mean error on zero-hole
     boards, rounded to 3 decimals. Pass if
     `|bias(feat_v2_rank)| ≤ 0.5 × |bias(legacy_ctrl)|`.
   * **Garbage gap** ≥ **−3.000**. This is `experiment037.garbage_gap`'s definition on the
     same boards: the equal-weight mean over 10-line bins below 130 of
     `mean V(10+ holes) − mean V(no holes)`, rounded to 3 decimals. V2 values come from
     torch, legacy from native. The legacy arm's torch and native values are cross-checked
     (max difference reported).
3. **Band invariance.** A positive gain in both the **0–129** and **130–229** line bands, by
   the vote parent board's lines.

**Statistics reported for every arm against `legacy_ctrl`:**

* counts and agreement;
* the counts where only one arm matches;
* the gain in points and exact McNemar p;
* a **paired 95% bootstrap interval** of the gain from **10,000 resamples** of votes, with
  `np.random.default_rng(55)`. One generator is drawn in the fixed order pooled, rounds 3–5,
  then bands, and the 2.5 / 97.5 percentiles are taken.

These are given pooled, by round and by band. Also reported, not gating: the secondary
(stored-choice) agreement, and 044's guard (agreement with v36's V18 on 042's 3,000 fixed
boards).

**Verdict.**

* All of gates 1–3 pass: **pass**. Record Step 3.1 (Track A, the 30 Hz `V39_v2` at 320+
  lines) as next.
* Otherwise: **fail**. 055 closes unrun and PLAN.md is updated.
* A precondition failure is **not evaluated**. It is fixed or reported before any gate is
  read.

## 10. Evidence retained (tracked under `experiments/055-v2-features-and-loss/`)

* `votes.npz` holds the per-vote evidence: round, parent cache index, parent lines, piece,
  `d3_18` board, stored board, every arm's chosen board, and the primary and secondary match
  flags. `report.py` recomputes every count, p, interval and gate flag from `votes.npz` and
  checks them against `result.json`.
* `result.json` holds identities, timings, checks, the ceiling table, `B`, the fit logs, the
  calibration and the gate.
* The fitted weights are kept: legacy arms as `.bin` exports, V2 arms as torch state dicts
  with `B` and the normalisation.
* `notes.md` holds the commands, timings and verdict.

## 11. CPU budget

At most 24 threads (load checked first). The estimates are:

* siblings, about 40 min wall (90-minute ceiling, section 5);
* V2 features for about 2.2 M boards, minutes;
* five fits, under 10 min each;
* the votes' `d3_18` recompute, about 1 min on 24 threads, or about 11 min on 2;
* calibration, seconds.

The whole step should take under 3 hours of wall time. GPUs are not used: both are busy and
the roadmap fixes this step to CPU.

## 12. Commands (filled in with the code; environment as 044)

```sh
repo=/home/harmon-chew/projects/code/fallgorithm
cd "$repo"
export PYTHONPATH=src CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 \
  BLOCK_STACK_ROOT=/home/harmon-chew/projects/code/block-stack \
  FALLGORITHM_NATIVE_LIB="$repo/.build/native/libfallgorithm_native.so"
.venv/bin/python -m block_stack_ai.experiment055 siblings --jobs 24
.venv/bin/python -m block_stack_ai.experiment055 run --jobs 24
.venv/bin/python experiments/055-v2-features-and-loss/report.py
```
