"""Local G01 image-detection identity review for FiftyOne 1.8.x."""
import csv
from datetime import datetime, timezone
from pathlib import Path

import fiftyone as fo
import fiftyone.operators as foo
import fiftyone.operators.types as types

DATASET = "swiss_nl_g01_player_image_review_pilot_v1"
ROSTER = Path(__file__).resolve().parents[2] / "data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv"
REVIEWER = "E_Wnike"


def roster_rows():
    with ROSTER.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    rows = [r for r in rows if r["research_game_id"] == "G01" and r["dressed"].strip().upper() == "TRUE"]
    ids = [r["player_id"] for r in rows]
    if len(rows) != 44 or len(set(ids)) != 44:
        raise ValueError(f"Expected 44 unique G01 dressed players, got {len(rows)}")
    return sorted(rows, key=lambda r: (r["team_side"], int(r["player_jersey"])))


def get_selection(ctx, dataset):
    if ctx.dataset_name != DATASET:
        raise ValueError("Open the G01 image-review dataset")
    labels = ctx.selected_labels or []
    if len(labels) != 1:
        raise ValueError("Select exactly one player/goalie bounding box")
    selection = labels[0]
    if selection.get("field") != "player_detections":
        raise ValueError("Select a box from player_detections")
    sample_id, label_id = selection.get("sample_id"), selection.get("label_id")
    if not sample_id or not label_id:
        raise ValueError("Missing selected sample or detection ID")
    sample = dataset[sample_id]
    matches = [d for d in sample.player_detections.detections if str(d.id) == str(label_id)]
    if len(matches) != 1:
        raise ValueError("Selected detection not found")
    return sample, matches[0]


class ReviewG01Player(foo.Operator):
    @property
    def config(self):
        return foo.OperatorConfig(name="review_g01_player", label="G01: Identify Player (Save)", dynamic=True)

    def resolve_input(self, ctx):
        inputs = types.Object()
        try:
            _, detection = get_selection(ctx, ctx.dataset)
            status = detection.get_field("identity_status")
            description = f"Selected {detection.label} | identity status: {status} | SIHF ID: {detection.get_field('verified_player_id')}"
        except (ValueError, KeyError, IndexError) as exc:
            description = f"Selection needed: {exc}"
        inputs.view("selection_info", types.Notice(label=description))
        choices = types.Dropdown()
        choices.add_choice("", label="— Select player —")
        rows = roster_rows()
        for row in rows:
            choices.add_choice(row["player_id"], label=f"{row['team_side']} #{row['player_jersey']} {row['player_name']} (SIHF {row['player_id']})")
        inputs.enum("player_id", [""] + [r["player_id"] for r in rows], label="G01 dressed player", view=choices, default="", required=False)
        statuses = types.RadioGroup()
        for value in ("verified", "uncertain", "rejected"):
            statuses.add_choice(value, label=value.capitalize())
        inputs.enum("decision", ["verified", "uncertain", "rejected"], label="Identity decision", view=statuses, required=True)
        inputs.str("notes", label="Evidence / notes", required=False)
        return types.Property(inputs, view=types.View(label="G01 Player Identity — Save"))

    def execute(self, ctx):
        dataset = fo.load_dataset(DATASET)
        dataset.reload()
        sample, detection = get_selection(ctx, dataset)
        if detection.get_field("identity_status") != "unverified":
            raise ValueError("This detection has already been reviewed; no overwrite")
        if getattr(detection, "review_status", None) not in (None, "pending"):
            raise ValueError("Existing review decision found; no overwrite")
        decision = ctx.params.get("decision")
        player_id = str(ctx.params.get("player_id") or "")
        notes = str(ctx.params.get("notes") or "").strip()
        roster = {r["player_id"]: r for r in roster_rows()}
        if decision not in ("verified", "uncertain", "rejected"):
            raise ValueError("Select a valid decision")
        if decision == "verified" and player_id not in roster:
            raise ValueError("Verified requires a G01 roster player")
        if decision == "rejected" and not notes:
            raise ValueError("Rejected requires notes")
        if decision != "verified" and player_id:
            raise ValueError("Only verified reviews may assign a player ID")
        row = roster.get(player_id) if decision == "verified" else None
        detection["identity_status"] = decision
        detection["review_status"] = decision
        detection["reviewer_id"] = REVIEWER
        detection["review_notes"] = notes
        detection["review_submitted_at"] = datetime.now(timezone.utc)
        detection["verified_player_id"] = row["player_id"] if row else None
        detection["verified_player_name"] = row["player_name"] if row else None
        detection["verified_team"] = row["team_id"] if row else None
        detection["verified_jersey_number"] = int(row["player_jersey"]) if row else None
        detection["training_approved"] = False
        sample.save()
        dataset.reload()
        saved = dataset[sample.id]
        matches = [d for d in saved.player_detections.detections if str(d.id) == str(detection.id)]
        if len(matches) != 1 or matches[0].get_field("identity_status") != decision or matches[0].get_field("verified_player_id") != (row["player_id"] if row else None):
            raise RuntimeError("Saved review failed read-back verification")
        return {"saved": True, "sample_id": str(sample.id), "detection_id": str(detection.id), "decision": decision, "sihf_player_id": row["player_id"] if row else None, "training_approved": False}

    def resolve_output(self, ctx):
        outputs = types.Object()
        outputs.obj("result", label="Saved review", view=types.JSONView())
        return types.Property(outputs)


def register(plugin):
    plugin.register(ReviewG01Player)
