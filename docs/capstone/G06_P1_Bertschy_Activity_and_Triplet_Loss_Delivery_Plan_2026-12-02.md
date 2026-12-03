# G06 Period 1 — Verified Player Activity Demonstration + Triplet-Loss Research Story

**Plan date:** December 2, 2026  
**Player:** FRI #22 Christoph Bertschy, SIHF ID `150352`  
**Goal:** Produce a finished, reproducible, evidence-linked case study using existing G06 data, alongside an accurate account of the ResNet18 triplet-loss Re-ID research.  
**Scope:** Player identity, tracking, game-clock timeline, manual shift context, camera visibility, and cautiously reviewed spatial observations. Automatic puck possession and pass extraction are outside the current demonstration.

## Two deliverables

### A. Verified player-activity demonstration

Create a compact G06 P1 FRI #22 release, based on already saved data:

1. **Frame-level observations CSV** — timestamp, frame, original detection and track ID, bounding box, evidence source, camera visibility, player identity provenance, and review status.
2. **Game-clock activity timeline CSV** — separately identifies verified visible observations, human-logged on-ice intervals, inferred intervals, and genuinely unknown intervals. Shift boundaries retain the precision and uncertainty of their human source.
3. **Visual timeline** — show the exact distinction between observed and inferred time. Accompany it with the existing 300-frame annotated Bertschy clip where sharing rights permit; otherwise use locally accessible review artifacts.
4. **Short technical README and evidence manifest** — source paths and hashes, clock alignment, data definitions, known limitations and reproduction steps.
5. **Optional spatial annotations** — rink zone and player movement only where frame-specific G06 homography is independently validated. Otherwise show image-space movement, with no unsupported claim of skating speed or physical distance.

### B. Triplet-loss experiment story

A concise narrative accompanying the demonstration:

1. **Motivation** — a bounding-box tracker UID does not establish a player's persistent SIHF identity; track IDs split and can switch persons when players overlap or cameras change.
2. **Method** — 5,444 G01–G05 verified crops, 45 identities, ImageNet ResNet18 with 256-dimensional appearance embeddings and 45 identity logits; cross-entropy plus 0.5 × same-team batch-hard triplet loss (margin 0.3, P=8 identities, K=4 images) using AdamW.
3. **Results** — frozen V2 G06 top-1 264/1,045 = 25.26%. FRI #22 Bertschy: 10/27 correct using 45-player centroid gallery (37.0%); 11/27 after *oracle* FRI-only restriction (40.7%). Two-goalie diagnostic: 25/38 against 45 candidates (65.8%), 26/38 under *oracle* two-goalie restriction (68.4%).
4. **Scientific lessons** — similarity centroids, hard same-team negatives, difficulties with team-uniform changes, number visibility, camera view, crop quality, and physically distinct goalie equipment. The two-image Berra number masking diagnostic shows different sensitivity across frames; it does not prove the network can read jersey digits.
5. **Limits and future research** — no CE-only ablation was run, so the isolated benefit of triplet loss has not yet been established. G06 is development data; G07 remains reserved. Future work may examine diverse, balanced FiftyOne-curated training crops and identity evidence accumulation across reliable tracks.

## Evidence already available

### Human-verified Bertschy track

- FRI #22, SIHF `150352`, G06 P1 source MP4 **00:03–00:13**.
- Temporary BoT-SORT track `S000:6`, human review confirmed the physical player remained Bertschy across the saved annotated sequence.
- **298/300 frames** contain the target track; frames **122** and **182** lack the target observation.
- The 99.3% ratio is numerical detection coverage, *not* automatic player-ID accuracy.
- Local outputs: `local_artifacts/reid/g06_track6_continuity_audit_v1/`, including `track6_full_300frames_review.mp4`, `track6_frame_audit.csv`, `audit_summary.json`, and `track6_human_verification_v1.json`.
- Original cached tracking file: `local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec/tracking/track_observations.csv`.

### Human-reviewed G06 opening shift/context

