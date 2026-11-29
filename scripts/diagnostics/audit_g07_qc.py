#!/usr/bin/env python3
"""Read-only G07 FiftyOne identity-QC completion and integrity audit.

Usage (from the nhl-passing-networks repository root, NHL-FiftyOne-3.12):
    python -u scripts/diagnostics/audit_g07_qc.py

This script reads the independent G07 QC dataset and official G07 SIHF roster.
It never writes to FiftyOne, changes annotations, or creates files.
Based on the verified G05 audit workflow, with G07-specific baseline counts.
"""

import csv
import json
from collections import Counter
from pathlib import Path

import fiftyone as fo

GAME = "G07"
DATASET = "swiss_nl_g07_identity_qc_20261119T072241_309058Z"
ROSTER_PATH = Path("data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv")
EXPECTED_IMAGES = 1140
EXPECTED_ORIGINALLY_VERIFIED = 1269
EXPECTED_PLAYER_GOALIE_DETECTIONS = 7907  # 1269 verified + 6638 unverified at QC restore
VALID_QC_ACTIONS = {"confirm", "correct", "uncertain"}
REQUIRED_FINAL_TAGS = {
    "confirm": "qc_identity_ok",
    "correct": "qc_identity_corrected",
    "uncertain": "qc_identity_review",
}


def norm(value):
    return None if value is None or str(value).strip() == "" else str(value).strip()


