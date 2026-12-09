# Seed register

The seeds in `seeds.json` (drawn by `python -m block_stack_ai.register seeds`, step 0a),
and every use of each set. "Seen" means the results were looked at before a choice was
made, so the set can no longer give an unbiased estimate for that choice.

## How the sets were drawn

Seed `i` of a set is the first two bytes (big-endian) of SHA256 of the set's label with
the index (`fallgorithm-register/<set>/v1/<i>`). A seed is skipped if its native start
state (seed erased) matches one of any `experiments/*/seeds*.json` (10 files, 29,917
start states) or of a seed already picked (screening, then development, then
confirmation). No game outcome was looked at. Only 803 of the 30,720 start states had
never been used, so confirmation has 200 seeds, not the roadmap's 500.

A fourth set, `comparison`, could not come from that draw: only 3 of the 30,720 start
states are free of every `experiments/*/seeds*.json` list, so the rule has nothing to give.
The owner decided on 2026-11-19 to take it from the start states no record agent was fitted
on, checked on, measured on or probed on (`../039-comparison-betatetris/unseen_pool.json`,
2,406 states), and to write the reuse down. Inside that pool the lead drew it: one
representative seed per state (the smallest), ordered by
`SHA256("fallgorithm-register/comparison/v1/<seed>")`, first 2,000, 406 left over
(`../039-comparison-betatetris/draw_comparison.py`; sha256 `cdf86c0a...`). No probe
exclusion is made: every seed list in 035's and 036's `seeds.json` is disjoint from the
2,406 states (14,200-15,199 are positions in 029's list, not seed values). Not fresh in
this register's sense: 1,123 of the 2,000 are also named by an 008-024 seed list, so those
states were played in those older experiments, and the other 877 are named by no seed list
at all. What matters for 039 is that `v36` and `v39r` saw none of them. The register's
`used_seeds()` globs `experiments/*/seeds*.json`, so a set filed as
`comparison-seeds.json` is not counted by it as used; the table row above is the record.

## Sets and their uses

| set | size | uses so far | seen before a choice |
|---|---|---|---|
| `screening` | 100 | 017 (1,778k), V agent sweep 15 (1,676k), Experiment 025's three hybrids (v_h29, v_h39, h_v39), Experiment 026's five deeper-search arms, Experiment 027's three arms (e29_k4 2,140k), Experiment 028's h39 (2,142k, not promoted), Experiment 029's v39 (2,323k), Experiment 030's v29 (2,376k), Experiment 031b's v39r (2,442k), Experiment 032's v18 (2,455k, not promoted), Experiment 033's v39r20 / v29r20 at 20 Hz (1,531k / 1,731k) and v29r20 at 30 Hz (2,179k, side check) | yes: chose v_h29 (025), promoted 026's arms and 027's arms (2026-11-02), stopped 028 (2026-11-03), promoted 029's v39 (2026-11-04), promoted 030's v29 (2026-11-05), promoted 031b's v39r (2026-11-06), stopped 032's v18 (+13.3k vs v39r, 2026-11-07), promoted 033's v29r20 (+199.8k vs v39r20 at 20 Hz, 2026-11-09) |
| `development` | 500 | 017 (1,797k), V agent (1,719k), Experiment 025's v_h29 (1,852k), Experiment 026's five arms (d3_d1b_k8 2,069k), Experiment 027's three arms (e29_k4 2,140k), Experiment 029's v39 (2,306k), Experiment 030's v29 (2,351k), Experiment 031b's v39r (2,419k), Experiment 033's v39r20 / v29r20 at 20 Hz (1,499k / 1,720k), Experiment 035b's v29r20d at 20 Hz (1,858k), Experiment 036's v36 at 20 Hz (1,939k) | yes: kept v_h29 (025), chose d3_d1b_k8 (026) and e29_k4 (027, 2026-11-02/03), kept 029's v39 (2026-11-04), kept 030's v29 (2026-11-05), kept 031b's v39r (2026-11-06), kept 033's v29r20 (2026-11-09), kept 035b's v29r20d (+138.7k vs v29r20, 2026-11-11), kept 036's v36 (+80.6k vs v29r20d, 2026-11-14) |
| `confirmation` | 200 | 017 (1,763k), Experiment 025's v_h29 (1,845k, passed) | yes: v_h29 went on to the held-out run (025, 2026-11-02); spent, no fresh confirmation set is left |
| `comparison` | 2,000 | drawn 2026-11-19 for 039's like-for-like comparison with BetaTetris (`v36` at 20 Hz, `v39r` at 30 Hz, one game each); no game played yet | - |
| 012's 1,000 held-out seeds (`../012-native-cem/seeds.json`) | 1,000 | the established record benchmark: one predeclared config per record attempt (012 to 017, 025's v_h29: 1,836k, then 026's d3_d1b_k8: 2,072k, then 027's e29_k4: 2,133k, then 029's v39: 2,315k, then 030's v29: 2,346k, then 031b's v39r: 2,410k, the 30 Hz record since 2026-11-06; at 20 Hz / 300 ms: 033's v39r20 baseline 1,490k, then 033's v29r20: 1,710k, the first 20 Hz record, 2026-11-09, then 035b's v29r20d: 1,855k, the 20 Hz record 2026-11-11 to 11-14, then 036's v36: 1,915k, the 20 Hz record since 2026-11-14) | - |

Games are stored replayable in `games/` (`<set>-<agent>.json.gz`; the 025 hybrids in
`../025-hybrids/games/`, 027's arms in `../027-deeper-39/games/`, 028's in `../028-hybrid-017-at-39/games/`, 029's v39 in `../029-v39-search-taught/games/`, 030's v29 in `../030-v29-search-taught/games/`, 031b's v39r in `../031-v39-retuned-cap/games/`, 032's v18 in `../032-v18-search-taught/games/`, 033's 20 Hz arms in `../033-v29-20hz/games/`, 035b's v29r20d in `../035-20hz-search-probes/games/`, 036's v36 in `../036-20hz-full-reteach/games/`).

029's training seeds (`../029-v39-search-taught/seeds.json`): 029 used indices 0-1,699; 030 used
1,700-4,099 (1,700-1,899 as extra probe seeds, 1,900-2,299 round 0, 2,300-4,099 rounds 1-9;
`../030-v29-search-taught/seeds.json`); 031 used 4,100-6,099 (4,100-4,299 as extra probe
seeds, 4,300-4,699 round 0, 4,700-6,099 rounds 1-7; `../031-v39-retuned-cap/seeds.json`); 032 used 6,100-8,799 (6,100-6,599 as
its probe seeds, 6,600-6,999 round 0, 7,000-8,799 rounds 1-9;
`../032-v18-search-taught/seeds.json`); 033 reserved 8,800-11,499 (8,800-9,299 as its probe seeds,
9,300-9,699 round 0, 9,700-11,299 rounds 1-8, 11,300-11,499 round 9 not played;
`../033-v29-20hz/seeds.json`); 034 used 11,500-14,199 (11,500-11,999 as its probe seeds,
12,000-12,399 round 0, 12,400-14,199 rounds 1-9; `../034-v29-20hz-true-handover/seeds.json`; it
played no register set: its `choose` picked no network); 035 used 14,200-15,199 (1,000 probe seeds: base, c18, c18_d18, adj12 and the
combined setting on all 1,000, `d3` on the first 500 and its timing on the first 4;
`../035-20hz-search-probes/seeds.json`; no register set played; 036 re-uses them as its
probe set: 14,200-14,699 probe A, 14,700-15,199 probe B; 038's step 0 re-used probe A for
its four column-0 bonus arms, 500 games each, `../038-level39-20hz/games/`, and drew no
training seeds); 036 reserved 15,200-20,999 (stage 1
15,200-15,599 round 0, 15,600-16,999 rounds 1-7; stage 2 17,000-17,399 round 0,
17,400-19,199 rounds 1-9; stage 3 19,200-19,599 round 0, 19,600-20,999 rounds 1-7;
`../036-20hz-full-reteach/seeds.json`) and played stage 1's round 0 and rounds 1-7, stage 2's
round 0 and rounds 1-5 (17,400-18,399; 18,400-19,199 not played) and stage 3's round 0 and
rounds 1-4 (19,600-20,399; 20,400-20,999 not played); the 1,400 reserved seeds not played
were never seen. A later run takes indices from 21,000 on (76 are
left).

Earlier seed sets (probe seeds, dev 0-99 and 100-199 and others) have been used to make
choices many times; treat them as screening or development only, never as confirmation.

054B reused 036's 500 stored 20 Hz probe A games and the first 200 of 041's
30 Hz probe B games, from the frame inputs recovered by 053. It sampled
only stored commits and closed before the probe. [054B report](../054-selective-search/notes.md)

055 used no seeds and played no games. It refitted V18 offline on 036 stage 2's
stored rounds 0-2 and evaluated on rounds 3-5's stored boards, exactly as 043/044.
[055 notes](../055-v2-features-and-loss/notes.md)

056a reused 055's stored training rows and held-out votes. The native
wiring check replayed the first 28 games of probe A with `v36` at 20 Hz
and the first 28 of probe B with `d3v18` at 30 Hz. The offline gate closed
056a before its paired probe. [056a notes](../056a-avx512-nnue/notes.md)

056b's CPU wiring check re-ran the first 28 `v36` games from 036's 20 Hz
probe A (029 training-list indices 14,200–14,699). Probe A has 500 unique
native start states and zero overlap with the development, held-out and
comparison sets. The timing pilot used six repetitions of each of the first four seeds. The paired probe replay-verified all 500 seeds.
[056b notes](../056b-spatial-convnet/notes.md)

057's replay audit reused the first four probe A seeds (`41904`, `57415`,
`42011`, `24811`) and their retained 20 Hz inputs. It used no fresh states.
The prospective paired screen reserves probe A positions 5–104 in stored
order for screening only. [057 audit](../057-v18-calibration/notes.md)
On 2026-12-10 the guarded screen used positions 5–28, seeds `4658`
through `38073`, as its 24-game pilot. It then stopped on its survival
rule. Positions 29–104 remain unplayed for 057.
