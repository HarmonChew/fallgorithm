# Experiment 047 - the 20 Hz mid-network swap (v36 with 030's V29 at 230-319)

PLAN.md step 6, written in on 2026-11-22 (lead decision, reported as a milestone). Code:
`src/block_stack_ai/experiment047.py`.

## 1. What it asks

`v36` (20 Hz record, `comparison` 1,928,637) and `d3v18` (30 Hz record) run the SAME search:
035's, commit level 18, k 4, adjust on the best 8x8 to level 28, `deep3` [29,1000,2,2,2].
Only the 230-319 network differs - `v36` uses 036 stage 3's `value_sweep1.bin`, `d3v18` uses
030's `value_sweep8.bin` (V29). So the 29-38 band differs between the two record agents by
that one file as well as by tap rate, and 20 Hz's priced room is 29-38.

One change, one question: does `v36` with 030's V29 at 230-319 score more at 20 Hz?

## 2. Why this is not 041's `n29`

041 tested the same network under 041's search at 30 Hz, on probe A, and it failed
(-38,292). A network swap does not transfer across a search change, and 035's 20 Hz search
is a different search: the network was taught under it (030's own sweep), which is the one
reason the swap is plausible here. The `n29` fail is why this is a cheap probe, not a step
with an expectation behind it.

## 3. Format and seeds

20 Hz (2-frame tap spacing), 300 ms reaction, v36's format and frozen parameters. Probe A:
the 500 seeds of `experiments/038-level39-20hz/games/v36-A.json.gz` (sha256
a2309681..., v36's stored games, mean 1,934,859.68, 500 games). Pairing by seed needs no new
base game. Probe A is screening: it is never quoted as the record, and 012's held-out 1,000
stays untouched.

## 4. The pairing licence

047's rows are played on a later commit than the stored v36 games. The licence is the gate:
047 plays `base` (v36 exactly) on the first 28 stored probe A seeds through 047's own code
path and requires every row field and every input to match the stored game. Engine commit,
native library sha256 and ABI must match between the two sets; `table` refuses otherwise.

## 5. Bar

Predeclared in `predeclared.md`, committed before any game: paired mean gain at least
+25,000, the 95% interval's lower end above 0, and the 29-38 Tetris share of lines up at
least +0.05 over the stored base's own 0.5927. Both parts because 039 priced the 20 Hz room
as mix, not survival.

## 6. Compute

CPU only. 041's timing puts a 20 Hz v36-class game at ~173 s at 28 jobs, so 500 games is
~50 min of wall time at 28 jobs, and the arm changes only which file the mid evaluator
loads, so the cost is v36's. The gate (28 games) and the timing run (28 games) come first.

## 7. What each result leads to

- Pass: the 20 Hz record agent's mid network becomes 030's V29, and the record attempt
  follows (gate on `development` 500 paired +15k, held-out 1,000 with the interval above 0,
  then `comparison` once, only if it is a record).
- Gain clears +25,000 but the share misses: fail as a record candidate, recorded with the
  number; the mix lever is re-priced from it, and the next 20 Hz idea comes from there.
- Under +25,000, flat or negative: the 20 Hz mid network is closed with 035's search. The
  next 20 Hz idea has to come from teaching (042 A/C) or something new; 30 Hz continues
  regardless (048 next for it, or a record attempt if 046 passes).
