
"""G03 QC identity review operator for an isolated FiftyOne 1.8.x dataset.

Only edits the independent QC copy; original collection dataset is never loaded
for writing. Every decision appends a JSON audit record to the detection.
"""

import csv
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import fiftyone as fo
import fiftyone.operators as foo
import fiftyone.operators.types as types

QC_DATASET = "swiss_nl_g03_identity_qc_20261119T072241_309058Z"
ROSTER_FILE = (
    Path(__file__).resolve().parents[2]
    / "data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv"
)
REVIEWER = "E_Wnike"


def roster_rows():
    with ROSTER_FILE.open(newline="", encoding="utf-8-sig") as stream:
        rows = [
            row for row in csv.DictReader(stream)
            if row["research_game_id"].strip() == "G03"
            and row["dressed"].strip().upper() == "TRUE"
        ]

    ids = [row["player_id"].strip() for row in rows]
    if len(rows) != 44 or len(set(ids)) != 44 or not all(ids):
        raise ValueError("G03 roster must contain 44 unique dressed SIHF IDs")

    return sorted(rows, key=lambda row: (
        row["team_side"], int(row["player_jersey"])
    ))


def resolve_selected_detection(ctx):
    """Map a selected QC crop to its detection in the parent image sample."""
    if ctx.dataset_name != QC_DATASET:
        raise ValueError("Open the G03 independent QC dataset, not the source G03 dataset")

    if type(ctx.view).__name__ != "PatchesView":
        raise ValueError("Open the verified player-crop PatchesView first")

    labels = ctx.selected_labels or []
    if len(labels) != 1:
        raise ValueError("Select exactly one player crop/label")

    selection = labels[0]
    if selection.get("field") != "player_detections":
        raise ValueError("Selection must be from player_detections")

    patch_id = str(selection.get("sample_id") or "")
    detection_id = str(selection.get("label_id") or "")
    if not patch_id or not detection_id or patch_id != detection_id:
        raise ValueError("Expected matching patch and detection IDs; aborting")

    # PatchesView provides the parent sample ID; never mistake the patch ID
    # for the original image sample ID.
    patch = ctx.view[patch_id]
    if str(patch.id) != patch_id:
        raise ValueError("QC patch ID does not match selection")

    patch_label = patch.get_field("player_detections")
    if patch_label is None or str(patch_label.id) != detection_id:
        raise ValueError("QC patch label does not match selection")

    parent_id = str(patch.sample_id)
    ds = fo.load_dataset(QC_DATASET)
    ds.reload()
    parent = ds[parent_id]
    box_group = parent.get_field("player_detections")
    if box_group is None:
        raise ValueError("Parent image does not contain player detections")

    matches = [
        det for det in box_group.detections
        if str(det.id) == detection_id
    ]
    if len(matches) != 1:
        raise ValueError("Selected detection not unique in parent image")

    return ds, parent, matches[0]


def identity_snapshot(det):
    result = {}
    for name in (
        "identity_status", "review_status", "verified_player_id",
        "verified_player_name", "verified_team", "verified_jersey_number",
        "reviewer_id", "review_notes", "review_submitted_at",
        "training_approved",
    ):
        value = getattr(det, name, None)
        if isinstance(value, datetime):
            value = value.isoformat()
        result[name] = value
    return result


def history_from_detection(det):
    raw = getattr(det, "qc_history_json", None) or "[]"
    history = json.loads(raw)
    if not isinstance(history, list):
        raise ValueError("Existing QC history is not a list; refusing overwrite")
    return history


