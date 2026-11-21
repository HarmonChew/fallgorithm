# Experiment 045 free look: 040's `safe` rule does not clear its bar

`safe` (PLAN step 3: at a danger decision, a placement after which some piece type has no
reachable place loses that piece's share of the value) was the only arm in PLAN never
tested. It is not built. On `v36`'s own probe A play the rule would have fired 41 times in
500 games, and only 4 of those firings came 3 or more pieces before a death it might save:
the net is **+2,783.5 points a game against a +15,000 bar**. The rule acts too late.

Definitions, the band and the bar were fixed in [predeclared.md](predeclared.md) before the
run (the owner answered "just follow your recommendations" to
question_3c3d84a3ec30a94b75d7 at 14:30). Numbers: [free_look.json](free_look.json), script
[free_look.py](free_look.py).

## What was run

```sh
PYTHONPATH=src BLOCK_STACK_ROOT=../block-stack .venv/bin/python \
    experiments/045-safe-free-look/free_look.py --jobs 8
```

CPU only, 79.7 s wall, 599 core-seconds - far under the consult's ~2 core hour estimate.
No game is played and no move chosen: `v36`'s 500 stored probe A games (seeds 14,200-14,699,
`experiments/038-level39-20hz/games/v36-A.json.gz`, sha a2309681...) are replayed on their
stored inputs. The replay reproduces the stored result on **500 of 500** games (same lines,
all ending `game_over`), so the search's own top-8 ranking (040's `_ranking` plus
`native.backup_values`) runs on the boards the agent actually saw. Native ABI 29 (library
sha 83c9b125, as 043 disclosed); the 320+ net's sha and both of v36's networks are checked
against the record before any work.

## The counts

| | |
|---|---|
| decisions in 230-329 | 111,794 |
| of those, danger (max height >= 9 or I-drought >= 8) | 51,336 (**45.92%**: the consult's 46%) |
| danger decisions whose played placement leaves a piece type with no reachable place | 117 (0.10% of danger decisions) |
| of those, no top-8 alternative keeps all 7 alive (the rule cannot act) | 76 |
| **firings** (played leaves one dead, some top-8 alternative leaves none) | **41** (0.082 a game) |
| deaths at 230-319 / 320-329 | 44 / 38 (82 dying games, as stored) |
| dying games with at least one firing | 40 of 82 |

Firings by pieces before the death: **1 piece 28, 2 pieces 9, 3 pieces 3, 22 pieces 1**. That
distribution is the result: the played placement only leaves a piece type place-less at the
very end, one piece before it dies. `safe` would have to fire earlier to matter, and firing
earlier is not the rule PLAN describes.

## The bar

    net a game = (deaths with a firing 3+ pieces early / 500) x 420,000
                 - (firings a game) x (mean value given up)

* **One-ply (the measure, fixed in predeclared.md):** 4 deaths, saved 3,360.0, cost 576.5
  (41 firings, mean value given up 7,030.6; median 3,348, p90 17,156, max 58,229; 5 of the
  41 cost nothing because the played placement was already worth more than its best safe
  alternative). **Net +2,783.5 a game against a +15,000 bar: do not build `safe`.**
* **Two-ply (040's stricter sense, reported only):** 2 deaths, saved 1,680.0, cost 403.4
  (18 firings, mean 11,204.4). Net +1,276.6, also below the bar.
* **Ceiling.** If all 40 deaths with a firing were saved and every firing were free the rule
  would be worth +33,600 a game, which would clear the bar. It fails on *timing*, not on
  reach: 37 of 41 firings are within 2 pieces of the death, and 42 of the 82 dying games
  have no firing at all.

## What this does and does not say

* It says: the rule as PLAN writes it, judged on the play it would run on, is worth about a
  fifth of its bar. Both senses of the rule fail, and neither is close.
* It does not price the games that survive (the consult's main objection stays unmeasured)
  or the Tetrises the rule costs at the 45.9% of band decisions that are danger decisions.
  Both would push the net down, not up, so they cannot rescue it.
* **No independent worker review**: the daily coding-session cap is exhausted (three
  refusals today, last at 13:15). Every number above is from the one run of `free_look.py`
  in this tree; a read-only review of this record is queued with the 044 step-0b review for
  00:05.

## What it changes

PLAN step 3's row "`safe` gains as much as `d4x`" cannot happen, and the last untested arm
there is now measured and fails. With 042's option table closed and every sized lever under
30,000 points, 20 Hz stands at **+48,795 against a +100,000 target, 51,205 short**, and this
free look leaves no step in PLAN that could close it. The 20 Hz margin goes to the owner as
the format's result.

**A variant this look does *not* support, written down so it is not re-proposed.** "Make the
same rule fire earlier" was my first reading of the pieces-before distribution, and the
distribution is against it: the rule's whole opportunity window on stored play is 1-2
pieces, because the played placement only leaves a piece type place-less once the board is
nearly committed (28 firings at 1 piece, 9 at 2, 3 at 3, 1 at 22). Firing 2-4 pieces earlier
would mean firing on boards where the played placement leaves *nothing* dead - a different,
unsupported signal - and it cannot be tested in a free look at all, since a changed choice
changes the board from that point on and only games can follow it. No such step is proposed.

## Why it is late rather than blocked

Of the 41 firings, **30 were the search's own top-ranked placement** (rank 1: 5, rank 2: 2,
rank 3: 3, rank 5: 1). The search picked the placement that ends some piece type's reach
because it scored highest, and its best safe alternative scored less - the same saturation
040 measured with `d3w` and `d3e`. So the rule has little room to act: where it can fire, it
is usually asking the search to take a placement the search already priced below the one it
took, and it asks only 1-2 pieces before the death.
