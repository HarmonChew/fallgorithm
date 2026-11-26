# 054A predeclared: would exact per-decision caches make the search at least 1.25x faster?

Written 2026-11-26 **before any code and any game.** This file is the gate; it is committed on
its own so the bar predates the run. Roadmap: `experiments/ROADMAP-next-gen.md` Phase 2, Part 2A
(renumbered 054A); PLAN.md section 3, "Next steps", order 1.

## The mechanism

`NetSearcher` (`native/netsearch.hpp`) caches nothing. Inside one decision the same settled
board can be valued many times: in `backup3` two placements of the first unknown piece can lead,
after the second, to one board with the same lines, drought and last piece, and `deep2_commit`
and `deep_adjust` re-run `backup`/`backup2` subtrees. 035's profile
(`experiments/035-20hz-search-probes/batched-evaluator.md`) puts the value network's forward at
85-86% of a decision, the 18 board features at 7.1% and placement enumeration (`reach.hpp`) at
4.0%. A cache returns a value the search already computed, so **it cannot change a move**: every
cached result must be bit for bit the value the uncached search computes.

Within one decision the network is fixed (`use_late_`/`use_mid_`/`use_lead_` are set once per
`search()`), and `start_level`, the line cap and the lead bonus too, so a value is a function of
`(columns, lines, drought, last)` there. Caches are cleared at the start of every `search()`.

## The tiers (the roadmap's three)

1. **ValCache** - full value: key `(columns[0..9], lines, drought, last)`, value the `double`
   `value()` returns. Direct-mapped, 65,536 slots.
2. **ColCache** - columns only: key `columns[0..9]`, value the 18 features and the first-layer
   partial sum after the biases and the filled cells (`start()` in `native/net.cpp`), so a hit
   skips `board_feature_values` and `start()`; the rest of the forward runs in the same order,
   so the result is the same bits. Direct-mapped, 4,096 and 16,384 slots both measured.
3. **ReachCache** - placements of a `ReachSearch::run` with `record == false`: key
   `(columns, piece, period, rows, interval)`. Direct-mapped, 4,096 slots.

A direct-mapped slot is `hash(key) & (N - 1)`; a lookup hits only on exact key equality; a miss
overwrites the slot.

## The free look (no games played for any bar; no network trained)

An instrumented copy of the library (a patch applied to a scratch copy of `native/`, built
outside `.build/`; the tracked native code is not changed) plays whole games through the same
Python game path the records use (`experiment041._game` for `d3v18`, `experiment040._game` with
`experiment036.search()` for `v36`), selected with `FALLGORITHM_NATIVE_LIB`:

* `d3v18` (30 Hz): the first 8 seeds of probe B (`runs/041/probe_b_seeds.json`);
* `v36` (20 Hz): the first 8 seeds of probe A (`experiment036.probe_seeds("A")`).

Probe seeds are allowed for screening (`experiments/register/SEEDS.md`); nothing is selected or
trained on them here. Each game must end on its stored score and lines (`runs/041/b_d3v18.jsonl`,
`experiments/038-level39-20hz/games/v36-A.json.gz`), or the instrumentation changed play and
nothing is readable (stop).

For every `value()` call the hook records, with `rdtsc`: the call's full key, its columns, its
total time, and the time of its features and of `start()`; for every `record == false` reach
call its key and time; and the time of each `search()` and of the whole game. Bookkeeping time
is measured and removed. From these, per decision, the exact hit counts of each tier (simulated
direct-mapped, cleared per decision) and of an unbounded per-decision cache, by band (18, 19-28,
29-38, 39+) and decision kind (commit, adjust).

**Projected speedup** of a tier set, per format, over all 8 games' decisions:

`speedup = T / (T - saved + overhead)`, with `T` the games' clean time (search plus the rest of
the game loop), `saved` the measured time of the work each hit skips (a ValCache hit: the whole
`value()` call; a ColCache hit on a ValCache miss: its features and `start()`; a ReachCache hit:
the reach call), and `overhead` charged at **100 ns per lookup per tier on every call it sees**
(hash, probe, compare, and the copy on a miss). Reach is counted only where measured.

## The gate, fixed here

**BUILD 054A** (the chosen tiers in `native/netsearch.hpp`, on by default) **only if** some tier
set projects **at least 1.25x on `d3v18` and at least 1.25x on `v36`**. The tiers built are the
smallest set that does, plus any further tier that adds at least +0.05x on either format.

Otherwise 054A closes unrun with its numbers, and PLAN.md moves to 053.

## If built: acceptance, fixed here

The build is kept only if all hold; otherwise it is reverted and the result recorded.

1. **Parity:** 046's gate (`experiment046 gate`, 28 probe B `d3v18` rows, every stored field) and
   047's gate (`experiment047 gate`, 28 stored probe A `v36` games, input for input) both match
   **28/28** on the cached build. No tuning on parity: one failure is a defect to fix, then both
   gates are run again in full.
2. **Measured speedup:** timed whole games, cached against uncached build, same machine, same
   load: 4 seeds x 7 copies, 28 jobs (046's timing protocol), for each format. Mean game time
   must fall by **at least 1.25x** at each format.
3. The non-integration unit suites pass (both commands in PLAN.md), plus a new unit test that a
   searcher with the caches on returns the same `backup`, `backup2` and `backup3` values and
   the same commit and adjust choices as with them off, on stored boards.
