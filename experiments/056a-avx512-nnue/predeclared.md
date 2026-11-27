# 056a · CPU NNUE offline gate

[PLAN.md §3](../../PLAN.md) and [roadmap Phase 4A](../ROADMAP-next-gen.md).
Test one CPU-only NNUE-V1 for V18 at 20 Hz / 300 ms. The training data and
held-out votes already exist. The game probe is conditional on the offline gate.

## Comparators and frozen evidence

* The decision and timing comparator is 044's float32 `legacy_ctrl`, the
  warm-started V18 reproduced byte for byte by 055. It uses the same stored
  value targets and matched 4,901 of the same 6,000 deeper-search choices.
  Use `experiments/055-v2-features-and-loss/legacy_ctrl.bin` (SHA-256
  `315e358fd0b320865547929605075fc274e19304d451e8a062ccdbfa44bd89c4`).
  055 missed its agreement and calibration gate, so there is no accepted
  Phase 3 V2 model to replace. Report its frozen `feat_v2_rank` results
  (4,983 matches) on the same votes for context.
* Use 055's exact training split and target join (1,492,687 rounds 0–2
  rows, kinds 0 and 1, stored targets), baseline table and 30,000 cached
  sibling groups from `runs/055/siblings.npz`. Check the inputs against the
  full training-file hashes and sibling hash in 055's retained
  `result.json` (SHA-256
  `509d56b0a782ec8bf91d0b9aed167109fef1f08a21c3086daaa53cb8064670cb`).
  Reuse the join and sibling checks. Use the same 6,000 rounds 3–5 votes
  from 055's retained `votes.npz` (SHA-256
  `97831e6e66eb81172e8421decbf8e5f41fc3234de7be2280dd913bac6a65acf9`).
  The saved teacher choices are `d3_18` from 044's vote path, one network
  per round. Require the control's native choices to reproduce 4,901
  (1,636 / 1,662 / 1,603), with all 6,000 chosen boards reproduced by the
  shared placement enumeration, reward and first-max path. No seed draw,
  fresh teacher labels or held-out data in training.
* The in-game control, if needed, is the standing 20 Hz agent `v36`,
  with the stored 500 probe A games pinned by Experiment 040's loader.
  Its V18 is the warm start that produced `legacy_ctrl`. In the candidate,
  only values below 230 lines use NNUE. Keep `v36`'s search and its 230+
  values, scoring, seeds and format fixed.

## Candidate

* Phase 4A's 691 binary features in order: occupied visible cells (200,
  bottom row first), per-column height (210), adjacent differences
  clipped to ±4 (81), per-column four-row vertical-I reserve (50),
  per-column covered holes clipped at 4 (50), row fill of 9/8/0 (60),
  per-column reach deficit clipped at 3 (40). Use 055's reserve
  definition and its flat-board occupancy method, with native reach
  at tap interval 3 and the four gravity regimes (including two rows
  per tick at 39+). Each categorical group is one-hot. Row fill is
  all-zero for other counts. Use 055's 22 context values in order,
  scaling lines left by 430 and capped drought by 64, then ten reserved
  zeros. Bucket and context lookup use start level 18 and cap 430.
* 691 sparse + 32 context → 512 → 64 → 64 → 51 logits, with residual
  baseline and HL-Gauss expectation, in level-18 Tetrises. QAT uses
  weights clipped to ±127/64, rounded on a 1/64 grid, and activations
  clipped to [0,1] on a 1/127 grid, with straight-through gradients.
  Project the byte-quantized context onto L1, round its combined
  contribution to the sparse accumulator's units, and apply the L1 bias
  in those units. L2/L3 biases use 1/(64 × 127); apply ReLU and round to
  the activation grid with half values rounded up. Output weights and
  bias are float32. Export NNUE-V1 magic `0x45554e4e` with an AVX-512
  VNNI evaluator and scalar fallback.
