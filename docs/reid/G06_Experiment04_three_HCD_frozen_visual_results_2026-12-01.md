# G06 Experiment 04 — Frozen Re-ID among HCD #21, #36, #96: targeted results

**Recorded:** 2026-12-01  
**Research status:** **Exploratory, human-selected three-identity visual comparison COMPLETE; improvement from hockey-prior fusion NOT tested or demonstrated.**  
**Source:** Mac Terminal stdout from the successful `python -u scripts/reid/g06_exp04_three_hcd_visual_v1.py run`, supplied by researcher. Local output files have not yet been transferred to GitHub or independently hash-audited.

## Purpose, data separation and model

After recovering/preserving the November 27 blind-rollout package in commit `b785559`, the project tested whether frozen V2 ResNet18 256-dimensional appearance embeddings could differentiate **three simultaneously on-ice HCD linemates**.

- **Frozen checkpoint:** `local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt`, SHA-256 `e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809`.
- **Gallery:** deterministic cap-24 reference crops per identity, **72 crops total**; source **G01–G05 only**, per-player distribution G01=5, G02=5, G03=5, G04=5, G05=4. Source reference-image hashes passed preflight.
- **Probes:** five cached G06 P1 detection boxes at original source frames **3810, 3828, 3855, 3861, 3891**, with existing JPEG source frames and 10-FPS timing verified against cached track observations. One G06 crop is evaluated **per reviewed detection**, rather than pooling three G06 crops per one-second window as in the earlier blind rollout.
- **Visual score:** for a given G06 probe and candidate identity, compute cosine similarity to each of that identity's 24 G01–G05 reference crops; average the **three highest individual-crop** similarities. This is **not a gallery-centroid cosine** and is not a calibrated probability. The 72-reference × 5-probe calculation yields **360 saved individual cosine scores**.
- **Scoring shortlist:** SIHF `316457` = HCD #21 Julian Parrée; `312365` = HCD #36 Simon Knak; `154648` = HCD #96 Chris Egli.
- **Evidence provenance:** #96 frame 3810 is a previously independently human-verified anchor. Other reviewed labels are human reports from an earlier selected contact-sheet review; #96 at frame 3861 is a **reacquisition candidate**, not an independently certified continuous identity link.
- **No new detector/tracker run; no retraining; G07 image files not opened; prior result folders not overwritten.**

## Results directly reported by Mac run

Scores are from the original frozen V2 checkpoint, not confidence probabilities.

| Source frame | Track UID | Human review | Review status | Score #21 | Score #36 | Score #96 | Visual top-1 | Human-reviewed identity's rank |
|---:|---|---|---|---:|---:|---:|---|---:|
| 3810 | `T10:0005` | HCD #96 | Previously verified anchor | 0.3167 | 0.2788 | 0.3018 | #21 | 2 |
| 3828 | `T10:0004` | HCD #21 | Human-reported single frame | 0.3593 | 0.3042 | 0.2778 | #21 | 1 |
| 3855 | `T10:0053` | HCD #36 | Human-reported single frame | 0.4748 | 0.3880 | 0.3338 | #21 | 2 |
| 3861 | `T10:0059` | HCD #96 | Human-reported reacquisition candidate | 0.2844 | 0.2734 | 0.1758 | #21 | 3 |
| 3891 | `T10:0070` | HCD #36 | Human-reported single frame | 0.3185 | 0.3189 | 0.3093 | #36 | 1 |

- Descriptive **top-1 agreement with human-reported labels: 2/5**.
- Descriptive **top-2: 4/5** and **top-3: 5/5** (all three candidates were preselected).
- **#96 top-1: 0/2** reviewed #96 examples, including the independently verified frame 3810 anchor.
- **Verified anchor only:** 0/1 top-1 agreement; #96 placed second.
- For four *other* human-reported labels, top-1 agreement: **2/4**.
- At frame 3891, scores #36=0.3189 and #21=0.3185 differ by only **0.0004** at four-decimal output precision: near tie, no calibrated margin.
- At frame 3861, #96=0.1758 is below #21=0.2844 and #36=0.2734; thus this scoring method does **not** automatically reidentify #96 despite the human-reported candidate.

## Why this does *not* prove fusion improved identity

The seed at original film **02:02** lists HCD #6, **#21**, **#36**, #38, **#96**. Therefore all three tested HCD players receive the same **+0.020 seed-lineup bonus** and the same conditional HCD color adjustment **+0.025** (if HCD is predicted) under the recovered November 27 heuristic. They are also recorded as **linemates simultaneously on ice** in the manual lineup, so a presence-only line prior does not distinguish them.

The Experiment 03 rolling linemate/entry heuristic is **conditional on knowing that a substitution occurred**. There is no separately verified substitution at this occlusion and no operational causal shift detector; applying an oracle entry event would leak unobservable information. Consequently, this result evaluates **visual discrimination in a human-selected three-player shortlist**, not a meaningful Re-ID + hockey-prior fusion gain.

## Scope, outputs and interpretation safeguards

- The sample is **five previously inspected detections**, chosen partly because of known failures. **2/5 is not an unbiased deployment accuracy, generalization estimate, or standalone success/failure rate.**
- Four review labels are supported by contact-sheet inspection, not fully independently verified continuous identities. Only the #96 anchor at frame 3810 has stronger direct-identity verification.
- The 72-reference shortlist is **oracle-informed**; 38-identity deployed selection may perform differently. No inference that all candidate players were uniquely visible.
- Tracking object `T10:0005` appears to switch team association after collision; never apply a permanent #96 identity to its later blue continuation. `T10:0059` is a candidate #96 reacquisition, not a proven automatic stitch.
- Missing player from camera frame is **not** evidence of OFF-ICE. G06 manual lineup is an **oracle**, not an automatically observed substitution. G07 remains a reserved protected test.
- This preliminary test uses single selected G06 crop per box and the same top-three reference scoring *per crop* as the original rollout. It is **not** a reproduced 308 tracklet-second experiment, nor a new split independence claim.

**Local output:** `local_artifacts/reid/G06_Exp04_three_HCD_frozen_visual_v1/` with `all_360_probe_gallery_cosines.csv`, `three_player_visual_rankings.csv`, `exploratory_human_review_comparison.csv`, `run_summary.json`.

**Code:** `scripts/reid/g06_exp04_three_hcd_visual_v1.py`; original Nov 27 code and the frozen seed held in `research/reid/archives/G06_blind_identity_rollout_v1/`. This document records stdout and known method. Before treating the output as permanently preserved, copy the four local CSV/JSON outputs to a new archival Git location and verify SHA-256 and staged bytes.

## Next responsible experiment decision

1. **Preserve the four small output files with checksum provenance.** Do not replace original local_artifacts or the original Nov 27 rollout output.
2. Do **not** tune new model weights, scoring thresholds or heuristic bonuses on these five preselected observations.
3. For an actual causal fusion test, separately select identity-labeled detections with *known prior evidence available before prediction*, distinguish team classifier vs oracle team, use a valid time-aligned on-ice estimator, and compare predeclared visual/team/line/abstain baselines with a credible independent evaluation split.
4. Prioritize any genuine new substitution events outside this occlusion for testing the Experiment 03 entrant prior; otherwise retain the scientifically defensible **no fusion improvement demonstrated** conclusion.

**Conclusion:** Frozen visual features alone failed to rank independently verified #96 first at its anchor and ranked the human-reported #96 reacquisition candidate last among the three linemates. This evidence documents an important failure mode, **not an improvement attributable to hockey-aware priors**.
