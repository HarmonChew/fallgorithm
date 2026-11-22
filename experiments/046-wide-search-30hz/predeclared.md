# Experiment 046 - predeclared bar and decisions

Committed 2026-11-22 before any 046 game (the gate is a replay and the timing run is 28
games of one setting, not evidence).

## Bar

d3w beats d3v18 when BOTH hold, on the 500 probe B seeds paired by seed against
runs/041/b_d3v18.jsonl:

1. mean score gain over d3v18 is at least +15,000;
2. the 95% bootstrap interval of that paired gain has its lower end above 0.

This is PLAN section 5's standing rule (041's bar), unchanged: one arm, one base, no
multiplicity correction. Reported whatever the score says: lines, deaths by band, P(320),
P(39), tetris share of lines and points per line by band, seconds a game.

## Decisions fixed in advance

- Pass: the wider third unknown piece joins the 30 Hz agent. It is a candidate record
  agent, not a record: PLAN section 5's record attempt applies (gate, development 500
  paired +15k, held-out 1,000 with the interval's lower end above 0) and comparison is
  played once, only if it is a record. If the timing puts a set over 600 s a game, the
  owner's OK comes before any record attempt, not before this screening set.
- Gain above 0 but under +15,000: read as fail. The number is recorded and is not quoted
  as a result; 30 Hz search closes.
- Flat or negative: 30 Hz search closes; the next step is the late-network re-teach at
  30 Hz (041's n29 network, re-taught at 30 Hz from d3v18's games), with its own
  predeclared bar.
- Any arm over 600 s a game: reported with the number; it does not change this bar.
- The arm plays d3w at full breadth (levels 29 up, no cut to 34-38): 040's cut was
  rejected for the same reason - a cut tests a weaker arm than the one that lifted 30 Hz.

## What this experiment cannot say

It cannot separate "the extra roots help" from "the extra roots change the rollout sample"
beyond the one native setting, and it says nothing about teaching a value under the wider
search (044 closed that route at 20 Hz, negative). It does not touch 20 Hz.
