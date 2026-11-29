#!/usr/bin/env python3
"""Install the G02 FiftyOne identity-correction QC plugin by cloning the proven G01 plugin.

Run at the root of nhl-passing-networks in NHL-FiftyOne-3.12:
    python -u scripts/diagnostics/install_g02_qc_identity_review.py

Writes only plugins/fiftyone_g02_qc_identity_review/{__init__.py,fiftyone.yml}
and a FiftyOne plugin-registration symlink. It never writes to datasets,
images, annotation backups, or the G01 plugin. Existing differing files
are never overwritten. Re-running after successful installation is safe.
"""

import ast
import csv
from collections import Counter
from pathlib import Path


GAME = "G02"
QC_DATASET = "swiss_nl_g02_identity_qc_20261119T072241_309058Z"
SOURCE_PLUGIN = "fiftyone_g01_qc_identity_review"
TARGET_PLUGIN = "fiftyone_g02_qc_identity_review"
OPERATOR = "review_g02_qc_identity"
URI = f"{TARGET_PLUGIN}/{OPERATOR}"


def stop(message):
    raise SystemExit(f"STOP: {message}")


def prepare_plugin(source: Path, target: Path):
    """Return validated G02 code/metadata; this function makes no changes."""
    required_files = ("__init__.py", "fiftyone.yml")
    for filename in required_files:
        if not (source / filename).is_file():
            stop(f"Missing G01 plugin source: {source / filename}")

    original_code = (source / "__init__.py").read_text(encoding="utf-8")
    original_yaml = (source / "fiftyone.yml").read_text(encoding="utf-8")

    # Refuse to replicate a different or incomplete operator.
    checks = (
        ('QC_DATASET = "swiss_nl_g01_identity_qc_20261119T072241_309058Z"', 1),
        ('class ReviewG01QCIdentity(foo.Operator):', 1),
        ('name="review_g01_qc_identity"', 1),
        ('plugin.register(ReviewG01QCIdentity)', 1),
        ('"qc_history_json"', 1),
        ('"qc_identity_corrected"', 1),
        ('"qc_identity_review"', 1),
        ('"qc_identity_ok"', 1),
        ('"training_approved"', 1),
        ('sample.save()', 1),
        ('ds.reload()', 1),
        ('ctx.selected_labels', 1),
    )
    for literal, minimum_count in checks:
        if original_code.count(literal) < minimum_count:
            stop(f"G01 plugin lacks expected safeguard: {literal}")

    for literal in (
        "name: fiftyone_g01_qc_identity_review",
        "  - review_g01_qc_identity",
    ):
        if literal not in original_yaml:
            stop(f"G01 plugin metadata lacks: {literal!r}")

    # Only game-specific names and operator names change. Review behavior stays identical.
    new_code = original_code.replace("G01", "G02").replace("g01", "g02")
    new_yaml = original_yaml.replace("G01", "G02").replace("g01", "g02")
    ast.parse(new_code, filename=str(target / "__init__.py"))

    if "G01" in new_code or "g01" in new_code or "G01" in new_yaml or "g01" in new_yaml:
        stop("Found an unconverted G01 reference")
    for literal in (
        f'QC_DATASET = "{QC_DATASET}"',
        "class ReviewG02QCIdentity(foo.Operator):",
        'name="review_g02_qc_identity"',
        'row["research_game_id"].strip() == "G02"',
        'plugin.register(ReviewG02QCIdentity)',
    ):
        if literal not in new_code:
            stop(f"Generated G02 code is missing {literal!r}")
    if f"name: {TARGET_PLUGIN}" not in new_yaml or f"  - {OPERATOR}" not in new_yaml:
        stop("Generated G02 plugin metadata is incomplete")

    return {"__init__.py": new_code, "fiftyone.yml": new_yaml}


