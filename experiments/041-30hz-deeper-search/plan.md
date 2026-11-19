# Experiment 041 - 035's deeper search at 30 Hz, and two network-only arms

Step 2 of PLAN.md section 6. Code: src/block_stack_ai/experiment041.py (main, 39fb508).
This file and predeclared.md are committed before any game is played.

## 1. What 039 left open

039 measured the 30 Hz record agent v39r at 2,401,203 on the comparison set, 61,036
behind BetaTetris's best 30 Hz setting (normal/high, 2,462,239; 95% -78,181..-44,016).
The loss is on identical lines and is points per line in bands 18 (lines 0-129, -35,208)
and 19-28 (130-229, -62,453); we lead 230-329 (+4,459) and 330+ (+32,165). Their tetris
share of lines at those two bands is 84.5% and 82.4% against our 78.9% and 72.2%.

Our own 20 Hz agent v36 already plays their mix (84.9% / 80.2%) - but v36 and v39r
share only the 320+ network (036's decision.json: below 230 = stage2/value_sweep2,
230-319 = stage3/value_sweep1; v39r = 023's value_sweep15 and 030's V29). So the gap
is consistent with the search and with the early/mid networks, and 039 could not tell
them apart. 041 is built to.

## 2. Settings

Every setting is the 30 Hz / 300 ms record agent v39r (031b's agent, 18 frames
reaction, 2-frame tap spacing), changed in one way:

| setting | change from base |
|---|---|
| base | none: v39r as stored (027's search: deep commit + second unknown piece from level 29; no third unknown piece) |
| c18_d18 | deep commit and second unknown piece from level 18 (035's arm) |
| d3 | c18_d18 plus a third unknown piece at the commit from level 29 (035's d3_setting [29, 1000, 2, 2, 2]) |
| v18 | c18_d18 with 032's V18 (value_sweep9.bin) below 230 in place of v15 |
| n18 | base's search with 036's stage2/value_sweep2.bin below 230 in place of v15 (one change) |
| n29 | base's search with 036's stage3/value_sweep1.bin at 230-319 in place of 030's V29 (one change) |

n18 and n29 are my addition inside the step (18:55, reported): they turn "is the
clear-mix gap the search or the networks?" into a measurement. c18_d18, d3 and v18
are the arms the plan names; v18 combines a search and a network change, so it is read
as an arm, not as a one-change test.

## 3. Format and seeds

30 Hz (2-frame tap spacing), 300 ms reaction, level-39 double killscreen, level-49 cap,
as 039's and 036's rows. Seeds: probe A only, 500 (035's seeds.json probe_seeds,
first 500 = 036's probe A). Probe A is screening: never a record, never quoted as one.
Probe B (500) runs once for whatever survives. 012's held-out 1,000 stays untouched
except to measure a record attempt.

Rows are 039's record format (experiment039.game_record): clears and band_clears by
band, tap spacing checked per game, versions, library, seeds file sha256, network
sha256 per setting; play refuses a dirty tree and a resume from another setting,
search, network set, seeds file, commit, library or engine.

## 4. Measures

Primary: score, paired by seed against base on the same 500 seeds, mean difference with
a 95% bootstrap interval (10,000 resamples, experiment012.paired's seed).
Secondary, reported for every setting: lines, reach 130/230/330, points by band, and per
band (18 = 0-129, 19-28 = 130-229, 29-38 = 230-329, 39+ = 330+) the tetris share of lines
and points per line, as 039's clear_mix.py.

## 5. Compute

CPU only; the two GPUs stay with the chess leads. Six sets of 500 games at 28 jobs.
Wall seconds a game recorded in timing.json on 4 seeds with 4 processes (timing only,
no gain is read from 4 games): base 35.3, c18_d18 69.0, d3 143.3, v18 65.2, n18 36.2,
n29 38.1. All are under the 600 s a game line that would need the owner before a record
attempt. Combined about 193,000 core-seconds; at 28 jobs the six sets are about 2 h
wall if they scale, and each set is measured when it runs.
