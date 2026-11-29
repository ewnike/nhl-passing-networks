# G07 — Identity Collection Milestone and Preservation Checkpoint

**Document date:** November 19, 2026
**Project:** NHL Puck Tracking & Passing Networks
**Status:** Collection target achieved; post-collection annotation export and quality review remain outstanding.

## 1. Evidence and scope

This document records the G07 read-only identity audit pasted by Eric in this conversation and the preceding G07 extension-import results. Its arithmetic was checked against all 44 pasted roster rows. It is not a fresh query of the MacBook's FiftyOne/MongoDB database, and no local annotations were accessed or changed to create this document.

The earlier user confirmation that all six zero-observation G07 players had zero ice time is retained as **user-confirmed participation information**, not as a new independent SIHF query.

This Markdown report is not an annotation export, database backup, or image archive. Its SHA-256 sidecar verifies only the bytes of this document.

## 2. Current G07 collection state

| Measure | Latest reported value |
|---|---:|
| Dataset | `swiss_nl_g07_player_image_review_pilot_v1` |
| Image samples | 1,140 |
| Period 1 images | 900 |
| Period 2 images | 240 |
| Player/goalie detections | 7,907 |
| All object detections | 12,736 |
| Detections marked `verified` | 1,269 |
| Detections marked `unverified` | 6,638 |
| Distinct verified SIHF player IDs | 38 |
| Dressed roster players | 44 |
| Zero-observation dressed players | 6 |
| Identified players with 1–9 observations | 0 |
| Minimum observations among identified players | 11 |
| Maximum observations for one identified player | 69 |
| Verified detections missing an SIHF ID | 0 |
| Verified IDs outside the G07 roster | 0 |
| Collection target | 1,200 |
| Above target | 69 |
| Target achieved | 105.8% (rounded) |

The 1,269 total counts **labeled player/goalie observations**, not 1,269 distinct image files. An image may contain several labeled detections. The audit does not establish how many frames have been exhaustively reviewed or how many observations have final training approval.

### Team and period breakdown

| Team | Side | P1 observations | P2 observations | Total | Identities represented |
|---|---|---:|---:|---:|---:|
| HC Davos | home | 654 | 19 | 673 | 19 |
| Fribourg-Gottéron | away | 544 | 52 | 596 | 19 |
| **Total** | | **1,198** | **71** | **1,269** | **38** |

Based on the user's zero-TOI confirmation, all 38 participating players are represented by saved identity labels. Roster-ID validity and identity coverage do not independently prove visual identity accuracy.

## 3. Complete 44-player audit

### HC Davos — home

| Jersey | SIHF roster name | SIHF ID | P1 | P2 | Total | Collection status |
|---:|---|---|---:|---:|---:|---|
| 1 | Solèr Laurin | 316491 | 0 | 0 | 0 | No observations; user confirmed zero TOI |
| 6 | Dahlbeck Klas | 340162 | 56 | 0 | 56 | Identified |
| 12 | Guebey Enzo | 310806 | 0 | 0 | 0 | No observations; user confirmed zero TOI |
| 15 | Ryfors Simon | 345037 | 38 | 0 | 38 | Identified |
| 18 | Zadina Filip | 346405 | 36 | 0 | 36 | Identified |
| 21 | Parrée Julian | 316457 | 35 | 0 | 35 | Identified |
| 22 | Lemieux Brendan | 347294 | 26 | 0 | 26 | Identified |
| 25 | Waidacher Beni | 321715 | 41 | 0 | 41 | Identified |
| 29 | Aeschlimann Sandro | 150983 | 46 | 0 | 46 | Identified |
| 35 | Aebli Niklas | 322485 | 0 | 0 | 0 | No observations; user confirmed zero TOI |
| 36 | Knak Simon | 312365 | 32 | 0 | 32 | Identified |
| 38 | Frick Lukas | 153736 | 20 | 0 | 20 | Identified |
| 44 | Stransky Matej | 337830 | 33 | 0 | 33 | Identified |
| 55 | Andersson Calle | 322236 | 28 | 0 | 28 | Identified |
| 57 | Barandun Davyd | 312287 | 54 | 4 | 58 | Identified |
| 70 | Corvi Enzo | 143575 | 25 | 0 | 25 | Identified |
| 72 | Kessler Tino | 301617 | 40 | 3 | 43 | Identified |
| 74 | Asplund Rasmus | 347698 | 27 | 0 | 27 | Identified |
| 77 | Gross Nico | 308175 | 22 | 6 | 28 | Identified |
| 90 | Jung Sven | 152416 | 53 | 0 | 53 | Identified |
| 93 | Frehner Yannick | 305976 | 18 | 4 | 22 | Identified |
| 96 | Egli Chris | 154648 | 24 | 2 | 26 | Identified |

