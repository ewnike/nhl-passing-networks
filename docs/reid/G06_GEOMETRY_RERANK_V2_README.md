# G06 P1 — Geometry-first track reconciliation, V2

**Date:** 2026-11-26 (America/Chicago)
**Status:** Packaged; syntax, self-test, and end-to-end synthetic CSV tests passed. The real G06 V2 evaluation must still run on the Mac.

## Purpose

Correct the V1 review-tier bug where extreme apparent motion across gaps longer than 0.7 seconds could be marked `geometry_plausible_review`. This version does **not** automatically merge tracks or infer real player identities.

## Existing evidence preserved

- Human-confirmed stable track: `S000:6` = FRI #22 Christoph Bertschy, SIHF `150352`, visually verified over G06 P1 source video 00:03–00:13. Observed in 298/300 tracked frames; two detection gaps.
- Human-confirmed same-referee fragmented pair: `S000:7 → S000:74`. Both observations are referees, not HCD skaters. Exclude from skater Re-ID evaluation; preserve the same-person evidence.
- Potential official-related pair: `S000:49 → S000:79`. Do not treat as a confirmed skater linkage; review both object classes.
- Suspicious fast jump: `S000:7 → S000:55` (the earlier tool measured about 674px over 0.17s). Its cosine score alone is not evidence of an identity match.

## What changes in V2

1. **Any-gap displacement screen:** Flags extreme or substantial apparent movement at any gap duration using displacement in units of average bounding-box diagonal, displacement per second, and pixel speed. V1 only flagged very short gaps.
2. **Conservative long-gap labeling:** Gaps longer than one second are marked `insufficient_geometry_evidence` unless a more serious issue is detected, rather than called geometry plausible.
3. **Scene-motion proxy:** Calculates median frame-to-frame bottom-center movement from other visible track IDs, excluding the two being compared. This may help recognize camera movement, **but combines camera motion and skater motion**; it is not homography or a measured camera transform.
4. **Class uncertainty:** The possible referee pair is always `review_object_class_first`, even if cosine similarity is high.
5. **Confirmed referee exclusion:** The `7 → 74` same-referee link remains available for diagnostics but is explicitly excluded from skater Re-ID evaluation.

All thresholds are exploratory diagnostic values, not calibrated probabilities, physical speed limits, or hard rules for accepting/rejecting a same-player match. Even a large screen displacement may be caused by camera changes. No false-merge rate can be calculated without verified negative pairs.

## Inputs on the Mac (read-only)

- `local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec/tracking/track_observations.csv`
- `.../tracking/tracking_metadata.json`
- `local_artifacts/reid/g06_track_reconciliation_triplet_v1/track_link_candidates_review.csv`

All 49 existing pairs remain in the CSV; V2 changes only review risk tiers and adds diagnostics.

## One-command preflight

From your current `NHL-FiftyOne-3.12` terminal, after downloading `G06_Geometry_Reconciliation_v2.zip`:

```bash
cd ~/Documents/github/nhl-passing-networks && unzip -n ~/Downloads/G06_Geometry_Reconciliation_v2.zip -d . && python scripts/reid/g06_geometry_rerank_v2.py preflight
```

This reads the existing inputs, prints priorities, and **writes no experiment output**. It refuses to proceed if the expected files or G06 source interval do not match.

To generate review CSVs after inspecting the preflight, run in a **separate step**:

```bash
python scripts/reid/g06_geometry_rerank_v2.py run
```

Output: `local_artifacts/reid/g06_track_geometry_rerank_v2/geometry_reranked_track_pairs.csv` and `audit_summary.json`. The directory must not already exist; no overwrite is allowed.

## Preservation and evaluation boundaries

- Existing tracker outputs, frozen V2 triplet-loss checkpoint, and original G06 video are unchanged.
- Does not load any image, run HockeyAI, or access G07.
- Track UIDs are transient, not SIHF identities.
- A reviewed positive pair alone does not establish the method's precision or recall. Next: label several true same-player and different-player pairs using unobstructed source video, then evaluate candidate ranking.
