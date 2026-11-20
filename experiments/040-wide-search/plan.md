# Experiment 040 - wider and selective search at 230-319 (20 Hz, networks frozen)

Step 3 of [PLAN.md](../../PLAN.md) section 6. Code: `src/block_stack_ai/experiment040.py`,
tests `tests/test_experiment040.py`. Status 2026-11-20: code for the two no-code arms and the
registry of all four; no game played. `predeclared.md` beside this file is a **draft**, not
yet committed as the protocol.

## 1. Question

`v36` (the 20 Hz / 300 ms record, 1,915,044 on 012's held-out) loses 102 of 1,000 held-out
games at 230-319 lines and 74 at 320-329. **Can more search at those lines win some back
without giving up Tetrises?**

Base: `v36` exactly as stored - 036's stage 2 network below 230 lines, stage 3's at 230-319,
031b's V39' from 320; 035's search (deep commit and second unknown piece from level 18, k 4;
adjust on the best 8 x 8 to level 28; third unknown piece `deep3` [29, 1000, 2 roots, k 2,
k2 2]). Networks are frozen in every arm. One change an arm.

## 2. Arms (from PLAN step 3)

One change each, 500 probe A seeds 14,200-14,699 (036's `seeds.json` `probe.A`), paired by
seed against `v36`'s stored probe A games
(`experiments/038-level39-20hz/games/v36-A.json.gz`, 038's checked copy of 036's
`stage3-sweep1-A`; sha256 pinned in the code):

| arm | change | new code |
|---|---|---|
| `d3w` | third unknown piece wider: 4 roots, k 4, k2 2, from level 29 | none |
| `d3e` | third unknown piece from level 18 instead of 29, narrow | none; time it first |
| `d4x` | a fourth unknown piece, only at danger decisions at 230-329 | native |
| `safe` | no extra depth: at danger decisions a placement after which some next piece has no reachable place loses that piece's share of the value | native |

How the two no-code arms map onto the existing native option (`NetSearcher::set_deep3`,
`native.late_hybrid_game(deep3=...)` -> `fn_deep3_game`, ABI 29):

| arm | `deep3` (from_level, to_level, roots, k, k2) | if over 350 s a game |
|---|---|---|
| `v36` (base) | [29, 1000, 2, 2, 2] | - |
| `d3w` | [29, 1000, 4, 4, 2] | cut to [34, 38, 4, 4, 2] |
| `d3e` | [18, 1000, 2, 2, 2] | dropped |

`d3w` widens the three-ply step in two places, `roots` and `k`. `roots` 2 -> 4 makes the
three-ply rescoring cover all four of the two-ply roots the base search keeps (`deep2_k` 4),
where the base rescored only its best 2. `k` 2 -> 4 is the number of placements kept for the
first unknown piece inside `backup3` (2 -> 4); `k2` stays 2, the second unknown piece inside
`backup3`. `d4x` and `safe` need a danger test (max height 9 or more, or
an I drought of 8 or more) inside the native search and, respectively, a fourth unknown piece
and a per-piece reachability penalty; neither exists in `native/` today. The module declares
them and refuses to resolve them (`NativeCodeRequired`).

## 3. Base reference (v36's stored probe A games, read from the file, no game played)

500 games, mean 1,934,860. Deaths (game over) before 230 / 230-319 / 320-329 / 330+:
7 / 44 / 38 / 411. P(320) 0.898, P(39) 0.822. A game: 62.0 Tetrises, 44.8 singles. By band
(18 / 19-28 / 29-38 / 39+): points 658,508 / 621,984 / 649,193 / 5,175; Tetris share of lines
85.7% / 80.4% / 59.3% / 2.6%. Mean decision time stored with the games: 163 s a game.

## 4. Free look (done on another branch; summary)

Done 2026-11-20 by a separate worker on `v36`'s stored held-out games, no games played:
branch `HarmonChew/lw-f3d00c1ca6`, commit 42eae3d, folder
`experiments/040-wide-search-230-319/` (`free_look.py`, `free_look.json`, `notes.md`). It is
not merged into this branch; the two folders are one experiment and should be joined when
both land (a merge decision, left to review). Its numbers, **from the free look; independent
reviewed 08:33, FIT TO COMMIT**:

* Danger share at 230-319: 96,083 / 207,529 decisions = 46.3% (230-329, where `d4x` acts:
  46.7%). An arm that acts only at danger decisions acts at about half of the band.
* Deaths: 176 of 1,000 (102 at 230-319, 74 at 320-329), all game over.
* The last decision at which another of the search's own top 8 placements left every one
  of the 7 piece types a reachable place: within 0 / 2 / 4 pieces of the death in
  0 / 118 / 176 of 176 deaths (stricter two-ply version: 0 / 71 / 163).
* Gate (PLAN, fixed; rereview FIT TO COMMIT 08:33): fewer than a third within 4 pieces would
  drop `d4x` and `safe`. 176/176 is above a third: **the native arms stay in scope, if the
  review confirms the numbers.**

Its caveats, kept as written there: the engine's piece RNG advances every frame, so "next
pieces" are the 7 types, not the stored sequence; a one-ply save only says the next piece
could go somewhere, not that the game would have lived longer (the gate passes because the
measure is weak); in 1 of the 176 deaths the reach model disagreed with the engine (it found
a place for the death piece where the engine ended the game).

## 5. Steps

1. Gate: `experiment040 check` - `base` replays the first 28 stored probe A `v36` games
   through this module's game and row, inputs and row fields (28/28 required on the
   library and engine the arms play on).
2. Timing: `experiment040 time` - `base`, `d3w`, `d3e` on the first 4 probe A seeds; the
   350 s rule decides `d3w` full / cut / dropped and `d3e` kept / dropped (`timing.json`).
3. Commit `predeclared.md` (from the draft, with the timing written in).
4. Arms: `experiment040 play --setting d3w|d3e --jobs 28`, then `experiment040 table`.
5. `d4x` and `safe`: native code, review, a wiring check that each with its change off
   replays `v36`, timing, then the same play and table. Not written yet (notes.md).
6. Two or more arms gain: the combined setting plays probe B (14,700-15,199) once. The
   setting for the record attempt is the best single arm or the combination, by total.

## 6. What each result leads to (PLAN step 3)

| result | meaning | next |
|---|---|---|
| an arm gains and holds on held-out | a new 20 Hz record from search alone | play it on `comparison`; if the target is met 20 Hz is done; else 042 option A |
| deaths fall but the total does not | the trade is priced: survival bought costs as many Tetrises | stop working on survival at 230-319; the room at 29-38 is the Tetris share; 042 option B or C |
| `safe` gains as much as `d4x` | the gain is knowing the exact reach, not depth | keep `safe` (cheaper); note it for training targets |
| `d3e` gains | depth below 29 is not exhausted | 042 option A with it in the search |
| nothing gains | search is exhausted at this band with these networks | 042 option B, then C |