- Source `data/pilots/G06_P1/G06_P1_candidate_matchup_intervals_v3.csv` places FRI #22 in the manually logged lineup from **20:00 to 19:32 game clock**, 28 seconds. It is a candidate lineup interval, not a 28-second continuously verified visual track.
- The same source has a later candidate #22 presence for **17:29–17:00**, flagged as awaiting confirmation that there were no further changes. Preserve this uncertainty.
- Source `data/pilots/G06_P1/G06_P1_synchronization_anchors_v3.csv`: opening faceoff at **game clock 20:00 / MP4 00:03**; first stoppage at **17:29 / MP4 02:34**, corresponding to 151 elapsed game seconds. After stoppages, game time and video time are not interchangeable via one fixed offset.
- Role/TOI source `data/pilots/G06_P1/G06_player_linemates_roles_TOI_template_v2.csv` lists #22 as nominal RW1, with #17 Biasca and #21 Borgström, and full-game reported TOI **18:22.8**. Full-game TOI is a coarse consistency constraint, not evidence of a particular shift boundary.

### Existing rink geometry research

- G01 Experiment 04: homography estimates for **75/75 consecutive 25-FPS frames**, a temporal-stability diagnostic.
- G01 Experiment 05: homography estimates for **52/60 1-FPS sampled frames (86.7%)**, with documented frame-view failures and qualitative overlay disagreement.
- Independent physical rink-position accuracy has **not** been established by those estimation rates.
- A G06 seven-frame pilot exists. G06 frame 3861 was marked unsafe for physical-coordinate identity gating because projected painted lines visibly misaligned. Original G01 homography matrices are specific to G01 views and are not a substitute for G06 calibration.
- Relevant files: `docs/hockeyrink/experiments/experiment_05_pilot_homography_evaluation.md`, `docs/hockeyrink/experiments/G06_Exp04_frame3861_independent_visual_geometry_audit_2026-12-01.md`, `data/reference/hockeyrink_56_landmarks_iihf.json`.

## Delivery stages and acceptance criteria

| Stage | Task | Concrete output | Standard |
|---|---|---|---|
| 1. Read-only inventory | Check the existing annotated clip, track audit, verification, lineup and sync files | Source inventory with SHA-256 hashes | Reuse source evidence; report missing files |
| 2. Timeline joining | Align the opening clip to game clock and link verified detection observations to human lineup candidates | Two small evidence-linked CSVs | Each row distinguishes direct observation from lineup inference |
| 3. Spatial review | Check any available G06 frame-specific calibration or visual zone annotations | Qualitative zone markers or explicit spatial-unknown field | Use physical meters/speed only if independently validated |
| 4. Demonstration | Render a clean timeline/annotated evidence and brief explanation | Shareable visual case study and README | No invented on-ice observation during camera gaps |
| 5. Triplet-loss story | Explain the frozen V2 training setup, controlled comparisons, failures, and future scope | Short research narrative/figure | No unsupported isolated triplet-loss improvement claim |
| 6. Preservation audit | Record provenance, local file hashes, row counts, versioned outputs | Release manifest | Existing data and experiments remain unchanged; G07 sealed |

## Evidence semantics for the activity timeline

Keep independent fields rather than collapsing everything into a single confidence score:

- `camera_visibility`: visible / not-visible / unknown.
- `person_identity_status`: human-verified / model-suggested / unknown.
- `on_ice_status`: observed-on / manually-logged-on / observed-off / unknown.
- `spatial_calibration`: validated / provisional / failed / unavailable.
- `video_timestamp` and `game_clock`, including alignment method.
- `track_uid`, `detection_id`, `SIHF_player_id`, source frame and review provenance.

A missing bounding box establishes neither a substitution nor a shift end. A similar appearance embedding is not a calibrated identification probability. Human-verified observations and manually logged candidate intervals must remain distinguishable.

## First deliverable milestone

Produce an accurate, inspectable **10-second verified Bertschy track anchored within a 151-second opening live-game context timeline**. Show the manually logged 20:00–19:32 on-ice interval as context, with the verified 00:03–00:13 MP4 observation distinctly overlaid. The remaining 151 seconds may be unknown or manual context instead of fabricated tracked positions.

The final activity demonstration and the triplet-loss explanation are both valuable even though full-period automatic shifts, puck possession and passing are not established.

## First local step: read-only inventory

Run the following command on the project's Mac from the repository root to confirm which immutable artifacts are present, then build small parsers over those files rather than rerunning model inference.

