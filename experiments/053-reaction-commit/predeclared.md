# 053 predeclared: would steering the commit to a frame-18 pose that waits for the preview gain +15k a game?

Written 2026-11-26 **before any free-look code and any game.** This file is the gate; it is
committed on its own so the bar predates the run. Roadmap: `experiments/ROADMAP-next-gen.md`
Phase 1 (renumbered 053); PLAN.md section 3, "Next steps", order 2.

## The mechanism

`native/agent.hpp`: at a spawn the agent commits with the preview unknown (`decide(game,
false)`: `NetSearcher::search` with `next_piece = -1`, at 18-28 the `backup2` commit) and walks
toward that placement. At the reaction frame (18 frames = 300 ms at both formats) it searches
again with the preview known (`deep_adjust`, `adjust_k` 8, through level 28) from wherever the
piece is. The commit picks a final placement, not a pose at frame 18, so it never prices keeping
options open for the adjust. 053 asks whether choosing the frame-0 walk for the pose it reaches at
frame 18, valued by what the adjust can do from there under each preview, would gain enough.

## What "the frame-18 pose" is, at 20 Hz in particular

The adjust runs inside the agent's `act` call with `frame_ == reaction_` (18): the piece has been
active for 18 engine ticks carrying the walk's masks 0..17. **The frame-18 pose** is the state the
adjust searches from: the engine's `(orientation, x, y, gravity_counter, first_delay)` and the
agent's own `(shift_wait, rotate_wait)`, exactly the `Flight` that `decide(game, true)` passes.

At 20 Hz the tap interval is 3 frames (`limits.py`), so a walk that taps from frame 0 can tap at
frames 0, 3, 6, 9, 12 and 15 before the preview; a tap at 15 leaves both waits at 0 by frame 18,
which is itself a tap frame. A tap at 16 or 17 is legal but leaves a wait at frame 18 and delays
the first adjust tap. Checked before writing this gate (mechanics only, no gain looked at) on the
first 10 stored `v36` probe A games, 5,931 pieces below 230 lines: **the commit's last tap before
frame 18 is at frame 12 or earlier on 5,928 of them** (frame 15: 1, 16: 1, 17: 1; 285 pieces have
no tap before 18), with at most 5 taps (spawn x 5 to column 0 is 5 taps); 4,688 (79%) have no tap
at or after frame 18. So at 20 Hz the frame-18 pose is in practice **the committed placement's
column and orientation, reached 6+ frames before the preview arrives, with gravity alone after
it**: the "initial taps end by frame 15" (in fact by 12), and frames 13-17 are spent waiting.
At level 18 (3 frames a row) the piece is then 6 rows down, at 19-28 (2 frames a row) 9 rows down.
The free look reports the same tap facts for all games and both formats, and for the chosen poses.

So the room 053 tests is: hold back some of the taps the commit spends at frames 0-15, keep the
piece where more placements stay reachable after frame 18 (taps at 18, 21, 24, ... at 20 Hz), and
let the adjust use them once it knows the preview.

## The free look (no games played for any bar; no network trained)

A scratch copy of `native/` with one added entry point (built outside `.build/`; tracked native code
unchanged) replays stored games input for input on the engine's own `blocks::Game`, mirroring
`BasicAgent::act`'s frame count, waits and drought. At **every piece that spawns with fewer than
230 lines** (levels 18-28, the levels where the adjust runs):

1. **Poses.** From the spawn flight, a copy of `ReachSearch::run`'s frame loop stopped after 18
   frames gives every live state at frame 18, split into single poses `z` (orientation, x, y,
   gravity counter, first delay, shift wait, rotate wait), and every placement that locks before
   frame 18 (a singleton pose). No pruning (pruning cannot change a maximum).
2. **What each pose can still reach.** `A(z)` = `ReachSearch::run` from `z`'s flight at the
   decision's level, the same call the adjust's `root_.run` makes. Each placement is mapped to its
   index in the spawn's full placement list.
