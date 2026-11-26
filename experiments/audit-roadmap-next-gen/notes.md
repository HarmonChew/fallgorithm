# Audit of `experiments/ROADMAP-next-gen.md` (commit 6481716, the owner's own commit)

The roadmap is a 392-line plan for experiments 052-057 committed to main on 2026-11-25 17:45,
after my four-option question to the owner (`question_1a19ecd8d74ef559ac50`) went out. It is a
document, not an instruction: it changes no bar, no step of PLAN.md and no goal. Two of its
statements bear on the *reason* I gave the owner for recommending option (a), so both are
measured here before I lean on either again. No games were played: 031's 500 stored 30 Hz
development games and 038's 500 stored 20 Hz probe A games are replayed input for input.

Scripts: `hidden_share.py` (its gate was fixed first, in `predeclared.md`, commit fc15eae) and
`well_column.py`. Both write their raw rows to an output gzip given on the command line.

## 1. Claim: hidden rows are non-empty on only 0.95% of 320+ boards, 95% of those die within 5 pieces

Measured on 031's 500 stored 30 Hz games (115,546 decisions at 320+ lines, 488 games reaching 320):

| reading | measured | roadmap says |
|---|---|---|
| share of 320+ decisions with a filled cell in the two hidden rows | **0.32%** (370) | 0.95% |
| games with at least one such decision | 142 of 488 (29.1%) | - |
| survive within 5 pieces of their last such decision | **93.5%** | 95% |

By band: 320-339 0.05%, 340-359 0.22%, 360-379 0.17%, 380-399 0.20%, 400-419 0.40%,
**420-439 1.56%**. Mean lines at such a decision 401; 142 of them are the final decision of their
game. When non-empty it usually holds 5-7 filled cells.

**Reading (fixed in `predeclared.md` before the run): at most 2% means the roadmap's number stands
as written and my question's "the 320+ net cannot see the top of the stack" is a thin premise.**
0.32% is at most 2%: I withdraw that sentence. The roadmap's own 0.95% is wrong but harmlessly
low; its 95% is right. This is my own error in the question, not the roadmap's.

## 2. Claim: the value features' well_column is hardcoded and wrong where the agent plays a well elsewhere

`native/board.hpp:23` has `well_column = width - 1` (column 9). Three of the 18 value features key
on it (`native/value.hpp`): f[9] well depth = `max(0, min(heights[0..8]) - heights[9])`, f[10] well
reserve (rows a vertical I in column 9 would clear, capped at 4), f[11] the well column's height.
`field_features` also *excludes* column 9 from f[3] aggregate height, f[4] bumpiness and from the
holes count, and f[13] pits skips it as a neighbour. The 18 features are dense inputs 200-217 of
the 231 the neural value takes (`native/net.hpp`: 200 cells, then 18 features, band, lines left,
drought, last piece), so the network does see the cells too; the features are a hand-made summary
on top of them.

Own well depth per column `c`: `max(0, min(h[c-1], h[c+1]) - h[c])`, walls = 20. Deepest = argmax.

| set | decisions | deepest well is col 9 | mean depth col 9 vs deepest | col 9 equal-or-deeper |
|---|---|---|---|---|
| 30 Hz d3v18, 320+ | 115,546 | **15.4%** (col 2 41.5%, col 3 6.9%) | 0.80 vs 2.53 | 29.2% |
| 30 Hz d3v18, 340+ | 93,679 | 8.4% (col 2 47.2%) | 0.52 vs 2.42 | 22.6% |
| 30 Hz d3v18, 380+ | 48,792 | 8.9% (col 2 42.8%) | 0.61 vs 2.62 | 21.6% |
| 30 Hz d3v18, 400+ | 28,515 | 10.2% (col 2 39.3%, col 3 10.0%) | 0.73 vs 2.78 | 21.8% |
| 20 Hz v36, 320+ | 21,645 | **56.3%** (col 2 8.3%, col 0 8.3%) | 2.44 vs 3.06 | 70.7% |

So the well features are aligned at 20 Hz and misaligned at 30 Hz at ~70-80% of 320+ decisions. A
column at depth 0 in column 9 while column 2 sits 2.5 rows down is what the net is told there is no
well. This is a concrete mismatch in the value's inputs, and repointing it is a smaller change than
a wider input: no native input-width change, no rows above 20, and the cached row sets
(`runs/031-data/targets*.npz`, 320-433 lines, `columns` stored) can price it offline with no games.

Caveat, recorded now: the value the 30 Hz agent actually plays at 320+ is V39' (`value_sweep5.bin`,
the 3-band linear model of `value.hpp`, 114 weights), not the neural net. The repoint prices the
*features*, which both value models share through `board_feature_values`.

## What this changes

* Option (a)'s stated case ("the net cannot see the top of the stack") is withdrawn. The sentence
  is withdrawn, not the option: the replacement case, if it holds, is "the well features point at
  the wrong column at ~70% of 30 Hz 320+ decisions".
* The roadmap's bare numbers are unverified until measured the same way. Of the two checked, one
  was 3x high with no consequence and one is right. Nothing in the roadmap is adopted here.
* The next step is the free look that prices the repoint: refit the 3-band value on 031's cached
  320+ rows twice, incumbent well definition (control) and deepest-well definition (treatment),
  same rows, same folds, paired held-out error. Gate committed before any code runs.