### Fribourg-Gottéron — away

| Jersey | SIHF roster name | SIHF ID | P1 | P2 | Total | Collection status |
|---:|---|---|---:|---:|---:|---|
| 1 | Galley Loic | 318567 | 0 | 0 | 0 | No observations; user confirmed zero TOI |
| 3 | Kapla Michael | 348075 | 27 | 12 | 39 | Identified |
| 5 | Seiler Simon | 155564 | 25 | 0 | 25 | Identified |
| 7 | Jecker Benoit | 154133 | 15 | 3 | 18 | Identified |
| 9 | Sörensen Marcus | 340142 | 32 | 4 | 36 | Identified |
| 12 | Nemeth Patrik | 343177 | 29 | 0 | 29 | Identified |
| 17 | Biasca Attilio | 317108 | 14 | 0 | 14 | Identified |
| 20 | Berra Reto | 101791 | 30 | 3 | 33 | Identified |
| 21 | Borgström Henrik | 348076 | 59 | 1 | 60 | Identified |
| 22 | Bertschy Christoph | 150352 | 22 | 0 | 22 | Identified |
| 23 | Walser Samuel | 154318 | 33 | 2 | 35 | Identified |
| 27 | Rathgeb Yannick | 160741 | 38 | 0 | 38 | Identified |
| 32 | Wallmark Lucas | 340149 | 15 | 9 | 24 | Identified |
| 33 | Johnson Ludvig | 322013 | 0 | 0 | 0 | No observations; user confirmed zero TOI |
| 37 | Nicolet Kevin | 313723 | 0 | 0 | 0 | No observations; user confirmed zero TOI |
| 39 | Reber Jamiro | 320388 | 11 | 0 | 11 | Identified |
| 61 | Gerber Jeremi | 308637 | 23 | 0 | 23 | Identified |
| 77 | Streule Maximilian | 312967 | 18 | 0 | 18 | Identified |
| 86 | Sprunger Julien | 121606 | 69 | 0 | 69 | Identified |
| 93 | Dorthe Jan | 319506 | 40 | 0 | 40 | Identified |
| 95 | De la Rose Jacob | 340141 | 32 | 18 | 50 | Identified |
| 97 | Marchon Nathan | 158205 | 12 | 0 | 12 | Identified |

## 4. Zero-TOI players: no further collection search required

The user already confirmed zero G07 ice time for all six players below. Do not repeat a request to establish whether these players played unless contradictory evidence appears.

| Team | Jersey | Player | SIHF ID |
|---|---:|---|---|
| HC Davos | 1 | Solèr Laurin | 316491 |
| HC Davos | 12 | Guebey Enzo | 310806 |
| HC Davos | 35 | Aebli Niklas | 322485 |
| Fribourg-Gottéron | 1 | Galley Loic | 318567 |
| Fribourg-Gottéron | 33 | Johnson Ludvig | 322013 |
| Fribourg-Gottéron | 37 | Nicolet Kevin | 313723 |

## 5. Workstation and file locations

All repository-relative paths below refer to the user's MacBook repository:

```text
/Users/ericwiniecke/Documents/github/nhl-passing-networks
```

### Dataset and operator

```text
Dataset:
  swiss_nl_g07_player_image_review_pilot_v1

Plugin source:
  plugins/fiftyone_g07_player_identity_review/

Configured plugin registration directory, as reported:
  /Users/ericwiniecke/fiftyone/__plugins__/

Operator URI:
  fiftyone_g07_player_identity_review/review_g07_player

Operator label:
  G07: Identify Player (Save)

Roster CSV:
  data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv

G07 SIHF game ID:
  20261105000421
```

The identity plugin is separate from the G06 passing-event prototype. Existing identity saves are protected against ordinary overwrites. An audited correction procedure is still planned; it is not documented here as already implemented.

### Existing review images and detections

```text
local_artifacts/hockeyai_test/swiss_nl_2026_finals/G07/player_review_1fps/
├── P1/
│   ├── frames/       # 600 initial P1 images
│   └── detection/
├── P2/
│   ├── frames/       # 240 initial P2 images
│   └── detection/
└── P1_extra_600_900/
    ├── batch_manifest.json
    ├── frames/       # 300 extra P1 images
    └── detection/
```

The G07 frame filenames were repaired to the established `frame_*.jpg` pattern before inference. Do not rerun extraction or inference to reproduce these already imported images.

### Source videos

```text
local_artifacts/flohockey/swiss_nl_2026_finals/G07/reconstructed_periods/
    G07_P1_normalized_v1.mp4
    G07_P2_normalized_v1.mp4
```

Source video rate: 25 FPS. Review-image sampling: 1 FPS. These are different quantities. The source reconstruction manifest still records provisional period boundaries/pending visual review; no newer resolution of that status is established in this checkpoint.

