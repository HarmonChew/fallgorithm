# 052 free look: the well features pointed at the deepest well predict worse, not better - 052 closes unrun

Gate: `predeclared.md` (commit 4a8f637, before any code). Script: `freelook.py`; output:
`freelook.json`. Run 2026-11-26 as a **working-tree run** from 4a8f637 plus the then-uncommitted
`freelook.py` (committed with this note, unchanged since the run); engine `../block-stack`
4d46782 (clean; no games played, the engine is not on this path). CPU only, 24 threads, torch
seeds 52001-52003. Each from-scratch fit took ~6 s (the predeclared estimate of "under an hour"
was far too high); the whole run took about 90 s.

```sh
.venv/bin/python experiments/052-well-column-repoint/freelook.py check   # checks only
.venv/bin/python experiments/052-well-column-repoint/freelook.py run --threads 24
```

## Checks (passed)

1. With the well at column 9 the Python features reproduce the six stored well-keyed features
   (f[3], f[4], f[9], f[10], f[11], f[13]) **exactly** on all 665,104 training rows, the 9,152
   check rows and all 1,183,769 rows of 024's ranking set. The other twelve features are carried
   over unchanged, not recomputed. (A first attempt mismatched on every row: stored boards hold
   the 20 visible rows only, bit 0 the top row, with no hidden-row bits. The check caught it
   before any fit ran.)
2. The treatment changes the features on 68.7% of training rows and 71.0% of check rows (deepest
   well not column 9 on 68.8% / 71.0%; column 2 is deepest on 33.1% / 32.5%). The audit's ~85%
   uses a plain argmax; the predeclared rule here sends ties and no-well boards to column 9. On
   024's ranking set (017's games) the treatment changes only 29.8% of rows: column 9 is the
   deepest there 69.5% of the time.

## Result

Held-out MSE on the check rows (Tetrises at level 18; 39 games, not the 40 the gate names: one
check seed has no row at 320+):

| | control (column 9) | treatment (deepest well) |
|---|---:|---:|
| seed 52001 | 0.15176 | 0.15846 |
| seed 52002 | 0.14513 | 0.15349 |
| seed 52003 | 0.15669 | 0.15905 |
| seed mean | **0.15119** | **0.15700** |

Relative gain `1 - MSE_T/MSE_C` = **-3.84%** (95% over games -7.62%..-0.03%). The treatment is
worse, and worst on exactly the rows it changes: **-6.05%** where the deepest well is not column 9
(6,501 rows), +0.94% where it is (2,651 rows, where the features are identical, so this is noise
from fitting). By 10-line band it is worse in 9 of 11 bands. The two better bands (320-329
+3.5%, 410-419 +22.9%) sit beside worse neighbours and read as noise. The control's seed-to-seed
gap is 7.6% of its MSE, so three seeds are a coarse instrument, but the sign holds in all three
seed pairs.

024's 39+ commit ranking (odd loss, lower is better): control 20.82 / 20.01 / 19.96 (mean
**20.27**), treatment 20.64 / 19.66 / 21.41 (mean **20.57**). The control's seed gap is 0.85.

## Gate

- (a) predicts better (>= 2%, interval above 0, beyond the control seed gap): **fails**. The
  sign is the wrong way.
- (b) ranks no worse, by more than the control seed gap: **fails**. 20.57 against 20.27.

**052 closes unrun.** The predeclared reading applies: the network already finds what it needs
about the well from the 200 cells. Pointing the six features at the deepest well, board by board,
does not help it. It hurts, most likely because the "deepest well" column jumps between boards
as the stack changes, while column 9 is a fixed reference the net can combine with the cells.

## What this closes and what it does not

- Closed: the roadmap's "broken `well_column = 9`" fix as a feature repoint on the late network
  (its Phase 3A well-agnostic part, as far as V39' is concerned). The mismatch the audit measured
  is real, but it is not a defect the value net suffers from.
- Not tested, and not opened by this result: other well definitions (a sticky well, the lowest
  column), adding the repointed features *beside* the column-9 ones rather than in their place,
  the mid (230-319) and early networks, and the roadmap's other items (reaction-aware commit,
  search caching, spatial nets). Each would need its own gate. A null on one definition does not
  bar them, but nothing here makes them look promising.
- Caveat: the comparison is between from-scratch nets (check MSE ~0.15). V39' itself, warm-started
  over 5 sweeps, scores 0.0968 on its own check targets (rms 0.3111). The fair test was
  from-scratch for both arms, as predeclared. A warm-started treatment would start out
  mismatched to its first layer and could only look worse.
