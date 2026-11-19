# 035 search, v36 setting: where a decision's time goes, and would a batched evaluator pay?

Written 2026-11-19. Measurement only: no network trained, no search or default changed, no
new game played (every decision measured is a position from a stored game, reached by
replaying its stored inputs), no GPU used. Numbers: [batched-evaluator.json](batched-evaluator.json)
(sampled decisions) and the full-game parity section below. Code: [evaluator/](evaluator/)
(`search_bench.cpp`, `CMakeLists.txt`, `run.py`).

**Short answer.** The value network is **85% of a decision** (86% by an independent sampled
profile). Batching its forward with torch on CPU (float32, MKL, one thread) gains at best
**1.78x on the forward (1.71x with building the inputs) at batch 256**, i.e. ~1.4x on a whole
decision. That is under the 2x bar, so **the CUDA path was not built**. The chosen move was
unchanged at every batch size on all 368 sampled decisions, and on every decision of the 3
stored games at batch 256 (section "Played line"). A GPU evaluator could pay (up to ~6x a
decision), but only after the search is reorganised to evaluate one tree level at a time, and
it buys roughly one cheap depth step (the third unknown piece below level 29), not a full
extra ply.

## Setup

* **Search:** 035's `search_for_036` as v36 plays it: deep commit and second unknown piece
  (k 4) from level 18, adjust 8 x 8 to level 28, third unknown piece `deep3` [29, 1000, 2, 2,
  2]; networks `036/stage2/value_sweep2.bin` (< 230 lines), `036/stage3/value_sweep1.bin`
  (230-319), `031/value_sweep5.bin` (320+); 20 Hz / 300 ms (interval 3, reaction 18 frames).
  The bench constructs `NetSearcher` exactly as `fn_deep3_game` does and includes
  `native/c_api.cpp` unchanged (the library sources are not modified).
* **Positions:** the first 3 games of 036's stored held-out `v36` run (seeds 61,737, 24,534,
  27,806; 1,651,380 / 1,928,300 / 2,113,720). The bench drives each game with its stored
  inputs and searches every 12th piece's commit and adjust decision: **368 decisions**
  (85 commits at 18, 63 at 19-28, 65 at 29-38, 3 at 39+; 152 adjusts). All 3 replays ended on
  the stored score and lines, and the plain search's choice reproduced the stored inputs on
  368 / 368 decisions.
* **Machine:** Ryzen 9 9950X (AVX-512), shared with 28-30 game workers the whole time (load
  ~30-40), bench at `nice 10`, one thread. Absolute times are noisy; ratios within a decision
  (all timings for one decision are taken back to back) are what to read.

## 1. Time split of a decision

Two independent measurements:

* **Exact:** `net_forward` is wrapped (net.cpp compiled with `-Dnet_forward=net_forward_impl`)
  and timed with `rdtsc` on each call; the search around it timed the same way.
* **Sampled:** a SIGPROF sampler (1 kHz of CPU time; `perf` is not permitted on this box) on
  a plain, unwrapped run of each decision; each sample's address mapped to its innermost
  inlined source file with `addr2line -i` (33,803 samples).

| part of a decision | share (sampled) |
|---|---|
| value-network forward (`net.cpp`, `net_layer2.cpp`) | **86.4%** |
| board features for the network input (`value.hpp`) | 7.1% |
| placement enumeration (`reach.hpp`) | 4.0% |
| settle and board copy (`board.hpp`) | 1.0% |
| tree bookkeeping (sorts, max, recursion in `netsearch.hpp`) | 0.2% |
| libc / libstdc++ / unattributed | 1.3% |

Exact timing agrees: forward **85.5%** of the search over all 368 decisions (84.8-88.3% in
every decision type). Evaluations per decision: commit 18 / 19-28: ~23,000; adjust 18-28:
~10,000; commit 29-38 (with `deep3`): ~86,000. By search time, commits at 29-38 are 69% of
the sampled decisions' time, commits at 18-28 20%, adjusts at 18-28 9%.

So the "~90% in the network" figure holds (85-86%); the rest is mostly feature extraction,
then reach. Removing the forward entirely would leave ~14%: **at most ~7x per decision**.

## 2. CPU batching (torch 2.14, float32, the exported weights, one thread)