```bash
cd ~/Documents/github/nhl-passing-networks && python - <<'PY'
from pathlib import Path
checks = {
    "Verified track summary": "local_artifacts/reid/g06_track6_continuity_audit_v1/audit_summary.json",
    "Human verification": "local_artifacts/reid/g06_track6_continuity_audit_v1/track6_human_verification_v1.json",
    "Annotated 300-frame video": "local_artifacts/reid/g06_track6_continuity_audit_v1/track6_full_300frames_review.mp4",
    "Per-frame track audit": "local_artifacts/reid/g06_track6_continuity_audit_v1/track6_frame_audit.csv",
    "Cached G06 tracking": "local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec/tracking/track_observations.csv",
    "Tracking metadata": "local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec/tracking/tracking_metadata.json",
    "Manual candidate lineups": "data/pilots/G06_P1/G06_P1_candidate_matchup_intervals_v3.csv",
    "Clock/video alignment": "data/pilots/G06_P1/G06_P1_synchronization_anchors_v3.csv",
    "Player role and TOI": "data/pilots/G06_P1/G06_player_linemates_roles_TOI_template_v2.csv",
    "Rink landmark reference": "data/reference/hockeyrink_56_landmarks_iihf.json",
}
for label, rel in checks.items():
    print(f'{"PASS" if Path(rel).is_file() else "MISSING":7s} {label}: {rel}')
PY
```

After reviewing the inventory, proceed one read-only command at a time. This is a bounded delivery plan, not another exploratory model-development cycle.


## December 3 addendum — existing G06 P1 passing notes also contain clock observations

**Source identified and inspected in GitHub:** `data/pilots/G06_P1/passing_piece05_provisional_2026-11-29/`.

- `G06_P1_passing_events_v1_PREVIEW_PIECES01_02_03A_03B_04_05.csv`: **172** human-narrated candidate events; **139** have `game_clock_release_mmss`, **5** have `film_release_time_mmss`, and **none** has `film_receive_time_mmss` or a frame-indexed release time. The five release-time pairs recorded are event 0060 (14:25 / 09:31), 0064 (13:56 / 10:01), 0069 (12:51 / 12:19), 0097 (10:07 / 18:12), and 0143 (03:34 / 29:37), written as game clock / film clock. Their `clock_alignment_status` values need explicit per-row review; **never** promote this file to a verified pass-event dataset or assume all times are synchronized.
- `G06_P1_lineup_checkpoints_piece05_v1.csv`: **12** later-period human-narrated checkpoints with both `game_clock_mmss` and `film_clock_mmss_as_narrated`. All marked `human_narrated_needs_video_confirmation`. Examples: **07:18 / 21:58**, **06:02 / 24:04**, **05:29 / 27:13**, **01:55 / 33:10**. These are potential timing *navigation aids*, not independently verified clock anchors, and their player lineups should not be automatically propagated through unseen substitutions.
- `G06_P1_piece05_review_flags_v1.csv`: **13** explicit review issues, including a **03:37** icing restart reportedly at **29:07 film clock**, earlier than the prior **29:40** whistle, and duplicate **00:43.4 / 35:29** whistle/restart film timestamps. Preserve contradictions as separate conflicting evidence.
- `README_PIECE05.md` says all 172 provisional passing events require video review, and there is an unresolved 11-second period-end transcription gap. **Do not** imply puck or pass verification based on timestamp use.

**Revised time-alignment methodology:** Merge authoritative `G06_P1_synchronization_anchors_v3.csv` with this **separate provisional source** only through a source-and-status preserving ledger. Keep source file/row, game clock, film time, checkpoint type, alignment confidence/verification, whether the video is live, known discontinuity and reviewer notes. Initial 0–151 seconds have independently documented opening and first-whistle anchors; after stoppages use only locally validated paired events and **piecewise clock mapping** with uncertainty. Never extrapolate one constant MP4 offset through stoppages or a narrative conflict.

**Near-term priority remains unchanged:** deliver the verified 10-second `S000:6` Bertschy track and the G06 player-activity evidence ledger, using additional time observations as separate contextual cues. No new puck-possession or passing-event annotation requirement.
