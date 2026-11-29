# NHL Puck Tracking & Passing Networks — Durable project continuity checkpoint

**Checkpoint date:** November 26, 2026 (America/Chicago).
**Purpose:** Preserve research continuity across ChatGPT conversations and make the very next technical action unambiguous.
**Data policy:** Preserve original sources, model checkpoints, reviews and SHA256 manifests; run diagnostics read-only first; write new versioned outputs. Never silently overwrite. One Terminal command at a time.
**IMPORTANT:** ChatGPT Project memory is not enabled in this conversation. This file is a durable **external checkpoint**; save it in the project repository and/or attach it to the Project's source files. Do not rely on ChatGPT automatically retaining all previous conversation details.

## What we're trying to build

Swiss National League Finals G01–G07, HC Fribourg-Gottéron (FRI) versus HC Davos (HCD). From broadcast video, detect people and puck; track people; attach a persistent **SIHF player ID** to temporary BoT-SORT track IDs; reconcile fragmented tracks; identify team and (if possible) time-specific on-ice combinations; create **human-auditable passing-event CSVs and passing networks**. Capstone deliverable for teammates (including Scott and Zach) is **passing data**, which must not be held hostage by incomplete Re-ID research.

Our integrated technical stack consists of HockeyAI detections; Ultralytics BoT-SORT temporary IDs; G01–G05-trained triplet-loss ResNet18 256D embeddings; G06 team-color extraction and shift-context experiments; optional G06 possession model provided by a teammate; FiftyOne human review; SIHF roster identifiers; eventual CSV/NetworkX downstream network edges. Do not confuse a tracker ID, player ID, team ID, shift, and continuous camera-visible segment.

## Where we left off — pivotal confirmations

**Stable G06 track (human verified):** FRI #22 Christoph Bertschy, SIHF **150352**, is `S000:6` in G06 P1 source MP4 seconds **00:03–00:13**. User watched complete 300-frame annotated clip and confirmed same player across sequence with no observed identity switches. Track present **298/300 frames (99.3%)**, missing at frame indices **122** and **182**. Saved read-only-input audit artifacts in `local_artifacts/reid/g06_track6_continuity_audit_v1/`; user saved `track6_human_verification_v1.json` with `identity_status: human_verified_visual_continuity`. This does not establish other tracks are error-free.

**Fragmented G06 track (human verified):** User reviewed original unobstructed video and confirmed `S000:7` and `S000:74` represent the **same physical player**. The V2 Re-ID track candidate ranked it with cosine **0.563678**; nominal missing-frame gap **1.433 s** and endpoint displacement **47.1 px**. Team-color predictions HCD. HCD jersey **#6 (Klas Dahlbeck)** was visually suspected but **not definitively confirmed**. SIHF ID **unassigned**. Verified record: `local_artifacts/reid/g06_track_reconciliation_triplet_v1/track7_74_human_verification_v1.json`, with `same_physical_player=true` and `sihf_player_id=null`. Do not silently promote the jersey guess to fact.

**Critical false-positive/sentinel:** `S000:49 → S000:79` received the **highest** track cosine **0.725930**, gap 1.233 s, displacement 22.2 px, but researcher reviewed candidate and identified **a referee**, rather than a player. It remains uncertain whether both segments track the same official; mark as an official-related review exclusion, **not** as confirmed player-to-player link. This illustrates a HockeyAI referee/player classification failure propagating into Re-ID.

**Suspicious motion candidate:** `S000:7 → S000:55`, cosine **0.597279**, displacement **674.2 px** in a **0.167 s empty-frame gap**. Do not call it a verified negative yet, but flag for severe apparent movement / camera motion review. This seemingly outranks the human-verified 7→74 link on appearance alone.

**Previous true positive (G01 development, NOT G06 validation):** Original Experiment 07 verified HCD jersey #6 tracked in selected G01 frames under both `C:24` and `C:119`, separated by ~0.84 s and ~34 px. Human verified at frames 0371,0621,0721,0749. This is training-game evidence, not an independent test case for a G01–G05-trained model.

## Original tracking research preserved