Every network input of each decision was recorded and run through torch
(`addmm`-`relu`-`addmm`-`relu`-`addmm` with the same float32 weights the C++ uses, 231 dense
inputs) in batches of B, in call order. Time per decision (mean of 368), and the gain against
the C++ forward's own time in the same decision:

| batch B | torch forward, ms / decision | + building inputs, ms | gain on the forward | gain incl. inputs | decision time if swapped in, ms | same move |
|---|---|---|---|---|---|---|
| (C++ today) | 106.5 (3.7 us / eval) | - | 1.00x | - | 109.7 | - |
| 1 | 447.6 | 5.7 | 0.24x | 0.24x | 469 | 368 / 368 |
| 16 | 84.8 | 2.5 | 1.26x | 1.22x | 103 | 368 / 368 |
| 64 | 63.3 | 2.3 | 1.68x | 1.62x | 82 | 368 / 368 |
| **256** | **59.9** | 2.5 | **1.78x** | **1.71x** | **78** | 368 / 368 |
| 1024 | 63.9 | 2.7 | 1.67x | 1.60x | 83 | 368 / 368 |
| 4096 | 65.0 | 3.3 | 1.64x | 1.56x | 84 | 368 / 368 |

The curve: one row at a time torch is 4x slower (call overhead); it rises to a plateau by
B 64 and peaks at B 256 (1.78x); beyond that it falls slightly (the activations leave cache).
By decision type at B 256: commits and adjusts at 18-28 1.35-1.44x, commits at 29-38 1.98x.
The C++ forward is sparse (it adds only the filled cells' first-layer rows and skips the
ReLU's zeros), so it costs ~2 us per board on the low boards of 18-28 but ~5 us on the
fuller boards of 29-38, while the dense GEMM costs the same for every board; that is why
batching pays most at 29-38. (Part of that band gap may be load: those decisions ran later
in each game.) Time-weighted over the decision mix, **1.78x on the forward, 1.71x with input
building, ~1.4x on a whole decision**: under the 2x bar, so step 3 (a CUDA path) was not built.

**Numerics.** Torch values are not bit-equal to the C++ values (largest difference 3.8e-5
Tetrises, ~0.9 points) and not bit-equal across batch sizes either (B 1 differs from B 16+).
Parity was tested by re-running each search with the torch values returned in call order
(a call whose input differs from the recorded one, i.e. a changed tree, gets a fresh torch
value and is counted). The move was the same at every B on all 368 decisions; 2 decisions (a
commit and an adjust at level 18, seed 61,737) chose a different top-k subtree on a near-tie
at B 16+ and still played the same move.

## Played line on the 3 stored games (every decision, B 256)

The same bench with `--stride 1 --batches 256` searched **every decision of the 3 games:
4,371 decisions** (1,444 + 1,454 + 1,473), each re-run with torch's batch-256 values
(`full_game_parity` in the JSON; `run.py parity`).

* **Same move on 4,371 / 4,371 decisions**, so the played line of all 3 stored games is
  unchanged with the batched float32 values.
* The plain C++ search reproduced the stored inputs on 4,368; the other 3 are each game's
  final spawn, where no placement is reachable (the game ends; the check counts "no move" as
  a mismatch). All 3 replays ended on the stored score and lines.
* **11 decisions (0.25%) changed tree**: a near-tie flipped which subtrees the top-k kept
  (7 at levels 18-24, 3 commits at 29 and 35), and in every one the move was still the same.
  These are where a move flip would eventually come from over many games.

## How value() calls group per search level

Each tree level's evaluations are independent of each other; the only dependencies are
the top-k selections between levels. With P placements a piece (about 20-25 at 18-28, fewer
at 29+) and R root placements:

| decision | levels as written (depth first) | one batched forward per level would be |
|---|---|---|
| adjust 18-28 (8 x 8) | R x P pairs, then 8 x 8 `backup`s of 7P each | 2 forwards: ~600, then ~9,900 |
| commit 18-28 (deep commit + deep2 k 4) | R `backup`s, then 4 x `backup2` (7P children, then 4 x 7 `backup`s) | 3 forwards: R x 7P (~4,300), 4 x 7P (~600), 112 x 7P (~17,000) |
| commit 29-38 (+ deep3 2/2/2) | the above, then 2 x `backup3` (7P children, 2 x 7 `backup2`s with k 2) | 3 more: ~300, 28 x 7P (~4,300), 392 x 7P (~60,000) |

As the code runs today (depth first), the largest group that needs no reordering is one
`backup` call: 7 pieces' placements, ~100-160 boards. That already sits on the CPU curve's
plateau (B 64-256), so **on CPU, batching per `backup` call captures the whole 1.7x** with a
local change (collect the leaves, one forward, then the max).

**Is one batched forward per level possible without changing the search or its move?** The
search order and every tie rule can be kept: each selection is a stable sort of values in
enumeration order, so a level-synchronous version that computes the same values makes the
same selections and the same move. What cannot be kept is **bit-exact values** with a dense
batched kernel (torch or a GPU): the summation order differs from the sparse C++ forward. On
the evidence above the move did not change (0 of 4,371 decisions; 11 changed trees), but the
stored-game gates (input for input) are not guaranteed by construction. A bit-exact batched
path is possible only by running today's per-row kernel over the batch, which gains nothing.

## Verdict: would a CUDA evaluator pay?

* **Upper bound:** forward is 85-86% of a decision, so even a free forward gives at most
  ~7x per decision; feature extraction (7%) would have to move to the GPU too to get near it.
  A realistic card (fast forward, compact board upload) might give ~5-6x per decision.
* **What that buys:** one more unknown piece everywhere is ~7 x k times the evaluations
  (14x at k 2), more than 6x, so not a full extra ply. It does buy the next cheap step: the
  third unknown piece from level 18 instead of 29 (commits at 18-28 would go from ~23,000
  to ~88,000 evaluations), or wider k at 29-38, at about today's game time.
* **What it needs:** (1) the search reorganised to evaluate level by level (2-6 forwards a
  decision, above), since per-`backup` batches of ~150 are too small for a GPU; (2) many
  games' decisions batched into one GPU worker (28 CPU workers today; a decision at 18-28 has
  only ~600-17,000 boards a level); (3) boards uploaded compactly (10 column words + 5 numbers)
  and expanded to the 231 inputs on the card; (4) a stored-game parity gate that accepts
  float32 differences (compare moves, report flips) instead of bit-exact values.
