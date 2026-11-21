# 045 free look: the `safe` arm's bar, fixed before the run (2026-11-21 15:00)

Follows PLAN step 3 (`safe`: at danger decisions a placement after which some next piece has
no reachable place loses that piece's share of the value) and the read-only consult's proposal
(`experiments/CONSULT-next-20hz.md`, section 4). The owner's 14:30 answer to
question_3c3d84a3ec30a94b75d7 ("just follow your recommendations") settles the order: this free
look first, then `safe` only if it clears the bar below.

This file is written and committed before the run starts. Numbers: `free_look.json`, script
`free_look.py` (replay and rule), search's own top 8 and values from 040's `free_look.py`.

## The data

`v36`'s stored probe A games (500 seeds, 14,200-14,699;
`experiments/038-level39-20hz/games/v36-A.json.gz`), replayed on the stored inputs. Probe A is
not held-out, which stays clean for a record attempt. No game is played, no move chosen.

## The definitions (as in the consult, with the band from PLAN step 3)

* **Band**: a decision (one piece's spawn) with lines at the spawn in 230-329 - where PLAN
  says `d4x` and `safe` act.
* **Danger decision**: max height >= 9 visible rows, or I-drought >= 8 (PLAN step 3's own
  definition, unchanged).
* **The played placement**: from the engine's full board, the reachable placement whose
  settled visible board equals the next spawn's.
* **A firing**: the played placement leaves at least one of the 7 piece types with no
  placement reachable from its spawn (at the level after the placement), and some placement
  among the search's own top 8 leaves all 7 with one.
* **Value given up**: the played placement's points + backup, minus the best safe top-8
  placement's. `safe` only fires when its best safe placement is worth less; this is that gap.
* **Saved death**: one death that `safe` avoids. Valued at 420,000 points (one game played from
  230-329 to 330 lines at 036's rate), the consult's figure.
* A death counts only from a firing **3 or more pieces before the death** (the consult's
  stricter sense, "040's stricter two-ply sense" in its words), and separately when the safe
  alternative also keeps every piece a place one piece deeper (040's two-ply check).

## The bar

    net a game = (deaths with a firing 3+ pieces early / 500) x 420,000
                 - (firings a game) x (mean value given up)

**+15,000 points a game or more: build `safe`.** Below it, `safe` is not built and the 20 Hz
margin goes to the owner as the format's result.

The one-ply firing is the measure; the two-ply number is reported beside it and does not
decide. Reason, so it cannot drift: the two-ply check is 040's stricter gate and `safe` as
written in PLAN fires on the one-ply condition, so the arm is judged on the rule it would run.

## What the free look cannot say

* It measures the rule's *firing* on v36's own play, not the games that follow a changed
  choice: a save that delays a death by three pieces instead of reaching 330 is valued as no
  save at all here and as a full one in the bar's first term. That is the consult's main
  objection to `safe` and this free look does not answer it.
* It cannot price the Tetrises the rule costs in the games that survive; the consult puts
  danger at 46% of decisions at 230-319.
* No native code, so no wiring check to pass before it.
