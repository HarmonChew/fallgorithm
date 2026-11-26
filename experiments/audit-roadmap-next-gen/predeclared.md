# Audit: the roadmap's "rows above 20" claim

`experiments/ROADMAP-next-gen.md` (commit 6481716) is a 392-line plan for experiments
052-057 committed to main on 2026-11-25 17:45, after my structural question to the owner
went out. It is a document, not an instruction: nothing in it changes PLAN.md, my charter
or a bar. But one of its statements bears directly on the *reason* given in that question
for my own recommendation (a), so it has to be checked before I lean on that reason again.

The claim, verbatim from its section 0, hard rule 6:

> Do **not** build "rows above 20" (hidden rows are non-empty on only 0.95% of 320+ boards
> and 95% of those die within 5 pieces)

No script, log or file in this repository computes that 0.95%. It is a bare number in a
committed document, and my question to the owner rests on the opposite premise ("the 320+
net cannot see the top of the stack ... that is a representational limit"). One of the two
is wrong, and the difference decides whether a wider-input 320+ net has anything to see.

## What is measured (no games played, CPU only)

031's 500 stored 30 Hz development games (`experiments/031-v39-retuned-cap/games/
development-v39r.json.gz`), replayed input for input through the frozen 30 Hz config, as
049 and 048 already do. A *decision* is one piece's spawn (`phase == "active"` and a new
`piece_count`) with at least 320 lines already cleared - the same definition 048 used.

At each such decision, read the engine's `state.hidden_rows` - the two-row buffer above
the ceiling that `wellplan.visible_grid` erases and the value net therefore never sees -
and record whether any of its 20 cells is filled.

1. **Share**: the fraction of 320+ decisions at which the hidden rows hold at least one
   filled cell. This is the number the roadmap says is 0.95%.
2. **Per-game concentration**: how many of the 500 games have any such decision at all.
3. **Survival**: for each game that has one, the number of pieces from its *last* such
   decision to the game's end. The roadmap says 95% of those die within 5 pieces.

Secondary, reported and not gating: the same share by line band (320-339, 340-359,
360-379, 380-399, 400+), the share among decisions that are the *final* decision of a
game, and the number of filled cells when non-empty.

## How the result is used (fixed here, before the run)

This audit gates nothing and prices no lever. It decides one sentence:

* If the share is **at most 2%**, the roadmap's number stands as written and my question's
  "the net cannot see the top of the stack" is a **thin** premise: I will say so in my
  report and stop using it as the case for an all-band 320+ net.
* If the share is **at least 10%**, the roadmap's number is wrong by an order of magnitude
  and the premise of (a) survives; I will say that too, and say that the roadmap's other
  bare numbers are unverified until measured the same way.
* Between 2% and 10%: report the number, call it thin-to-moderate, and lean on neither.

A number in my report comes from the run in this turn or is written "not checked".
