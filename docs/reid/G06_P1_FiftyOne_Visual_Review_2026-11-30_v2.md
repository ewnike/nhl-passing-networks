# G06 Period 1 — FiftyOne Visual Review Notes

**Review date:** 2026-11-30
**Dataset:** `swiss_nl_g06_p1_goalie_conflict_review_v1` (28 selected frames)
**Reviewer:** Project owner, inspecting the 28 selected image samples in the FiftyOne App using its label visibility and class filters
**Status:** Human visual observations; **not** yet matched to unique `source_frame_index` or detection IDs.
**Scope:** User's notes about visible prediction and bounding-box errors. Original model predictions remain unchanged.

## Review method — clarification from the project owner

The project owner reviewed images **inside the FiftyOne App**, from the dataset `swiss_nl_g06_p1_goalie_conflict_review_v1` (28 selected frames), **not** by reading a spreadsheet. In the sidebar, hiding the `player` class in `hockeyai_predictions` made goalie-class detections easier to inspect. These checkboxes change visibility/filtering **only**; they do not edit predictions, relabel objects, or update tracking.

**Important overlay caution:** `conflict_player_box` and `conflict_goalie_box` are separate, additional **display fields containing copies of selected original predictions**. `control_goalie_box` is likewise a selected copy. They can remain displayed independently of the `hockeyai_predictions` class filter and therefore visually stack on the same person. To inspect the original HockeyAI `goalie` predictions *alone*, leave `hockeyai_predictions` visible, filter it to `goalie`, and temporarily hide `conflict_player_box`, `conflict_goalie_box`, and `control_goalie_box`. **Do not count overlay boxes as separate HockeyAI detections.**

Your 23 entries below are qualitative observations, not all independent false-positive detections. The notes use broadcast game clock readings; sample IDs and exact boxes must be linked before computing metrics.

## Images available from this review

These five images are supplied evidence; the collection does **not** contain screenshots of every one of the 28 FiftyOne samples. The first three are direct FiftyOne UI screenshots; the latter two are previously generated diagnostic contact sheets used as additional context.

**FiftyOne: referee correctly labeled, conflicting goalie labels nearby**

![FiftyOne screenshot of original detector labels, with referee and goalie-class predictions](evidence/G06_FiftyOne_Referee_Correct_Goalie_Conflicts.png)

**FiftyOne: an official labeled player**

![FiftyOne screenshot showing an official labeled player](evidence/G06_FiftyOne_Referee_Mislabeled_Player.png)

**FiftyOne: label filter panel (not annotation editor)**

![FiftyOne sidebar with hockeyai_predictions and conflict overlay fields](evidence/G06_FiftyOne_Label_Filter_Panel.png)

**21 selected high-overlap player/goalie conflicts**

![Diagnostic contact sheet of 21 conflicts](evidence/G06_player_goalie_conflict_contact_sheet_v1.png)

**Eight provisional goalie-control examples**

![Diagnostic contact sheet of eight goalie controls](evidence/G06_goalie_control_candidates_contact_sheet_v1.png)

## Original observations, in review order

The timestamps below are **broadcast game-clock readings**, not video elapsed timestamps. Suffixes `(2)` and `(3)` were supplied by the reviewer to distinguish separate screenshots with the same displayed clock. All notes preserve the original observations, including uncertainties. They do not independently establish per-box ground truth.

