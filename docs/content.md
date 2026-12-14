## Abstract

In NES Tetris, a long piece can clear four lines at once. At high speed, it can land before the player has time to move it into the gap.

Fallgorithm finds the moves it can physically make, looks ahead at the pieces that might come next, and uses a neural network to estimate how many points the resulting board is worth. We tested two versions, **Fallgorithm 20Hz** and **Fallgorithm 30Hz**, named for their maximum tapping speeds.

Across 2,000 games at each speed, Fallgorithm averaged **48,795 more points at 20 Hz** and **118,546 more at 30 Hz** than the highest published BetaTetris average at each speed. Most of the lead came from level 29 onward. The two projects used separate games and slightly different rules. Fallgorithm’s game clock paused during calculation.

## The challenge

At level 18, clearing four rows at once earns 22,800 points. Four single clears at the same level earn just 3,040. Players often leave a narrow gap, called a *well*, for a vertical long piece. As the stack grows, a new piece has less distance to fall and less time to move sideways.

Suppose a piece needs to move three columns to the right and has six frames left. If the first tap is available immediately and the path is clear, **only the 30 Hz agent can make all three moves**. Try changing the time available below.

<figure class="timing" id="tap-example">
  <label for="frames">Frames before landing <output for="frames" id="frame-count">6</output></label>
  <input type="range" min="1" max="12" value="6" id="frames">
  <div class="tap-grid" aria-hidden="true"></div>
  <p class="tap-summary" aria-live="polite"></p>
  <figcaption>Each arrow marks a horizontal tap. At 20 Hz, taps must be at least three frames apart. At 30 Hz, they can be two frames apart. Rotations have their own timer.</figcaption>
</figure>

The game runs at about 60 frames per second. At level 29 a piece falls one row per frame. At level 39 it falls two. Both agents wait 18 frames, about 300 milliseconds, before using the preview of the next piece. By then, the current piece may already have landed.

## Watch the agents play

Select **Lv 39** to start both replays where gravity doubles. Watch how much empty space each agent keeps above the stack. In these games Fallgorithm 20Hz clears 337 lines and Fallgorithm 30Hz clears 409.

<div id="replay-root" class="replay"></div>

Of 100 recorded pairs, we selected the one closest to the two benchmark averages by total absolute difference. Both games start from the same seed. The piece generator advances every frame, so different move timings can change which pieces appear later. The agents also use different early and middle networks, so the gap between them cannot be attributed to tap speed alone.

