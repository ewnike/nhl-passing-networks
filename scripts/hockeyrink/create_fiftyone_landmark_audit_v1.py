#!/usr/bin/env python3
"""Create a reproducible FiftyOne pilot for hockey rink landmark QA.

Read-only with respect to HockeyRink images, YOLO annotations, residual CSVs,
and the landmark dictionary. Creates a NEW persistent FiftyOne dataset only
when --create is explicitly provided. Does not alter source landmark IDs.

Run from the nhl-passing-networks repository root:
  python scripts/hockeyrink/create_fiftyone_landmark_audit_v1.py --check
  python scripts/hockeyrink/create_fiftyone_landmark_audit_v1.py --create
"""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

DATASET_NAME = "nhl_hockeyrink_landmark_audit_v1"
DEFAULT_MANIFEST = Path("docs/hockeyrink/experiments/results/fiftyone_landmark_audit_v1.json")


def load_annotations(path):
    lines = [s.split() for s in path.read_text().splitlines() if s.strip()]
    if len(lines) != 1 or len(lines[0]) != 173:
        raise ValueError(f"Expected exactly one 173-field YOLO annotation: {path}")
    point_data = lines[0][5:]
    result = {}
    for kp in range(56):
        i = kp * 3
        x, y = map(float, point_data[i:i+2])
        visibility = int(float(point_data[i+2]))
        if visibility not in (0, 1, 2):
            raise ValueError(f"Unexpected visibility {visibility} at KP-{kp:02d}: {path}")
        if visibility != 0 and not (0 <= x <= 1 and 0 <= y <= 1):
            raise ValueError(f"Out-of-range source point at KP-{kp:02d}: {path}")
        result[kp] = {"x": x, "y": y, "visibility": visibility}
    return result


def load_residuals(path):
    with path.open(newline="") as f:
        return {int(row["landmark_id"]): row for row in csv.DictReader(f)}


def load_image_dimensions(path):
    import cv2
    im = cv2.imread(str(path))
    if im is None:
        raise FileNotFoundError(f"Image could not be read: {path}")
    return im.shape[1], im.shape[0]


def audit_inputs(root, manifest):
    issues_by_frame = defaultdict(list)
    for issue in manifest["issues"]:
        issues_by_frame[issue["frame_id"]].append(issue)
    known_frames = {f["frame_id"] for f in manifest["frames"]}
    if len(known_frames) != len(manifest["frames"]):
        raise ValueError("Duplicate frame IDs in manifest")
    for issue in manifest["issues"]:
        if issue["frame_id"] not in known_frames or issue["kp_id"] not in range(56):
            raise ValueError(f"Invalid manifest issue: {issue}")

    prepared = []
    for frame in manifest["frames"]:
        image = (root / frame["image"]).resolve()
        annotation = (root / frame["annotation"]).resolve()
        residual_csv = (root / frame["residual_csv"]).resolve()
        for path in (image, annotation, residual_csv):
            if not path.is_file():
                raise FileNotFoundError(path)

        width, height = load_image_dimensions(image)
        source = load_annotations(annotation)
        residuals = load_residuals(residual_csv)
        present = [kp for kp, p in source.items() if p["visibility"] != 0]
        if set(present) != set(residuals):
            raise ValueError(f"Source vs CSV KP IDs differ: {frame['frame_id']}")
        for kp, row in residuals.items():
            px = float(row["annotated_x"])
            py = float(row["annotated_y"])
            d = ((source[kp]["x"] * width - px)**2 +
                 (source[kp]["y"] * height - py)**2)**0.5
            if d >= 0.05:
                raise ValueError(f"Source-vs-residual pixel mismatch at {frame['frame_id']} KP-{kp:02d}: {d}")

        issue_list = issues_by_frame[frame["frame_id"]]
        prepared.append((frame, image, (width, height), source, residuals, issue_list))
        print(f"PASS {frame['frame_id']}: {width}x{height}, "
              f"{len(present)} annotated KPs, {len(issue_list)} review entries, "
              f"projection={frame['projection_basis']}")
    return prepared


