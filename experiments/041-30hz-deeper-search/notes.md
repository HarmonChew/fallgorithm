# Experiment 041 - 035's search at 30 Hz (notes)

Plan: `plan.md`; bar and decisions: `predeclared.md` (probe A sets) and its addendum of
19 Nov 23:20 (probe B). Status: probe A's six 500-game sets are played and gated; probe B
(five arms, fresh 500 seeds) is running; no record attempt yet.

## Probe A - six settings, 500 seeds each (14,200-14,699), 30 Hz

Gated by `runs/041/gate.py`: every row of all 3,000 games has one agent, one record agent,
`tap_hz` 2 (30 Hz), one seeds file and sha256 (83683092...), one engine, one library, one
fallgorithm commit `91d9d1e`; no dirty tree; `tap_check` passed on every row; clear sums equal
lines in both `clears` and `band_clears`; no duplicate seed; each arm's seed set equals base's;
0 bad rows. Table: `runs/041/table.json` (module `table`, main at `c70ab89`).

| setting | mean | sd | vs base | 95% interval | bar | s a game |
|---|---|---|---|---|---|---|
| `base` (v39r) | 2,413,561 | 331,334 | - | - | - | 73 |
| `c18_d18` | 2,465,182 | 277,461 | +51,622 | +13,116 .. +90,399 | PASS | 138 |
| `d3` | 2,527,646 | 261,339 | +114,085 | +77,215 .. +151,585 | PASS | 281 |
| `v18` | 2,500,543 | 286,755 | +86,982 | +49,586 .. +126,246 | PASS | 113 |
| `n18` | 2,375,268 | 486,755 | -38,292 | -89,203 .. +11,352 | FAIL | 59 |
| `n29` | 2,264,443 | 327,720 | -149,118 | -181,462 .. -117,193 | FAIL | 75 |

One change each, paired by seed on the same 500 seeds (reported, not read for the bar):

- `d3` vs `c18_d18`: +62,463 (+30,814 .. +94,619), 283 / 216 / 1 (higher / lower / equal).
- `v18` vs `c18_d18`: +35,360 (+2,087 .. +69,468), 276 / 224 / 0.

## Mix, the four numbers PLAN section 6 asks for

Tetris share of lines and points a line, by the level at a piece's spawn:

| setting | band 18 share | band 18 pts/line | band 19-28 share | band 19-28 pts/line |
|---|---|---|---|---|
| `base` | 79.1% | 4,714 | 72.2% | 5,731 |
| `c18_d18` | 79.7% | 4,746 | 78.0% | 6,102 |
| `d3` | 79.7% | 4,746 | 78.0% | 6,102 |
| `v18` | 85.0% | 4,995 | 81.4% | 6,315 |
| `n18` | 83.9% | 4,942 | 76.4% | 5,997 |
| `n29` | 79.1% | 4,714 | 72.2% | 5,731 |

BetaTetris normal / high, same measure (039): 84.5% / 4,970 at band 18, 82.4% / 6,356 at 19-28.

## What it says

- The search port gains: `c18_d18` +51,622 and `d3` +114,085, both above the bar. `d3`'s bands
  18 and 19-28 are identical to `c18_d18`'s in all 500 games (its deep3 is [29,1000,2,2,2], off
  below 29), so its whole +62,463 over `c18_d18` is level 29 and up - the band where 039 had us
  level with them at 30 Hz (+4,459).
- 035's search alone moves the 19-28 mix (72.2% -> 78.0%, 5,731 -> 6,102 a line) and barely
  band 18 (79.1% -> 79.7%). 032's V18 on top moves both: 85.0% / 4,995 and 81.4% / 6,315, at or
  within a whisker of their 84.5% / 4,970 and 82.4% / 6,356. 039's arithmetic upper bound on
  closing the 30 Hz mix gap was "at most about +88k"; `v18` delivered +86,982, so the bound was
  close to exact and the gap was the network's, not the search's.
- Both network arms failed. `n29`'s bands 18 and 19-28 are identical to base's (its change is
  230-319 only), so its whole -149,118 is level 29-38: 036's stage 3 network, fitted at 20 Hz
  under 035's search, is much worse there than 030's V29 under base's search at 30 Hz. `n18`
  raises the band-18 mix (83.9% / 4,942) and lowers 19-28 (76.4% / 5,997), and its spread is the
  widest of the six (sd 486,755 against 261,339-331,334 for the others).
- Against predeclared's decision lines: the search arms pass, so 040 moves back or shrinks to
  its no-code arms; no network arm passes, so 042's route is teaching the 30 Hz networks, not
  importing 036's, and 036's stage 2/3 nets are not candidates for it.

## Next

Probe B on 14,700-15,199 (fresh, screening only), five arms at one commit `757d547`: `base`,
`c18_d18`, `d3`, `v18`, and the combined `d3v18` = `c18_d18` + 035's deep 3 from 29 + 032's V18
below 230, i.e. every arm that gained on probe A. Bar as predeclared; `d3v18` against `d3` and
`v18` by seed reported outside the bar. If the combined arm holds, it is the 30 Hz candidate for
the record attempt against v39r's stored games.

