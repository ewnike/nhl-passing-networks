#!/usr/bin/env python3
"""Open only the G05 verified player/goalie detections awaiting QC.

Read-only launcher for the independent G05 QC dataset. Launching the view
makes no annotation changes. A reviewer may subsequently save a decision
through the G05 QC operator.

Run from the nhl-passing-networks repository with NHL-FiftyOne-3.12 active.
Stop an existing FiftyOne launch on port 5151 before running.
"""

import json
from pathlib import Path

import fiftyone as fo
import fiftyone.operators as foo

DATASET = "swiss_nl_g05_identity_qc_20261119T072241_309058Z"
OPERATOR = "fiftyone_g05_qc_identity_review/review_g05_qc_identity"
EXPECTED_IMAGES = 840
EXPECTED_ORIGINAL_VERIFIED = 1247
PREVIOUSLY_MISSED_IDS = {
    "6afb3771bee4d3d2700fb43b",
    "6afb3771bee4d3d2700fb48f",
    "6afb3771bee4d3d2700fbd85",
    "6afb3771bee4d3d2700fc018",
    "6afb3772bee4d3d2700fc4c3",
    "6afb3772bee4d3d2700fc4cf",
}


def main():
    print("\nG05 — OPEN REMAINING IDENTITY QC CROPS")
    print("=" * 72)

    if not fo.dataset_exists(DATASET):
        raise SystemExit(f"STOP: Missing G05 QC dataset: {DATASET}")

    ds = fo.load_dataset(DATASET)
    ds.reload()
    if not ds.persistent or len(ds) != EXPECTED_IMAGES:
        raise SystemExit("STOP: Unexpected G05 dataset size or persistence")

    try:
        operator = foo.get_operator(OPERATOR)
    except Exception as exc:
        raise SystemExit(f"STOP: G05 QC operator not available: {exc}") from exc

    originally_reviewed = set()
    remaining = []
    all_detection_ids = set()

    for sample in ds.iter_samples():
        labels = getattr(sample, "player_detections", None)
        if labels is None:
            continue
        for det in labels.detections:
            did = str(det.id)
            if did in all_detection_ids:
                raise SystemExit(f"STOP: Duplicate detection ID: {did}")
            all_detection_ids.add(did)
            raw = getattr(det, "qc_history_json", None)
            if raw:
                try:
                    history = json.loads(raw)
                except (ValueError, TypeError) as exc:
                    raise SystemExit(f"STOP: Invalid QC history on {did}: {exc}")
                if not isinstance(history, list) or not history or not isinstance(history[0], dict):
                    raise SystemExit(f"STOP: Malformed QC history on {did}")
                if history[0].get("before", {}).get("identity_status") == "verified":
                    originally_reviewed.add(did)
            elif getattr(det, "identity_status", None) == "verified":
                remaining.append((did, getattr(det, "verified_player_name", None), Path(sample.filepath).name))

    remaining_ids = {did for did, _, _ in remaining}
    if not remaining_ids.issubset(PREVIOUSLY_MISSED_IDS):
        unexpected = sorted(remaining_ids - PREVIOUSLY_MISSED_IDS)
        raise SystemExit(f"STOP: Unexpected missing detection IDs: {unexpected}")

    if len(originally_reviewed) + len(remaining_ids) != EXPECTED_ORIGINAL_VERIFIED:
        raise SystemExit(
            "STOP: Original verified population does not reconcile: "
            f"{len(originally_reviewed)} reviewed + {len(remaining_ids)} remaining "
            f"!= {EXPECTED_ORIGINAL_VERIFIED}"
        )

    print("Dataset:", ds.name)
    print("Operator:", operator.config.label)
    print("Originally verified:", EXPECTED_ORIGINAL_VERIFIED)
    print("Already reviewed:", len(originally_reviewed))
    print("Remaining without QC decisions:", len(remaining_ids))

    for did, player_name, image_name in sorted(remaining):
        print(f"  {did} | {player_name or 'Unknown'} | {image_name}")

    if not remaining_ids:
        print("\nSTATUS: ALL G05 ORIGINAL IDENTITIES REVIEWED")
        print("Next: python -u scripts/diagnostics/audit_g05_qc.py")
        return

    # Previously verified: patch sample IDs equal the original detection IDs.
    view = (
        ds.to_patches("player_detections")
        .select(sorted(remaining_ids))
        .sort_by("player_detections.verified_player_id")
    )
    actual_ids = {str(p.id) for p in view.iter_samples()}
    if len(view) != len(remaining_ids) or actual_ids != remaining_ids:
        raise SystemExit("STOP: Patch selection does not match missing detection IDs")

    print(f"\nSTATUS: PASS — {len(view)} UNREVIEWED PLAYER CROPS SELECTED")
    print("Launching a view does not modify labels or images.")
    print("Select one crop and use G05 QC: Review or Correct Identity.")

    session = fo.launch_app(view=view, address="127.0.0.1", port=5151)
    print("\nOpen http://localhost:5151")
    print("Keep this terminal open while reviewing.")
    session.wait()


if __name__ == "__main__":
    main()
