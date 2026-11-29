#!/usr/bin/env python3
"""Read-only comparison of three candidate sets for the frozen Re-ID V2 model.

Run from the NHL repository root:
    python -u scripts/reid/evaluate_reid_v2_g06_roster_toi_v1.py

Evaluation uses G01-G05 training-gallery crops and G06 validation crops ONLY.
The G07 test CSV is checked for partition provenance by the existing V2 loader,
but G07 image files are never opened, scored, or used for model selection.

The six ZERO-TOI identities below were confirmed by the researcher in the
G06 SIHF results. This is a frozen external research input, NOT inferred from
G06 validation labels or predicted model performance. Reconcile with the
official SIHF TOI export before deploying this constraint for other games.

The team-constrained experiment uses ground-truth team IDs from G06 QC labels:
it is an ORACLE diagnostic, NOT an achievable live accuracy claim.

No files are written. No training, dataset changes, or AWS operations.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
from collections import Counter, defaultdict
from pathlib import Path

ZERO_TOI_G06 = frozenset({
    "318567",  # Galley Loic, Fribourg
    "322013",  # Johnson Ludvig, Fribourg
    "313723",  # Nicolet Kevin, Fribourg
    "316491",  # Soler Laurin, Davos
    "310806",  # Guebey Enzo, Davos
    "322485",  # Aebli Niklas, Davos
})
EXPECTED_V2_SHA256 = "e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809"
EXPECTED_ARCHIVE_SHA256 = "c4760bcd303208cfa8f254fc629c14c0208db2f8be597393110a902b48ee24d8"


def require(condition, message):
    if not condition:
        raise SystemExit("STOP: " + message)


def load_module(path: Path, name: str):
    require(path.is_file(), f"Missing existing Python source: {path}")
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, f"Cannot import: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha256_file(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_g06_roster(path: Path):
    require(path.is_file(), f"Missing official roster: {path}")
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = [r for r in csv.DictReader(stream)
                if r["research_game_id"].strip() == "G06"
                and r["dressed"].strip().upper() == "TRUE"]
    roster = {r["player_id"].strip(): r for r in rows}
    require(len(rows) == 44 and len(roster) == 44 and all(roster),
            "Expected exactly 44 unique G06 dressed SIHF player IDs")
    require(ZERO_TOI_G06.issubset(roster), "Zero-TOI ID not in G06 dressed roster")
    teams = {r["team_id"].strip() for r in rows}
    require(len(teams) == 2 and all(teams), "Expected two nonempty G06 team IDs")
    active = set(roster) - ZERO_TOI_G06
    require(len(active) == 38, "Expected 38 G06 participants with positive TOI")
    return roster, active


def evaluate_three(score_rows, probes, gallery_ids, active, roster):
    """Score the SAME frozen similarity matrix using 45, 38 and oracle-team IDs.

    Return counts AND per-probe predictions for before/after error analysis.
    """
    require(len(score_rows) == len(probes) and bool(probes), "Score/probe mismatch")
    require(len(gallery_ids) == len(set(gallery_ids)), "Duplicate gallery identities")
    all_gallery = set(gallery_ids)
    require(active.issubset(all_gallery), "Active G06 identity missing from train gallery")
    results = {}
    for title, oracle in (
        ("Unrestricted V2 gallery", False),
        ("G06 roster + positive TOI", False),
        ("G06 roster + TOI + ORACLE team", True),
    ):
        if title == "Unrestricted V2 gallery":
            base_allowed = all_gallery
        else:
            base_allowed = active
        correct1 = correct5 = excluded_true = 0
        predictions = []
        confusions = Counter()
        candidates = Counter()
        for probe, score in zip(probes, score_rows):
            require(len(score) == len(gallery_ids), "Similarity-score dimension mismatch")
            actual = probe["sihf_player_id"]
            allowed = base_allowed
            if oracle:
                # IMPORTANT: team_id comes from the annotated G06 probe, not a
                # deployed team's pixel-based classifier. This is an oracle.
                true_team = probe["team_id"]
                allowed = {
                    pid for pid in base_allowed
                    if roster[pid]["team_id"].strip() == true_team
                }
            ranks = sorted(
                (idx for idx, pid in enumerate(gallery_ids) if pid in allowed),
                key=lambda idx: (-float(score[idx]), gallery_ids[idx]),
            )
            require(bool(ranks), "Probe has no allowed gallery candidates")
            ranked_ids = [gallery_ids[idx] for idx in ranks]
            first = ranked_ids[0]
            correct1 += first == actual
            correct5 += actual in ranked_ids[:5]
            excluded_true += actual not in allowed
            candidates[len(ranked_ids)] += 1
            predictions.append(first)
            if first != actual:
                confusions[(actual, first)] += 1
        results[title] = {
            "n": len(probes), "correct1": correct1, "correct5": correct5,
            "excluded_true": excluded_true, "predictions": predictions,
            "confusions": confusions, "candidate_counts": candidates,
        }
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--v2-script", type=Path, default=Path("scripts/reid/reid_pk_batchhard_v2.py"))
    parser.add_argument("--v1-script", type=Path, default=Path("scripts/reid/reid_triplet_baseline_v1.py"))
    parser.add_argument("--split-dir", type=Path, default=Path("local_artifacts/reid/triplet_baseline_v1"))
    parser.add_argument("--archive", type=Path, default=Path.home() / "Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1")
    parser.add_argument("--checkpoint", type=Path, default=Path("local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt"))
    parser.add_argument("--roster", type=Path, default=Path("data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv"))
    args = parser.parse_args()

    require(args.checkpoint.is_file(), f"Missing V2 checkpoint: {args.checkpoint}")
    require(sha256_file(args.checkpoint) == EXPECTED_V2_SHA256,
            "V2 model SHA-256 changed; compare against the archived checkpoint")
    v2 = load_module(args.v2_script, "nhl_g06_v2_constraints_eval")
    inputs = argparse.Namespace(baseline=args.v1_script.resolve(),
                                splits=args.split_dir.resolve(),
                                archive=args.archive.expanduser().resolve())
    splits, meta, base = v2.load_inputs(inputs)
    require(meta["archive_manifest_sha256"] == EXPECTED_ARCHIVE_SHA256,
            "Source archive manifest differs from verified archive")
    require(len(splits["val"]) == 1045, "G06 validation crop count changed")
    require(set(r["game_id"] for r in splits["val"]) == {"G06"},
            "Validation must contain G06 only")
    require(set(r["game_id"] for r in splits["train"]) == {"G01", "G02", "G03", "G04", "G05"},
            "Gallery source must contain G01-G05 only")
    # V2 loader checks G07 split metadata but never opens G07 crop files.

    roster, active = read_g06_roster(args.roster)
    for probe in splits["val"]:
        pid = probe["sihf_player_id"]
        require(pid in active, f"G06 probe {pid} missing from positive-TOI roster")
        require(roster[pid]["team_id"].strip() == probe["team_id"],
                f"G06 SIHF roster team mismatch for {pid}")

    torch, nn, F, Dataset, DataLoader, models, transforms = v2.tensor_components()
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    for field in ("archive_manifest_sha256", "split_sha256"):
        require(checkpoint.get(field) == meta[field], f"Checkpoint {field} differs from frozen split")
    train_ids = sorted({r["sihf_player_id"] for r in splits["train"]})
    require(train_ids == checkpoint.get("train_player_ids"),
            "Frozen checkpoint identity ordering differs from training split")

    gallery = base.gallery_rows(splits["train"], cap=int(checkpoint["gallery_cap"]))
    probes = splits["val"]
    ids = sorted({r["sihf_player_id"] for r in gallery})
    require(len(ids) == 45 and active.issubset(set(ids)),
            "Gallery player identities do not cover the G06 active roster")
    model = v2.make_reid_model(nn, F, models,
                                num_players=len(train_ids), pretrained=False)
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    device = v2.device_for(torch)
    model = model.to(device).eval()
    transform = v2.transforms_for(transforms, train=False)

    class Embedder(nn.Module):
        def __init__(self, net):
            super().__init__()
            self.net = net

        def forward(self, images):
            return self.net(images)[0]

    print("\nG06 — V2 ROSTER AND TOI CANDIDATE TEST (READ ONLY)", flush=True)
    print("=" * 86, flush=True)
    print("Checkpoint SHA-256:", EXPECTED_V2_SHA256)
    print("Train gallery:", len(gallery), "crops |", len(ids), "player IDs")
    print("G06 validation:", len(probes), "crops | 38 participating player IDs")
    print("Roster: 44 dressed | 6 confirmed zero-TOI | 38 positive-TOI participants")
    print("TOI source: six zero-TOI IDs confirmed earlier by researcher; not inferred from labels")
    print("Team oracle: TRUE G06 annotation team; not operationally available without team recognition")
    print("G07 crops opened: NO")
    print("Computing frozen embeddings once on", device, "...", flush=True)

    with torch.inference_mode():
        gallery_embeddings = base.embeddings_for_rows(
            gallery, inputs.archive, Embedder(model), torch, DataLoader,
            Dataset, transform, device)
        probe_embeddings = base.embeddings_for_rows(
            probes, inputs.archive, Embedder(model), torch, DataLoader,
            Dataset, transform, device)
        by_pid = defaultdict(list)
        for i, row in enumerate(gallery):
            by_pid[row["sihf_player_id"]].append(i)
        centers = torch.stack([
            F.normalize(gallery_embeddings[by_pid[pid]].mean(0), p=2, dim=0)
            for pid in ids
        ])
        scores = (probe_embeddings @ centers.T).cpu().tolist()

    results = evaluate_three(scores, probes, ids, active, roster)
    baseline = results["Unrestricted V2 gallery"]
    require(baseline["correct1"] == int(checkpoint["val_top1"] * len(probes) + 0.5),
            "Unrestricted result does not match frozen 25.26% V2 result")
    for result in results.values():
        require(result["excluded_true"] == 0,
                "A constraint excluded a known true G06 identity; halt")
    require(results["G06 roster + positive TOI"]["correct1"] >= baseline["correct1"],
            "Unexpected drop from removing only known nonparticipants")
    require(results["G06 roster + TOI + ORACLE team"]["correct1"] >=
            results["G06 roster + positive TOI"]["correct1"],
            "Unexpected drop from adding the oracle team constraint")

    print("\nEXPERIMENT".ljust(38), "CANDIDATES".rjust(12),
          "TOP-1".rjust(9), "TOP-5".rjust(9), "RIGHT/N".rjust(12))
    print("-" * 86)
    for title, result in results.items():
        sizes = sorted(result["candidate_counts"])
        pool = str(sizes[0]) if len(sizes) == 1 else f"{sizes[0]}–{sizes[-1]}"
        print(f"{title:<38} {pool:>12} {result['correct1']/result['n']:>8.2%} "
              f"{result['correct5']/result['n']:>8.2%} "
              f"{result['correct1']:>5}/{result['n']}")
    print("\nERROR CHANGES RELATIVE TO UNRESTRICTED")
    original_predictions = baseline["predictions"]
    for title, result in list(results.items())[1:]:
        newly_correct = sum(
            old != row["sihf_player_id"] and new == row["sihf_player_id"]
            for old, new, row in zip(original_predictions, result["predictions"], probes)
        )
        still_wrong = result["n"] - result["correct1"]
        new_wrong = sum(
            old == row["sihf_player_id"] and new != row["sihf_player_id"]
            for old, new, row in zip(original_predictions, result["predictions"], probes)
        )
        print(f"  {title}: {newly_correct} previously wrong now correct; "
              f"{still_wrong} still wrong; {new_wrong} previously correct now wrong")

    print("\nBASELINE PREDICTIONS OF NONPARTICIPANTS")
    nonparticipants = Counter(pid for pid in original_predictions if pid not in active)
    for pid, count in nonparticipants.most_common():
        print(f"  {roster.get(pid, {}).get('player_name', '(not dressed)')} "
              f"(SIHF {pid}): {count}")
    if not nonparticipants:
        print("  None")

    print("\nBASELINE CONFUSION PAIRS REMOVED BY CANDIDATE FILTERING")
    for title, result in list(results.items())[1:]:
        removed = [
            (pair, count)
            for pair, count in baseline["confusions"].items()
            if result["confusions"][pair] == 0
        ]
        removed.sort(key=lambda entry: (-entry[1], entry[0]))
        print(f"  {title}: {len(removed)} distinct baseline wrong-prediction pairs no longer observed")
        for (true_id, pred_id), count in removed[:7]:
            print(f"    {roster.get(true_id, {}).get('player_name', true_id)} -> "
                  f"{roster.get(pred_id, {}).get('player_name', pred_id)}: "
                  f"{count} previous occurrences")
    print("  Note: A vanished wrong-prediction pair may have become a different wrong prediction.\n"
          "        Use 'previously wrong now correct' above to measure actual fixes.")

    print("\nTOP REMAINING ERRORS AFTER POSITIVE-TOI FILTER")
    g06_names = {pid: r["player_name"] for pid, r in roster.items()}
    for (true_id, pred_id), count in results["G06 roster + positive TOI"]["confusions"].most_common(10):
        print(f"  {g06_names.get(true_id, true_id)} -> "
              f"{g06_names.get(pred_id, pred_id)}: {count}")

    print("\nTOP REMAINING ERRORS WITH ORACLE TEAM")
    for (true_id, pred_id), count in results["G06 roster + TOI + ORACLE team"]["confusions"].most_common(10):
        print(f"  {g06_names.get(true_id, true_id)} -> "
              f"{g06_names.get(pred_id, pred_id)}: {count}")

    print("\nSTATUS: PASS — G06 CONSTRAINT EVALUATION COMPLETE (READ ONLY)")
    print("G07 image files, model, split CSVs, FiftyOne, S3, and source archive unchanged.")
    print("No player positions, game-clock events, or replay classifications produced.")


if __name__ == "__main__":
    main()
