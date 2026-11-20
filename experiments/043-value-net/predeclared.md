# Experiment 043 option C · step 0 protocol (draft, fixed before any fit)

## Inputs and fits

Train on 036 stage 2's sweep-3 training set: rounds 0-2 under `runs/036-data/stage2/`
(round 0 without its first 40 check seeds, 037's `step0_parts("V18")`), with the cached
targets `targets3.npz`, whose key is checked against 036's sweep-3 key exactly as 042
does (`experiment042.training_targets`; the uncached fallback is 037's `build_targets`).
No game is played and no seed is drawn.

Both arms start from v36's V18
(`experiments/036-20hz-full-reteach/stage2/value_sweep2.bin`) and use 036's fit settings
(`experiments/023-self-taught-value/config.json`): CPU, Adam with one-cycle peak learning
rate 0.0003, batch 4,096, 3 epochs, torch seed 23 + 100 x 2 + 3 = 226 set before reading
the warm start (042's order, so `baseline` is 042's baseline fit).

* `baseline`: 231 -> 256 -> 128 -> 1, as 042.
* `wide`: 231 -> 512 -> 256 -> 1. `experiment043.widen` copies each hidden unit
  (unit k of the wide layer is unit k mod n of the narrow one), divides the copies'
  outgoing weights by the number of copies (2), and adds Gaussian noise of 0.01 x that
  layer's weight standard deviation to the copies' incoming weights (torch generator
  seed 43). The global RNG is untouched, so its fit draws the same batches as `baseline`.

`allband` is not fitted (see [plan.md](plan.md)).

Each exported file is read back by the native library on 1,000 test boards and must
match PyTorch within 0.001 Tetrises; the header's hidden sizes are recorded.
`native/net.cpp` reads `hidden` and `hidden2` from the file header and sizes every
layer from them, so a 512/256 network loads without a rebuild (checked by
`tests/test_experiment043.py`).

## The board set and the search's choices

Board set: **036 stage 2 round 3** (`runs/036-data/stage2/round3.npz`, 200 games played
by `value_sweep3.bin` below 230 under 035's search at 20 Hz, 0.5% exploration),
**boards below 230 lines**.

Reconstruction. The rows of a game are stored contiguously in play order (checked: the
number of runs of `game` equals the number of games, else step 0 stops). For each row
below 230 with a next row in the same game, the next row is the board the search left
after placing the next row's `last` piece on it. One vote per such parent board, piece =
the child's `last`. Dropped and counted: the last board of a game below 230 (no
successor), and a child with no piece (none expected).

Validation. A pair votes only if the child board (columns and lines) equals the settled
board of some placement of that piece reachable from spawn on the parent, at the
parent's level gravity and the 20 Hz tap interval (native `reachable` and `settle`;
the stored columns are the 20 visible rows, shifted up by the 2 hidden rows for the
native call). The count of pairs failing the check is reported, with up to 50 of their
row indices.

Measured before any fit (21 Nov, the check only): 116,260 rows, 200 games, 116,067
boards below 230, 7 last boards dropped, 116,060 pairs, **3 fail** the check (rows
48,577, 88,919 and 88,922), 116,057 votes.

A network's choice. `experiment042.one_piece_choices` (native one-piece backup at
20 Hz, the best next board for each of the 7 pieces under the network). It agrees when
its best board for the placed piece has the child's columns and lines. Placements that
leave the same board count as the same choice.

## Fixed bar

`wide` passes if, on the same votes,

    100 x (wide matching - baseline matching) >= 2 x votes

i.e. its agreement with the search is at least 2 percentage points above `baseline`'s.
Nothing else gates.

## Reported for context only (no gate)

* 042's three bar parts for both arms (risk bias on round 3 below 130 lines, one-piece
  agreement with v36's V18 on 037's 3,000 fixed boards, garbage gap), and
  `experiment042.passes_bar` for `wide` against `baseline`'s risk bias.
* Search agreement of v36's V18 (`value_sweep2.bin`) and of `value_sweep3.bin` (the
  network that played round 3) on the same votes.
* Each candidate's sha256, the reconstruction counts and failing rows, timings.

## Commands

In a worktree without `runs/036-data`, link it first:

```sh
repo=/home/harmon-chew/projects/code/fallgorithm
mkdir -p runs && ln -sT "$repo/runs/036-data" runs/036-data
```

```sh
repo=/home/harmon-chew/projects/code/fallgorithm
PYTHONPATH=src CUDA_VISIBLE_DEVICES='' "$repo/.venv/bin/python" -m pytest -q tests/test_experiment043.py

PYTHONPATH=src CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  BLOCK_STACK_ROOT=/home/harmon-chew/projects/code/block-stack \
  FALLGORITHM_NATIVE_LIB="$repo/.build/native/libfallgorithm_native.so" \
  "$repo/.venv/bin/python" -m block_stack_ai.experiment043 step0 --jobs 2
```

One process, at most two CPU threads. Outputs: `baseline.bin`, `wide.bin` and
`step0.json` in this folder. Expected wall time 5-10 minutes (see plan.md).
