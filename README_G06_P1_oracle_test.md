# G06 P1 manual shift-context oracle — frozen V2 Re-ID test

**Status:** The 90-event pilot timeline has been audited. Actual Re-ID test accuracy is **not yet measured** in this sandbox because the user's Mac-only frozen PyTorch checkpoint and archived G06 crop JPEGs are not mounted here. The test is designed to run read-only in the existing `NHL-FiftyOne-3.12` environment.

## Research question

On *exactly the same G06 Period 1 player crops*, does restricting the pretrained V2 Re-ID similarity ranking to candidates known to be on ice at that video instant improve top-1 SIHF identity accuracy? The manual lineup is an **oracle constraint**; this does **not** establish that shifts or identities can already be inferred automatically.

## Inputs

- `scripts/reid/evaluate_g06_p1_onice_oracle_v1.py` — new read-only evaluation.
- `data/pilots/G06_P1/G06_P1_FRI_events_v3.csv` — **41** FRI researcher-reported events.
- `data/pilots/G06_P1/G06_P1_HCD_events_v3.csv` — **49** HCD researcher-reported events.
- `data/pilots/G06_P1/G06_P1_candidate_matchup_intervals_v3.csv` — **24** provisional combined on-ice intervals, covering 180 elapsed game seconds.
- `data/pilots/G06_P1/G06_P1_synchronization_anchors_v3.csv` — original clock/MP4 anchors.
- Existing repo scripts, frozen V2 checkpoint, G01–G05 gallery crops and G06 validation crops in the verified local archive, and G06 official SIHF roster.

The script does not write, retrain, or modify any existing data. The original v3 events and provenance fields are preserved.

## Primary evaluation window

Use **20:00 to 17:29** on the game clock (MP4 `00:03` to `02:34`) before the first stoppage. 151 seconds of elapsed game time are covered; one second (`18:43` to `18:42`) contains an incomplete transition, and detections within one second of reported substitution boundaries are withheld to avoid overconfident hard filtering. A G06 P1 `frame_000138.jpg` source sample is provisionally mapped to MP4 second 137 based on the prior G06 source-frame audit. Confirm this mapping against actual filenames in the returned diagnostic output before interpreting accuracy.

The *remaining 29 game seconds* are retained in the ledger but **excluded from the first performance comparison** because the video/game-clock offset changes during two stoppages and the exact restart frames have not yet been independently verified. The researcher reports no further substitutions before the 16:54 goal-review stoppage, which is useful for later expansion.

## Comparison on the same eligible images

1. Full **45-player** gallery.
2. G06 positive-TOI roster: **38 identities**.
3. Same roster constrained by ground-truth team: **~19 identities (team oracle)**.
4. **10 on-ice skaters** across both teams (shift oracle, team not assumed).
5. **5 on-ice skaters from the labeled team** (shift + team oracle).

Goalkeeper detections are not scored in this *skater* experiment; goalies can be evaluated independently. An observed skater whose independently verified label is absent from the manually recorded on-ice pool is flagged for audit, not quietly forced into the pool. Results report both the count of scored crops and excluded/unmappable samples. This sample is not comparable directly to the previous full-G06 25.26% until all methods are reevaluated on the same eligible subset.

**Important:** A true-identity-preserving candidate filter can only improve or maintain top-1 ranking relative to a superset; however, incomplete shifts, bad time sync, substitutions, replay, or team-classification mistakes can remove the true identity and cause failures. The five-player experiment is an optimistic upper-bound research result, not current deployable performance.

## Installation and execution

Extract the ZIP into the existing `~/Documents/github/nhl-passing-networks` repository, preserving directories and without overwriting files. Ensure your usual `NHL-FiftyOne-3.12` Python environment is activated. From the repository root run:

```bash
python -u scripts/reid/evaluate_g06_p1_onice_oracle_v1.py
```

A read-only timeline audit without opening any JPEG or checkpoint can be run using `--pilot-only` instead. The evaluator stops if the frozen checkpoint/source archive/SIHF roster provenance disagrees with the verified G06 baseline, reproduces the previous **264/1,045** unrestricted G06 score as a safety check, then measures all five candidate sets on the **same** eligible G06 first-period images.

**Protection:** G07 crop images are never opened, and all original datasets, QC exports, prior scripts, model weights, S3 objects, and source videos remain untouched.
