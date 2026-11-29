# NHL Puck Tracking & Passing Networks — End-of-Day Checkpoint

**Session:** November 27–28, 2026 (America/Chicago)
**Milestone:** First Swiss National League jersey-number fine-tuning completed; passing-event collection ready to begin
**Tomorrow's priority:** video-verified G06 P1 passes → `G06_P1_passing_events_v1.csv`
**Handoff state:** No verified passing-event rows yet. Preserve experiment evidence; do not imply video events were automatically recovered.

## Short executive summary

Today we took explicit jersey-number recognition from a missing component to a working, hockey-trained PARSeq model, a 773-crop human-selected player-image pool, 306 human-approved number regions, and a completed Swiss-league fine-tuning experiment. The fine-tuned model **did not improve** accuracy on the independent G04 benchmark: **57/120 (47.5%) both before and after**. The original research hockey PARSeq checkpoint remains a suitable baseline. We also clarified how player identity, puck movement, and controlled possession should produce the verified pass records needed for our networks.

**Important project decision:** End the loop of incremental Re-ID/OCR heuristics for now. Put the first video-verified completed passes and reviewed-interval provenance into CSV. Track and number models may suggest identities, but only sufficiently supported, video-reviewed passes with both endpoints identified enter primary player-to-player edges.

## Work completed today / proven results

### 1) Jersey-number recognition and labeled data

| Item | Result |
|---|---|
| Original G04 selected player crops | **373** images, **38** players |
| Additional G01/G02/G03/G05 selected player crops | **400**, **42** distinct players across those games |
| Total selected player crops | **773** |
| Automated number-ROI proposals from 400 multigame candidates | **307/400** (76.8% proposal yield; not a general recall figure) |
| Human-approved number ROIs | **306/307**; **1** rejected, **0** pending |
| Approved training split | **222** ROIs from G01–G03; **34** distinct training jersey numbers |
| Approved validation split | **84** ROIs from G05; **29** distinct validation jersey numbers |
| Reserved G04 evaluation | **70 easy + 50 difficult** untrained player-image benchmark samples; another **253 G04** development images held out |
| G06, G07 | **Not opened** during number-model training; preserve held-out boundaries |

**OCR discovery:** Initial Tesseract audit accidentally read entire 1920×1080 frames. After correcting to verified player crops, Tesseract read only **1/50** correctly on a difficult G04 pilot. General pretrained PARSeq achieved **15/50** on the same difficult crops and **23/70** (32.9%) on easier ones. Research **hockey-trained** PARSeq achieved **37/70** (52.9%) on the easy G04 crops, showing the value of a hockey-specific model. Exact number recognition requires the correct *number region* as input, not just a player box.

The researcher hockey checkpoint was downloaded, its SHA-256 verified, and converted to a separate inference-only checkpoint because legacy PyTorch checkpoint training metadata could not load safely. Its architecture/weights were strictly verified; the research checkpoint remains unchanged. All work ran in an isolated PARSeq Python environment, protecting `NHL-FiftyOne-3.12` and Re-ID V2.

### 2) First Swiss-league-specific fine-tuning

- Using `jersey_number_parseq_finetune_v1_1.py`, a teacher-forced **CPU smoke test** passed with a frozen encoder, finite loss ~**0.04383**, and **26** gradient tensors. Earlier non-finite smoke loss came from using the prediction-time decoder for supervised training.
- **222** approved G01–G03 number ROIs staged for training; **84** approved G05 number ROIs for validation.
- Three training epochs completed successfully (losses **0.0302**, **0.0337**, **0.013946**); new checkpoint saved without modifying original hockey PARSeq or frozen Re-ID V2.
- **G05 validation was already 84/84 (100%) before training**, and remained 84/84 after all epochs. This is **not evidence of improvement**: the original hockey model and known labels had been used to mine/select matching ROIs; this introduces selection bias.
- **Protected G04 same-crop benchmark after fine-tune:**
  - Easy: **37/70** before; **37/70** after (1 improved, 1 regressed, 68 unchanged).
  - Difficult: **20/50** before; **20/50** after (1 improved, 1 regressed, 48 unchanged).
  - Combined: **57/120 = 47.5%** both before and after; net improvement **zero**.
- **Decision:** preserve the Swiss fine-tuned model as an experimental checkpoint, do **not** claim enhanced recognition or integrate it as a superior default. Retain the working hockey research checkpoint for comparison. Later evaluate better number localization on independently selected/unseen player crops and multi-frame number voting before more training.

**Mac experiment paths (from terminal output):**

```text
local_artifacts/reid/jersey_number_roi_fiftyone_review_v1/exports/20261128T061752Z/
local_artifacts/reid/jersey_number_parseq_finetune_v1_1/training_run_v1_1/swiss_number_parseq_best_v1_1.pt
local_artifacts/reid/jersey_number_parseq_finetune_v1_1/training_run_v1_1/G04_protected_test_v1_1
~/Downloads/NHL-Jersey-PARSeq-v1/models/hockey_parseq_inference_only_v1_6.ckpt
```

### 3) Identity, puck, and passing architecture

- **Persistent SIHF identity is separate from temporary track ID.** We should retain a verified player ID through short number-invisible stretches and occlusions only when supported by track continuity/Re-ID, team and number observations, and the lineup state. Unknown or severed track fragments must remain unresolved rather than transferring a player's ID to the nearest person.
- **Number recognition can anchor identity**, but must first be associated with the correct player box and team. The G06 blind candidate test found plausible top-ranked entrants, but the HCD #90 review showed an FRI bench player and FRI #23 among the apparent candidates. The visual system has **not** demonstrated autonomous three-change lineup recovery.
- **Puck proximity is not possession.** A player skating near the puck may not control it. Evidence must include motion over consecutive frames and ideally stick control/contact. Distinguish carrying, stationary control, release, flight, reception, deflection, and contest.
- **Team possession ≠ individual possession**; during flight, individual control may be none. A successful pass is a video-supported transfer from the controlled puck of one skater to controlled reception by a teammate; receiver identity must be verified for the primary network edge.
- Our 10 FPS G06 puck probe produced **206 puck detections in 157/320 sample frames** (163 frames with none), so there will be occlusions and gaps. Use source 30 FPS video for decisive events when possible. Do not infer a continuous puck path from intermittent detections alone.

