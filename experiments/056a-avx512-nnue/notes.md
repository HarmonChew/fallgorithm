# 056a · CPU NNUE cleared speed and missed move agreement

The 20 Hz V18 NNUE ran in **1.361 µs per board** on the Ryzen 9 9950X,
against **1.749 µs** for 044's float32 `legacy_ctrl` (1.29× faster).
It matched **4,883 / 6,000** of `d3_18`'s moves against the control's
**4,901 / 6,000**, a paired difference of **−0.30 percentage points**
(95% CI −1.37 to +0.78). Quantized NNUE kept **95.58%** of its float32
choices, below the **99%** threshold. The predeclared stop rule closed
056a before the 500-game probe.

The experiment used 044's control because 055 reproduced its weights
byte for byte and its choices on these votes, and 055's V2 arm missed
the Phase 3 gate. For context, that arm matched 4,983 teacher choices
on the same votes. The protocol was committed alone at `0e8f58d`.
[Predeclaration](predeclared.md) · [Result and raw timing trials](result.json)

## Native speed and verification

The Release build used GCC 15.2.0 and ABI 32. Each measurement included
feature extraction, network evaluation and the scalar value readout.
Both evaluators used the same sampled boards on one pinned logical CPU
(CPU 11). Each table entry is the median of nine alternating trials.

| Board lines | Boards | Legacy µs/board | VNNI µs/board |
|---|---:|---:|---:|
| Pooled | 2,000 | 1.749 | 1.361 |
| 0–129 | 500 | 1.733 | 1.388 |
| 130–229 | 500 | 1.706 | 1.374 |
| 230–329 | 500 | 1.612 | 1.298 |
| 330+ | 500 | 1.538 | 1.217 |

The later bands exercise the evaluator outside its V18 training range.
All 2,000 feature vectors and scalar/VNNI values matched exactly.
The maximum native-to-PyTorch QAT difference was 0.000003815 Tetrises
against the 0.002 limit. Native and PyTorch QAT chose the same moves on
all 6,000 held-out votes.

054A's profile assigns 49.12% of `v36` game time to early search.
Crediting that entire share with the measured early-band speedups
projects **1.107×** whole-game speedup. Even removing all that work
would give **1.965×** on that profile. The tie path required 2×.

## Move agreement

The one-piece scorer reproduced the legacy control's settled board on
all 6,000 votes and scored every reachable afterstate on those votes.
The single CPU fit used 1,492,687 stored target rows and 29,999 usable
sibling groups. The fit ran 2,915 steps in 103.6 seconds after preparation.

| Vote subset | Votes | Control matches | NNUE matches | Gain (pp, paired 95% CI) | NNUE vs its float32 moves |
|---|---:|---:|---:|---:|---:|
| Pooled | 6,000 | 4,901 | 4,883 | −0.30 [−1.37, +0.78] | 95.58% |
| Round 3 | 2,000 | 1,636 | 1,625 | −0.55 [−2.35, +1.30] | 95.40% |
| Round 4 | 2,000 | 1,662 | 1,664 | +0.10 [−1.70, +1.90] | 96.10% |
| Round 5 | 2,000 | 1,603 | 1,594 | −0.45 [−2.30, +1.40] | 95.25% |
| Lines 0–129 | 3,516 | 2,846 | 2,856 | +0.28 [−1.14, +1.71] | 95.51% |
| Lines 130–229 | 2,484 | 2,055 | 2,027 | −1.13 [−2.74, +0.44] | 95.69% |

The float32 comparison bypasses fake weight and activation quantization
in the fitted model while using its same input bytes. It matched
4,858 teacher moves. The +1.0 pp quality path required at least 4,961
matches and a nonnegative gain in each early band.

## Retained evidence and reproduction

The clean producer was fallgorithm `3231633` and Block Stack
`4d467820deb842bad3a1310b24fcfe9947f80292`. The build and normal CLI
connection replay verified. The existing 047 and 046 verification paths
matched all 28 `v36` and all 28 `d3v18` games, frame inputs included.
The broader unit runs passed 840 checks with one skip on the current
engine, and 164 checks on the legacy checkout. The three new NNUE tests
also passed. Of 68 non-desktop integration checks, 64 passed on the
current setup. Three retained engine fingerprints passed on rerun with
`../block-stack-legacy-8ca4158` and its rebuilt binding library. The
remaining hidden-row test passed in the binding's tuple mode. With NumPy
enabled, its existing equality assertion compares arrays as scalars.

The record keeps the fitted PyTorch and native weights, the 2,000 parity
boards and values, the 6,000 per-vote choices, and the replay check.
Full fit and vote reconstruction use the earlier 036, 044 and 055
caches named and hash-checked by the protocol. The parity cache also
includes 031's stored 39+ boards. No training seeds were drawn.
[Retained artifacts](records/)

From the repository root with those caches and the recorded engine:

```sh
.venv/bin/python scripts/build_native.py
CUDA_VISIBLE_DEVICES='' OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=8 \
  .venv/bin/python -m block_stack_ai.experiment056a fit
CUDA_VISIBLE_DEVICES='' OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  .venv/bin/python -m block_stack_ai.experiment056a wiring --jobs 16
CUDA_VISIBLE_DEVICES='' OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=8 \
  .venv/bin/python -m block_stack_ai.experiment056a offline --cpu 11
```