- Experiment 06B: 75 frames, 20 unique temporary IDs, 2 tracks appeared on all 75 frames; no formal identity accuracy established.
- G01 Experiment 06D2: 750 frames, 6,482 observations, 86 unique track IDs. Wide/close camera changes at frame pairs 0132→0133 and 0270→0271 led to observed track gaps.
- G01 Experiment 06D3 camera-aware initialization: 6,495 observations, **13** additional detections exactly at those two transitions, almost identical elsewhere; saved in S3 and independently SHA256 verified. Does NOT demonstrate physical-player identity recovery.
- G01 Experiment 06D4: documented goalie/player class switching, overlapping bboxes reaching IoU **0.914**, candidate off-ice detections, and need for the proposed Context-Aware Validation and Inference Framework (CAVIF).
- Player track coverage ≠ verified physical identity accuracy; visual review always matters.
- Sources: `docs/hockeyai/experiments/experiment_06d_extended_tracking_evaluation.md`, `experiment_06d4_identity_validation.md`, `experiment_07_persistent_player_identity.md` (also attached to ChatGPT conversation). Original code `scripts/hockeyai/run_g01_botsort_experiment_06d3.py`.

## Identity photo archive / frozen ML

- Across G01–G07: **8,510 verified identity observations** and **113 uncertain** after QC; source JPEGs **6,371**; separate verified crop images **8,510**. Original identity archives preserved. S3 post-QC archive `s3://ewnike-nhl-passing-networks-2026/identity_qc/g01_g07_post_qc_20261126_v1/`, **14,972 objects**, independently inventoried/checksummed. Full independent FiftyOne restoration still untested.
- Train: G01–G05 **5,444 clean crops / 45 identities**. G06 validation: **1,045** clean crops. G07 **1,113** images RESERVED as strictly untouched test, never open for development.
- Frozen V2: ResNet18 **256-dimensional embeddings**, PK sampling + batch-hard triplet and classification, `local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt` SHA256 `e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809`. G06 validation Top-1 264/1045 = **25.26%**. Full G06 official roster + TOI + oracle team improved Top-1 to 30.81% (using ground truth team, not deployable).
- G06 3-minute pilot: **90** FRI/HCD On/Off events; fully known 10-skater lineup **179/180 game seconds**; 1-second transition uncertain. Game clock P1 starts 20:00. First stoppage at 17:29 / MP4 02:34; after that MP4/game-clock offset changes with stoppages. User completed pilot to **17:00** game clock; no additional line changes before subsequent stoppage at 16:54. Manual shift events are **oracle**, not automatically extracted.
- G06 first 151 sec of live gameplay provide 216 clean skater-crop probes at 79 distinct video seconds. Same 216 images, frozen model Top-1: unrestricted 45=**58/216 (26.9%)**; roster 38=61/216 (28.2%); roster+oracle-team=64/216 (29.6%); 10 known on-ice skaters=115/216 (53.2%); 10 skaters + predicted jersey-color-team=**120/216 (55.6%)**; 5 on-ice+oracle-team=124/216 (57.4%). Oracle results are upper-bound context studies, not automated shift detection.
- G06 uniform classifier fixed torso ROI/HSV: 194/198 (98.0%) correct **among classified**, 198/216 (91.7%) classified, 18 UNKNOWN; four confident errors, all HCD→FRI: HCD #44 **Matej Stransky** in 3, HCD #18 **Filip Zadina** in 1. FRI wore blue and blue helmets, HCD yellow and usually white helmets; both teams have distinctive Top Scorer jerseys (FRI #21 Borgström, HCD #44 Stransky). Helmet color was not used by classifier; top-scorer hypothesis needs image evidence.

## G06 first 10s possession probe

Mac: `~/Documents/github/nhl-passing-networks`; working Python env `NHL-FiftyOne-3.12` (torch/Re-ID etc.). Isolated possession env `~/Documents/nhl_possession_probe_venv`, TensorFlow **2.21.0**, matching Keras nightly **3.16.0.dev2026102704**, scikit-learn **1.9.1**, Ultralytics **8.4.191**. Original `nhl_passing_venv` exists in repo and is not to be modified for this test.

Teammate-supplied `~/Downloads/RBF_SVM_Notebook_And_Files.zip`: HockeyAI+BoT-SORT, YOLO11 segmentation, ConvNeXt-Tiny encoder 768D, RBF SVM for individual **possession state** (`no_puck`,`stand_puck`,`moving_puck`). It is NOT a direct video-verified team-possession or completed-pass detector. Saved Keras model successfully loaded on Mac. G06 P1 seconds 3–13 probe v2 executed, **300 video frames**, 50 sampled timestamps, 526 sampled tracked person/frame observations. Decisions **owner 4, no_owner 1, unknown 4, ambiguous 41**, 32 unique sampled track UIDs, 39 full tracking-summary rows. NO ground-truth possession accuracy established. Do not infer a pass merely from tracker-ID or guessed puck-owner changes.