* Fit once with 055's HL-Gauss parameters, ranking KL (temperature 0.20,
  weight 2.0), replay sampling with replacement (4,096 value rows and
  64 sibling groups per step), torch seed 226 and default linear-layer
  initialization. Use AdamW (lr 0.001, weight decay 0.01, default betas)
  with cosine decay to zero over 2,915 steps (eight passes by sample
  count), eight CPU threads and the final weights. No tuning, alternative
  checkpoints or architecture sweep. Floating-point move parity uses
  the same weights with fake quantization bypassed.

## Hardware, verification and gate

* Run the build, the repository unit suites on their documented engine
  versions and the native integration checks. Reuse the stored-game
  wiring checks with NNUE disabled: first 28 probe A `v36` games
  (047 path), first 28 probe B `d3v18` games (046 path), checking
  input streams and outcomes. For `d3v18` use 053's stored input-stream
  replay as well as 041's outcome rows, since 041 did not save inputs.
  Bind the wiring results to the engine and native library identities.
* For feature and value parity and timing, draw 500 real board rows per
  level band without replacement with `default_rng(56)`, in ascending
  band order. Use 036 stage 2 round 3 for lines 0–129 and 130–229,
  `runs/036-data/stage3/round0.npz` for 230–329 (SHA-256
  `6e6d9ddbc369db16e5796af8da191835830b70bae6cd19c7bd58cfa8d64da97b`)
  and `runs/031-data/round0.npz` for 330+ (SHA-256
  `b681ba0756a198a9ce0a54bd5326148ee9d1e8bb0b4d722ca65fa9b758f1ba3f`).
  The late bands exercise the implementation outside its trained band.
  Require exact features, scalar and VNNI agreement, and maximum
  `abs(native - QAT torch) < 0.002` Tetrises across all 2,000 boards.
* Speed: pin one 9950X logical CPU and use a single native thread. Measure
  wall time inside C++ with loaded weights, including feature extraction
  and the scalar value readout. For each 500-board band and the pooled
  2,000 boards use 16 warmup passes per evaluator and nine paired trials
  of 128 passes. Alternate kernel order by trial, starting with the
  control. Record all trials and their medians. Require VNNI, and median
  NNUE ≤ **1.50 µs/board** pooled and in each band. Time the exact same
  boards with the existing native control evaluator.
* Agreement: score each reachable afterstate as clear points plus value
  and use first maximum in native enumeration order. Count agreement
  with `d3_18` by settled board and line count. Quantization must
  retain **at least 99%** of the float32 choices, pooled and in each
  V18 band. The candidate must gain **at least 60 matches (+1.0 pp)**
  over the control with a nonnegative gain in each V18 band, or tie or
  beat the control pooled and in both V18 bands with **at least 2×
  projected whole-game speedup**. For the projection, treat all of
  054A's `v36` level 18–28 search time as eligible for the measured
  early-band evaluator ratio, leaving other time fixed. This is an
  optimistic estimate. Compute the share from the exact early decision
  shares and search share in 054A's `freelook.json`. If the tie path
  qualifies, verify the 2× speedup on games at matching concurrency.
  Report paired 95% intervals with 10,000 bootstrap resamples (seed
  56), overall, by round and by V18 band. Record pooled and per-band
  counts, native/QAT move parity and the float32 comparison.

## Stop and conditional probe

If any prerequisite, speed or agreement gate misses, record the values
and stop 056a. No candidate games, new fit, wider search or 056b. Fix
verifier or implementation defects before reading the gate. Keep failed
measurements if a defect invalidated them.

On a pass, add only the V18 evaluator dispatch to the existing native
game path. Re-run the off-option compatibility gates and complete the
roadmap's independent review before candidate games. Run the 500 paired
probe A games, matching stored `v36` by seed and saving compressed frame
inputs and replay outcomes through the existing native path. Replay
and verify the outputs, and report paired score gain with 10,000
bootstrap resamples. The probe passes at **+15,000 points/game** or
more and a 95% lower bound above zero, with measured 2× game speedup
also required if entry was through the offline tie path. Stop after
the probe. Development, held-out and comparison seeds are outside
056a.