class ReviewG03QCIdentity(foo.Operator):
    @property
    def config(self):
        return foo.OperatorConfig(
            name="review_g03_qc_identity",
            label="G03 QC: Review or Correct Identity",
            dynamic=True,
        )

    def resolve_input(self, ctx):
        inputs = types.Object()
        try:
            _, _, det = resolve_selected_detection(ctx)
            current = identity_snapshot(det)
            info = (
                f"Selected detection {det.id} | "
                f"status: {current['identity_status']} | "
                f"player: {current['verified_player_name']} "
                f"(SIHF {current['verified_player_id']}) | "
                f"previous QC decisions: {len(history_from_detection(det))}"
            )
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            info = f"Select one verified crop first: {exc}"

        inputs.view("selection_info", types.Notice(label=info))
        choices = types.RadioGroup()
        for value, label in (
            ("confirm", "Confirm current identity"),
            ("correct", "Correct to another roster player"),
            ("uncertain", "Mark identity uncertain"),
        ):
            choices.add_choice(value, label=label)
        inputs.enum(
            "decision", ["confirm", "correct", "uncertain"],
            label="QC decision", view=choices, required=True,
        )

        players = types.Dropdown()
        players.add_choice("", label="— Select only for correction —")
        rows = roster_rows()
        for row in rows:
            players.add_choice(
                row["player_id"],
                label=(
                    f"{row['team_side']} #{row['player_jersey']} "
                    f"{row['player_name']} (SIHF {row['player_id']})"
                ),
            )
        inputs.enum(
            "correct_player_id", [""] + [row["player_id"] for row in rows],
            label="Correct SIHF player (only for Correct)",
            view=players, default="", required=False,
        )
        inputs.str(
            "reason", label="QC evidence / reason (required for correction or uncertain)",
            required=False,
        )
        return types.Property(inputs, view=types.View(
            label="G03 QC — Review or Correct Identity (QC copy only)"
        ))

    def execute(self, ctx):
        ds, sample, det = resolve_selected_detection(ctx)
        if getattr(det, "identity_status", None) != "verified":
            raise ValueError("Only currently verified player identities can be reviewed in v1")
        before = identity_snapshot(det)
        history = history_from_detection(det)
        old_id = str(before.get("verified_player_id") or "")
        if not old_id:
            raise ValueError("Verified detection has no current SIHF ID")

        decision = ctx.params.get("decision")
        target_id = str(ctx.params.get("correct_player_id") or "").strip()
        reason = str(ctx.params.get("reason") or "").strip()
        roster = {row["player_id"]: row for row in roster_rows()}

        if decision not in ("confirm", "correct", "uncertain"):
            raise ValueError("Choose a valid QC decision")
        if decision == "correct":
            if target_id not in roster or target_id == old_id:
                raise ValueError("Choose a DIFFERENT, valid G03 SIHF player")
            if not reason:
                raise ValueError("Corrections require an evidence/reason note")
        elif target_id:
            raise ValueError("Only Correct may assign a new SIHF player")
        if decision == "uncertain" and not reason:
            raise ValueError("Mark Uncertain requires an evidence/reason note")

        original_box = list(det.bounding_box)
        original_class = det.label
        n_before = len(sample.player_detections.detections)

        if decision == "correct":
            row = roster[target_id]
            det["verified_player_id"] = row["player_id"]
            det["verified_player_name"] = row["player_name"]
            det["verified_team"] = row["team_id"]
            det["verified_jersey_number"] = int(row["player_jersey"])
            det["identity_status"] = "verified"
            det["review_status"] = "verified"
        elif decision == "uncertain":
            det["verified_player_id"] = None
            det["verified_player_name"] = None
            det["verified_team"] = None
            det["verified_jersey_number"] = None
            det["identity_status"] = "uncertain"
            det["review_status"] = "uncertain"

        # Never set training_approved=True automatically.
        det["training_approved"] = False
        after = identity_snapshot(det)
        action_id = str(uuid.uuid4())
        event = {
            "qc_action_id": action_id,
            "utc": datetime.now(timezone.utc).isoformat(),
            "reviewer_id": REVIEWER,
            "action": decision,
            "reason": reason,
            "dataset": QC_DATASET,
            "parent_sample_id": str(sample.id),
            "detection_id": str(det.id),
            "before": before,
            "after": after,
        }
        det["qc_history_json"] = json.dumps(
            history + [event], ensure_ascii=False, sort_keys=True
        )
        det["qc_last_action"] = decision
        det["qc_reviewer_id"] = REVIEWER
        det["qc_reviewed_at"] = datetime.now(timezone.utc)

        # Tag the selected label, not the parent sample.
        qc_tag = {
            "confirm": "qc_identity_ok",
            "correct": "qc_identity_corrected",
            "uncertain": "qc_identity_review",
        }[decision]
        det.tags = [
            tag for tag in (det.tags or [])
            if tag not in (
                "qc_identity_ok", "qc_identity_corrected", "qc_identity_review"
            )
        ] + [qc_tag]
        sample.save()

        ds.reload()
        saved = ds[str(sample.id)]
        matches = [
            label for label in saved.player_detections.detections
            if str(label.id) == str(det.id)
        ]
        if len(matches) != 1 or len(saved.player_detections.detections) != n_before:
            raise RuntimeError("Saved QC detection or label count failed read-back")
        stored = matches[0]
        updated_history = history_from_detection(stored)
        if (
            len(updated_history) != len(history) + 1
            or updated_history[-1]["qc_action_id"] != action_id
            or identity_snapshot(stored) != after
            or stored.label != original_class
            or list(stored.bounding_box) != original_box
            or qc_tag not in (stored.tags or [])
        ):
            raise RuntimeError("Saved QC correction failed read-back validation")

        return {"result": {
            "saved": True,
            "qc_only": True,
            "action": decision,
            "action_id": action_id,
            "detection_id": str(det.id),
            "old_player_id": old_id,
            "new_player_id": after["verified_player_id"],
            "history_records": len(updated_history),
            "original_collection_dataset_untouched": True,
        }}

    def resolve_output(self, ctx):
        outputs = types.Object()
        outputs.obj("result", label="QC Decision Saved", view=types.JSONView())
        return types.Property(outputs)


def register(plugin):
    plugin.register(ReviewG03QCIdentity)
