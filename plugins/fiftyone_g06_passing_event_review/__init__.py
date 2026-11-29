"""G06 P1 passing-event annotation for FiftyOne 1.8.x."""

import csv
import uuid
from datetime import datetime, timezone
from pathlib import Path

import fiftyone as fo
import fiftyone.operators as foo
import fiftyone.operators.types as types


DATASET = "swiss_nl_g06_passing_event_review_v1"

ROSTER = (
    Path(__file__).resolve().parents[2]
    / "data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv"
)

REVIEWER = "E_Wnike"
VIDEO_DURATION = 2178.0
FPS = 30


def roster_rows():
    with ROSTER.open(
        newline="", encoding="utf-8-sig"
    ) as stream:
        rows = list(csv.DictReader(stream))

    rows = [
        row for row in rows
        if row["research_game_id"] == "G06"
        and row["dressed"].strip().upper() == "TRUE"
    ]

    ids = [row["player_id"] for row in rows]

    if len(rows) != 44 or len(set(ids)) != 44:
        raise ValueError("G06 roster validation failed")

    return sorted(
        rows,
        key=lambda row: (
            row["team_side"],
            int(row["player_jersey"]),
        ),
    )


class RecordG06PassingEvent(foo.Operator):

    @property
    def config(self):
        return foo.OperatorConfig(
            name="record_g06_passing_event",
            label="G06: Record Passing Event",
            dynamic=True,
        )

    def resolve_input(self, ctx):
        inputs = types.Object()

        inputs.view(
            "instructions",
            types.Notice(
                label=(
                    "Pause G06 P1 video at a passing event. "
                    "Enter the video timestamp in seconds. "
                    "Official game-clock alignment is pending."
                )
            ),
        )

        inputs.float(
            "video_time_seconds",
            label="Video timestamp (seconds)",
            min=0,
            max=VIDEO_DURATION,
            required=True,
        )

        teams = types.Dropdown()
        teams.add_choice(
            "home", label="Home — HC Davos"
        )
        teams.add_choice(
            "away", label="Away — Fribourg-Gottéron"
        )

        inputs.enum(
            "team_side",
            ["home", "away"],
            label="Passing team",
            view=teams,
            required=True,
        )

        rows = roster_rows()

        players = types.Dropdown()
        players.add_choice(
            "", label="Unknown / not identified"
        )

        for row in rows:
            players.add_choice(
                row["player_id"],
                label=(
                    f"{row['team_side']} "
                    f"#{row['player_jersey']} "
                    f"{row['player_name']}"
                ),
            )

        values = [""] + [
            row["player_id"] for row in rows
        ]

        for field, label in [
            ("passer_id", "Passer"),
            ("intended_receiver_id", "Intended receiver"),
            ("actual_receiver_id", "Actual receiver"),
        ]:
            inputs.enum(
                field,
                values,
                label=label,
                view=players,
                default="",
                required=False,
            )

        event_choices = types.RadioGroup()

        for value, label in [
            ("pass_attempt", "Pass attempt"),
            ("dump_in", "Dump-in"),
            ("clearance", "Clearance"),
            ("other", "Other puck movement"),
        ]:
            event_choices.add_choice(
                value, label=label
            )

        inputs.enum(
            "event_type",
            [
                "pass_attempt",
                "dump_in",
                "clearance",
                "other",
            ],
            label="Event type",
            view=event_choices,
            required=True,
        )

        outcome_choices = types.Dropdown()

        for value in [
            "completed",
            "incomplete",
            "intercepted",
            "unknown",
        ]:
            outcome_choices.add_choice(
                value, label=value.capitalize()
            )

        inputs.enum(
            "outcome",
            [
                "completed",
                "incomplete",
                "intercepted",
                "unknown",
            ],
            label="Outcome",
            view=outcome_choices,
            required=True,
        )

        verification = types.RadioGroup()

        for value in [
            "video_verified",
            "uncertain",
        ]:
            verification.add_choice(
                value, label=value.replace("_", " ").title()
            )

        inputs.enum(
            "verification_status",
            ["video_verified", "uncertain"],
            label="Verification status",
            view=verification,
            required=True,
        )

        inputs.str(
            "notes",
            label="Evidence / reviewer notes",
            required=False,
        )

        return types.Property(
            inputs,
            view=types.View(
                label="G06 P1 — Record Passing Event"
            ),
        )

    def execute(self, ctx):
        if ctx.dataset_name != DATASET:
            raise ValueError(
                "Open the G06 passing-event dataset"
            )

        dataset = fo.load_dataset(DATASET)
        dataset.reload()

        if len(dataset) != 1:
            raise ValueError(
                "Expected exactly one G06 P1 video sample"
            )

        sample = dataset.first()

        if sample.game_id != "G06" or sample.period != "P1":
            raise ValueError(
                "Unexpected game or period"
            )

        params = ctx.params

        timestamp = float(
            params["video_time_seconds"]
        )

        if not 0 <= timestamp < VIDEO_DURATION:
            raise ValueError(
                "Timestamp outside G06 P1 video"
            )

        team_side = params.get("team_side")

        if team_side not in ("home", "away"):
            raise ValueError("Invalid passing team")

        roster = {
            row["player_id"]: row
            for row in roster_rows()
        }

        player_fields = [
            "passer_id",
            "intended_receiver_id",
            "actual_receiver_id",
        ]

        players = {}

        for field in player_fields:
            player_id = str(
                params.get(field) or ""
            )

            if player_id and player_id not in roster:
                raise ValueError(
                    f"Unknown SIHF player ID: {player_id}"
                )

            if player_id:
                if roster[player_id]["team_side"] != team_side:
                    raise ValueError(
                        f"{field} belongs to another team"
                    )

            players[field] = player_id or None

        event_type = params.get("event_type")
        outcome = params.get("outcome")
        status = params.get("verification_status")

        if event_type not in (
            "pass_attempt",
            "dump_in",
            "clearance",
            "other",
        ):
            raise ValueError("Invalid event type")

        if outcome not in (
            "completed",
            "incomplete",
            "intercepted",
            "unknown",
        ):
            raise ValueError("Invalid outcome")

        if status not in (
            "video_verified",
            "uncertain",
        ):
            raise ValueError("Invalid verification status")

        if (
            outcome == "completed"
            and players["actual_receiver_id"] is None
        ):
            raise ValueError(
                "Completed passes require an actual receiver"
            )

        if (
            players["passer_id"] is not None
            and players["passer_id"]
            == players["actual_receiver_id"]
        ):
            raise ValueError(
                "Passer and actual receiver cannot match"
            )

        event_id = str(uuid.uuid4())

        event = {
            "event_id": event_id,
            "game_id": "G06",
            "period": "P1",
            "video_time_seconds": timestamp,
            "video_frame_index": int(
                timestamp * FPS
            ),
            "game_clock_seconds": None,
            "team_side": team_side,
            "passer_id": players["passer_id"],
            "intended_receiver_id": (
                players["intended_receiver_id"]
            ),
            "actual_receiver_id": (
                players["actual_receiver_id"]
            ),
            "event_type": event_type,
            "outcome": outcome,
            "verification_status": status,
            "reviewer_id": REVIEWER,
            "review_notes": str(
                params.get("notes") or ""
            ).strip(),
            "created_utc": datetime.now(
                timezone.utc
            ).isoformat(),
        }

        existing = list(
            sample.get_field("passing_events") or []
        )

        if any(
            item.get("event_id") == event_id
            for item in existing
        ):
            raise RuntimeError(
                "Duplicate event identifier"
            )

        sample["passing_events"] = existing + [event]
        sample.save()

        dataset.reload()
        saved = dataset[sample.id]

        saved_events = list(
            saved.get_field("passing_events") or []
        )

        matches = [
            item for item in saved_events
            if item.get("event_id") == event_id
        ]

        if len(matches) != 1:
            raise RuntimeError(
                "Saved event failed read-back verification"
            )

        if len(saved_events) != len(existing) + 1:
            raise RuntimeError(
                "Unexpected passing-event count"
            )

        return {
            "saved": True,
            "event_id": event_id,
            "total_events": len(saved_events),
            "video_time_seconds": timestamp,
        }

    def resolve_output(self, ctx):
        outputs = types.Object()
        outputs.obj(
            "result",
            label="Saved passing event",
            view=types.JSONView(),
        )
        return types.Property(outputs)


def register(plugin):
    plugin.register(RecordG06PassingEvent)
