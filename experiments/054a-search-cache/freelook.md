# 054A free look: exact per-decision caches would buy 1.10-1.12x, not 1.25x - 054A closes unrun

Run 2026-11-26 against the gate in [predeclared.md](predeclared.md) (59f5d77), fixed before any
code. No native code in `native/` changed, no network trained, no game played for any bar.
Numbers: [freelook.json](freelook.json). Code: [profile.patch](profile.patch) (instrumentation,
applied to a scratch copy of `native/`), [freelook.py](freelook.py) (games and report).

**Short answer.** Within one decision the search re-values the same board (same lines, drought
and last piece) in 3-9% of value calls at levels 18-28 and 21-26% at 29+. Skipping those calls
saves 12-15% of game time. The best tier set, the full-value cache plus the reach cache, projects
**1.124x on `d3v18` and 1.097x on `v36`**. Adding the columns-only cache makes it worse: its
lookups cost more than they save. Even unbounded caches of every tier with zero lookup cost
would reach only **1.259x and 1.204x** (independent review), so `v36` cannot pass under any
per-decision exact cache. No tier set reaches 1.25x at either format, so **054A is not built**.
PLAN.md moves to 053.

## Setup

* **Instrumented library:** `profile.patch` on a scratch copy of `native/` (built in
  `runs/054a/build/`). Its hooks: `NetSearcher::search` (begin and end of a decision),
  `NetSearcher::value` (key, total time, and the time of `board_feature_values` and of the
  first layer's `start()`), and the five `record == false` reach call sites (`ply_`, `ply2_`,
  `ply3_`). The hooks time with `rdtsc` (TSC 4.292 GHz) and simulate each tier as a
  direct-mapped cache with a generation tag, cleared at every `search()`. Hook bookkeeping
  (hash sets, simulated caches) is timed and taken out of the game time.
* **Games:** the records' own game functions (`experiment041._game(seed, "d3v18")`,
  `experiment040._game(seed, experiment036.search())`) with `FALLGORITHM_NATIVE_LIB` pointing at
  the instrumented library: 8 `d3v18` games on the first 8 probe B seeds and 8 `v36` games on
  the first 8 probe A seeds, one process each, 16 at once. **All 16 ended on their stored score
  and lines**, so the instrumentation did not change play.
* **Projection:** `T / (T - saved + overhead)`, with `T` the games' time without bookkeeping,
  `saved` the measured time of the calls each hit would skip, and an overhead of 100 ns per
  lookup per tier (predeclared).

## Where the time goes (share of game time)

| | `d3v18` (30 Hz) | `v36` (20 Hz) |
|---|---:|---:|
| search | 98.5% | 98.6% |
| `value()` calls in total | 96.0% | 94.6% |
| of which board features | 9.8% | 9.0% |
| of which first layer's cells (`start()`) | 21.6% | 24.5% |
| placement enumeration (record == false) | 2.5% | 4.0% |

## How often a decision repeats a board (share of value calls)

| decision | value calls / decision | same full key (unbounded) | ValCache 65,536 | same columns (unbounded) | ColCache 16,384 on a ValCache miss | share of search time (`d3v18` / `v36`) |
|---|---:|---:|---:|---:|---:|---:|
| commit 18 | ~22,900 | 8.5-8.7% | 7.8-7.9% | 14.3-14.4% | 6.1% | 14% / 20% |
| adjust 18 | ~10,500-10,900 | 3.0-3.2% | 2.9-3.1% | 3.5-3.7% | 0.6% | 7% / 9% |
| commit 19-28 | ~22,600-22,800 | 8.4-8.6% | 7.7-7.9% | 14.1-14.3% | 6.0-6.1% | 11% / 15% |
| adjust 19-28 | ~9,400-9,700 | 2.8-2.9% | 2.7-2.8% | 3.3% | 0.5% | 4% / 6% |
| commit 29-38 (with `deep3`) | ~88,000-90,000 | 23.7-26.1% | 19.1-21.2% | 32.7-35.6% | 9.7-10.6% | 38% / 48% |
| commit 39+ | ~83,000 (`d3v18`), ~47,000 (`v36`) | 20.9-24.2% | 17.5-19.7% | 30.2-33.1% | 9.8-10.3% | 27% / 3% |

Ranges are the two formats. A repeat needs the same board with the same lines, drought and
last piece. Most transpositions (piece A then B against B then A) differ in the last piece, a
network input, so they do not repeat. The repeats that exist come mostly from the third unknown
piece (`deep3`): there the top-k subtrees of different first-piece placements meet.

## Projection (predeclared formula, 100 ns a lookup per tier)