### 4) G06 evidence already recorded (do not redo)

- Existing G06 roster worksheet: **44 dressed** (22/team), **38** recorded participants (19/team), **6** zero-TOI players; 38 game roles populated, 36 TOI values populated. Game roles and linemates are soft priors, not frame-level proof of presence.
- Existing manual pilot: **90 on/off entries** across film **00:03–03:15**, with **24 event-derived lineup snapshots**; contains a stoppage and is not 3:12 of continuous live play.
- G06 P1 focused segment (nominal film **02:02–02:34**): seed at 02:02 HCD **6, 21, 36, 38, 96**; FRI **23, 27, 77, 86, 93**. Held-out on/off changes: **02:13** HCD #6 off, #90 on; **02:16** HCD #38 off, #55 on; **02:24** FRI #77 off, #3 on. Human timestamps versus exact source frames **remain unverified**.
- HCD **#51** at 03:15 restart is an unresolved pilot notation; **#21** is a plausible typo but not confirmed. This is outside the target 02:02–02:34 window; do not silently correct.
- Older track `S000:7 → S000:74` is the **same HCD defenseman** (not a referee); prior contrary referee tagging was corrected. Player SIHF identity remains uncertain. Our confirmed geometric track identity switch `T10:0005` near 02:08 is another caution against treating track IDs as permanent identities.
- The G06 commentary transcription reportedly includes **805 English segments** suitable for proposing pass-review locations, but **commentary is not verified passing ground truth**. Search it only as an aid after beginning video review.

## What does NOT exist yet

- No completed **video-verified** `G06_P1_passing_events_v1.csv` observations; a fresh **header-only** CSV is included in this handoff with **zero rows**. Do not present a source cue or model hypothesis as a verified event.
- No completed G06 passing-network edge table. Derive it only after confirmed completed passes with both verified SIHF IDs.
- No validated end-to-end autonomous team assignment, player identity persistence, puck possession, or pass extraction. All remain experimentally bounded.

## Tomorrow's minimum viable workflow (start here)

**First deliverable: a small set of real video-verified G06 P1 passes, not a complete automatic network.**

1. **Open the CSV and source:** `data/pilots/G06_P1/G06_P1_passing_events_v1.csv` (empty header) and the normalized G06 P1 source video at `local_artifacts/flohockey/swiss_nl_2026_finals/G06/reconstructed_periods/G06_P1_normalized_v1.mp4` (previous Mac path—verify it exists). Open the companion lookup CSV when confirming SIHF IDs.
2. **Review one bounded live-play interval:** Start at *nominal* source film **02:02–02:34**, as listed in `G06_P1_morning_review_queue_v1.csv`. Check game-clock visibility, camera cuts, and timestamp alignment; use clean frames so boxes do not hide jersey numbers. **If no clear pass appears**, switch to another short continuous live-play interval. Do not force this window to produce events.
3. **For each potential pass:** establish controlled possession by passer, note release time, follow puck if visible, verify teammate receiver's controlled reception (or classify incomplete/intercepted/unknown), and independently establish both player identities using video/roster/number/Re-ID only as supported.
4. **Log immediately:** Put a row in `G06_P1_passing_events_v1.csv` for each meaningful video-reviewed pass attempt, including incomplete/uncertain events as such. Keep unknown identity cells **blank**, record clock uncertainties, and mark replay segments invalid for live-event counts. Begin at event ID `G06-P1-PASS-0001`.
5. **Record actual review coverage:** Add each truly reviewed segment to `G06_P1_reviewed_intervals_v1.csv`, including reviewed segments containing zero passes. The morning queue's proposed windows are **not** coverage evidence.
6. **Verify first 1–3 completed passes** (both SIHF endpoints confirmed) and check the CSV fields with the teammate before scaling to longer clips or other games. Only then derive `passing_network_edges.csv` by counting directed passer→receiver verified completed transfers.
7. **Keep scope focused:** no further major number-model training or manual full-game shift charts until some passing records exist. If identity cannot be established, preserve a partial candidate event instead of blocking the full export.

## Files created with this checkpoint

```text
docs/checkpoints/NHL_Puck_Tracking_Checkpoint_2026-11-28.md
data/pilots/G06_P1/G06_P1_passing_events_v1.csv           # headers, 0 pass rows
data/pilots/G06_P1/G06_P1_passing_events_schema_v1.md     # field definitions and edge rules
data/pilots/G06_P1/G06_P1_player_lookup_v1.csv            # 44 roster identities; not on-ice proof
data/pilots/G06_P1/G06_P1_reviewed_intervals_v1.csv       # headers, 0 reviewed segments
data/pilots/G06_P1/G06_P1_morning_review_queue_v1.csv     # planned windows only
```

**Preservation rules:** never overwrite raw G06 frames, the frozen Re-ID V2 checkpoint, the hockey PARSeq research checkpoint, the fine-tuned experimental checkpoint, the existing human lineup pilot, or protected G04/G06/G07 evaluation sets. Manual evidence and model suggestions require provenance and separate confidence states. Replays are not new live events. Missing players from the camera view are not assumed off ice.