## Record attempt tool - `experiment041eval` (code, gate and timing only; no development or held-out game yet)

PLAN section 6 step 2, "record attempt as 035b": `d3v18` (`experiment041.SETTINGS`) against the
standing 30 Hz record `v39r`'s stored games, modelled on `experiment036eval`.

    python -m block_stack_ai.experiment041eval gate [--jobs N]
    python -m block_stack_ai.experiment041eval develop [--jobs N]
    python -m block_stack_ai.experiment041eval heldout [--jobs N]
    python -m block_stack_ai.experiment041eval summarize {development,heldout}

- **Base games and seeds.** 031b's stored games, `experiments/031-v39-retuned-cap/games/
  development-v39r.json.gz` (the register's 500) and `heldout-v39r.json.gz` (012's 1,000). The
  seed list is each file's own `seeds`, checked equal to its episodes, to the stage's list
  (`experiment025._seeds`) and to the game count and v39r mean of 031b's `development.json` /
  `heldout.json` (those two hold no seed list themselves). Nothing new is written as a seed list.
- **Gate** (`record_gate.json`): `base` replays the first 28 stored held-out `v39r` games through
  the module's own game-and-row path (`_row_job`, the one `develop`/`heldout` play `d3v18`
  through); the inputs and every row field a replay fixes (start state, both state hashes,
  score, lines, level, stopping reason, points and clears by band, the 30 Hz tap check) must
  equal the stored game's row. `develop` and `heldout` refuse to start unless it matched 28/28
  on the same library (sha256, ABI) and engine. **Result: 28/28 matched** at `23a9e74`, library
  `67d501e3...` (the same build as probe A/B), engine `4d46782`, 73 s at 28 jobs.
- **Play.** Only `d3v18`; one `experiment041` row a game (`experiment039.game_record` plus
  search, networks, library, versions, `seeds_file` = the stored games file and its sha256,
  `seeds_list` = the stage) appended to `runs/041eval/<stage>-d3v18.jsonl`. Clean tree required;
  a re-run resumes, and refuses a file of another setting, search, networks, stage, games file,
  commit, library or engine, a seed twice, a seed with no stored `v39r` game, or a row whose
  start state is not the stored game's. `heldout` needs `record_development.json` kept.
- **Rule** (predeclared, PLAN section 5): paired by seed against the stored `v39r` games,
  `experiment012.paired` (10,000 resamples, RNG seed 12). Development is kept if the paired
  mean is +15,000 or more and the 95% interval's lower end is above 0; held-out is a new 30 Hz
  record if the interval's lower end is above 0. `summarize` prints the paired mean and
  interval for partial rows with no verdict; a complete set gets the verdict and
  `record_<stage>.json`.
- **Timing check** (4 development seeds, 4 processes, rows kept outside the repository and not
  read for anything): 119 s a game. Probe A's `d3` ran at 281 s a game in its 500-game set, so
  plan on roughly 1-1.5 h for development and 2.5-3 h for held-out at 28 jobs.

## 2026-11-20 - the goal bar at 30 Hz: met

`comparison`, 2,000 games of `d3v18` at 30 Hz on fresh states
(`experiments/register/comparison-seeds.json`), 28 jobs, run lw-8d94db3efe4a, exit 0, 20,422 s
wall (286 s a game). `experiments/039-comparison-betatetris/gate_comparison.py ... 30`:
**2,000 rows, mean 2,580,785, sd 254,736, min 1,251,660, max 3,122,160, rejected 0**, one variant
(fallgorithm `e7007b8`, engine `4d46782`, library `67d501e3...` ABI 29, tap 30 Hz), seeds sha
`cdf86c0a...`.

| reference (30 Hz) | `d3v18` - reference | 95% interval |
|---|---|---|
| BetaTetris normal/high, their best (2,462,239) | **+118,546** | +103,835..+132,829 |
| BetaTetris normal/mid | +151,752 | +138,060..+165,032 |
| BetaTetris normal/low | +485,793 | +473,928..+497,334 |
| `v39r`, 039's 30 Hz record (2,401,203) | +179,582 | not computed (difference of means) |

Table: `runs/041eval/table_goal.json` (runs/ is gitignored).

**Goal bar (PLAN section 8, the owner): mean at least +100,000 over their best setting with the
95% interval's lower end above +50,000. Met at 30 Hz: +118,546, lower end +103,835.**

`comparison` sits +13,393 above the held-out mean (2,567,392), inside trigger 3's ~25k.
Development was kept (+152,708, 2,571,689 vs 2,418,981) and held-out is the new record
(+157,437, 2,567,392 vs 2,409,955).

**What follows (PLAN trigger 1 and step 2's table): 30 Hz is done; all effort goes to 20 Hz.**
At 20 Hz `v36` is 1,928,637 against their 1,879,842 - +48,795, i.e. 51,205 short of the same bar
(039). Next by PLAN's order is step 3 (040) at 20 Hz.