| tier set | `d3v18` saved | overhead | **speedup** | `v36` saved | overhead | **speedup** |
|---|---:|---:|---:|---:|---:|---:|
| ValCache 65,536 | 14.8% | 3.9% | **1.122x** | 11.9% | 3.3% | **1.094x** |
| ColCache 16,384 alone | 4.9% | 3.9% | 1.011x | 4.5% | 3.3% | 1.012x |
| ValCache + ColCache 4,096 | 15.9% | 7.2% | 1.095x | 13.0% | 6.3% | 1.073x |
| ValCache + ColCache 16,384 | 16.7% | 7.2% | 1.106x | 13.8% | 6.3% | 1.082x |
| ReachCache 4,096 | 0.4% | 0.2% | 1.002x | 0.5% | 0.1% | 1.003x |
| ValCache + ReachCache (best) | 15.1% | 4.1% | **1.124x** | 12.4% | 3.5% | **1.097x** |
| ValCache + ColCache 16,384 + ReachCache | 17.1% | 7.3% | 1.108x | 14.3% | 6.4% | 1.085x |
| *bound: unbounded full-key ValCache, no overhead* | | | *1.217x* | | | *1.167x* |
| *bound: unbounded Val + Col-on-miss + Reach, no overhead (review)* | | | *1.259x* | | | *1.204x* |

**Gate: no tier set reaches 1.25x at both formats (none reaches it at either). 054A is not built.**

The verdict does not depend on the overhead charge at `v36`: at 0 / 25 / 50 ns a lookup, the
best listed set projects 1.206 / 1.180 / 1.155x on `d3v18` and 1.166 / 1.145 / 1.124x on `v36`
(review). At zero overhead with every tier unbounded, `d3v18` would scrape past 1.25x
(1.259x) but `v36` would not (1.204x). Caching whole `backup`/`backup2` subtrees does not lift
that ceiling: a repeated subtree is made only of repeated value and reach calls, and the rest of
the game is 1.4-1.5% of its time (1.283x / 1.225x even with that rest removed). The columns-only tier pays least: a hit saves only the features and the cells' part of
the first layer (33-35% of a call), and only 6% (18-28) to 10% (29+) of ValCache misses hit.

## What this means

* The roadmap's premise ("zero caching across transpositions", 2x+ from Phase 2) assumed
  transpositions repeat. Most do not, because the last piece is a network input and the drought
  follows the order. Per-decision exact caching is worth about 10%, not the 1.25x that would
  justify the code and the parity work.
* The time that repeats sits in `deep3`'s commits at 29+ (65% of search time for `d3v18`, 50% for `v36`), which is
  also what 054B (selective deepening) would cut. Per decision, remembering buys little there.
* A ValCache + ReachCache build (~1.1x, bit-exact) stays available if a later experiment becomes
  compute-bound at 29+. It is not built now (AGENTS.md: no speculative infrastructure).

## Independent review (2026-11-26)

A separate reviewer (Fable 5.2) read the predeclaration, the patch, the driver and the raw
profiles, without this note's conclusion. It recomputed `freelook.json` exactly from
`runs/054a/profile/*.json`. It found the keys complete (the network choice and lead flag are
fixed per `search()`, and the line cap and start level per game), all five reach call sites
covered, and the hit simulation and gate logic correct. **Verdict: the gate verdict is correct.**
Its corrections are in the text above: the val+reach set (missing from the first run), the
all-tier ceiling, and overhead sensitivity. Timing biases it found are small and mostly favour
building: the 19% bookkeeping pollutes the CPU cache, so measured value calls are probably a
little slow, and the 100 ns charge is then relatively cheap.

**Outside the gate: caches kept across decisions.** The predeclaration clears every cache at
each `search()`. The reviewer also measured never-cleared caches (the network choice and the lead
flag added to the key) on 4 games per format, all matching their stored results:

| kept across decisions | `d3v18` | `v36` |
|---|---:|---:|
| value-call hit rate (per-decision: 16.1% / 13.5%) | 27.7% | 24.8% |
| Val + Reach, 100 ns a lookup | 1.291x | 1.247x |
| Val + Reach, 50 ns a lookup | 1.331x | 1.283x |

Adjust decisions repeat 23-29% of the previous commit's values. That run used unbounded tables
(32M slots), so a realistic table would hit less and cost more per lookup. This is near the
bar at `v36`, not a pass, and it is not 054A's question. If faster games are ever needed, a
cross-decision cache would have to be predeclared on its own and measured on 8 games per format
with a bounded table size. It is noted here, not queued.
