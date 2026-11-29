# Experiment 07E — Human-Verified Hockey Player Identity Reference Dataset

**Project:** NHL Puck Tracking & Passing Networks
**Dataset:** Swiss National League Finals — G01
**Official game ID:** 20261105000415
**Experiment:** 07E
**Checkpoint date:** November 3, 2026
**Status:** 22-player pilot completed; 44-player expansion planned

## 1. Research Objective

Develop a reproducible, human-reviewed hockey player identity-reference dataset using broadcast video, HockeyAI detections, BoT-SORT tracking observations, and official Swiss Ice Hockey Federation player identities.

The dataset is intended to support research into persistent physical player recognition, appearance-based re-identification, and identity reconciliation across fragmented tracking sequences.

The initial pilot uses three consecutive 30-second intervals from Swiss National League Finals Game 01.

The longer-term objective is to obtain verified observations for all 44 players listed on the official G01 roster.

## 2. Experimental Methodology

### 2.1 Source footage

The pilot uses 90 seconds of broadcast footage, divided into three intervals.

| Interval | Source time | Tracking experiment | Identity-reference stage |
|---|---|---|---|
| 1 | 300–330 s | 06D3 | 07E2 |
| 2 | 330–360 s | 07E4 | 07E5 |
| 3 | 360–390 s | 07E7 | 07E8 |

Each interval contains 750 frames at 25 frames per second.

### 2.2 Player detection and tracking

Player and goalie detections were processed using HockeyAI and BoT-SORT.

The tracking configuration used a confidence threshold of 0.15, an image size of 1280, and CPU inference.

The three tracking experiments differed in their handling of broadcast camera transitions.

| Measurement | 06D3 | 07E4 | 07E7 |
|---|---:|---:|---:|
| Frames processed | 750 | 750 | 750 |
| Track observations | 6,495 | 7,116 | 4,608 |
| Tracking identifiers | 86 | 64 | 96 |
| Camera transitions | 2 | 0 | 6 |
| Camera segments | 3 | 1 | 7 |
| Camera-cut resets | Yes | No | Yes |

The three experiments produced 18,219 tracking observations across 2,250 processed frames.

Tracking identifiers are not equivalent to physical player identities. Their interpretation is limited to the applicable tracking run and camera segment.

### 2.3 Human identity verification

Selected tracking observations were associated with physical players through human visual review.

The annotation records include team affiliation, jersey number, frame index, and tracking identifier.

Later stages additionally record official player identifiers, player names, source-video timestamps, and evidence categories.

All 301 annotation records specify `human_visual_review` as their verification method.

The 07E5 and 07E8 records additionally specify `human_reviewed_identity` as their evidence type.

These fields document the recorded review procedure but do not constitute an independent measurement of annotation accuracy.

### 2.4 Appearance crop extraction

Verified tracking observations were used to construct player appearance references.

The checkpoint preserves PNG crops and stage-specific appearance manifests.

The dataset contains 301 crops distributed across three collections.

| Stage | Crops | Distinct players |
|---|---:|---:|
| 07E2 | 147 | 11 |
| 07E5 | 124 | 13 |
| 07E8 | 30 | 5 |
| **Combined** | **301** | **22 unique players** |

Players represented in multiple stages were deduplicated using team and jersey number.

The resulting 22-player count agrees with the checkpoint manifest.

## 3. Experimental Results

### Finding 07E.1 — Construction of a 22-Player Identity Reference Dataset

The pilot produced 301 human-reviewed observations representing 22 distinct team-and-jersey identities.

The dataset contains:

- 11 HC Davos players.
- 11 Fribourg-Gottéron players.
- 181 HC Davos observations.
- 120 Fribourg-Gottéron observations.

The dataset spans three consecutive video intervals and multiple broadcast camera segments.

### Finding 07E.2 — Identity Coverage Across Tracking Experiments

The dataset preserves identity observations from three different tracking experiments.

This provides reference examples across footage with different camera-transition characteristics.

The observations may support future investigation of identity persistence across tracking fragments.

However, no independent identity-reconciliation accuracy estimate has been established.

### Finding 07E.3 — Annotation and Crop Count Consistency

The three annotation datasets contain 147, 124, and 30 records, respectively.

These counts match the corresponding appearance-crop totals.

The combined count is 301.

This establishes aggregate consistency between the annotation inventory and appearance-crop inventory.

A record-level annotation-to-crop correspondence audit remains a separate validation requirement.

### Finding 07E.4 — Reproducible Experimental Checkpoint

A checkpoint was created with the identifier:

`experiment_07_pilot_22_players_301_crops`

The checkpoint preserves:

- Human-reviewed annotation CSV files.
- Appearance crop images.
- Appearance reference manifests.
- Tracking metadata.
- BoT-SORT configuration files.
- Tracking and crop-extraction scripts.
- Identity-candidate generation scripts.
- Official G01 player dictionary.
- Checkpoint manifest.

The manifest records 323 artifact files and their SHA-256 checksums.

Including the checkpoint manifest itself, the AWS S3 archive contains 324 objects.

A final remote integrity audit reported successful inventory and checksum validation for all 324 objects.

This establishes integrity of the archived checkpoint relative to its recorded manifest.

## 4. Dataset Limitations

The initial pilot has several important limitations.

First, the dataset covers only 90 seconds of one game.

Second, the 301 crops are not statistically independent observations. Multiple crops may originate from nearby frames or the same tracking sequence.

Third, player representation is uneven. Some identities have substantially more observations than others.

Fourth, the pilot does not establish reliable automated physical player recognition.

Fifth, no independent annotation-error estimate has been established.

Sixth, the dataset does not yet cover all 44 players listed on the official G01 roster.

Finally, the checkpoint excludes a context-supported goalie identity, consistent with its stated human-visual-review evidence requirements. The exact exclusion decision should be documented from its original review record.

## 5. Research Significance

Experiment 07E establishes an initial identity-reference dataset connecting broadcast tracking observations to human-reviewed physical player identities.

The dataset provides a foundation for evaluating appearance-based player re-identification and developing the proposed Context-Aware Validation and Inference Framework.

It also demonstrates a reproducible workflow for preserving annotations, extracted appearance references, tracking metadata, and processing scripts in an integrity-verified checkpoint.

The primary contribution is dataset development and provenance preservation, not demonstrated automated identity-recognition performance.

## 6. Next Experimental Phase — Complete 44-Player Coverage

The next phase will expand the identity-reference dataset to include all 44 players listed on the official G01 roster.

The expansion will prioritize players without existing verified observations.

Each newly included identity should have a traceable relationship to the official player dictionary, source footage, tracking observation, and visual evidence.

Players whose identity cannot be established through sufficient visual evidence must remain unresolved rather than receive inferred labels.

The existing 22-player checkpoint will remain unchanged.

## 7. Conclusion

Experiment 07E produced a 22-player, 301-crop pilot identity-reference dataset from 90 seconds of Swiss National League Finals G01 footage.

The checkpoint passed the final AWS S3 inventory and SHA-256 integrity audit.

The next research objective is to expand identity coverage to all 44 rostered players while maintaining the same standards for human review, artifact provenance, and reproducibility.