# Consult: the next 20 Hz step after 042 D closes

Written 2026-11-21 as a read-only consult. No games, no GPU, no fits and no commits. Sources:
PLAN.md sections 2, 3, 6 and 7; `044-deep-targets/step0b-240000.{json,md}`;
`042-v18-targets/notes.md`; `043-value-net/step0b.md`; the 036, 037, 039 and 040 notes;
the 040 free look. It assumes the full-set relabel confirms D as NULL or NEGATIVE. If D
passes at 1,094 steps, D continues and this note does not apply.

One correction to the brief first. 039 does not put the 20 Hz gap below level 29; that is
its 30 Hz finding. At 20 Hz `v36` leads BetaTetris in bands 18, 19-28 and 29-38 (+9,456 /
+3,595 / +36,514), so the 51,205 must be won inside bands we already lead. Against the
all-Tetris ceiling the room is 198k below 230 lines and 404k at 29-38.

## 1. Pick

**Build 040's `safe` arm, gated by a no-games free look first.** `safe` is an exact-reach
penalty at 230-329 lines: at a danger decision, a placement after which some next piece has
no reachable place loses that piece's share of the value.

Why:

* Everything below 230 lines is now closed by measurement: targets (042 B), width (043),
  our own deeper search as teacher (044, if confirmed), and deeper search in play (040
  `d3e`, +993).
* 29-38 holds twice the room, and 176 of 1,000 games die at 230-329 at about 420k each.
* `safe` is the one arm in the plan dropped by argument, not by a number. 040's two played
  arms added search that still ranks by V29, and 037 measured V29 over-valuing long-drought
  and tall boards by 0.3-0.9 Tetrises. `safe` does not ask the network; it uses the reach
  model. 040's free look found a saving alternative inside the search's own top 8 within 4
  pieces for 176 of 176 deaths.

Cost: about 2 core hours for the free look. If that passes: about 1.5 days of native code
and review, then about 193 core hours of games (500 probe A, a record attempt of 1,528
games, 2,000 `comparison` games, at 173 s a game), which is about 7 wall hours on 28
threads.

It cannot meet the target alone: 037 caps the survival win at 20-30k a game, so the best
case is about +75k against +100k. The owner should hear that with the proposal.

## 2. The best case against it

* **The ceiling is below the gap.** 20-30k against 51,205. A full success still ends
  without the target and leaves the same question for the owner, 1.5 days later.
* **The free look's gate is weak, and says so itself.** The saving decision is a median of
  2 pieces before the death, on a stack of about 13.6 rows in an I drought of about 16.6
  pieces. A save that late probably delays the death by a few pieces, not to 320 lines.
* **The rule is not selective.** Danger is 46.3% of decisions at 230-319. A penalty that
  fires that often will cost Tetrises in the 824 games that survive, which is the trade
  036, 037 and 038 each found expensive.
* **040's played arms moved deaths 44 -> 44 and 44 -> 41.** The lead read that as the band
  being saturated for these networks, and `safe` is another change at the same band.
* **It rebuilds the shared native library**, so the gate and wiring check must pass again.

On this view the honest plan change is to take the margin to the owner now: 20 Hz is at
+48,795 with every sized lever under 30k.

## 3. Two candidates rejected

| candidate | the number that killed it |
|---|---|
| Option A, one more re-teach cycle at 20 Hz | **+75.3k**: 032's V18 warm start on 036's probe A, which stage 2's own sweeps never beat (the whole of `v36` held out at +60.2k, and sweep 6 fell to -214.9k). Re-teaching has no gain of its own to repeat, and the networks already play under the search they were taught with. |
| Real-outcome targets with more games per board (042 B's own suggestion) | **47 games per prefix**: (11.276 / 1.645)^2, what it takes for the between-prefix signal to equal the luck. At 173 s a game, 2,000 prefixes is about 4,500 core hours, 6.7 days on all 28 threads, for a signal-to-noise of 1. |

## 4. The cheapest measurement that tests the pick

A free look in the style of 040's, on `v36`'s stored probe A games (500 games, seeds
14,200-14,699; not held-out, which stays clean for a record attempt). Replay the stored
inputs; no game is played and no move is chosen. At every danger decision at 230-329:

1. Does the played placement leave any of the 7 piece types without a reachable place?
   Count how often, separately for games that die and games that survive.
2. Where it does, what does the search give up by taking its best top-8 placement that
   keeps all 7 alive? Use points plus backup from `native.backup_values`.
3. For each death, did the rule fire 3 or more pieces before the end (040's stricter
   two-ply sense)?

Bar, fixed before the run: deaths with a firing 3 or more pieces early, times 420k, over
500 games, minus firings a game times the mean value given up, is +15k a game or more.
Below that `safe` is not built and the margin goes to the owner.

**Cost: about 2 core hours** (estimate, not measured). The replay is about 1.2 s a game.
Valuing about 48,000 danger decisions at about 0.05 s a board, 044 step 0a's calibration
cost, is about 0.7 core hours. Reach checks and overhead take the rest. No native change.

## 5. What 042's results have already made impossible in PLAN's option table

* **"20 Hz record still `v36` after 040 -> B, then C".** Both are spent. The row has no
  option left.
* **"A's V18 stage fails its guards -> B".** B is closed, so A's V18 stage has no fallback.
* **"A at that format" for 20 Hz.** Its trigger is a record agent changing its search or a
  network. 040 set no record, so the trigger cannot fire at 20 Hz.
* **"gap at 29-38 and the survival trade priced -> C first".** Width is closed at a quarter
  of the bar. The all-band half cannot be fitted from stored data: no row at 320+ lines
  exists.
* **B's taught stage** ("only a passing candidate is taught"). None passed, so there is no
  stage.
* **The 2-point stored-choice bar, in C and in D as written.** D's is unreachable by
  construction: our deep search differs from the stored choice on 17.98-19.97% of boards.
  C's is out of reach in practice: on round 5 the round's own player, three teaching sweeps
  later, beats the baseline refit by 1.07 points (74.11% against 73.04%). No same-data fit
  clears a bar that 036's own later networks did not.
* **D's later stages** (4 seeds for speed, one band taught), if the full-set run confirms
  the 240,000-row result.
* **D's "a GPU card is free" condition** is moot, not impossible: the relabel is CPU work
  and the fits take seconds.