def build_dataset(prepared, manifest, dataset_name):
    import fiftyone as fo

    if dataset_name in fo.list_datasets():
        raise RuntimeError(
            f"FiftyOne dataset '{dataset_name}' already exists. No changes made. "
            f"Open it using `fiftyone app launch {dataset_name}`."
        )

    dataset = fo.Dataset(dataset_name)
    dataset.persistent = True
    dataset.info["audit_manifest_version"] = manifest["schema_version"]
    dataset.info["source_policy"] = "Source annotations and historical residuals preserved unchanged"
    dataset.info["coordinate_convention"] = manifest["dictionary_geometry"]
    dataset.save()

    for frame, image, (width, height), source, residuals, issues in prepared:
        by_kp = {issue["kp_id"]: issue for issue in issues}
        src_labels, proj_labels, review_labels, proposed_labels = [], [], [], []
        skipped_proj = 0

        for kp, p in source.items():
            if p["visibility"] == 0:
                continue
            row = residuals[kp]
            issue = by_kp.get(kp)
            common = {
                "label": f"KP-{kp:02d}",
                "points": [(p["x"], p["y"])],
                "source_visibility": p["visibility"],
                "residual_px": float(row["reprojection_error_px"]),
                "historical_ransac_inlier": str(row["ransac_inlier"]).lower() == "true",
            }
            label = fo.Keypoint(**common)
            if issue:
                label.tags.append("manual_review")
                label["review_status"] = issue["review_status"]
                label["review_note"] = issue["note"]
            src_labels.append(label)

            ux = float(row["projected_x"]) / width
            vy = float(row["projected_y"]) / height
            if 0 <= ux <= 1 and 0 <= vy <= 1:
                proj_labels.append(fo.Keypoint(
                    label=f"KP-{kp:02d}", points=[(ux, vy)],
                    residual_px=float(row["reprojection_error_px"]),
                    projection_basis=frame["projection_basis"],
                ))
            else:
                skipped_proj += 1  # Still accessible in source label's residual_px

        for issue in issues:
            kp = issue["kp_id"]
            p = source[kp]
            if p["visibility"] == 0:
                continue  # Log still preserved on sample as text
            review_labels.append(fo.Keypoint(
                label=f"KP-{kp:02d}: {issue['issue_type']}",
                points=[(p["x"], p["y"])],
                review_status=issue["review_status"],
                review_note=issue["note"],
                tags=["manual_review"],
            ))
            target = issue.get("proposed_kp_id")
            if target is not None:
                proposed_labels.append(fo.Keypoint(
                    label=f"PROPOSED KP-{target:02d}",
                    points=[(p["x"], p["y"])],
                    original_annotation_slot=kp,
                    review_status="hypothesis_not_applied_to_source",
                    tags=["hypothesis"],
                ))

        sample = fo.Sample(filepath=str(image))
        sample["frame_id"] = frame["frame_id"]
        sample["annotation_filepath"] = frame["annotation"]
        sample["residuals_filepath"] = frame["residual_csv"]
        sample["projection_basis"] = frame["projection_basis"]
        sample["review_summary"] = frame["review_summary"]
        sample["review_notes"] = "\n".join(
            f"KP-{x['kp_id']:02d} [{x['review_status']}]: {x['note']}" for x in issues
        )
        sample["review_entry_count"] = len(issues)
        sample["out_of_frame_saved_projections"] = skipped_proj
        sample["source_annotations"] = fo.Keypoints(keypoints=src_labels)
        sample["historical_projections"] = fo.Keypoints(keypoints=proj_labels)
        sample["review_flags"] = fo.Keypoints(keypoints=review_labels)
        sample["proposed_relabels"] = fo.Keypoints(keypoints=proposed_labels)
        sample.tags.extend(["hockeyrink", "landmark_audit", frame["projection_basis"]])
        if any(x["review_status"].startswith("human_flagged") for x in issues):
            sample.tags.append("needs_review")
        dataset.add_sample(sample)
    print(f"Created persistent FiftyOne dataset: {dataset_name} ({len(dataset)} frames)")
    print("Fields: source_annotations, historical_projections, review_flags, proposed_relabels")
    print("In FiftyOne, toggle label fields independently in the sidebar.")
    return dataset


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--manifest", type=Path, default=None)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Validate all inputs, no FiftyOne DB changes")
    mode.add_argument("--create", action="store_true", help="Create one new persistent FiftyOne dataset")
    parser.add_argument("--dataset-name", default=DATASET_NAME)
    parser.add_argument("--no-app", action="store_true", help="Do not launch browser after dataset creation")
    args = parser.parse_args()

    root = args.repo.resolve()
    manifest_path = args.manifest or root / DEFAULT_MANIFEST
    manifest = json.loads(manifest_path.read_text())
    prepared = audit_inputs(root, manifest)
    print("Manual review issue types:", dict(Counter(x["issue_type"] for x in manifest["issues"])))
    if args.check:
        print("CHECK ONLY: No source files or FiftyOne datasets were changed.")
        return

    dataset = build_dataset(prepared, manifest, args.dataset_name)
    if not args.no_app:
        import fiftyone as fo
        session = fo.launch_app(dataset)
        print("FiftyOne App launched; close the App or Ctrl-C to stop the session.")
        session.wait()


if __name__ == "__main__":
    main()
