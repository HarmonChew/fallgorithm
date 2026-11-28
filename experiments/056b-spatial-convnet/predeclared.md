# 056b · Spatial V18 value network

Does one value-only spatial ConvNet at 20 Hz / 300 ms reproduce the deeper
search's choices more often than 056a's CPU NNUE? This is Phase 4B of the
[roadmap](../ROADMAP-next-gen.md#path-4b-when-a-gpu-card-frees-spatial-row-column-convnet--two-tier--gpu-batched-search).

## Frozen data and comparisons

- Reuse 055's below-230 line fit, 1,492,687 value rows from rounds 0–2 and the
  29,999 usable groups from its 30,000 frozen sibling decisions. Reuse the
  055 target join and residual baseline `B[L]` (clamped at 229), and check the
  hashes and sibling checks through 056a's fit input verifier. Reuse the
  6,000 held-out vote rows of rounds 3–5 and 044's cached `d3_18` choices
  through 056a's vote verifier. The extra timing samples in 056a are outside
  this test. No new labels or games are needed for the offline check.
- Use the per-vote NNUE choices in `056a-avx512-nnue/records/moves.npz`
  (SHA-256 `34670686392bbd17aac88f43bc16b0e6599b268493bc608f64a6eeffc9c9b877`).
  Rejoin them by round and parent cache index, compare the teacher boards and
  recompute the 4,883 NNUE hits from the chosen boards. Require the native
  float32 `legacy_ctrl` to reproduce the saved 4,901 moves that match the
  teacher, and require the shared scorer to reproduce the native control's
  chosen boards on all 6,000 decisions.

## Candidate and fit

- Decode visible column bits into bottom-first 20 × 10 planes. The eight
  channels are occupancy, covered holes, open overhangs (055's geometric
  side-access definition), height / 20, the cells above the flat 20 Hz
  reach ceiling (056a's four gravity bands), row fill / 10, empty cells
  in a contiguous nine-filled run from the top of each column (at most
  four rows), and row index / 19. Use 28 metadata inputs: 055's 22 context
  values with lines left / 430 and drought capped at 64 and divided by 64,
  plus six zeros. Reuse the existing 055 hat basis and 056a reach ceilings.
- Sum centered same-size 5 × 5, 20 × 1 and 1 × 10 convolutions and a
  broadcast metadata projection. Give even kernels one extra padding
  cell at the bottom/right in tensor index order. Use 64 channels,
  ReLU, and four two-convolution residual blocks (3 × 3, BatchNorm and
  ReLU, with the second ReLU after the residual addition). The head is
  1 × 1 convolution to 4 channels, flatten to 800, linear to 256, and
  ReLU. Add an interaction between the 256 activations and a line-count
  embedding through a 16-dimensional projection into the 51 HL-Gauss
  logits. Use a learned 16-vector for each remaining line count.
- One scratch fit, 5,830 updates of 2,048 sampled value rows and 32
  sampled sibling groups with replacement. Fix model and sampling seeds
  at 226 with separate generators. Use BF16 convolution/linear
  autocast on one idle CUDA card, FP32 loss and AdamW state, AdamW
  defaults with lr 0.001 and weight decay 0.01, cosine decay to zero.
  Reuse 055's HL-Gauss residual targets and sibling KL (temperature
  0.20, weight 2.0). Score sibling roots with reward + baseline +
  residual expectation in level-18 Tetrises. Use the final checkpoint,
  with FP32 inference and BatchNorm running statistics for the gate.
  CPU smoke checks can exercise data loading and a synthetic update.

## Decisions

Use the established native 20 Hz reach enumeration and first-maximum
tie rule on every legal afterstate. The sole offline pass threshold is
**5,033 of 6,000 matches**, the roadmap's +2.5 percentage points over
056a. Report paired 95% intervals pooled and by round and V18 band
against 056a, the legacy control and 055's rank arm. Preserve fitted
weights, hashes, revisions and per-vote choices. Check preconditions
before evaluating the gate. A miss closes 056b before candidate games.

On a pass, use the existing float32 native evaluator for deep leaves and
pruning, since 056a's NNUE missed its move gate. Only a shortlisted
frontier uses batched GPU values, and only for V18. Predeclare the
frontier and measure the end-to-end cost before candidate games. Verify
the legacy wiring and replay inputs through the existing native path.
Run the 500 paired 20 Hz probe A games against `v36`; the probe bar is
**+15,000 points/game** and **≤350 seconds/game**. The roadmap requires
**+20,000 points/game** before a level-synchronous GPU search. Record
seeds in the development, held-out and comparison sets are outside
this probe.
