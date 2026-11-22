# Experiment 047 - the 20 Hz mid-network swap: fail, cost 241k a game

`v29` (v36 with 030's V29 at 230-319, everything else v36's) is **-241,405 a game** against
v36's stored probe A games on the same seeds, 95% interval **-268,911 to -213,531**. The
predeclared bar's gain part (+25,000) fails outright; the mix part passes (+0.058 against a
+0.05 requirement) - and that pass is the interesting part of the failure, because the share
rose while the band's points fell by 238k a game.

Protocol fixed in [predeclared.md](predeclared.md) (committed bef449e, before any game),
plan [plan.md](plan.md) (0abe7a4). Gate 8688fa0 (28/28 input for input), timing 5c4269a
(127.8 s a game). Numbers: [table.json](table.json).

## The numbers (500 games, probe A, paired by seed)

| | `v29` | `v36` (base, same seeds) |
|---|---|---|
| mean score | 1,693,454 | 1,934,860 (-241,405) |
| mean lines | 236.9 | 275.1 (-38.18) |
| deaths before 230 / 230-319 / 320-329 / 330+ | 7 / 332 / 24 / 137 | 7 / 44 / 38 / 411 |
| P(320) | 0.322 | 0.898 |
| P(39) | 0.274 | 0.822 |
| 29-38 Tetris share of lines | 0.6505 | 0.5927 |
| 29-38 points a game | 411,040 | 649,193 |
| 29-38 points a line | 7,192.8 | 6,930.9 |
| 39+ points a game | 1,922 | 5,175 |
| wins / losses / ties | 139 / 351 / 10 | |
| seconds a game (28 jobs) | 147.1 | ~173 (041's figure) |

Bands 18 and 19-28 are identical by construction (the swap is at 230-319 only; the paired
deltas there are exactly 0.0), which is also the cleanest evidence the pairing is sound.

## What it says

The two late bands lose everything, in the order you would expect a style change to work: the
29-38 mix genuinely improves - Tetris share of lines 0.5927 -> 0.6505, up 0.058, past the bar
- but only because the games that reach 29-38 are the ones that survived a mid-game network
that now prefers well-building to survival. 332 of 500 games die at 230-319 against 44 for
v36: **P(320) falls 0.898 -> 0.322**, so the band is played in 2.7 games fewer, and the band's
points fall by 238k a game. 39+ follows (-3,253 a game, interval -4,127..-2,386): even the
games that do reach 330 play the well less well, or die in it earlier.

So the 29-38 Tetris share was never the whole lever. Buying +0.058 of share by a network that
halves mid-game survival is a net loss of 241k, and the bar's two-part design is exactly what
catches this: a single share gate would have called this a pass.

## Consequence

Step 6's fail row applies: **the 20 Hz mid network is closed with 035's search.** 030's V29 is
a 30 Hz network (taught at 30 Hz) and it does not transfer into the 20 Hz search - the same
reading as 041's `n29` at 30 Hz (-38,292), and now measured from the other direction. The next
20 Hz idea has to be teaching (042 A/C) or something new; 30 Hz continues regardless (step 8,
experiment 049, is next and is already written into PLAN.md).

The mirror-image lesson for 048: an imported network carries its whole style, not the band it
was swapped into. 048 re-teaches V39' *under* our own search, which is the only variant now
untried, and 047 is one more reason the expectation there is modest.
