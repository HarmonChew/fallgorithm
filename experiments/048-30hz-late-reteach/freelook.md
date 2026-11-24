# 048 free look: does V39' misprice the rising middle at 320+?

Run 2026-11-24 before any training and before any game. 031's 500 stored 30 Hz development
games (`experiments/031-v39-retuned-cap/games/development-v39r.json.gz`) replayed input for
input through `freelook.py`; no games played, no training, both GPUs were chess-model's.
Raw output: `freelook-30hz.json.gz`. 500 games, 488 reach 320, 184 at the 430 cap.

A *decision* is one piece's spawn with 320+ lines already cleared: 115,546 of them, 231.1 a
game. At each, the board the agent sees (visible field, hidden rows erased) is scored by V39'
(031's `value_sweep5.bin`) through `native.net_values`, plain, in points; the realised value is
the game's points after that spawn. *Middle height* is the tallest of columns 3-6 - the shape
050's declines showed: a well in column 0 under a 19-row middle. *Bias* is predicted minus
realised. The matched-line bias is, per exact line count, the high-middle group's mean bias
minus the low group's, weighted by min(n_high, n_low), so stage is not the explanation; the
interval is a bootstrap over games (2,000 resamples, seed 20261124).

## The gate, fixed before the run

In `freelook.py`'s docstring, written before the analysis ran (this step played no games, so
no game bar needed a `predeclared.md`; the free-look gate's only record is that docstring):

- **RUN 048** if the matched-line bias is at least **23,000 points a board** (5% of 049's mean
  460,637 points after 330) with a 95% interval above 0, **and** high-middle boards are at
  least **25%** of the 320+ decisions.
- **CLOSE 048 UNRUN** otherwise.

That text and the run landed in one commit (the 045 protocol slip again, which I am not
repeating a third time after this): read the bar as one the lead fixed and stated in advance,
not as a protocol anchored by an earlier commit.

## What the games say

| | all decisions | high middle | low middle |
|---|---|---|---|
| decisions | 115,546 | 3,174 (2.7%) | 112,372 (97.3%) |
| mean predicted | 228,037 | 18,315 | 233,961 |
| mean realised | 298,040 | 19,922 | 305,896 |
| mean bias | -70,003 | **-1,607** | **-71,935** |

Matched-line bias: **+30,707** points a board (95% +21,857 .. +39,447) over 107 line counts.
That is the one leg of the gate that passes.

**The share leg fails, and the effect does not survive the check that matters.** High-middle
boards are 2.7% of 320+ decisions, not 25%: the shape 050 found at the deaths is rare in play.
Among the 184 games that reach the cap - survival conditioned away - the matched-line bias is
**-32,229** over 23 line counts (high share 0.005). The sign reverses. The +30,707 is the
signature of a game about to die, not a value error the search could act on: those boards sit in
games that end below the cap, where realised points are low.

| band | decisions | high share | predicted | realised | bias high | bias low | corr |
|---|---|---|---|---|---|---|---|
| 320-339 | 21,867 | 0.013 | 316,069 | 481,413 | -4,590 | -167,542 | +0.376 |
| 340-359 | 23,312 | 0.015 | 289,340 | 402,686 | +2,014 | -115,131 | +0.426 |
| 360-379 | 21,575 | 0.011 | 264,378 | 324,852 | -15,422 | -60,979 | +0.434 |
| 380-399 | 20,277 | 0.018 | 206,434 | 229,986 | +6,797 | -24,110 | +0.512 |
| 400-419 | 18,368 | 0.034 | 124,611 | 130,660 | -2,612 | -6,169 | +0.636 |
| 420-439 | 10,147 | 0.128 | 50,611 | 44,427 | -1,267 | +7,280 | +0.684 |

The high-middle bias is flat around zero while the low group's is deeply negative, and the low
group's negative bias shrinks as the lines approach the cap: that is the staged value of a
game's remaining points, not a middle-height error.
