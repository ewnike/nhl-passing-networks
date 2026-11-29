#!/usr/bin/env python3
"""Read-only completion and integrity audit for the independent G05 FiftyOne QC copy.

Run from the nhl-passing-networks repository root with NHL-FiftyOne-3.12 active.
No annotations, media, labels, checkpoints, or dataset metadata are written.
"""

import csv
import json
from collections import Counter
from pathlib import Path

import fiftyone as fo

GAME = "G05"
DATASET = "swiss_nl_g05_identity_qc_20261119T072241_309058Z"
EXPECTED_IMAGES = 840
EXPECTED_ORIGINALLY_VERIFIED = 1247
ROSTER_CSV = Path("data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv")
FLAGGED_DETECTION = "6afb3771bee4d3d2700fb77c"
EXPECTED_CORRECT_ID = "322236"  # Andersson Calle, #55
EXPECTED_PREVIOUS_ID = "143575"  # Corvi Enzo, #70


def normalized(value):
    return None if value is None or str(value).strip() == "" else str(value).strip()


def main():
    print("\nG05 — IDENTITY QC COMPLETION AUDIT (READ ONLY)")
    print("=" * 78)

    if not ROSTER_CSV.is_file():
        raise SystemExit(f"STOP: Roster missing: {ROSTER_CSV} — run from repository root")

    with ROSTER_CSV.open(newline="", encoding="utf-8-sig") as stream:
        roster_rows = [
            row for row in csv.DictReader(stream)
            if row["research_game_id"].strip() == GAME
            and row["dressed"].strip().upper() == "TRUE"
        ]
    roster = {normalized(row["player_id"]): row for row in roster_rows}
    if len(roster_rows) != 44 or len(roster) != 44 or None in roster:
        raise SystemExit("STOP: Expected exactly 44 unique, dressed G05 roster IDs")

    if not fo.dataset_exists(DATASET):
        raise SystemExit(f"STOP: Dataset does not exist: {DATASET}")
    ds = fo.load_dataset(DATASET)
    ds.reload()

    statuses = Counter()
    classes = Counter()
    final_actions = Counter()
    all_actions = Counter()
    tags = Counter()
    errors = []
    missed = []
    originally_reviewed = set()
    reviewed_ids = set()
    history_entries = 0
    approved = 0
    flagged = None
    seen_detection_ids = set()
    seen_action_ids = set()

    for sample in ds.iter_samples():
        container = getattr(sample, "player_detections", None)
        if container is None:
            continue
        for det in container.detections:
            did = str(det.id)
            if did in seen_detection_ids:
                errors.append(f"Duplicate detection ID: {did}")
            seen_detection_ids.add(did)

            status = getattr(det, "identity_status", None)
            statuses[str(status or "missing")] += 1
            classes[str(det.label)] += 1
            current_id = normalized(getattr(det, "verified_player_id", None))

            if getattr(det, "training_approved", False):
                approved += 1

            for tag in det.tags or []:
                if str(tag).startswith("qc_"):
                    tags[str(tag)] += 1

            if status == "verified":
                if current_id is None:
                    errors.append(f"Verified detection without SIHF ID: {did}")
                elif current_id not in roster:
                    errors.append(f"Verified SIHF ID not in G05 dressed roster: {did} -> {current_id}")
                else:
                    player = roster[current_id]
                    if normalized(getattr(det, "verified_team", None)) != normalized(player["team_id"]):
                        errors.append(f"Verified team inconsistent with roster: {did}")
                    if normalized(getattr(det, "verified_jersey_number", None)) != str(int(player["player_jersey"])):
                        errors.append(f"Verified jersey inconsistent with roster: {did}")
                    if str(getattr(det, "verified_player_name", None)) != player["player_name"]:
                        errors.append(f"Verified name inconsistent with roster: {did}")

            raw_history = getattr(det, "qc_history_json", None)
            if not raw_history:
                if status == "verified":
                    missed.append(did)
                if did == FLAGGED_DETECTION:
                    flagged = (det, sample, [])
                continue

            try:
                history = json.loads(raw_history)
            except (TypeError, ValueError) as exc:
                errors.append(f"Invalid QC history JSON: {did} ({exc})")
                continue

            if not isinstance(history, list) or not history:
                errors.append(f"Empty or invalid QC history: {did}")
                continue
            if not all(isinstance(item, dict) for item in history):
                errors.append(f"QC history contains non-object entry: {did}")
                continue

            reviewed_ids.add(did)
            history_entries += len(history)
            before = history[0].get("before", {})
            if isinstance(before, dict) and before.get("identity_status") == "verified":
                originally_reviewed.add(did)
            else:
                errors.append(f"First QC event did not start from verified identity: {did}")

            for event in history:
                action = event.get("action")
                all_actions[action or "missing"] += 1
                if action not in ("confirm", "correct", "uncertain"):
                    errors.append(f"Unexpected QC action: {did} -> {action}")
                if normalized(event.get("detection_id")) != did:
                    errors.append(f"History references wrong detection ID: {did}")
                action_id = event.get("qc_action_id")
                if action_id:
                    if action_id in seen_action_ids:
                        errors.append(f"Repeated QC action ID: {action_id}")
                    seen_action_ids.add(action_id)

            last = history[-1]
            action = last.get("action", "missing")
            final_actions[action] += 1
            after = last.get("after", {})
            if not isinstance(after, dict):
                errors.append(f"Last QC event has no after-record: {did}")
                continue

            for name in (
                "identity_status", "verified_player_id", "verified_player_name",
                "verified_team", "verified_jersey_number",
            ):
                observed = getattr(det, name, None)
                stored = after.get(name)
                if normalized(observed) != normalized(stored):
                    errors.append(f"Saved {name} disagrees with last QC history: {did}")

            required_tag = {
                "confirm": "qc_identity_ok",
                "correct": "qc_identity_corrected",
                "uncertain": "qc_identity_review",
            }.get(action)
            if required_tag and required_tag not in (det.tags or []):
                errors.append(f"Missing final-action label tag {required_tag}: {did}")

            if did == FLAGGED_DETECTION:
                flagged = (det, sample, history)

    print("Dataset:", ds.name)
    print("Image samples:", len(ds))
    print("Total player/goalie detections:", sum(classes.values()))
    print("Detection classes:", dict(sorted(classes.items())))
    print("\nIDENTITY STATUS COUNTS")
    for status, count in sorted(statuses.items()):
        print(f"  {status}: {count}")

    print("\nQC COVERAGE")
    print("Originally verified observations:", EXPECTED_ORIGINALLY_VERIFIED)
    print("Originally verified with QC history:", len(originally_reviewed))
    print("Remaining without QC history:", len(missed))
    print(f"Coverage: {100 * len(originally_reviewed) / EXPECTED_ORIGINALLY_VERIFIED:.1f}%")
    print("Total QC history entries (including repeats):", history_entries)

    print("\nFINAL QC DECISIONS (one per reviewed detection)")
    for action, count in sorted(final_actions.items()):
        print(f"  {action}: {count}")
    print("All QC actions including repeats:", dict(all_actions))

    print("\nQC LABEL TAGS")
    for tag, count in sorted(tags.items()):
        print(f"  {tag}: {count}")

    print("\nINTEGRITY")
    print("Detections marked training_approved:", approved)
    print("Verified detections lacking QC history:", len(missed))
    for did in missed:
        print("  UNREVIEWED:", did)
    print("History/roster inconsistencies:", len(errors))
    for msg in errors[:25]:
        print("  WARNING:", msg)
    if len(errors) > 25:
        print(f"  ... {len(errors) - 25} more")

    print("\nSPECIFIC #55 CALLE ANDERSSON CORRECTION")
    if flagged is None:
        print("  WARNING: Detection not found:", FLAGGED_DETECTION)
        flagged_ok = False
    else:
        det, sample, history = flagged
        print("  Detection:", det.id)
        print("  Image:", sample.filepath)
        print("  Current player:", getattr(det, "verified_player_name", None))
        print("  Current jersey:", getattr(det, "verified_jersey_number", None))
        print("  Current SIHF ID:", getattr(det, "verified_player_id", None))
        print("  QC tags:", list(det.tags or []))
        edits = [e for e in history if e.get("action") == "correct"]
        flagged_ok = (
            normalized(getattr(det, "verified_player_id", None)) == EXPECTED_CORRECT_ID
            and any(
                normalized(e.get("after", {}).get("verified_player_id")) == EXPECTED_CORRECT_ID
                and normalized(e.get("before", {}).get("verified_player_id")) == EXPECTED_PREVIOUS_ID
                for e in edits
            )
        )
        print("  Recorded correction from #70 to #55:", "PASS" if flagged_ok else "REVIEW REQUIRED")
        for e in edits:
            print("  Reason:", e.get("reason", ""))

    print("\n" + "=" * 78)
    if (
        len(ds) == EXPECTED_IMAGES
        and len(originally_reviewed) == EXPECTED_ORIGINALLY_VERIFIED
        and not missed
        and not errors
        and approved == 0
        and flagged_ok
        and sum(final_actions.values()) == len(originally_reviewed)
    ):
        print("STATUS: PASS — G05 QC REVIEW COVERAGE VERIFIED")
    else:
        print("STATUS: REVIEW REQUIRED — Inspect results before exporting G05")
    print("READ-ONLY AUDIT COMPLETE — No annotations or images modified")


if __name__ == "__main__":
    main()