| # | Game clock as noted | Reviewer observation |
|---:|---|---|
| 1 | 18:01 | Goalie cam identified as puck. Two players in corner surrounded by one box. |
| 2 | 18:01 (2) | Two players in corner bounded by one box. |
| 3 | 18:01 (3) | Players in corner bounded by one box. |
| 4 | 17:59 | One player left in NW corner identified as both goalie and player. Blue #27 identified twice as a player. |
| 5 | 17:55 | Two players along boards on NE side identified as player and goalie. Puck identified twice. Identification by goal line correct. |
| 6 | 17:54 | Below eastern goal line, skater carrying puck identified twice as player and goalie. |
| 7 | 17:54 (2) | Referee along mid-NE boards labeled goalie. Player out of bounds on bench identified as a player. |
| 8 | 17:54 (3) | Player on bench identified as player. |
| 9 | 17:53 | Blue player skating below goal line near own goalie identified as both goalie and player. Player on bench still recognized as on-ice player. |
| 10 | 17:53 (2) | Player below goal line identified as goalie and player with different confidences; goalie prediction 0.29. Player on bench still marked player. |
| 11 | 17:52 | Player below goal line marked player and goalie. Three players at south faceoff-circle hash marks covered by four boxes. |
| 12 | 17:50 | Player on bench identified as player. |
| 13 | 17:50 (2) | Player on bench identified as player. Player in corner occluded by glass identified as goalie and player. |
| 14 | 17:47 | Near net, three players identified as goalie; one of those three is the real goalie. |
| 15 | 17:47 (2) | Player identified as both goalie and player. Player occluding goalie. Puck identified twice. |
| 16 | 17:46 | Referee below goal line identified as goalie and referee. |
| 17 | 17:46 (2) | Referee identified as goalie and referee. Player behind net unaccounted for. |
| 18 | 17:39 | Referee at blue line identified as player. |
| 19 | 17:34 | Player behind net identified as both goalie and player. Another player in scrum enclosed by two boxes. |
| 20 | 17:34 (2) | Referee in lower south corner of screen identified as player. Two bounding boxes missed in eight-player scrum in front of net. |
| 21 | 17:33 | Yellow player by net identified as both goalie and player. Referee in south corner marked goalie. Only six of eight players in scrum identified. |
| 22 | 17:32 | Player outside crease in scrum identified as goalie. Two players bounded by one box. |
| 23 | 17:31 | Player in crease identified as both goalie and player. |

## What these observations support

- **Cross-class duplication:** same physical person may receive both `player` and `goalie` labels.
- **Official-classification instability:** referees may be labeled `player` or `goalie`, sometimes alongside a correct `referee` prediction.
- **Duplicate or merged boxes:** one person may receive multiple boxes, or multiple skaters may be enclosed by one box.
- **Missing detections in crowded play:** some visible players are unboxed, especially in scrums and behind the net.
- **Bench false inclusions:** visible people on the bench are being detected as `player`, but should not automatically be treated as active on-ice skaters.
- **Other apparent errors:** duplicated puck detections and a reported goalie-camera/puck misclassification. These are recorded for completeness, not a priority in the current Re-ID experiment.

## Evidence and methodological limitations

1. **23 distinct timestamped review entries are present; this is not a claim that all 28 dataset samples have been reviewed.** The same game clock may appear on multiple source frames.
2. Match each note to `source_frame_index`, sample filepath, and where feasible specific detection IDs before converting it to detection-level verified labels or computing accuracy.
3. This review is a targeted, nonrandom sample; it identifies failure modes but cannot establish overall HockeyAI error rates.
4. Retain all original `hockeyai_predictions` and the previously committed `G06_P1_player_goalie_conflicts_human_review_v3.csv` unchanged.
5. Focus next on targeted filtering/flagging and the `T10:0005` tracking-association failure, followed by frozen triplet-loss Re-ID evaluation. Do not expand into a full 320-frame manual review solely to identify these failure modes.

**G07 remains protected and outside scope.**

## Reproducibility note (2026-11-30)

This v2 packet supplements the previously created review note and does **not** replace the 21 human-reviewed conflict CSV (`docs/reid/G06_P1_player_goalie_conflicts_human_review_v3.csv`). It does not update any FiftyOne sample fields or detector outputs. The images document a targeted review and need frame-level/detection-level pairing for quantitative evaluation. Original model outputs and protected G07 remain unchanged.
