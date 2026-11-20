# Experiment 040 - free look (no games played)

Done 2026-11-20, before `plan.md`/`predeclared.md` (PLAN.md, Step 3). Read-only on `v36`'s
stored held-out games (012's 1,000 seeds,
`experiments/036-20hz-full-reteach/games/heldout-v36.json.gz`): their stored inputs were
replayed on the engine (block-stack 4d46782, the commit the games were recorded on); no game
was played and no search chose a move. All 1,000 games and all 176 deaths are covered.

Files:
* `free_look.py`: the script (run from the repository root, `--jobs 2`; 9.9 min at 2
  processes, ~1.2 s a game to replay). Its docstring holds every definition.
* `free_look.json`: its output: summary, per-game danger counts, every death's result.
* `tests/test_experiment040_free_look.py`: the reach check and the ranking's board row.

## 1. Danger share at 230-319

A decision is one piece's spawn, banded by the lines at the spawn (039's convention).
Danger = max height 9 or more, or an I drought of 8 or more. **Max height**: the tallest of
the ten columns in visible rows (its top filled cell; holes below count), read from the
engine board at the spawn, before the piece is placed (`wellplan.visible_grid` ->
`pathaware.grid_columns` -> `experiment035._heights`, as 037's and 038's free looks).
**Drought**: the engine's `stats.current_i_drought` at the spawn (the current piece counted;
the same as the agent's commit drought).

| | decisions | danger | share |
|---|---|---|---|
| 230-319 (987 games reach 230) | 207,529 | 96,083 | **46.3%** (height 73,984, drought 54,166, overlapping) |
| 230-329 (where `d4x` would act) | 231,282 | 107,995 | 46.7% |

Per game reaching 230: 210 decisions at 230-319, 97.4 of them danger (median 98, p10-p90
72-125); share per game median 46%, p10-p90 36-59%. So an arm that acts only at danger
decisions acts at about half of the band's decisions: these thresholds do not make it
selective. They may be moved once before `predeclared.md` (PLAN).

## 2. Deaths and the last saving alternative

**Deaths: 102 at 230-319 + 74 at 320-329 = 176 of 1,000 (PLAN's figure confirmed)**, all
`game_over`.

For each, walking back from the death piece (the last piece spawned): the last decision at
which another of the search's own top 8 placements (not the one played) would have left
every next piece a place to go.

* *Top 8*: the commit search's own first ranking at the spawn (preview not known; `v36`
  commits deep from level 18): every placement reachable from the spawn at 20 Hz, valued
  points + `NetSearcher::backup` under the band's network (V29@20 below 320, V39' from 320)
  through `native.backup_values`, as the agent sees the board. The played placement is the
  one whose board equals the next spawn's; it was found in all 491 walked decisions, always
  within the top 8 and never below 4th (ranks 1-4: 328/80/51/32, which matches v36's
  deep2 k = 4).
* *Every next piece a place to go* (primary, agreed with the lead): after the alternative,
  played on the real board (the engine's hidden rows included), **each of the 7 piece types**
  has a placement reachable from its spawn. The next pieces are the 7 types, not the stored
  sequence: the engine fixes the next piece at the spawn (the agent does not see it at commit),
  and the pieces after it change with the timing (the piece RNG advances every frame). This is a property of the measurement, not corrected for.
* *Two-ply* (stricter, labelled separately): every piece type has a reachable placement after
  which every piece type again has one.

| pieces before the death | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| one ply (7 types), deaths | 0 | 49 | 69 | 48 | 10 | 0 | 0 | 0 |
| two ply (stricter), deaths | 0 | 25 | 46 | 65 | 27 | 9 | 2 | 2 |

| | within 0 | within 2 | within 4 | any distance | mean / median |
|---|---|---|---|---|---|
| one ply (primary) | 0/176 | 118/176 | **176/176 (100%)** | 176/176 | 2.1 / 2 |
| two ply (stricter) | 0/176 | 71/176 | 163/176 (92.6%) | 176/176 | 2.8 / 3 |

By band (one ply, within 4): 102/102 at 230-319, 74/74 at 320-329.

Model check: in 175 of 176 deaths the reach model finds no placement for the death piece, as
the engine did; in 1 it finds one (the engine's overlapped-spawn or lock rule and the reach
model differ there). Not followed up.

## 3. Gate (PLAN, fixed)

Fewer than a third of the deaths with such a decision within 4 pieces -> drop `d4x` and
`safe`. **176/176 = 100% (two ply: 92.6%), above a third: the native arms are not dropped.**

Read with care: the gate is passed because the measure is weak. Every death had a one-ply
"save" 1-4 pieces before it, but a one-ply save only means the very next piece could go
somewhere; it does not show that the game would have lived longer (the two-ply version moves
the distances out by under a piece). The gate cannot tell whether `d4x`/`safe` would win games
back; only the arms' games can.

Independent rereview (2026-11-20, read-only; all 176 deaths recomputed with independent code):
at 94/176 of the found one-ply decisions the placement v36 actually played also left every
piece type a place to go (two ply: 80/176), so the save is often the last point where the
board still had room for every type, not a placement the search got wrong. Counting only
decisions where the played placement fails the one-ply test gives at least 82/176 deaths
within 4 pieces (46.6%, a lower bound), still above the bar of 59: the gate passes under
every reading tried. `Within 4` is read as 4 pieces before the death (`GATE_PIECES = 4` in
the script); the one-ply distances never exceed 4. Every headline number reproduced, 0
per-game or per-death mismatches, the 3 tests pass. Fit to commit.