def main():
    # Import here so the pure source transformation can be checked without FiftyOne.
    import fiftyone as fo
    import fiftyone.operators as foo

    root = Path.cwd().resolve()
    roster_file = root / "data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv"
    source = root / "plugins" / SOURCE_PLUGIN
    target = root / "plugins" / TARGET_PLUGIN

    print("\nG02 — QC CORRECTION PLUGIN SETUP")
    print("=" * 72)

    if not roster_file.is_file():
        stop("Run from the NHL repository root (SIHF roster missing)")
    if source.is_symlink() or not source.is_dir():
        stop("Expected a regular G01 QC plugin directory in the repository")

    with roster_file.open(newline="", encoding="utf-8-sig") as stream:
        roster = [
            row for row in csv.DictReader(stream)
            if row["research_game_id"].strip() == GAME
            and row["dressed"].strip().upper() == "TRUE"
        ]
    ids = [row["player_id"].strip() for row in roster]
    sides = Counter(row["team_side"].strip().lower() for row in roster)
    if len(roster) != 44 or len(set(ids)) != 44 or not all(ids) or sides != Counter({"home": 22, "away": 22}):
        stop(f"G02 roster validation failed: {len(roster)} players, teams={dict(sides)}")

    if not fo.dataset_exists(QC_DATASET):
        stop(f"Independent G02 QC dataset missing: {QC_DATASET}")
    dataset = fo.load_dataset(QC_DATASET)
    dataset.reload()
    if dataset.name != QC_DATASET or not dataset.persistent or dataset.media_type != "image" or len(dataset) != 840:
        stop("G02 QC dataset does not match expected independent 840-image copy")

    verified = sum(
        getattr(det, "identity_status", None) == "verified"
        for sample in dataset.iter_samples()
        for det in (getattr(sample, "player_detections", None).detections
                    if getattr(sample, "player_detections", None) is not None else [])
    )
    if verified != 1179:
        stop(f"Expected 1,179 original verified G02 identities, found {verified}; inspect before installation")

    files = prepare_plugin(source, target)

    if target.is_symlink():
        stop(f"Repository plugin path is a symlink: {target}")
    if target.exists() and not target.is_dir():
        stop(f"Plugin target path is not a directory: {target}")

    # Preflight all paths *before* writing anything; never replace edited code.
    for filename, expected in files.items():
        path = target / filename
        if path.exists() or path.is_symlink():
            if not path.is_file() or path.read_text(encoding="utf-8") != expected:
                stop(f"Existing G02 plugin file differs; no overwrite: {path}")

    plugins_dir = getattr(fo.config, "plugins_dir", None)
    if not plugins_dir:
        stop("FiftyOne plugin directory is not configured")
    registration = Path(plugins_dir).expanduser() / TARGET_PLUGIN
    if registration.is_symlink():
        if registration.resolve() != target.resolve():
            stop(f"Registration symlink points elsewhere: {registration}")
    elif registration.exists():
        stop(f"Plugin registration path already occupied: {registration}")

    target.mkdir(parents=True, exist_ok=True)
    for filename, content in files.items():
        path = target / filename
        if not path.exists():
            with path.open("x", encoding="utf-8") as stream:
                stream.write(content)

    registration.parent.mkdir(parents=True, exist_ok=True)
    if not registration.is_symlink():
        registration.symlink_to(target, target_is_directory=True)

    loaded = foo.get_operator(URI)
    if loaded.uri != URI or loaded.config.name != OPERATOR:
        stop("Operator discovery returned unexpected identity")

    print("QC dataset:", dataset.name)
    print("Images:", len(dataset))
    print("Original verified observations:", verified)
    print("G02 dressed roster:", len(roster))
    print("Plugin source:", target)
    print("Registration:", registration)
    print("Operator:", loaded.config.label)
    print("URI:", loaded.uri)
    print("Python syntax: PASS")
    print("Original G01/G02 datasets and QC annotations: UNCHANGED")
    print("STATUS: PASS — G02 QC CORRECTION OPERATOR AVAILABLE")
    print("NEXT: Restart FiftyOne and test one CONFIRM save in the G02 QC copy.")


if __name__ == "__main__":
    main()
