# HockeyRink Goalie-Crease Coordinate Audit — Source Reconciliation and Decision Gate

**Prepared:** 2026-10-17  
**Status:** **Evidence review planned — no dictionary change approved**  
**Separate question from goal-line/curved-board corner geometry.**

## Research question

Do our project-assigned **physical coordinates** and semantic labels for the goalie-crease keypoints agree with (a) the **IIHF Official Rule Book 2024/25, Appendix VI, p. 218** and (b) the **HockeyRink authors' original numbered keypoint targets** (their Figure 2 and dataset documentation)? These two sources must be reconciled, not assumed equivalent.

The user's visual reviews of two SHL frames suggested that some original source annotations lie near **goalposts** rather than at the painted **crease-boundary intersections** assigned by our project dictionary. This observation is **provisional**, and homography residuals alone do not identify the correct semantics.

## Authoritative IIHF rulebook source and distinct dimensions

**Source actually supplied by user:** *IIHF Official Rule Book 2024/25*, Appendix VI, p. 218, titled **Goal Crease and Goalkeeper’s Restricted Area**, depicting dimensions in **centimeters**. Official PDF: https://blob.iihf.com/iihf-media/iihfmvc/media/contentimages/4_sport/officiating/rule_book/24_25/2024_iihf_rulebook_24052024_v1.pdf

Visible drawing dimensions:

| Feature | Nominal dimension | Physical interpretation / caution |
|---|---:|---|
| Goal opening | 183 cm | Goalposts lie nominally at ±0.915 m from goal center. |
| Outer crease width at goal line | 245 cm | Outer crease edges lie nominally at ±1.225 m from goal center **if measuring outer edges**. |
| Offset from posts to outer crease edges | 31 cm per side | This makes goalpost vs crease edge a physically distinct target. |
| Curved crease radius | 183 cm | Nominal arc radius from center of goal line, subject to exact drawing / stripe reference convention. |
| Red painted boundary width | 5 cm | Outer edge vs centerline conventions can shift nominal coordinates. |
| Goal line to boards longitudinal distance | 400 cm | Distinct from goalie-crease front boundary length. |

**Not interchangeable:** 183 cm goal-opening width, 183 cm front-arc radius, 245 cm crease width, and the separately shown 122 cm dimension. Their similar numeric values or nearby drawing labels must not be confused. We should inspect the 122 cm callout's endpoints in the original rulebook rather than asserting a KP location from the number alone.

**Version tracking:** This screenshot is **2024/25 p. 218**, while the current project dictionary also contains references to the **2025/26** edition. Check the edition/version before claiming any dimension changed or is unchanged between rulebooks.

## Existing project dictionary: candidates requiring verification

Under the existing 60 m × 30 m, center-ice origin convention, western goal line is `X = -26 m` and eastern goal line is `X = +26 m`.

| West KP | Current project physical point (m) | Current interpretation | East counterpart | What still needs to be verified |
|---|---|---|---|---|
| 04 | (-26.00, +1.22) | North crease boundary × goal line | 50 (+26.00, +1.22) | Whether HockeyRink KP-index target is crease intersection vs **goalpost**; line-edge reference. |
| 05 | (-26.00, -1.22) | South crease boundary × goal line | 51 (+26.00, -1.22) | Same; original frame could visually mark a goalpost. |
| 08 | (-24.63, +1.22) | Front/north crease-boundary point | 46 (+24.63, +1.22) | What exact point of the straight-to-curved transition the indexed KP denotes. |
| 09 | (-24.63, -1.22) | Front/south crease-boundary point | 47 (+24.63, -1.22) | Same, plus printed 122 cm dimension and 5 cm paint reference. |

**Nominal consistency check:** Half the displayed 2.45 m crease width is 1.225 m, versus current ±1.22 m, a **5 mm** difference. This may be a precision/line-edge convention, not proof of error. The goalposts are at ±0.915 m, a **0.305–0.310 m** difference from the crease-boundary coordinates, large enough to matter for a homography.

### Conditional geometric cross-check — not an approved correction

If (and only if) we model the front crease arc as an ideal circle of radius 1.83 m centered on the goal-line midpoint and use a nominal lateral coordinate of ±1.225 m for its connection with the side boundary, the forward longitudinal offset of that circle at the intersection would be

\[
\Delta X = \sqrt{1.83^2 - 1.225^2}\approx 1.35951\ \mathrm{m},
\]

