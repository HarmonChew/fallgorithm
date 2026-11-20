# Experiment 043 step 0b: step 0's networks on rounds 3-5, paired

Step 0's two exports (`baseline.bin` sha256 136b3a82…, `wide.bin` sha256 a54aacb9…)
judged again, with no refit, on 036 stage 2 rounds 3, 4 and 5, alongside v36's V18
(`value_sweep2.bin`) and each round's own player (`value_sweep{3,4,5}.bin`).
Record: [step0b.json](step0b.json). CPU, `--jobs 2`, wall 384 s (about 2 min per round).

## Method

* Votes per round exactly as step 0: `search_pairs`, `validate_pairs` (native reach and
  settle at 20 Hz), the parent boards via `e23._rows(e33._split(...))`, and
  `search_agreement` on each network's `one_piece_choices`.
* Paired baseline vs wide on the same votes: wide-only matches (b), baseline-only (c),
  exact two-sided McNemar (2 x P(X <= min(b, c)), X ~ Binomial(b + c, 1/2)), and a 95%
  percentile interval for the agreement difference from 2,000 bootstrap resamples over
  votes (numpy `default_rng(43)`).
* Bar as step 0: `100 x (wide matching - baseline matching) >= 2 x votes`.
* Self-check: round 3 must reproduce step0.json's counts exactly (baseline 86,049,
  wide 86,532, v36 V18 85,304, round-3 player 86,460 of 116,057 votes; failed rows
  48,577, 88,919, 88,922). It did.

## Limits of this reproduction

* The native library in `.build/` is not the one that played 036's rounds (036's records
  name 83c9b125…, the current `.so` is 67d501e3…, same ABI 29), so a from-scratch rerun
  cannot be byte-identical to 036's own runs. The counts above were reproduced exactly
  against `step0.json`, which is the comparison that matters.
* 036 recorded npz hashes only for round 3; rounds 4 and 5 are corroborated by row counts
  and the round players' records, not by a hash.
* Independent check: a read-only rerun from a clean checkout of 6ea124f reproduced every
  count, both `.bin` sha256s, the round→player mapping, the out-of-sample claim (both fits
  used rounds 0-2 only) and the intervals; a game-level bootstrap is no wider
  ([0.29, 0.54], [0.37, 0.65], [0.38, 0.61] on rounds 3-5).

## Result

| round | votes | failed reach | baseline | wide | v36 V18 | round's player |
|---|---|---|---|---|---|---|
| 3 | 116,057 | 3 | 86,049 (74.14%) | 86,532 (74.56%) | 85,304 (73.50%) | 86,460 (74.50%) |
| 4 | 116,661 | 3 | 86,325 (74.00%) | 86,920 (74.51%) | 85,736 (73.49%) | 86,982 (74.56%) |
| 5 | 117,189 | 0 | 85,600 (73.04%) | 86,184 (73.54%) | 84,768 (72.33%) | 86,848 (74.11%) |

Reconstruction: 200 games per round; dropped last boards 7 / 7 / 6; failed reach rows
round 4: 37,996, 63,791, 96,757; round 5: none.

| round | wide only (b) | baseline only (c) | wide - baseline | McNemar p | 95% interval | 2-point bar |
|---|---|---|---|---|---|---|
| 3 | 3,216 | 2,733 | +0.42 pts | 4.0e-10 | [+0.28, +0.55] | fail |
| 4 | 3,348 | 2,753 | +0.51 pts | 2.7e-14 | [+0.38, +0.64] | fail |
| 5 | 3,249 | 2,665 | +0.50 pts | 3.3e-14 | [+0.37, +0.63] | fail |

The wide network's gain over the baseline is real and consistent (about +0.4 to +0.5
points on every round, each interval well above 0) but a fifth to a quarter of the
2-point bar (21% on round 3, 26% and 25% on rounds 4 and 5); every interval excludes +2. Rounds 4 and 5 are out of sample for both fits as well
as round 3 (both were fitted on rounds 0-2).

## Command

```sh
repo=/home/harmon-chew/projects/code/fallgorithm
PYTHONPATH=src CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=2 \
  BLOCK_STACK_ROOT=/home/harmon-chew/projects/code/block-stack \
  FALLGORITHM_NATIVE_LIB="$repo/.build/native/libfallgorithm_native.so" \
  "$repo/.venv/bin/python" -m block_stack_ai.experiment043 step0b --jobs 2
```
