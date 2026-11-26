# 052 predeclared: do the value's well features predict better pointed at the deepest well?

Written 2026-11-26 **before any code, any training and any game.** This file is the gate; it is
committed on its own so the bar predates the run.

Numbering: `experiments/ROADMAP-next-gen.md` uses 052 for the frame-18 reaction-aware commit.
PLAN.md (fab7aaf) gave 052 to this free look, so the roadmap's 052-057 are 053-058 from here on.

## The mechanism

`native/board.hpp:23` fixes `well_column = 9`. The audit of the roadmap
(`experiments/audit-roadmap-next-gen/notes.md`) measured on 031's 500 stored 30 Hz games that at
320+ lines the deepest well is column 2 in 41.5% of decisions and column 9 in 15.4% (mean depth
0.80 in column 9 against 2.53 in the deepest). Six of the 18 value features key on column 9:
f[3] aggregate height and f[4] bumpiness (column 9 left out), f[9] well depth, f[10] well
reserve, f[11] the well column's height, f[13] pits (column 9 skipped, and not a neighbour).
Edge depth f[12] is about columns 0 and 9 as edges, not as the well, and is unchanged.

## A correction to the audit, recorded before use

The audit's caveat says the value the 30 Hz agent plays at 320+ is "the 3-band linear model of
`value.hpp`, 114 weights". It is not: `value_sweep5.bin` (031b's V39') is a 231-256-128-1 network
(header magic `0x30323046`, 369,684 bytes; 031's `sweep` fits it with `experiment020.ValueNet`).
Its inputs are the 200 cells, the 18 features, band, lines left, drought and last piece. So the
free look refits **the network**, not the linear model, and the open question is sharper: the net
already sees every cell, so it may have learned the real well from them, and the repoint may buy
nothing. A null result is a likely and readable outcome. V39' is also the 320+ net of `v36` at
20 Hz, where column 9 is the deepest well at 56.3% of decisions.

## The treatment

For each board, the well column `w` is the column of the deepest own well,
`depth(c) = max(0, min(h[c-1], h[c+1]) - h[c])` with walls counted as height 20. Ties go to
column 9 if it is among them, otherwise to the lowest index; a board with no well (all depths 0)
keeps column 9. The six features above are recomputed with `w` in place of 9 by the same rules
(pits: a neighbour that is the well or a wall counts as height 20). The other twelve features and
all other inputs are unchanged. Control: the stored features (column 9).

## Data (no games)

`runs/031-data/targets5.npz`: sweep 5's own training rows (665,104: 200,550 own-game rows of
rounds 0, 2, 3, 4 and 464,554 children) with its two-piece backup lambda-return targets, and its
check targets for round 0's 40 check seeds (9,152 rows, never trained on). These are exactly the
rows and targets V39' was fitted to.

## Arms and fits

Both arms are fitted **from scratch** (warm-starting from sweep 4 would favour the control, whose
first layer was trained on column-9 features): `experiment020`'s fit (hidden 256, hidden2 128,
batch 4096, Adam one-cycle, lr 0.001, 8 epochs, normalisation from the training rows), same rows,
same targets, three torch seeds each (52_001, 52_002, 52_003), the arms paired by seed. CPU only;
both GPUs are another project's.

## Checks that must pass first (else stop: nothing is readable)

1. The Python feature code with `w = 9` reproduces the stored `features` exactly on all 665,104
   training rows, the 9,152 check rows and every row of 024's ranking set.
2. The treatment differs from the control on some rows, and its share of 320+ check rows with
   `w != 9` is reported next to the audit's 84.6%.

## What is measured

1. **Held-out error.** On the 9,152 check rows: MSE of each fitted net against the check targets,
   in Tetrises at level 18. Primary number: relative change `1 - MSE_T / MSE_C`, seed-averaged,
   with a 95% bootstrap interval over the 40 check games (paired rows, same games resampled for
   both arms). Reported by 10-line band and on the rows where `w != 9`.
2. **Ranking.** 024's 39+ commit ranking check (`experiment029.ranking`'s table: the net's commit
   picks at 017's rollout-ranked decisions, judged by the rollouts) for every fitted net, the
   treatment with its candidate boards' features recomputed the same way.

## The gate, fixed here

**OPEN 052's build step** (the repoint in native code behind a flag, then a games screen against
`d3v18` with a re-taught V39') **only if both hold:**

- **(a) it predicts better:** held-out MSE falls by at least **2%** relative, the 95% interval
  above 0, and the seed-averaged gain exceeds the largest gap between two control seeds;
- **(b) it ranks no worse:** the treatment's seed-averaged 39+ commit odd loss is below the
  control's, by more than the largest gap between two control seeds.

**CLOSE 052 UNRUN otherwise.** That says the network already finds the well from the cells, and
the roadmap's "broken well_column" fix (its Phase 3A, the well-agnostic part) is priced at
nothing on the late net. It does not close the roadmap's other items.

Not readable as a pass: a gain that shows only on rows where `w == 9` (it would be a fitting
artefact), or one that comes only from the 420-429 band (cap behaviour, 048's lesson).

Cost: CPU only. Six from-scratch fits of a 92k-weight net on 665k rows; estimated well under an
hour each on 28 threads. No games.

Owner of the run: the lead. Bar fixed before any code exists.
