# Experiment 046 - the wide third unknown piece (d3w) at 30 Hz

Lead decision, 2026-11-22, after the 09:06 consult (ses_fedbc4d86d8e566632d1) and
against PLAN.md section 6's next step (the late-network re-teach). Chosen because 040's
negative d3w result was measured at 20 Hz only, and the 20 Hz search is saturated where
the 30 Hz search is not: at 30 Hz d3v18's gains came from exactly this lever (041: d3
+114,085 and d3v18 +204,215 on probe B against v39r), so "wider, not deeper" is unpriced
at 30 Hz while a late-net re-teach is priced at +10-30k at best.

Code: src/block_stack_ai/experiment046.py (worker: brief.md in this folder).

## 1. What it asks

040 measured d3w - the third unknown piece at the commit, four roots, k 4, k2 2, from
level 29 (deep3 [29,1000,4,4,2]) - at 20 Hz on v36, and it lost (-8,297, 95%
-22,911..+6,632; deaths at 230-319 44 -> 44). The 30 Hz record agent d3v18 plays the
narrow version ([29,1000,2,2,2]) under 035's search from level 18. 046 asks the one
change d3v18 -> d3w at 30 Hz, networks unchanged.

It is one change, so a result is attributable: d3w is d3v18 plus four roots at the third
unknown piece instead of two.

## 2. Format and seeds

30 Hz (2-frame tap spacing), 300 ms reaction, level-39 double killscreen, level-49 cap -
v39r's format and d3v18's. Probe B: the 500 seeds in runs/041/probe_b_seeds.json
(sha256 1025098a...), the seed list 041's own d3v18 set was played on.
runs/041/b_d3v18.jsonl (500 games, mean 2,580,002, search commit 18 + deep3
[29,1000,2,2,2], networks V18 / V29 / V39', library 67d501e3... ABI 29, engine 4d46782)
is the base: pairing by seed needs no new base games.

Probe A and probe B are screening; neither is ever quoted as the record. 012's held-out
1,000 stays untouched until a record attempt.

## 3. Why the pair is valid without a new base run

046's rows are played on a later fallgorithm commit than the base rows (1e731b89). The
licence is the gate: 046's d3v18 replays the first 28 stored probe B rows field for field
(score, lines, level, stopping reason, bands, clears, band clears, state hashes, tap
check) through 046's own code path. Engine commit and native library sha256 and ABI must
match between the two sets, and table refuses otherwise.

## 4. Measures

Primary: score, paired by seed against b_d3v18, mean difference with a 95% bootstrap
interval (10,000 resamples, experiment012.paired's seed). Secondary, reported whatever the
score says: lines, deaths by band (before 230 / 230-319 / 320-329 / 330+), P(320), P(39),
tetris share of lines and points per line by band, and seconds a game.

## 5. Compute

CPU only; GPUs stay with the chess-model runs on both cards (pid 830615, 852015). time
measures d3w on 4 seeds x 7 copies at 28 jobs before the set. From 040's 20 Hz timings
(d3w 398.9 s against d3 143.3 s, x2.78) and 041's d3v18 at 30 Hz (254.4 s a game at 28
jobs), d3w should land near 700 s a game -> about 3.5 h for 500 games at 28 jobs. The
timing decides the estimate; if it lands over 600 s a game, PLAN's rule applies to a
record attempt (the owner's OK first) but not to this screening set.

## 6. What each result leads to

- d3w gains >= +15,000 with the interval above 0: the 30 Hz search lever is not
  exhausted. d3v18 + the wider third piece becomes the candidate record agent, and its
  record attempt (gate, development, held-out, then comparison) needs the owner's OK
  first if it is over 600 s a game.
- a gain above 0 but under +15,000: the wider piece is not worth its cost at 30 Hz; 30 Hz
  search closes and the next step is the late-network re-teach at 30 Hz, starting from
  d3v18's stored games.
- flat or negative: same as above, and 040's 20 Hz result is confirmed as
  format-independent.