def main():
    print("\nG07 — IDENTITY QC COMPLETION AUDIT (READ ONLY)")
    print("=" * 78)

    if not ROSTER_PATH.is_file():
        raise SystemExit(f"STOP: Missing official roster: {ROSTER_PATH} (run from repository root)")

    with ROSTER_PATH.open(newline="", encoding="utf-8-sig") as stream:
        roster_rows = [
            row for row in csv.DictReader(stream)
            if row["research_game_id"].strip() == GAME
            and row["dressed"].strip().upper() == "TRUE"
        ]
    roster = {norm(row["player_id"]): row for row in roster_rows}
    if len(roster_rows) != 44 or len(roster) != 44 or None in roster:
        raise SystemExit("STOP: Expected exactly 44 unique, nonblank G07 dressed-player SIHF IDs")

    if not fo.dataset_exists(DATASET):
        raise SystemExit(f"STOP: Independent QC dataset not found: {DATASET}")
    ds = fo.load_dataset(DATASET)
    ds.reload()

    classes = Counter()
    statuses = Counter()
    qc_tags = Counter()
    final_actions = Counter()
    all_actions = Counter()
    verified_by_team = Counter()
    verified_by_player = Counter()
    unreviewed = []
    errors = []
    original_reviewed_ids = set()
    seen_detection_ids = set()
    seen_action_ids = set()
    history_count = 0
    training_approved = 0
    period_images = Counter()

    for sample in ds.iter_samples():
        period_images[getattr(sample, "period", None)] += 1
        if getattr(sample, "game_id", None) not in (None, GAME):
            errors.append(f"Unexpected game ID on sample {sample.id}")
        container = getattr(sample, "player_detections", None)
        if container is None:
            errors.append(f"Missing player_detections on sample {sample.id}")
            continue

        for det in container.detections:
            did = str(det.id)
            if did in seen_detection_ids:
                errors.append(f"Duplicate detection ID: {did}")
            seen_detection_ids.add(did)

            status = norm(getattr(det, "identity_status", None)) or "missing"
            statuses[status] += 1
            classes[str(det.label)] += 1
            assigned_id = norm(getattr(det, "verified_player_id", None))
            training_approved += int(getattr(det, "training_approved", False) is True)

            for tag in det.tags or []:
                if str(tag).startswith("qc_"):
                    qc_tags[str(tag)] += 1

            if status == "verified":
                if assigned_id not in roster:
                    errors.append(f"Verified ID missing from G07 roster: {did} -> {assigned_id}")
                else:
                    row = roster[assigned_id]
                    verified_by_team[row["team_side"].strip().lower()] += 1
                    verified_by_player[assigned_id] += 1
                    for field, expected in (
                        ("verified_player_name", row["player_name"]),
                        ("verified_team", row["team_id"]),
                        ("verified_jersey_number", str(int(row["player_jersey"]))),
                    ):
                        if norm(getattr(det, field, None)) != norm(expected):
                            errors.append(f"Verified roster mismatch ({field}): {did}")
            elif status == "uncertain":
                if any(
                    norm(getattr(det, field, None)) is not None
                    for field in (
                        "verified_player_id", "verified_player_name",
                        "verified_team", "verified_jersey_number",
                    )
                ):
                    errors.append(f"Uncertain detection retains active verified identity: {did}")
            elif status != "unverified":
                errors.append(f"Unexpected identity status: {did} -> {status}")

            raw_history = getattr(det, "qc_history_json", None)
            if not raw_history:
                if status in ("verified", "uncertain"):
                    unreviewed.append((did, sample.filepath, assigned_id, status))
                continue

            try:
                history = json.loads(raw_history)
            except (ValueError, TypeError) as exc:
                errors.append(f"Unparseable history for {did}: {exc}")
                continue

            if not isinstance(history, list) or not history or not all(
                isinstance(item, dict) for item in history
            ):
                errors.append(f"Empty/non-list/non-object QC history: {did}")
                continue

            history_count += len(history)
            first_before = history[0].get("before", {})
            if isinstance(first_before, dict) and first_before.get("identity_status") == "verified":
                original_reviewed_ids.add(did)
            else:
                errors.append(f"QC history did not start from a verified identity: {did}")

            for event in history:
                action = event.get("action")
                all_actions[action or "missing"] += 1
                if action not in VALID_QC_ACTIONS:
                    errors.append(f"Unexpected QC action {action}: {did}")
                if norm(event.get("detection_id")) != did:
                    errors.append(f"History uses wrong detection ID: {did}")
                action_id = norm(event.get("qc_action_id"))
                if action_id:
                    if action_id in seen_action_ids:
                        errors.append(f"Duplicate QC action UUID: {action_id}")
                    seen_action_ids.add(action_id)

            last = history[-1]
            final_action = last.get("action", "missing")
            final_actions[final_action] += 1
            after = last.get("after", {})
            if not isinstance(after, dict):
                errors.append(f"Last QC entry lacks after record: {did}")
                continue

            for field in (
                "identity_status", "verified_player_id", "verified_player_name",
                "verified_team", "verified_jersey_number",
            ):
                if norm(getattr(det, field, None)) != norm(after.get(field)):
                    errors.append(f"Current {field} differs from last QC decision: {did}")

            tag_required = REQUIRED_FINAL_TAGS.get(final_action)
            if tag_required and tag_required not in (det.tags or []):
                errors.append(f"Final QC action tag {tag_required} missing: {did}")

    reviewed = len(original_reviewed_ids)
    print("Dataset:", ds.name)
    print("Image samples:", len(ds))
    print("Samples by period:", dict(sorted(period_images.items(), key=lambda pair: str(pair[0]))))
    print("Total player/goalie detections:", sum(classes.values()))
    print("Detection classes:", dict(sorted(classes.items())))

    print("\nIDENTITY STATUS COUNTS")
    for key, value in sorted(statuses.items()):
        print(f"  {key}: {value}")

    print("\nQC COVERAGE")
    print("Originally verified observations:", EXPECTED_ORIGINALLY_VERIFIED)
    print("Originally verified with QC history:", reviewed)
    print("Remaining without QC history:", len(unreviewed))
    print(f"Coverage: {100 * reviewed / EXPECTED_ORIGINALLY_VERIFIED:.1f}%")
    print("Total history entries (including repeats):", history_count)

    print("\nFINAL QC DECISIONS (one per reviewed detection)")
    for action, count in sorted(final_actions.items()):
        print(f"  {action}: {count}")
    print("All QC actions including repeats:", dict(all_actions))

    print("\nQC LABEL TAGS")
    if qc_tags:
        for tag, count in sorted(qc_tags.items()):
            print(f"  {tag}: {count}")
    else:
        print("  (none recorded)")

    print("\nCURRENT VERIFIED OBSERVATIONS BY TEAM")
    for team, count in sorted(verified_by_team.items()):
        print(f"  {team}: {count}")
    low = sorted(
        ((verified_by_player[pid], roster[pid]) for pid in verified_by_player),
        key=lambda x: (x[0], x[1]["player_name"]),
    )[:8]
    if low:
        print("Lowest eight nonzero player counts (for evaluation, not automatic exclusion):")
        for count, row in low:
            print(f"  {row['team_side']} #{row['player_jersey']} {row['player_name']}: {count}")

    print("\nINTEGRITY")
    print("Training-approved detections:", training_approved)
    print("Verified/uncertain detections missing QC history:", len(unreviewed))
    for did, path, pid, status in unreviewed[:30]:
        print(f"  UNREVIEWED: {did} | {Path(path).name} | {status} | ID {pid}")
    if len(unreviewed) > 30:
        print(f"  ... {len(unreviewed) - 30} more")
    print("History/roster inconsistencies:", len(errors))
    for message in errors[:30]:
        print("  WARNING:", message)
    if len(errors) > 30:
        print(f"  ... {len(errors) - 30} more")

    print("\n" + "=" * 78)
    passed = (
        len(ds) == EXPECTED_IMAGES
        and period_images == Counter({1: 900, 2: 240})
        and sum(classes.values()) == EXPECTED_PLAYER_GOALIE_DETECTIONS
        and reviewed == EXPECTED_ORIGINALLY_VERIFIED
        and not unreviewed
        and sum(final_actions.values()) == reviewed
        and statuses["verified"] + statuses["uncertain"] == EXPECTED_ORIGINALLY_VERIFIED
        and not errors
        and training_approved == 0
    )
    if passed:
        print("STATUS: PASS — G07 QC REVIEW COVERAGE VERIFIED")
    else:
        print("STATUS: REVIEW REQUIRED — Inspect results before exporting G07")
    print("READ-ONLY AUDIT COMPLETE — No annotations, files, or images modified")
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