Frozen run path: `local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec`. Track observations under `tracking/track_observations.csv`, annotated frames under `tracking/annotated_frames/`, original inputs under `tracking_source_frames/`. Track-reconciliation V1 produced **26** track embeddings, **49** nonoverlap candidate pairs, **37** color-compatible-or-unknown. Output `local_artifacts/reid/g06_track_reconciliation_triplet_v1/track_link_candidates_review.csv` plus identity registry. No original track IDs merged.

## Immediate next technical challenge — geometry FIRST, appearance SECOND

User correctly proposed using existing **bounding-box pixel coordinates** to gate improbable reconciliations. We are not training another model. Compare candidate track endpoint position, time gap, apparent pixel velocity, box scale, optional short-window movement extrapolation, camera-cut status, team color, referee-vs-skater class, and frozen triplet cosine. Preserve human-verified positive **7→74**, high-cosine referee-related **49→79**, high-motion-risk **7→55**, stable reference **6→FRI #22**. Spatial image distance is NOT physical rink distance and includes camera pan. No hard merges. Need confirmed negative pairs before measuring false-match rate/precision.

A new script `scripts/reid/g06_geometry_rerank_v1.py` is packaged separately in **G06_Geometry_Reconciliation_v1.zip** with a README and this checkpoint. It uses the saved G06 tracking CSV and frozen existing candidate CSV only, standard library. It creates `local_artifacts/reid/g06_track_geometry_rerank_v1/geometry_reranked_track_pairs.csv`, refuses overwrite, never opens G07. Built-in self-test and synthetic end-to-end input/output tests passed; it has NOT yet run on Mac real G06 data.

**Next single Mac command after downloading ZIP:**

```bash
cd ~/Documents/github/nhl-passing-networks && unzip -n ~/Downloads/G06_Geometry_Reconciliation_v1.zip -d . && python scripts/reid/g06_geometry_rerank_v1.py preflight
```

Then review output and run `python scripts/reid/g06_geometry_rerank_v1.py run` only after the preflight. No need to recollect G06 shifts or rerun HockeyAI.

## Parallel urgent teammate deliverable: PASSING DATA

The capstone still needs a **human-auditable passing-event CSV** for Scott/Zach. G06 P1 English commentary transcript on Mac: `local_artifacts/flohockey/swiss_nl_2026_finals/G06/transcriptions/G06_P1_commentary_transcription_v1/transcript_segments.csv` (~805 Whisper segments). Timestamps are approximate until synced to broadcast. We prepared `G06_P1_Passing_Handoff_v1.zip` with `scripts/passing/build_g06_p1_commentary_pass_candidates_v1.py`; its actual output on Mac is **not yet reported**. Candidate commentary hits must not be called verified pass events. Fallback workflow: transcript → existing LLM (NOT training a new LLM) → passage-linked candidate pass events → video/FiftyOne review → verified CSV with unknown recipients allowed → NetworkX. Repo `possession_networks/` contains canonical data contracts and structured-event possession inference, not necessarily the teammate's direct video classifier.

National League AG inquiry about exact shift start/end records (possible official supplier 49ing) was drafted to `info@nationalleague.ch`; user intended to send. Delivery/response not confirmed; do not assume commercial shift data acquired. No purchase unless actual need demonstrated.

## Safeguards and unresolved questions

1. **No automatic project memory guarantee:** keep this document in repo `docs/capstone/checkpoints/` and upload to ChatGPT Project sources, or provide it in future chats.
2. Never modify original G06/G07 datasets, frozen V2 model, audited QC, preservation receipts, S3 source, or prior run outputs.
3. G07 stays unopened until method finalized. G01–G05 are training; G06 is development/validation; no G01 train-case reported as held-out proof.
4. Do not equate 99.3% tracking coverage to 99.3% identity accuracy. The **researcher actually watched all ten seconds** to verify Track S000:6 identity continuity.
5. Do not label `S000:7 → S000:74` as definitely HCD #6 until jersey number or SIHF identity is separately visually verified, despite the same-person match being confirmed.
6. Do not label `S000:49 → S000:79` a true same-referee pair from only a report of an official in the visual candidate.
7. `S000:7 → S000:55` is *high apparent motion risk*, not confirmed different-person ground truth. Geometry thresholds require calibration; camera motion can cause high image displacement.
8. Goalie identities have NOT been individually verified end-to-end in current G06 pipeline; don't silently claim the goalie locks are tested.
9. If user asks for next step, **resume with new geometry-first re-ranking, then review actual pairs and gather negatives**, while separately making the passing-event CSV deliverable. No more shift logging necessary for this pilot.

**Checkpoint deliberately records uncertainty, not merely positive conclusions.**