3. **Q_known the way the adjust values it** (`NetSearcher::deep_adjust`, `adjust_k` 8): for each
   placement `a` and each possible preview `p`, the pairs `(a, b)` over `p`'s placements from the
   spawn on `a`'s board, with the agent's adjust drought for that preview (`(cur == I or p == I) ? 0 :
   drought_before + 1`, then the pair drought as `deep_adjust`). `P1[a][p]` = the best pair's
   `first + (second + V)` (the adjust's ranking key, = `best_preview`); `R[a][p]` = the maximum over
   `a`'s best 8 pairs by that total of `first + (second + backup(pair board, pair lines, pair
   drought, p))`. The same expressions in the same order as `deep_adjust`, with the decision's
   network (below 230 lines: the early network) and the game's line cap and start level.
4. **The adjust from a pose.** For preview `p`, the adjust from `z` ranks `A(z)` (in reach order)
   by `P1` (stable), keeps the best 8, and plays the first of the highest `R`:
   `V(z, p)` = that `R`, `pick(z, p)` = that placement. A placement with no pair is not ranked; if
   no placement in `A(z)` has a pair, `V` is the best clear points in `A(z)` (the game ends). A
   pre-18 lock `a` has `V = R[a][p]` (the next piece then spawns with `p` known; valued as the
   adjust values a pair - an approximation, noted).
5. **The pose's worth.** `U(z) = sum_p nes_odds(cur, p) * V(z, p)`.
6. **The current pose** `z_cur` is the stored game's own frame-18 pose (or its pre-18 lock).
   **Two choosers**, both from the spawn with the preview unknown:
   * **F (adjust-faithful):** `z_F = argmax U(z)` (first in enumeration order on ties).
   * **C (cheap):** `z_C = argmax U1(z)`, with `U1` as `U` but `V1(z, p) = max_{a in A(z)}
     P1[a][p]` (the roadmap's `best_preview` Q, no `backup`).
   Per decision `dR = U(z*) - U(z_cur)` for each chooser (C's choice is valued by the adjust-faithful
   `U` too, so C can lose).
7. **Selection-bias control.** `dR_F >= 0` by construction and is a maximum over poses of the same
   network's errors, so it overstates. Each chosen pose is therefore also valued one unknown piece
   deeper: for every preview `p` where `pick(z*, p) != pick(z_cur, p)`, both picks are valued by
   `D[a][p]` = the maximum over `a`'s best 8 pairs of `first + (second + backup2(pair board, ...,
   k = 4))` (the commit's `deep2_k`), and `dD = sum_p nes_odds(cur, p) * (D[pick(z*, p)][p] -
   D[pick(z_cur, p)][p])` (0 where the picks agree). The choice is made by `R`/`P1`, the
   evaluation by `D`.
8. **Cost.** The scratch build counts `value()` calls. The extra cost of a chooser per decision is
   the value calls needed to compute its `U` over all poses (F: `P1` for every `(a, p)` plus `R` for
   every `(a, p)` some pose's best 8 needs; C: `P1` for every `(a, p)`), the `D` evaluation excluded.
   Projected whole-game time = `1 + extra calls per game / base calls per game`, the base from
   054A's profile of the same agents (`experiments/054a-search-cache/freelook.json`: 8 games a
   format, decisions times value calls per decision summed over bands and kinds; value calls are
   94.6-96.0% of game time there). The commit's own search is kept in the count (an upper bound).

**Fidelity checks (stop rules; nothing is read until they pass).**
1. Every `z_cur` is among the enumerated poses (or pre-18 locks) of its decision.
2. For the actual preview, `pick(z_cur, p_actual)` is the placement the stored game locked, on
   every decision where the agent adjusted. A mismatch is a defect in the free look, fixed and the
   whole run repeated; if it cannot be made exact, 053 stops unread.
3. The 30 Hz games (below) end on their stored score and lines.

## Data

* **20 Hz:** `v36`'s 500 stored probe A games
  (`experiments/038-level39-20hz/games/v36-A.json.gz`, the file `experiment040.stored()` pins),
  early network `036/stage2/value_sweep2.bin`, 035's search.
* **30 Hz:** `d3v18` on the **first 200 probe B seeds** (`runs/041/probe_b_seeds.json`), played
  through `experiment041._game(seed, "d3v18")` on the current library to get their inputs (041's
  rows dropped them), each checked against `runs/041/b_d3v18.jsonl`; early network
  `032/value_sweep9.bin`. Probe B rather than the roadmap's probe A because probe B has stored
  `d3v18` results to check the replays against; both are screening seeds
  (`experiments/register/SEEDS.md`) and nothing is selected or trained on them.
* If the first 20 games' timing projects the whole run over 6 hours of wall time at the jobs the
  machine allows, the 20 Hz set is cut to the first 250 games, decided from timing alone before any
  gain is computed.

Per game, `sum dR` and `sum dD` over its decisions below 230 lines. Intervals: 10,000 bootstrap
resamples over games (seed 53), percentile 95%. Line sub-bands by the spawn's lines: 0-64, 65-129
(level 18), 130-179, 180-229 (19-28). Reported also: stack-height strata (max column height < 8,
8-11, >= 12), the share of decisions with `dR > 0`, the tap facts of `z_cur` and `z*` (taps before
18, last tap frame, waits at 18, taps held back), and per-decision value calls.

## The gate, fixed here

**BUILD 053** only if, **at either format, one chooser (F or C)** meets all four:

1. mean per-game `sum dR >= +15,000` points, 95% lower bound > 0;
2. mean per-game `sum dD >= +15,000` points, 95% lower bound > 0 (the deeper evaluation of the
   same choices);
3. `dR`'s per-game lower bound > 0 in at least 3 of the 4 line sub-bands, and > 0 over 130-229
   (19-28) taken together;
4. projected whole-game time <= 1.35x base.

Otherwise 053 closes unrun with its numbers and PLAN.md moves to 054B. If a chooser passes 1-3 but
not 4, the record says so and names the cost; it is not built.

## If built: acceptance, fixed here

Native code behind an off-by-default option (`fn_*` entry points unchanged, ABI 30), the passing
chooser only, at the passing format(s):

1. **Parity:** with the option off, 046's gate (28 probe B `d3v18` rows) and 047's gate (28 probe A
   `v36` games) match 28/28.
2. **Pose landing:** a unit test that walking the chosen frame-0 masks on `blocks::Game` lands on
   the chosen frame-18 pose, on stored boards at 20 and 30 Hz, levels 18 and 19-28.
3. **Probe:** 500 probe seeds (20 Hz probe A against `v36`'s stored games, 30 Hz probe B against
   041's stored `d3v18` rows), paired by seed: mean >= +15,000 a game, 95% lower bound > 0, timed
   game <= 1.35x base. Only then the record path (gate, development 500, held-out 1,000,
   comparison 2,000), saving inputs.
4. The non-integration unit suites pass (both commands in PLAN.md).
