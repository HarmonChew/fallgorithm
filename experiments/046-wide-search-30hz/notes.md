# Experiment 046 - `d3w` at 30 Hz: fail, and inside the noise

`d3w` (the third unknown piece at the commit, four roots, k 4, k2 2, from level 29; `deep3`
[29,1000,4,4,2]) is **+8,472 a game** against `d3v18` on the 500 probe B seeds, with the 95%
interval **-20,221 to +37,270**: it misses both parts of the predeclared bar (+15,000 gain,
lower end above 0). 040's 20 Hz result (-8,297, interval spanning 0) is confirmed at 30 Hz:
more roots at the third unknown piece buy nothing at either format, and 30 Hz search closes
as a lever.

Both late bands move inside the noise - 29-38 +4,398 (-4,556..+13,290), 39+ +4,074
(-21,991..+30,144) - and bands 18 and 19-28 are identical by construction (the two settings
differ only from level 29). It also costs 2.48x: 630.4 s a game against `d3v18`'s 254.4 at
28 jobs.

Protocol fixed in [predeclared.md](predeclared.md) before the first game (the gate 71b403e
and the timing run 464e48b precede it). Numbers: [table.json](table.json), gate
[wiring_check.json](wiring_check.json), timing [timing.json](timing.json).

## What was run

    PYTHONPATH=src .venv/bin/python -m block_stack_ai.experiment046 gate  --setting d3v18 --jobs 28
    PYTHONPATH=src .venv/bin/python -m block_stack_ai.experiment046 time  --setting d3w   --jobs 28
    PYTHONPATH=src .venv/bin/python -m block_stack_ai.experiment046 play  --setting d3w   --jobs 28 --out runs/046/d3w.jsonl
    PYTHONPATH=src .venv/bin/python -m block_stack_ai.experiment046 table --rows runs/046/d3w.jsonl --out experiments/046-wide-search-30hz/table.json

The gate replayed 28 stored `d3v18` probe B rows field for field and matched 28/28 before any
game. CPU only; both GPUs stayed with chess-model (pid 830615 card 0, pid 2640845 card 1).
Play: run `lw-3539f44f0404`, pid 1395854, 11,472 s wall, 500/500 games, 2.62 games/min at the
end. Engine `4d46782`, native library `67d501e3…` ABI 29, fallgorithm `464e48b`; the base
`runs/041/b_d3v18.jsonl` is on fallgorithm `1e731b89` with the same engine and library.

## The numbers (500 games, probe B, paired by seed)

score `d3w` 2,588,474.68 against base 2,580,002.20: +8,472 (-20,221 .. +37,270). Lines
-1.074 (-4.76 .. +2.55). Games higher / lower / equal 254 / 244 / 2 - not a one-sided
difference, the interval is symmetric about a small mean.

| | `d3w` | `d3v18` (base) |
|---|---|---|
| deaths before 230 / 230-319 / 320-329 / 330+ | 1 / 6 / 2 / 268 | 1 / 3 / 1 / 267 |
| games reaching the 430 cap | 223 | 228 |
| P(320) / P(39) | 0.986 / 0.982 | 0.992 / 0.990 |
| seconds a game (28 jobs) | 630.4 | 254.4 |

Points by band, mean a game: 18 653,646 and 19-28 628,407 in both arms (identical by
construction - the settings differ only from level 29); 29-38 805,877 against 801,479; 39+
500,545 against 496,471. Band deltas 29-38 +4,398 (-4,556 .. +13,290), 39+ +4,074
(-21,991 .. +30,144).

Band mix, the two late bands:

| band | `d3w` Tetris share / points a line | `d3v18` share / points a line |
|---|---|---|
| 29-38 | 0.7298 / 8,126.4 | 0.7241 / 8,070.6 |
| 39+ | 0.3424 / 6,123.9 | 0.3305 / 6,005.5 |

## Timing

The 28-game timing run gave 560.9 s a game (619-628 s for the first seven, 443-449 for the
next seven, 571-604 for the rest - the spread is per seed), and the full set landed at 630.4 s
a game, 11,472 s wall at 28 jobs against 041's 254.4 s for `d3v18`: 2.48x. Under PLAN's 600 s
rule at 30 Hz a `d3w` record attempt would have needed the owner's OK first; the screening set
plays regardless, as predeclared. The cost is moot - the arm fails.

## What this closes

- **30 Hz search closes as a lever.** 041's search arms (`c18_d18` +51,622, `d3` +114,085)
  pass their bar and are what `d3v18` already plays; the two arms that made the search
  *deeper* than that - 041's `n18` -38,292 and `n29` -149,118, and now `d3w` at +8,472 with
  an interval spanning 0 - all fail. The settings `d3v18` plays are the best measured at
  30 Hz. Do not reopen `d3w` or `d3e` at either format without a new reason.
- **It does not touch the networks.** `d3v18`'s three networks were all taught at **30 Hz**
  (033's plan, line 10: "Everything so far was trained and judged at 30 taps a second" -
  030's V29 on 4 Nov and 032's V18 on 6 Nov both precede the 20 Hz track), but under 027's
  shallower search, not 041's. What is left for step 7 (048) is a re-teach under the deeper
  search, not a format fix; see "What 048 is now" below.
- **It does not touch 20 Hz.** Step 6 (047) runs next.
