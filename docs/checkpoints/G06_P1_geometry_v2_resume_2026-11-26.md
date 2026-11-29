# G06 P1 geometry reconciliation V2 — resume checkpoint

**November 26, 2026 (America/Chicago) · Chat: Preflight Resume Check**

**Resume at:** inspect the saved pair rows. Do not rerun the geometry script, rename the output directory, or delete it. This note records results from the Mac terminal and project README pasted into the chat, not an independent inspection of the Mac.

## What is on disk

Repository: `~/Documents/github/nhl-passing-networks`
Output directory: `local_artifacts/reid/g06_track_geometry_rerank_v2/`

- `geometry_reranked_track_pairs.csv`: the read-only check counted **49 data rows**.
- `audit_summary.json`: parsed successfully; reports **49 candidates**, **35 observed tracks**, **30.0 FPS**, for **G06 P1 source video 00:03–00:13**. Its tier counts sum to 49.
- A later `run` attempt found the directory already present and stopped at the no-overwrite guard. It did not regenerate the outputs. Row count alone does not verify the identity or uniqueness of all 49 pairs.

## Recorded tiers

| Audit tier | Candidates |
|---|---:|
| `geometry_candidate_review` | 2 |
| `insufficient_geometry_evidence` | 5 |
| `scale_change_review` | 1 |
| `team_color_review` | 2 |
| `substantial_motion_or_camera_review` | 6 |
| `severe_motion_or_camera_review` | 32 |
| `review_object_class_first` | 1 |
| **Total** | **49** |

## Evidence that must not be conflated

- **Known identity within one track:** `S000:6` is FRI #22 Christoph Bertschy, SIHF `150352`. The README records human verification and observations in 298/300 frames. This is a continuity result, not a test of linking fragments.
- **Known link across two tracks:** `S000:7 → S000:74` is human-confirmed as the same person, without a confirmed SIHF identity. Preflight labeled the pair `insufficient_geometry_evidence`; that label does not override the human observation.
- **Object-class concern:** `S000:49 → S000:79` is flagged in the audit. Confirm that its saved CSV row is the one labeled `review_object_class_first`. Do not accept it as a skater match or label it as a verified negative.
- **Fast-jump check:** `S000:7 → S000:55` was flagged in the README as a suspicious apparent jump. Inspect the actual saved V2 tier rather than assuming it.
- **Exploratory review candidates:** preflight printed `S000:22 → S000:34` and `S000:10 → S000:19` as `geometry_candidate_review`. Neither is a confirmed link on that basis.

## Next steps, in order

1. From the repository root, inspect the saved rows for `7 → 74`, `49 → 79`, and `7 → 55`. Check endpoints, tier, and any human-review fields against the expectations above. No write step is needed.
2. For new labels, review both endpoints in the original source video, starting with the two geometry candidates and the object-class concern. Keep same-person, different-person, and unresolved decisions distinct; record roles separately from identity. Do not assign a roster identity without supporting evidence.
3. Evaluate ranking only against independent human labels. The 38 motion/camera flags are review priorities, not false matches. Pixel displacement is not rink distance; the scene-motion proxy is not homography. No precision or recall claim follows from this audit.

## Source fingerprints recorded in the audit (not newly recomputed)

```
tracking_csv  13376edafcbe86df78b03ee77e9f4b972950090e9e1d94af928a7d55ba03c72b
candidate_csv a84dedc0942ce6d99d6a645101d622f0e0ada007f46be9192db927fd06ce505e
meta          49ec1d68b73fef481b320b4220dccd0b93eec791cb9f91f5825c5a1ed0b57076
```

The audit reports that no original tracks or SIHF identities were changed and no original video, photos, S3, FiftyOne, or G07 images were accessed by the screen.
