#!/usr/bin/env python3
"""Open only unreviewed, originally verified G06 player crops in FiftyOne.

This launcher is read-only. It never saves or changes datasets or labels.
Run from the NHL repository root with the NHL-FiftyOne-3.12 environment.
"""

import json
from pathlib import Path

import fiftyone as fo

DATASET_NAME = "swiss_nl_g06_identity_qc_20261119T072241_309058Z"
EXPECTED_UNREVIEWED = {
    "6afbeb4ad3c912fa45c73538",  # Stransky Matej
    "6afbeb4ad3c912fa45c73556",  # Gerber Jeremi
    "6afbeb4ad3c912fa45c7399a",  # Walser Samuel
    "6afbeb4ad3c912fa45c739c7",  # Kapla Michael
    "6afbeb4bd3c912fa45c74764",  # Wallmark Lucas
}


def main():
    print("\nG06 — OPEN THE REMAINING QC PLAYER CROPS")
    print("=" * 72)
    if not fo.dataset_exists(DATASET_NAME):
        raise SystemExit(f"STOP: QC dataset not found: {DATASET_NAME}")

    dataset = fo.load_dataset(DATASET_NAME)
    dataset.reload()
    if not dataset.persistent or len(dataset) != 840:
        raise SystemExit("STOP: Unexpected dataset state; nothing was changed")

    missing = {}
    for sample in dataset.iter_samples():
        labels = getattr(sample, "player_detections", None)
        if labels is None:
            continue
        for detection in labels.detections:
            status = getattr(detection, "identity_status", None)
            history = getattr(detection, "qc_history_json", None)
            if status == "verified" and not history:
                missing[str(detection.id)] = {
                    "name": getattr(detection, "verified_player_name", None),
                    "sihf_id": getattr(detection, "verified_player_id", None),
                    "image": Path(sample.filepath).name,
                }

    print("Currently unreviewed verified crops:", len(missing))
    for detection_id, info in sorted(missing.items(), key=lambda pair: (pair[1]["name"] or "", pair[0])):
        print(f"  {info['name'] or 'Unknown':<27} | {info['image']:<18} | {detection_id}")

    if not missing:
        print("\nAll currently verified G06 crops have QC histories. Run the G06 audit.")
        return

    if set(missing) != EXPECTED_UNREVIEWED:
        print("\nSTOP: Current unreviewed IDs differ from the five recorded in the audit.")
        print("Only in current dataset:", sorted(set(missing) - EXPECTED_UNREVIEWED))
        print("No longer unreviewed:", sorted(EXPECTED_UNREVIEWED - set(missing)))
        raise SystemExit("Rerun audit_g06_qc.py to confirm the latest state; no changes made")

    # Each patch sample ID corresponds to its original detection ID.
    # A patches view permits full-frame context in the sample modal.
    view = (
        dataset.to_patches("player_detections")
        .select(sorted(missing))
        .sort_by("player_detections.verified_player_id")
    )

    if len(view) != len(missing):
        raise SystemExit(
            f"STOP: Expected {len(missing)} patches, got {len(view)}; no changes made"
        )

    print("\nPatches to display:", len(view))
    print("Operator: G06 QC: Review or Correct Identity")
    print("This script does NOT change identities, tags, or training approvals.")
    print("Open http://localhost:5151 and keep this terminal running.")

    session = fo.launch_app(view=view, address="127.0.0.1", port=5151)
    session.wait()


if __name__ == "__main__":
    main()
