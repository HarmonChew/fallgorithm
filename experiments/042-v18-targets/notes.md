# 042 option B step 0 - V18 target recipes: result

Run `lw-2e5408d09ef6`, exit 0 at 2026-11-21 05:12 (+08), 70 s wall on CPU (2 jobs), no GPU.
Code 3d8b734. Everything below is from `step0.json`; the bar was fixed in `predeclared.md`
before the run.

## The bar and the numbers

Bar (predeclared): risk bias on round 3 <= a third of the freshly fitted baseline's, i.e.
|bias| <= 13.895 level-18 Tetrises; one-piece agreement with `v36`'s V18
(`stage2/value_sweep2.bin`) >= 86% on the 3,000 fixed boards; garbage-board gap >= -3.0.

| recipe | risk bias | agreement vs v36 | garbage gap | passed |
|---|---:|---:|---:|---|
| baseline (036's recipe refitted) | 41.685 | 88.30% | -3.902 | (reference) |
| risky_outcome | 34.613 | 65.61% | -11.141 | no |
| prefix_mean_outcome | 42.224 | 29.20% | -3.276 | no |
| lambda1_triple_epochs | 30.000 | 49.53% | -15.615 | no |

`"passing": []`. Nothing marginal: `prefix_mean_outcome` is nearest and its gap (-3.276)
is inside the marginal band [-3.588, -3.0), but it fails the other two parts widely.

## Is the harness right? (checked before trusting the numbers)

* The warm start `stage2/value_sweep2.bin` through `e37.evaluate`: bias 41.998, gap -3.588 -
  037's measured reference for that same network, exactly.
* 036's own `stage2/sweep3.json`: 41.823 / -3.756. Our refit of the same recipe on the same
  cached targets: 41.685 / -3.902. The drift is the torch seed.
* v36's agreement with itself is 100% by construction; the baseline fit scores 88.3% and
  036's sweep 3 scores 88.43%. Part 2 is passable, so the recipes lose it by choosing
  different moves, not through a broken reference.
* Read-only review (worker ses_d9ac3944f0b6eeb837f3, no files changed, no games) recomputed
  all three metrics from the saved boards and weights independently and reproduced the
  table. It also checked array lengths, units, ordering and finiteness, that the risky swap
  changes 1,414 of 1,494,152 rows (0.095%), and that 342 first-placement rows with identical
  child inputs carry prefix/lambda target conflicts of +24.55 / +21.41 Tetrises against the
  baseline's +0.69.

## Why the recipes lose

The real outcome is nearly all luck on these data: over 25 prefix groups the between-group
sd of mean finals is 1.645 Tetrises against a within-group residual sd of 11.276. Replacing
036's near-deterministic backup target (fit loss ~0.2) with a real-outcome target turns the
regression into a fit of noise - full-set MSE 0.845 (risky), 53.382 (prefix mean), 49.593
(lambda 1) against the baseline's 0.343. The networks are not broken; the targets are
uninforming at this sample size. More games per board, not another target mix, is what could
change that - which is why C is the next step rather than a fifth recipe.

## Decision

Option B is closed: V18's calibration is closed with this network and these data (PLAN
section 6 B's "none passes" row). Option C starts with its step 0, the plan's own next row.
