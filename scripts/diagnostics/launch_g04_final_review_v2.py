#!/usr/bin/env python3
"""Open G04's unreviewed QC crops plus one previously flagged identity.

Read-only launcher. The FiftyOne operator writes a QC decision only after the
reviewer explicitly selects an action and clicks Execute.

Run in the NHL-FiftyOne-3.12 environment. Stop other FiftyOne sessions on
port 5151 before launching.
"""
import json
from pathlib import Path

import fiftyone as fo
import fiftyone.operators as foo

DATASET = "swiss_nl_g04_identity_qc_20261119T072241_309058Z"
OPERATOR = "fiftyone_g04_qc_identity_review/review_g04_qc_identity"
EXPECTED_ORIGINALLY_VERIFIED = 1243
FLAGGED_ID = "6af7c5b85f085bcde80b9296"


def main():
    print("\nG04 — OPEN REMAINING + FLAGGED QC CROPS")
    print("=" * 72)
    if not fo.dataset_exists(DATASET):
        raise SystemExit(f"STOP: Missing QC dataset: {DATASET}")

    ds = fo.load_dataset(DATASET)
    ds.reload()
    if not ds.persistent or len(ds) != 840:
        raise SystemExit("STOP: G04 dataset size or persistence differs from checkpoint")

    try:
        op = foo.get_operator(OPERATOR)
    except Exception as exc:
        raise SystemExit(f"STOP: G04 QC correction operator not available: {exc}") from exc

    remaining = []
    flagged = None
    originally_reviewed = 0

    for sample in ds.iter_samples():
        labels = getattr(sample, "player_detections", None)
        if labels is None:
            continue
        for det in labels.detections:
            did = str(det.id)
            raw = getattr(det, "qc_history_json", None)
            history = None
            if raw:
                try:
                    history = json.loads(raw)
                except (ValueError, TypeError) as exc:
                    raise SystemExit(f"STOP: Invalid QC history for {did}: {exc}")
                if not isinstance(history, list) or not history:
                    raise SystemExit(f"STOP: Empty/malformed QC history for {did}")
                if history[0].get("before", {}).get("identity_status") == "verified":
                    originally_reviewed += 1
            elif getattr(det, "identity_status", None) == "verified":
                remaining.append((did, getattr(det, "verified_player_name", ""), Path(sample.filepath).name))

            if did == FLAGGED_ID:
                flagged = {
                    "name": getattr(det, "verified_player_name", None),
                    "jersey": getattr(det, "verified_jersey_number", None),
                    "status": getattr(det, "identity_status", None),
                    "last_action": history[-1].get("action") if history else None,
                    "image": Path(sample.filepath).name,
                }

    if originally_reviewed + len(remaining) != EXPECTED_ORIGINALLY_VERIFIED:
        raise SystemExit(
            "STOP: Originally verified population does not reconcile "
            f"({originally_reviewed} reviewed + {len(remaining)} missing "
            f"!= {EXPECTED_ORIGINALLY_VERIFIED})"
        )
    if flagged is None:
        raise SystemExit(f"STOP: Previously flagged detection not found: {FLAGGED_ID}")

    print("Dataset:", ds.name)
    print("QC operator:", op.config.label)
    print("Originally verified identities:", EXPECTED_ORIGINALLY_VERIFIED)
    print("Reviewed with history:", originally_reviewed)
    print("Still missing a QC decision:", len(remaining))
    for did, name, filename in remaining:
        print(f"  UNREVIEWED {did} | {name} | {filename}")

    print("\nPreviously flagged detection (review separately):")
    print("  Detection ID:", FLAGGED_ID)
    print("  Current identity:", flagged["name"])
    print("  Current jersey:", flagged["jersey"])
    print("  Identity status:", flagged["status"])
    print("  Last QC action:", flagged["last_action"])
    print("  Image:", flagged["image"])
    print("  NOTE: Visually determine whether #22 is correct; do not assume.")

    selection = list(dict.fromkeys([item[0] for item in remaining] + [FLAGGED_ID]))
    view = (
        ds.to_patches("player_detections")
        .select(selection)
        .sort_by("player_detections.verified_player_id")
    )
    selected_ids = {str(p.id) for p in view.iter_samples()}
    if len(view) != len(selection) or selected_ids != set(selection):
        raise SystemExit("STOP: Selected patches do not match target detection IDs")

    print(f"\nSTATUS: PASS — {len(view)} QC crops selected")
    print("Of these:", len(remaining), "need first QC decisions; one flagged crop needs visual recheck")
    print("No annotations or images changed by this launcher.")
    session = fo.launch_app(view=view, address="127.0.0.1", port=5151)
    print("Open http://localhost:5151 and leave this terminal open")
    session.wait()


if __name__ == "__main__":
    main()
