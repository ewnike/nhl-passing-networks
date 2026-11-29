#!/usr/bin/env python3
"""Install G07 QC identity-review plugin from the proven G06 implementation.

Run from nhl-passing-networks repository root in NHL-FiftyOne-3.12:
    python -u scripts/diagnostics/install_g07_qc_identity_review.py

Writes only a new G07 plugin directory and FiftyOne registration symlink.
Does not change any FiftyOne samples, labels, images, or existing plugin files.
Refuses to overwrite differing plugin code or occupied registration paths.
"""

import ast
import csv
from collections import Counter
from pathlib import Path

GAME = "G07"
SOURCE_GAME = "G06"
QC_DATASET = "swiss_nl_g07_identity_qc_20261119T072241_309058Z"
SOURCE_DATASET = "swiss_nl_g06_identity_qc_20261119T072241_309058Z"
SOURCE_PLUGIN = "fiftyone_g06_qc_identity_review"
TARGET_PLUGIN = "fiftyone_g07_qc_identity_review"
OPERATOR = "review_g07_qc_identity"
URI = f"{TARGET_PLUGIN}/{OPERATOR}"
EXPECTED_IMAGES = 1140
EXPECTED_VERIFIED = 1269


def stop(message):
    raise SystemExit(f"STOP: {message}")


def prepare_plugin(source, target):
    for filename in ("__init__.py", "fiftyone.yml"):
        if not (source / filename).is_file():
            stop(f"Missing reference plugin file: {source / filename}")

    original_code = (source / "__init__.py").read_text(encoding="utf-8")
    original_yaml = (source / "fiftyone.yml").read_text(encoding="utf-8")

    checks = (
        f'QC_DATASET = "{SOURCE_DATASET}"',
        "class ReviewG06QCIdentity(foo.Operator):",
        'name="review_g06_qc_identity"',
        "plugin.register(ReviewG06QCIdentity)",
        'row["research_game_id"].strip() == "G06"',
        '"qc_history_json"',
        '"qc_identity_corrected"',
        '"qc_identity_review"',
        '"qc_identity_ok"',
        '"training_approved"',
        "sample.save()",
        "ds.reload()",
        "ctx.selected_labels",
        '"PatchesView"',
    )
    for literal in checks:
        if literal not in original_code:
            stop(f"Reference G06 plugin lacks expected safeguard: {literal}")

    for literal in (
        "name: fiftyone_g06_qc_identity_review",
        "  - review_g06_qc_identity",
    ):
        if literal not in original_yaml:
            stop(f"Reference G06 plugin metadata lacks: {literal}")

    # No behavioral changes: replace game-specific references only.
    new_code = original_code.replace("G06", "G07").replace("g06", "g07")
    new_yaml = original_yaml.replace("G06", "G07").replace("g06", "g07")
    ast.parse(new_code, filename=str(target / "__init__.py"))

    for literal in (
        f'QC_DATASET = "{QC_DATASET}"',
        "class ReviewG07QCIdentity(foo.Operator):",
        'name="review_g07_qc_identity"',
        'row["research_game_id"].strip() == "G07"',
        "plugin.register(ReviewG07QCIdentity)",
    ):
        if literal not in new_code:
            stop(f"Generated G07 plugin is missing {literal}")
    if "G06" in new_code or "g06" in new_code or "G06" in new_yaml or "g06" in new_yaml:
        stop("Found unconverted G06 reference in generated plugin")
    if (
        f"name: {TARGET_PLUGIN}" not in new_yaml
        or f"  - {OPERATOR}" not in new_yaml
    ):
        stop("Generated G07 plugin metadata is incomplete")
    return {"__init__.py": new_code, "fiftyone.yml": new_yaml}


