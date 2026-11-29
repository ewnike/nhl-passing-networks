#!/usr/bin/env python3
"""Launch only G03 verified detections that have no QC history.

Read-only: does not edit the dataset or images. FiftyOne's review operator
may subsequently write QC decisions when explicitly executed by the user.
Run with the NHL-FiftyOne-3.12 environment activated.
"""
import json
from pathlib import Path

import fiftyone as fo

DATASET = "swiss_nl_g03_identity_qc_20261119T072241_309058Z"
EXPECTED_ORIGINAL_VERIFIED = 1156
EXPECTED_REMAINING = 3


def main():
    print("\nG03 — OPEN REMAINING QC PLAYER CROPS")
    print("=" * 72)

    if not fo.dataset_exists(DATASET):
        raise SystemExit(f"STOP: QC dataset not found: {DATASET}")

    ds = fo.load_dataset(DATASET)
    ds.reload()
    if len(ds) != 1031 or not ds.persistent:
        raise SystemExit("STOP: G03 QC dataset size/persistence differs; inspect before launch")

    missing = []
    reviewed_original = 0
    for sample in ds.iter_samples():
        labels = getattr(sample, "player_detections", None)
        if labels is None:
            continue
        for det in labels.detections:
            history_raw = getattr(det, "qc_history_json", None)
            if history_raw:
                try:
                    events = json.loads(history_raw)
                except (TypeError, json.JSONDecodeError) as exc:
                    raise SystemExit(f"STOP: Invalid QC history on detection {det.id}: {exc}")
                if not isinstance(events, list) or not events:
                    raise SystemExit(f"STOP: Empty/malformed QC history on detection {det.id}")
                if events[0].get("before", {}).get("identity_status") == "verified":
                    reviewed_original += 1
            elif getattr(det, "identity_status", None) == "verified":
                missing.append((str(det.id), str(sample.filepath),
                                getattr(det, "verified_player_name", None)))

    print("Previously reviewed verified identities:", reviewed_original)
    print("Remaining verified identities:", len(missing))
    if reviewed_original + len(missing) != EXPECTED_ORIGINAL_VERIFIED:
        raise SystemExit("STOP: Original verified population does not reconcile")
    if len(missing) != EXPECTED_REMAINING:
        raise SystemExit(
            f"STOP: Expected {EXPECTED_REMAINING} remaining, found {len(missing)}. "
            "Rerun the completion audit before proceeding."
        )

    missing_ids = [det_id for det_id, _, _ in missing]
    print("\nUnreviewed detections:")
    for det_id, filepath, player_name in missing:
        print(f"  {det_id} | {player_name or 'Unknown'} | {Path(filepath).name}")

    # Verified on G01: FiftyOne patch IDs equal their original detection IDs.
    view = (ds.to_patches("player_detections")
            .select(missing_ids)
            .sort_by("player_detections.verified_player_id"))
    selected_ids = {str(p.id) for p in view.iter_samples()}
    if selected_ids != set(missing_ids) or len(view) != len(missing_ids):
        raise SystemExit("STOP: Patch-to-detection selection check failed")

    print("\nSTATUS: PASS — EXACTLY THREE UNREVIEWED PATCHES SELECTED")
    print("No existing QC decisions or image files modified")
    print("Operator: G03 QC: Review or Correct Identity")

    session = fo.launch_app(view=view, address="127.0.0.1", port=5151)
    print("\nOpen http://localhost:5151")
    print("Leave this terminal open while reviewing")
    session.wait()


if __name__ == "__main__":
    main()
