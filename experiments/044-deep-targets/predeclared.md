# Experiment 044 option D · protocol (DRAFT, not fixed; the fit's bar is the owner's)

PLAN.md section 6, step 4, option D: teach the below-230 value network (V18 at 20 Hz)
from our own deeper search instead of 036's targets. This draft says what a fit step
needs from step 0a ([step0a.md](step0a.md), [step0a.json](step0a.json)) and the rule
that turns step 0a's numbers into how many training rows are relabelled. Nothing here
is fitted, and nothing is fixed until the owner fixes the bar below.

## What step 0a measures (done, measurement only)

On 036 stage 2 rounds 3, 4 and 5 (the boards below 230 lines; votes exactly as 043:
`search_pairs`, `validate_pairs`), each round's own network (`value_sweep{3,4,5}.bin`),
20 Hz, a fixed random sample of the votes (seed 44):

* `c036` - **calibration**: 036's own search (035's setting: deep commit and second
  unknown piece k 4 from level 18; third unknown piece from level 29, which never fires
  below 230 lines, levels 18-28) as a single-board commit decision
  (`native.net_commit`, next piece not known, flight at spawn). The stored choice is the
  played adjust (preview known, reaction-frame flight state, 0.5% exploration), which no
  single-board native entry reproduces, so `c036`'s disagreement with the stored choice
  is the floor set by preview + flight + exploration, not a search difference.
* `d3_18`: the third unknown piece at the commit from level 18 ([18, 1000, 2 roots,
  k 2, k2 2]).
* `d3_18_r4`: `d3_18` with 4 roots for the third piece (a larger commit budget).
* Four unknown pieces is not measured: the native search has no fourth-piece backup.
  Building it (a `backup4` and a `set_deep4` in `native/netsearch.hpp`, a new argument
  to `fn_net_commit`, an ABI bump from 29, which 036's `library_record` pins) is a native
  change; its cost is estimated in step0a.md's notes, not built.

For each arm: disagreement with the stored choice (count, %, N), disagreement with
`c036` on the same boards (the search change alone), the arm's value of its own choice
vs the stored one on the disagreeing boards (mean, sd, share higher), seconds a board
(search; value), and ESTIMATES for a full round and for the 1,494,152 training rows of
036's sweep-3 set (043 step0.json: 448,387 played + 1,045,765 child rows).

## What a fit step needs from these numbers

1. **Which arm teaches.** The teacher is the deepest arm whose relabelling fits the
   compute budget below; between two arms that disagree with `c036` on about the same
   share of boards (within 1 point at step 0a's N), the cheaper.
2. **What is relabelled.** A row's new target is the teacher's value of that row's board
   (points + the arm's deepest backup, in Tetrises at 18), not a choice. Finding which
   rows the teacher disagrees on already costs a full search of every row (the search,
   not the value, is the expensive part: step0a's search seconds a board), so
   "relabel only the disagreeing rows" saves value calls, not search calls.
3. **The decision rule (draft).** Let r be the teacher's disagreement with `c036` (the
   search change alone, not the floor) pooled over rounds 3-5 at step 0a's N, and C the
   estimated wall hours on 2 CPU processes to search all 1,494,152 rows with the teacher.
   * If C <= B (B = the compute budget the owner sets; suggested 24 wall hours on 2
     CPU processes): search every row; relabel the rows where the teacher's choice
     differs from the stored one with the teacher's value, keep 036's target elsewhere.
   * If C > B and r < X% (suggested X = 10): sample S rows uniformly with S x
     search seconds / 2 <= B, relabel those (all of them, not only the disagreeing
     ones: their new target is the teacher's value either way), and fit on the sampled
     relabelled rows mixed with 036's targets for the rest.
   * If C > B and r >= X%: the teacher changes too many boards for a sampled relabel to
     be a small correction; stop and take the question (a GPU evaluator, a native
     speed-up, or a cheaper arm) back to the plan before any fit.
4. **Floors the fit must respect.** `c036`'s disagreement with the stored choice is
   about the preview, not depth: a fit judged by agreement with the stored choice (043's
   bar) cannot exceed it by relabelling with a preview-unknown teacher. A fit step's
   agreement measure should therefore be agreement with the teacher on held-out boards
   (round 5), with 043's stored-choice agreement reported beside it.

## What the rule gives on step 0a's numbers (for the owner; not a decision)

Pooled over rounds 3-5: r = 5.17% [4.43, 6.02] for `d3_18` (n 3,000) and 5.08%
[3.98, 6.48] for `d3_18_r4` (n 1,200). The two cannot be separated at these N, so by
point 1 `d3_18` is the teacher. Its C is about 43 wall hours (86 core hours) on 2 CPU
processes. With the suggested B = 24 h and X = 10%, the rule gives the sampled branch: S
of about 24 x 3600 x 2 / 0.206, roughly 840k rows. That is just over half of the
1,494,152 rows. `c036`'s floor against the stored choice is 17.98% [17.03, 18.98].

## The fit's bar

**Left for the owner to fix.** (043's option C bar, for reference: +2 percentage points
of agreement over the baseline on the same votes.)