def main():
    import fiftyone as fo
    import fiftyone.operators as foo

    root = Path.cwd().resolve()
    roster_file = root / "data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv"
    source = root / "plugins" / SOURCE_PLUGIN
    target = root / "plugins" / TARGET_PLUGIN

    print("\nG07 — QC CORRECTION PLUGIN SETUP")
    print("=" * 72)

    if not roster_file.is_file():
        stop("SIHF roster not found; run from NHL repository root")
    if source.is_symlink() or not source.is_dir():
        stop("Expected a regular G06 QC plugin source directory in repo")

    with roster_file.open(newline="", encoding="utf-8-sig") as stream:
        roster = [
            row for row in csv.DictReader(stream)
            if row["research_game_id"].strip() == GAME
            and row["dressed"].strip().upper() == "TRUE"
        ]
    player_ids = [row["player_id"].strip() for row in roster]
    team_sides = Counter(row["team_side"].strip().lower() for row in roster)
    if (
        len(roster) != 44
        or len(set(player_ids)) != 44
        or not all(player_ids)
        or team_sides != Counter({"home": 22, "away": 22})
    ):
        stop(f"G07 roster invalid: {len(roster)} players, teams={dict(team_sides)}")

    if not fo.dataset_exists(QC_DATASET):
        stop(
            f"G07 independent QC dataset missing: {QC_DATASET}. "
            "First restore it using: "
            "python -u scripts/diagnostics/nhl_identity_backup_qc.py qc "
            "--backup-dir /Users/ericwiniecke/Documents/nhl-research-backups/"
            "G01_G07_identity_20261119T072241_309058Z --game G07"
        )
    dataset = fo.load_dataset(QC_DATASET)
    dataset.reload()
    if (
        dataset.name != QC_DATASET
        or not dataset.persistent
        or dataset.media_type != "image"
        or len(dataset) != EXPECTED_IMAGES
    ):
        stop("Unexpected G07 QC dataset or image count")

    verified = 0
    for sample in dataset.iter_samples():
        labels = getattr(sample, "player_detections", None)
        if labels is None:
            continue
        verified += sum(
            getattr(det, "identity_status", None) == "verified"
            for det in labels.detections
        )
    if verified != EXPECTED_VERIFIED:
        stop(
            f"Expected {EXPECTED_VERIFIED} initially verified G07 identities; "
            f"found {verified}. If QC has already begun, do not rerun this "
            "installer blindly; first inspect the existing G07 plugin."
        )

    prepared = prepare_plugin(source, target)

    if target.is_symlink() or (target.exists() and not target.is_dir()):
        stop(f"Unexpected repository plugin path: {target}")
    for filename, content in prepared.items():
        path = target / filename
        if path.exists() or path.is_symlink():
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                stop(f"Existing G07 plugin file differs; refusing overwrite: {path}")

    plugins_dir = getattr(fo.config, "plugins_dir", None)
    if not plugins_dir:
        stop("FiftyOne plugin directory is not configured")
    registration = Path(plugins_dir).expanduser() / TARGET_PLUGIN
    if registration.is_symlink():
        if registration.resolve() != target.resolve():
            stop(f"Registration symlink points elsewhere: {registration}")
    elif registration.exists():
        stop(f"Registration is already occupied: {registration}")

    # All preflight checks passed. Only new plugin files and symlink are written.
    target.mkdir(parents=True, exist_ok=True)
    for filename, content in prepared.items():
        path = target / filename
        if not path.exists():
            with path.open("x", encoding="utf-8") as stream:
                stream.write(content)

    registration.parent.mkdir(parents=True, exist_ok=True)
    if not registration.is_symlink():
        registration.symlink_to(target, target_is_directory=True)

    loaded = foo.get_operator(URI)
    if loaded.uri != URI or loaded.config.name != OPERATOR:
        stop("G07 operator discovery returned the wrong operator")

    print("G07 QC dataset:", dataset.name)
    print("Images:", len(dataset))
    print("Originally verified observations:", verified)
    print("G07 dressed roster:", len(roster))
    print("G07 source period frames: 900 P1 + 240 P2 = 1,140 images")
    print("Plugin source:", target)
    print("Registration:", registration)
    print("Operator:", loaded.config.label)
    print("Operator URI:", loaded.uri)
    print("Python syntax: PASS")
    print("Original G01–G07 datasets and all QC annotations: UNCHANGED")
    print("STATUS: PASS — G07 QC CORRECTION OPERATOR AVAILABLE")
    print("NEXT: Restart FiftyOne in the G07 verified-patches view; test one CONFIRM save")


if __name__ == "__main__":
    main()