## 6. P1 extension and timing provenance

The extension added 300 images from nominal P1 **video time 600–900 seconds (10:00–15:00)**. This is not the official hockey game clock.

Sample tag:

```text
G07_P1_extra_600_900
```

The importer added the 600-second batch offset to the detector's local timeline. It retained the batch-relative index/time separately. The 25-FPS source-frame index is approximate, not proof of the exact decoded source frame selected by FFmpeg.

Confirmed import results:

- 300 samples appended to the existing dataset; no dataset replacement.
- Original 840 sample records compared unchanged.
- Verified observations before and after that import: 817.
- New player detections: 1,968; new goalie detections: 190.
- New player/goalie detections: 2,158, initially unverified.
- New object detections of all classes: 3,420.
- Final image count after extension: 1,140.

Reported import receipt on the user's MacBook:

```text
local_artifacts/fiftyone_exports/G07/g07_p1_extension_import_20261119T021215_925971Z.json
```

The code created a pre-extension JSON checkpoint and SHA-256 sidecar. Its exact path was not included in the pasted final validation; do not fabricate a confirmed checkpoint filename. Read the import receipt's `backup` and `backup_sha256` fields when locating it.

**Preservation gap:** The confirmed pre-extension snapshot covered 817 verified observations. The latest audit reports 1,269, an increase of 452. A post-collection export containing these latest annotations has not yet been confirmed. The import receipt itself is not an annotation backup.

## 7. Quality-control decisions already made

1. Keep identity correctness separate from image sharpness and training suitability.
2. Do not automatically delete blurry images or discard correct identity labels. A reliable continuous player-following sequence can support identity even when a single crop is blurred.
3. Use crop-level quality flags and player-grouped contact sheets to identify review candidates. A whole frame may contain both usable and unusable player crops.
4. Do not use a blur score to resolve an identity uncertainty or automatically relabel observations.
5. Preserve all original images and annotations. Record any training exclusions separately.
6. Back up the latest annotations before corrections. Record old/new identity, detection and sample IDs, reason, reviewer, and timestamp for confirmed corrections.
7. Roster-ID integrity passing is not proof that every selected identity is visually correct.
8. The latest collection audit does not establish final `training_approved` counts, model accuracy, or an approved train/test split.

G07's period mix is P1-heavy (1,198 P1 observations versus 71 P2). Retain this fact for later sampling and evaluation; do not present the current observation set as balanced by period or composed of statistically independent examples.

## 8. Immediate next actions

**First: preserve the current G07 annotations.** Pause identity saves during a non-destructive export, read all current sample/detection records, write a new exclusively created JSON checkpoint, read it back, and compute/store SHA-256. Check the current live counts rather than overwriting an older checkpoint. The latest expected values are 1,140 images, 1,269 verified observations, 38 IDs, and 7,907 player/goalie detections.

**Second: inventory preservation across G01–G07.** Locate the actual latest exports and verify their integrity. Do not assume that a persistent MongoDB dataset, a Markdown report, or a same-disk checkpoint establishes an independent off-device backup. Preserve the source images separately and verify a second-storage copy before claiming off-device protection.

**Third: proceed to targeted identity/appearance quality review.** Work from the saved checkpoints, retain traceability, and exclude unusable training crops rather than deleting research evidence. No further collection is needed solely to satisfy G07's 1,200-observation target.

## 9. Independent passing-data deliverable remains unchanged

The agreed task is a practical transcript-assisted FiftyOne review and export tool for Scott and Zach, using an **existing language model**. It is not a plan to build or train a language model.

```text
Existing transcript + game-specific roster + instructions/examples
    -> existing language model
    -> saved candidate passing events with evidence and uncertainty
    -> human video verification in FiftyOne
    -> event/coverage exports for teammates
```

This data-delivery workflow must remain usable independently of Re-ID, tracking, or puck-detection results. The full model-to-queue-to-verified-export workflow has not yet been demonstrated in the supplied context. The G06 transcript timing discrepancy remains unresolved; transcript times must not be treated as verified video or game-clock times. Review known G06 passing-plugin issues before production use (including team-side labels and interception handling).

## 10. Resumption note

> G07 collection target is achieved: 1,269 saved verified observations across 38 identities in a 1,140-image dataset. Six zero-observation roster players are user-confirmed zero TOI. No identified player has fewer than 11 observations. Next: a fresh non-destructive G07 annotation JSON checkpoint, then preservation review and targeted QC. Do not recreate the dataset, rerun detection, delete blurred images, or treat the Markdown document as the annotation backup.

Suggested repository location:

```text
docs/checkpoints/G07_Identity_Collection_Milestone_2026-11-19.md
```
