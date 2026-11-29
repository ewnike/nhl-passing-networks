# G06 — Track Fragment Reconciliation with Frozen Triplet-Loss V2 (v1)

## Purpose

Test the **actual reason we trained the Re-ID model**: compare temporary BoT-SORT segments to suggest whether they might belong to the same physical skater, retaining a permanent SIHF player identifier in a **separate** human-reviewed registry.

We are **not** re-training or replacing BoT-SORT. We are evaluating one narrow ten-second G06 segment already tracked by Experiment 06D3 code through the teammate's possession probe.

## Inputs

- Frozen G01–G05 trained 256-dimensional ResNet18 / batch-hard-triplet V2 checkpoint, pinned SHA-256 `e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809`.
- Verified G01–G05 appearance crop gallery (eight references per identity by default), inside the existing verified seven-game archive; G07 JPEGs are **never opened**.
- G06 00:03–00:13 `track_observations.csv` and **already saved source frames** from `local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec/`.
- Previously frozen V1 and V2 Re-ID Python modules. Run in `NHL-FiftyOne-3.12`, **not** the new TensorFlow possession environment.

## Run

From repository root, after extracting this add-on with `unzip -n`:

```bash
python scripts/reid/g06_track_reconciliation_triplet_v1.py self-test
python scripts/reid/g06_track_reconciliation_triplet_v1.py preflight
python -u scripts/reid/g06_track_reconciliation_triplet_v1.py run
```

If the output directory exists, do **not** overwrite it. Use `--output local_artifacts/reid/g06_track_reconciliation_triplet_v1b` for an explicitly new run.

## Outputs (created in a NEW output directory only)

- `track_gallery_candidates.csv`: gallery top-3 SIHF candidate IDs for each G06 track, *not ground truth*.
- `track_link_candidates_review.csv`: pairs of non-overlapping old/new tracklets, ranked by frozen triplet embedding cosine similarity. Includes gap and endpoint displacement, and color-team consistency signals. **No automatic merges.**
- `track_identity_registry_review.csv`: one row per G06 track, candidate labels plus **blank** `human_verified_sihf_player_id`, reviewer fields, and `identity_status=unassigned`. Reviewers explicitly assign verified SIHF identities; a single SIHF ID can map to multiple track IDs.
- `run_report.json`: SHA-256 input audit and methodological limitations.

The jersey-color policy uses **blue=FRI, yellow=HCD**, checking torso pixels rather than helmet; it **abstains** when ambiguous. Special top-scorer jerseys are known confounders. No color hard-gating changes an identity automatically.

## Important safeguards

1. **No evaluation accuracy yet.** The user hypothesizes that Track `S000:6` follows FRI #22 at the opening faceoff, but that association must be verified in footage before entering an SIHF ID in the registry. Track coverage alone proves nothing about physical identity continuity.
2. Two tracks present at the same time are excluded from proposed merges, as a conservative first-pass rule. Detector duplicates could warrant separate investigation.
3. Uncertain identities remain blank. A model's top similarity is not a calibrated confidence probability.
4. This is G06 development data; G07 stays untouched. The known G01 `C:24` and `C:119` same-player example is in the V2 training partition and cannot serve as unbiased held-out performance evaluation.
5. One ten-second segment may have few clean sequential fragments. If few candidates appear, **do not infer that reconnection is unnecessary or solved.** Extend the G06 sample only after reviewing this run.
6. Original source frames, tracking outputs, FiftyOne databases, model checkpoints, and S3 objects are never modified.
7. This experiment is separate from the **passing-data deliverable**, which still needs event proposals and video verification.

## Review protocol

Start with `S000:6` and inspect its original annotated frames; verify whether it really is FRI #22. Then review top-ranked proposed old→new track links against actual video, recording `same_physical_player=yes/no/uncertain`, reviewer evidence and real SIHF ID only where supported. Only after reviewed links exist should a separate downstream process propagate persistent IDs.
