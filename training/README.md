# How the networks were trained

Each agent estimates future points with a 231 → 256 → 128 → 1 network. The 231 inputs describe the visible board, 18 board features, speed, distance to the cap, drought and previous piece. The export folds normalization into the first layer. One output unit equals 22,800 points, the value of four lines cleared at level 18.

## Fit a candidate

First complete the [native build](../README.md#run-a-game-on-cpu). Use a separate Python 3.12 environment for fitting. The example starts from the released 20 Hz agent, plays a game on a training seed and fits a new early network. It writes a separate file.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install numpy==2.5.4 torch==2.14.0
OMP_NUM_THREADS=1 .venv/bin/python train.py 20hz early .build/candidate.bin --seeds 33593
```

The example uses actual native play, samples exploratory moves with probability 0.005 inside the selected band and keeps the first board crossing into the next band. It searches two unknown pieces ahead with four candidates. It blends estimates backwards along each game with λ = 0.95 and includes children of a third of the played boards. The next network values boards crossing a band boundary. At 20 Hz, the middle network hands over to a calibrated value of the shared late network.

The fit uses Adam, a one-cycle learning-rate schedule peaking at 0.0003, three epochs and batches up to 4,096. The batch shrinks for small examples. Pass multiple training seeds after `--seeds`. Use `--device cuda` only for a compatible PyTorch installation. The shared late network is trained at 30 Hz. Keep evaluation seeds separate from training.

## Which network to train

| Agent | Before 230 lines | 230–319 lines | 320 lines onward |
|---|---|---|---|
| Fallgorithm 20Hz | `20hz-early.bin` | `20hz-mid.bin` | `shared-late.bin` |
| Fallgorithm 30Hz | `30hz-early.bin` | `30hz-mid.bin` | `shared-late.bin` |

Use `20hz` or `30hz` for the first argument and `early`, `mid` or `late` for the second. To train the shared late network, use `30hz late`. The late network was trained at 30 Hz. Its output is calibrated for the transition from the 20 Hz middle network during fitting.

The example runs one additional training round. The [weight records](sweeps.json) include the original fit settings, training logs and hashes. The [provenance guide](../PROVENANCE.md) explains what can be reproduced.
