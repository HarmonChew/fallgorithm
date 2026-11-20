# Experiment 043 option C · the network, step 0 (draft)

Does a twice-as-wide below-230 value network choose the stored three-piece search's
placement more often than the present-size network fitted the same way? This is the
offline test in [PLAN.md §6 C](../../PLAN.md). It uses stored Experiment 036 stage 2
data and the existing native library on CPU. No games are played and nothing is rebuilt.
The owner runs step 0 after reviewing the draft.

## Arms

* `baseline`: 042's baseline fit, repeated here: v36's V18 (231 -> 256 -> 128 -> 1,
  `stage2/value_sweep2.bin`) warm-started and fitted on 036's sweep-3 training set
  (`runs/036-data/stage2/targets3.npz`) with 036's fit settings and seed. This is the
  "present network" of the bar.
* `wide`: 231 -> 512 -> 256 -> 1. To keep everything else identical, including the warm
  start, v36's V18 is widened by Net2Net (every hidden unit copied, its outgoing weights
  shared out; the noiseless widening is function-preserving), the copies' incoming weights
  get 1% noise (torch generator seed 43) to break the symmetry - so the wide arm's actual
  start is not the narrow function, it can differ by up to ~1.4 Tetrises - and the fit is
  the baseline's: the same
  targets, settings, seed and batch draws.
* `allband` (one network for the whole game, lines as an input): **not fitted**. 036's
  stage 1 and stage 3 both teach 230-319; the only stored boards at 320 or more are the
  hand-over boards, valued by `max(0, c x V39' backup2)`. A network for 320+ would need
  031's 30 Hz data rescaled with 034's `c`, or new games. That is not a short join, so
  step 0 stops at the wide arm (the coordinator's instruction).

## Bar (fixed in [predeclared.md](predeclared.md) before any fit)

On 036 stage 2 round 3, boards below 230 lines, the wide network's one-piece choice
equals the board the stored search actually left at least 2 percentage points more often
than the baseline's does. Only that gates. For context, step 0 also reports 042's three
bar parts for both arms, and the agreement of v36's V18 and of `value_sweep3.bin` (the
network that played round 3).

## Known limits

* The round-3 search ran with `value_sweep3.bin` below 230, so every network fitted from
  v36's V18 on sweep-3 targets starts close to the player. The bar is relative, on the
  same votes, so this bias is the same for both arms.
* 0.5% of round-3 placements below 230 were random exploration moves. They cannot be told
  apart in the stored rows; they are in every arm's votes alike.
* The widened network inherits the narrow network's solution. A from-scratch wide fit
  would separate capacity from warm start; it is not in step 0.

## Cost

Measured on this workstation (2 CPU threads, existing ABI-29 library): the
reconstruction check over round 3 takes ~7 s; a 3-epoch fit ~30 s per arm; one-piece
choices on the 116,057 votes ~45 s (narrow) and ~95 s (wide). Expected step 0 wall time
5-10 minutes with the retained target cache.
