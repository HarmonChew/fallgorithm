# 046 brief: d3w at 30 Hz (the coding worker's spec)

Read `src/block_stack_ai/experiment041.py`, `experiment040.py`, `experiment039.py`,
`experiment035.py` first. 046 reuses their helpers and matches their style: a module
docstring that spells out every command and rule, argparse subcommands, the same
`_write`/`_load`.

**Question.** 040 measured `d3w` (the third unknown piece wider: `[29,1000,4,4,2]`, four
roots, k 4, k2 2, from level 29) at 20 Hz only, and it lost there. The 30 Hz record agent
is 041's `d3v18`. 046 asks the same one change at 30 Hz.

**Settings.** `SETTINGS = ("d3v18", "d3w")`.
- `d3v18` = `e41.search_of("d3v18")` (commit_level 18, adjust_k 8, adjust_max_level 28,
  deep2_level 18, deep2_k 4, deep3 `[29,1000,2,2,2]`), `e41.network_paths("d3v18")`.
- `d3w` = that base with `deep3` `[29,1000,4,4,2]`, same networks.
- Do not change `experiment041`'s `SETTINGS`, `search_of` or its tests: 046 is
  self-contained.

**Code.**
- `_game(seed, setting)`: `e41._game`'s `native.late_hybrid_game` call verbatim, with that
  setting's search and `deep3` as a tuple.
- Rows: `e39.game_record` with ids from `e41.run_ids` (agent = setting, record_agent
  `v39r`, tap_hz 30, search, networks, library, versions, seeds file + sha256, seeds
  list); each game through `e41._job`'s `register.checked_game` plus `e39.tap_check` and
  `wall_seconds`.
- `gate [--games 28] [--jobs N]`: play `d3v18` on the first 28 seeds of
  `runs/041/probe_b_seeds.json` through 046's own path and require each row to equal the
  stored `d3v18` row of that seed in `runs/041/b_d3v18.jsonl` on every field the stored
  row holds except `wall_seconds` and `decision_seconds`. The stored file keeps no
  inputs, so the row is the replay check. Write
  `experiments/046-wide-search-30hz/wiring_check.json` with games, matched_games,
  matched, per_game, library, versions, wall_seconds.
- `time [--jobs 28]`: `d3w` on the first 4 probe B seeds, 7 copies each (28 games, 040's
  timing); rows to `runs/046/timing-d3w.jsonl`, `timing.json` with search, seeds, jobs,
  seconds_a_game, mean_seconds_a_game, mean_score, mean_lines.
- `play --setting d3w --jobs N [--seeds FILE] [--out FILE] [--limit N]`: probe B by
  default, default out `runs/046/d3w.jsonl`; resume, refusing a file of another setting,
  search, networks, seeds file, commit, library or engine (`e41.require_resumable`,
  `e39.require_clean`); refuse rows whose engine or library differ from
  `wiring_check.json` (as 040's `require_gate`).
- `table --rows runs/046/d3w.jsonl --out experiments/046-wide-search-30hz/table.json`:
  base = the `d3v18` rows of `runs/041/b_d3v18.jsonl`, paired by seed through
  `e41.paired`; bar `e41.bar` (+15,000 and the 95% lower end above 0) on a complete set
  only; `e41.band_style` and `e40.report` for each set; record each set's commit, engine
  and library and refuse a pair whose engine or library differ from each other or from
  `wiring_check.json`. The fallgorithm commit differing is expected (the base rows are
  commit 1e731b89) and the gate is what licenses the pair: say so in the docstring.

**Tests** (`tests/test_experiment046.py`, no real games: monkeypatch
`native.late_hybrid_game`): `d3w` differs from `d3v18` only in `deep3` and each passes its
own tuple; networks are 041's `d3v18` set; the gate compare accepts a matching row and
fails on one changed field; table arithmetic on synthetic rows (+20,000 all positive
passes, +10,000 fails, a partial set gets no bar line); refusals: another agent's rows, a
duplicate seed, rows whose library differs from `wiring_check.json`.

Do not write `predeclared.md` or `plan.md`; the lead writes those.
