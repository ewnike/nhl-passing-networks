# G06 Experiment 03 — Rolling changes and linemate/partner completion (v1)

**Status:** New, exploratory offline test. The code passed syntax and synthetic unit tests; results on the user's G06 files are pending. **This is not an independent held-out test**: we inspected Experiment 02's held-out errors before proposing the new scoring heuristic.

## Research question

Given a team's last *human-reviewed* on-ice forwards or defensive pair, and given that a player change is occurring, can we rank the identity of an incoming skater more effectively than the Experiment 02 uniform-roster, naive cyclic-line, or limited historical-rotation baselines?

The motivating example is FRI at game clock 18:02: #23 and #93 remain, while #39 departs and #86 enters. The previous cyclic benchmark preferred the next complete line, whereas a *linemate completion* prior ought to favor their missing nominal fourth-line teammate #86. The same principle applies to mixed defense pairs. **Never assume all members of a line change together.**

## Inputs; all remain unchanged

- `scripts/reid/g06_shift_aware_next_line_prior_v1.py`: import its original validated parsing, 0–89 sec train / 90–150 sec holdout, rank statistics, and three Experiment 02 baselines
- `docs/reid/G06_P1_shift_aware_prior_holdout_v1_summary.json`: verify that the four input files' SHA-256 values match the original experiment and that the original three metrics reproduce
- `data/pilots/G06_P1/G06_player_linemates_roles_TOI_template_v2.csv`: player numbers, nominal ranks (`LW1`, `C1`, `RW1`, `LD1`, `RD1`, etc.)
- `data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv`: G06 dressed roster and IDs
- `data/pilots/G06_P1/G06_P1_candidate_matchup_intervals_v3.csv`: human-reviewed individual line changes
- `data/pilots/G06_P1/G06_P1_synchronization_anchors_v3.csv`: verified opening live-play clock alignment

The **true incoming skater** and post-change lineup are read only for scoring, never for constructing a candidate ranking. In this experiment the previous on-ice unit and event time remain **human ORACLE context**; the program is **not** discovering shifts automatically.

## Candidate methods (same 12 incoming-player cases)

1. Reproduce the three original Experiment 02 baselines unchanged: uniform roster; nominal cyclic rotation; earlier-events-only history.
2. **Linemate completion:** For an eligible forward not in the previous on-ice group, add +3 if two nominal linemates are already on the ice, +0.75 if one is present. For a defenseman, add +2 when the nominal partner is already on the ice. All candidates retain a base score of 1.
3. **Completion + pure-line cyclic:** Same bonuses, with an additional +1 on the next nominal line/pair *only when the previous unit is an intact nominal unit*. There is no cyclic bonus for mixed groups.

These scores are **heuristic relative ranking values, not calibrated probabilities**. The strengths were selected after studying the prior errors. Do **not** describe any apparent improvement as fresh generalization. No hard exclusions: every eligible not-current same-team forward (or defender) remains in the candidate pool. Unknown and uncertain states must be supported in a later deployment model.

## Rolling change timing sensitivity

For each held-out human-recorded change time, mark the clock seconds within ±0, ±1, and ±2 seconds as potentially uncertain. Count overlapping uncertain seconds rather than treating recorded shift boundaries as exact to the video frame. This is a **sensitivity diagnostic only**. It does not infer the exact substitution time, individual OFF events, or possession from broadcast footage. It does not supply the future lineup to a predictor.

## Run (from Git repository root in NHL-FiftyOne-3.12)

```bash
python -u scripts/reid/g06_shift_aware_rolling_completion_v1.py self-test
python -u scripts/reid/g06_shift_aware_rolling_completion_v1.py preflight
python -u scripts/reid/g06_shift_aware_rolling_completion_v1.py run
```

`self-test` checks the known FRI #86 completion, mixed defensive-pair cases, tie-aware metrics, and preservation of candidate sets using synthetic inputs.

`preflight` reads the original G06 CSVs and Experiment 02 summary; checks source SHA-256 provenance, reproduces all three original baselines, evaluates proposed rankings, and prints an uncertainty-window audit. It writes nothing. **Run only after reading the output and verifying expected counts.**

`run` repeats the validations and creates these two files exclusively (never overwrites):

- `docs/reid/G06_P1_rolling_change_linemate_completion_v1.csv`
- `docs/reid/G06_P1_rolling_change_linemate_completion_v1_summary.json`

## What this does NOT demonstrate

- Automatic substitution recognition or automatic lineup reconstruction
- Calibrated on-ice or identity probabilities
- Persistent player identity recovery or triplet-loss inference; that is subsequent work
- Genuine shift timing precision beyond the manually recorded second
- Fresh holdout accuracy (the same G06 holdout was studied during Experiment 02)
- Any camera-visibility-based inference that a skater is off the ice

## Next experimental step

If the exploratory candidate rankings show a useful gain, develop an **identity-state prior with explicit rolling-change uncertainty and abstention**, then test it on a *new, independently reviewed* segment or reserved evaluation data after finalizing methodology. Combine with frozen triplet-loss scores only after separately validating its contribution. The reserved G07 test data are never opened by this experiment.

**Non-negotiable invariant:** Disappearing from the camera is NOT evidence of leaving the ice. Keep `camera_visibility`, `on_ice_status`, `temporary_track_id`, and `persistent_sihf_identity` separately maintained.