In [Block Stack Arena](https://block-stack-web.harmonchew.dev/), choose **Live AI** to change tap speed and reaction time during a game.

## How it works

**1. Find the reachable moves.** The agent tries combinations of shifts, rotations and waits, one frame at a time. It accounts for gravity, collisions and the time since the last tap. This breadth-first search returns every reachable landing spot and a sequence of button presses that gets there.

**2. Choose a move before seeing the preview.** For each landing, the agent considers every possible next piece. It finds the best response to each and averages their values using the probabilities of the NES piece generator. This method is called *expectimax*.

The agent looks two unknown pieces ahead for the four most promising moves. From level 29 onward, it looks three pieces ahead for the best two. Limiting deeper search to a few candidates keeps the calculation manageable, at the cost of sometimes overlooking a better move.

**3. Adjust when the preview arrives.** If the current piece is still falling after 18 frames, the agent searches again from its actual position. It can now plan for the known next piece. Through level 28, it also looks one unknown piece further for up to eight current moves and eight replies per move.

**4. Estimate the remaining score.** The agent adds the points earned in the search to the network’s estimate of future points. A move that scores nothing now can win if it sets up a valuable clear later.

## How the networks learn

As gravity speeds up, a safe board can become dangerous. Each agent uses three networks and chooses one at the start of each decision. The same network judges all the options in that search.

| Lines already cleared | Levels | Network |
|---|---|---|
| 0–229 | 18–28 | Early, specific to each tap speed |
| 230–319 | 29–37 | Middle, specific to each tap speed |
| 320 onward | 38 onward | Late, shared by both agents |

The late network takes over at level 38, ten lines before gravity doubles. Sharing it brings the total to **five networks**. Each occupies about 370 KB and takes 231 inputs, including the 200 visible cells, board features such as holes, and the number of pieces since the last long piece. Two hidden layers of 256 and 128 units produce one estimate of future points.

During training, the agent plays games and occasionally tries a random reachable move. It revisits the resulting boards with a search that looks two unknown pieces ahead. For each board, it combines the search estimate with points earned and estimates from later in the game. The network learns to predict that combined value. Repeating this process lets a small network use information from a more expensive search.

We compared candidates on development games and reserved a separate set of 1,000 starting positions to measure the selected agents. Neither agent learns during evaluation.

## Results

Games start at level 18 and end when the stack gets too high or the player reaches at least 430 lines. Each Fallgorithm agent played 2,000 comparison games. [BetaTetris v1.0.0](https://betatetris.github.io/btpg/stats/) reports 5,001 games per setting. Its Normal model with high aggression had the highest average score at both speeds.

| Mean points per game | 20 Hz | 30 Hz |
|---|---:|---:|
| Fallgorithm | **1,928,637** | **2,580,785** |
| BetaTetris Normal/high | 1,879,842 | 2,462,239 |
| Fallgorithm lead | **+48,795** | **+118,546** |
| 95% confidence interval for the lead | +36,860 to +60,725 | +103,835 to +132,829 |

On the separate 1,000 held-out games, Fallgorithm 20Hz averaged 1,915,044 points and Fallgorithm 30Hz averaged 2,567,392. Those scores are a second check on performance. We used only the 2,000-game sets for the comparison above.

## Where the lead comes from

**At 20 Hz, most of the gap opens between levels 29 and 38.** Fallgorithm earned 36,514 more points per game in that stretch. It reached level 39 in 83.1% of games, compared with 74.9% for BetaTetris. Once gravity doubled, both scored few additional points.

**At 30 Hz, the biggest difference comes at level 39 and beyond.** That stage accounted for 87,483 points of the 118,546-point lead. Fallgorithm cleared 33.0% of its lines there in groups of four, compared with 28.8% for BetaTetris. It reached the 430-line cap in 43.6% of games, compared with 39.7%.

<figure class="chart-fig" id="chart-bands">
  <figcaption><strong>Scoring by level.</strong> Switch between points per game and the share of lines cleared four at a time. The points average includes games that ended before a stage began, so it reflects both survival and scoring.</figcaption>
</figure>

The difference also appears in a typical game. At 30 Hz, the median score was 2,634,140 for Fallgorithm and 2,533,200 for BetaTetris. The median is the score in the middle when all games are sorted from lowest to highest.

<figure class="chart-fig" id="chart-percentiles">
  <figcaption><strong>How scores vary.</strong> The 50th percentile (p50) is the median. At p10, one game in ten scored below that point. Select a tap speed to compare the same part of each score distribution.</figcaption>
</figure>

## Limitations

**Thinking time.** The benchmark pauses the game clock during search. The 300 ms rule controls when the agent may use the preview. It places no deadline on the calculation itself. On one CPU core, games averaged about three minutes at 20 Hz and five minutes at 30 Hz. Live performance depends on the device.

**Game rules.** Fallgorithm uses a timing-dependent piece generator. BetaTetris uses TetrisGYM v5, where the sequence is independent of play. Fallgorithm can also make more late slides and rotations, and the engines differ in how they handle pieces above the visible board. We have not measured how much these differences affect scores.

**Uncertainty.** To estimate each interval, we resampled the Fallgorithm games 10,000 times. In each trial we drew a BetaTetris average from a normal distribution using its measured mean and standard error. The middle 95% of the resulting differences describes sampling uncertainty. The intervals exclude the effects of rule differences.

## Reproducibility

Download the [20 Hz scores](static/data/comparison-20hz.csv) or [30 Hz scores](static/data/comparison-30hz.csv) and average the <code>score</code> column. Each row is one game. The [release guide](https://github.com/HarmonChew/fallgorithm/blob/main/REPRODUCE.md) explains how to check the intervals, build the CPU runner and verify the five weight files.

To replay the two examples and run one held-out game per agent, use these commands from the built release.

```sh
node docs/static/js/check-games.mjs
python3 fallgorithm.py verify
```

The replay check feeds the saved button presses to the [Block Stack engine](https://github.com/HarmonChew/block-stack/tree/4d467820deb842bad3a1310b24fcfe9947f80292). The second command runs both agents so they choose their moves again. The [research archive](https://github.com/HarmonChew/fallgorithm-research) preserves the original measurements and training records.