which for the western end yields `X ≈ -24.64049 m`, compared with the present `-24.63 m`. **That is a geometry consistency example, not a proven replacement for KP-08/KP-09**: it assumes the researcher-labeled target, exact curve/straight junction, centerline/outer-edge convention, and circle center correspond to this constructed intersection. The official drawing's straight segment and line thickness must be reconciled first.

## Evidence sources and what they can establish

| Evidence | Available / needed | Appropriate use |
|---|---|---|
| **IIHF 2024/25 Appendix VI p.218 image** | Available, user-provided | Establish physical dimensions of posts, crease boundaries, paint and arc. Does **not** assign numbered HockeyRink KPs. |
| **HockeyRink paper Figure 2** | Need a readable enlarged figure with IDs near both crease/goal regions | Establish **authors' intended indexed landmark identities**. Crucial before editing the dictionary. |
| **Original SHL frame `00be33b8...` source overlay** | Available locally under `reference_set_2/` | Compare original KP-04/05/08/09 positions visually with both goalposts and painted crease. |
| **Earlier western frame `8d4fe67c...`** | Available in `experiment_3_samples/` | Cross-check whether suspected ID shifts overlap a **semantic** mismatch. Original label remains unchanged. |
| **Historical and new homography residual CSVs** | Available locally | Flag disagreements and test sensitivity. A low residual does **not** establish semantic correctness. |
| **Pretrained HockeyRink model predictions** | Not yet examined in these specific experiments | Separate neural-network inference from original training annotations. |

## Required decision procedure

1. **Freeze source evidence.** Keep every original `.jpg`, `.txt`, saved `.csv`, `.json` homography, and previous FiftyOne dataset unchanged.
2. **Confirm indexed semantics.** Read actual numbered Figure 2 to determine what KP-04/05/08/09 and KP-46/47/50/51 are intended to mark. If ambiguous, mark `unknown`; do not infer from paper's generic mention of goalposts.
3. **Mark actual features independently.** For each of at least two SHL frames, inspect the goalpost centers, the crease/goal-line painted intersections, and the straight-to-arc front boundary. When obscured, mark not independently verifiable; do not fabricate pixel coordinates.
4. **Check the IIHF drawing and 5 cm stripe convention.** Decide explicitly whether project KPs refer to outer edge, stripe center, or intersection of painted line centerlines. Record the chosen profile and accuracy/uncertainty.
5. **Propose competing dictionaries in memory or isolated experimental copies.** Examples: current crease intersections, rulebook-derived crease intersections with explicit paint convention, or author-confirmed goalpost locations (if authors really use goalposts). Never silently replace the existing dictionary.
6. **Perform controlled calibration tests.** Hold annotations fixed; compare fixed-H coordinate sensitivity and **separate refits**. Evaluate withheld verified landmarks and spatial support; inspect RANSAC membership and condition/coverage changes.
7. **Decide with a written approval record.** Approve coordinate changes **only** if authors' KP semantics, rulebook geometry, paint convention, and independent frame evidence agree. Otherwise keep the current values **provisional** and document ambiguity.

## Evidence-based decision as of 2026-10-17

**Do we currently have sufficient evidence to change the goalie-crease coordinates in the official project dictionary? NO.**

The 2024/25 rulebook is authoritative for **physical dimensions**, but we have not yet verified the **original HockeyRink keypoint numbering semantics** against Figure 2 at readable resolution or resolved the image-feature/painted-line reference. It would be premature to replace KP-04/05 with goalpost coordinates, or adjust KP-08/09 to a modeled arc intersection, without those checks.

This decision is separate from the corner-geometry hypothesis affecting KP-02/07/48/53. The corner-radius and goalie-crease coordinate investigations must stay in **separate experimental versions** so that changes and results are interpretable.

## Next small, read-only task

Obtain or share a legible crop of **HockeyRink paper Figure 2** around KP-04, KP-05, KP-08, and KP-09 (and their eastern counterparts). Label each proposed mapping as `author_confirmed`, `visual_hypothesis`, or `unresolved`. Only after that should we build experimental crease-coordinate variants.

## References

- *IIHF Official Rule Book 2024/25*, Appendix VI p. 218: https://blob.iihf.com/iihf-media/iihfmvc/media/contentimages/4_sport/officiating/rule_book/24_25/2024_iihf_rulebook_24052024_v1.pdf
- HockeyRink research paper: Houshmand Sarkhoosh et al. (2025), *HockeyRink: A Dataset for Precise Ice Hockey Rink Keypoint Mapping and Analytics*, DOI: https://doi.org/10.1145/3712676.3718338
- Project dictionary: `docs/hockeyrink/hockeyrink_keypoints.md`; original project coordinates and definitions are a project construction, not independently approved ground-truth semantics.