* **Recommendation:** do not build the CUDA path now. If speed is wanted first, batch per
  `backup` call on CPU (torch/MKL, or a dense AVX-512 kernel): ~1.4x a game, no search
  reorganisation. Build the GPU path only together with a planned depth step it pays for
  (deep3 from level 18), and then with the level-synchronous search.
* **Main risk:** numerics. Any dense batched evaluator gives slightly different values, so
  near-ties can flip a subtree (11 of 4,371 decisions here) and, eventually, a move; the stored-game gates
  would then fail and records would no longer replay bit for bit. Second risk: the CPU
  numbers come from a loaded machine (absolute times uncertain by tens of percent; the
  ratios were taken back to back in each decision).

## Reproduce

```sh
T=$(.venv/bin/python -c "import torch,os;print(os.path.dirname(torch.__file__))")
cmake -S experiments/035-20hz-search-probes/evaluator -B .build/search-bench \
      -DCMAKE_BUILD_TYPE=Release -DTORCH_ROOT=$T -DBLOCK_STACK_ROOT=../block-stack
cmake --build .build/search-bench --parallel
.venv/bin/python experiments/035-20hz-search-probes/evaluator/run.py extract
.venv/bin/python experiments/035-20hz-search-probes/evaluator/run.py play --jobs 3   # ~5 min
.venv/bin/python experiments/035-20hz-search-probes/evaluator/run.py summarize
# full-game parity at batch 256 (~1 h on the loaded box, 3 processes):
W=.build/search-bench/work; mkdir -p $W/full
for s in 61737 24534 27806; do .build/search-bench/search_bench \
  --early experiments/036-20hz-full-reteach/stage2/value_sweep2.bin \
  --mid experiments/036-20hz-full-reteach/stage3/value_sweep1.bin \
  --late experiments/031-v39-retuned-cap/value_sweep5.bin --seed $s \
  --inputs $W/inputs-$s.bin --out $W/full/bench-$s.jsonl --stride 1 --batches 256 & done; wait
.venv/bin/python experiments/035-20hz-search-probes/evaluator/run.py parity
```

Built against engine 4d46782 (`../block-stack`). The bench accepts `--device cuda` (configure
with `-DWITH_CUDA=ON`) for the torch side, but that only moves the recorded batches; it was
not run, and it is not the level-synchronous search a card would need.
