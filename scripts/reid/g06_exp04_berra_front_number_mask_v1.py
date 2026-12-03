#!/usr/bin/env python3
"""Frozen G06 Berra front-number masking study — paired diagnostic, no retraining.

The researcher identified approximate visible front-number rectangles in the
source-crop pixel coordinates for G06 frames 068 and 075. This intentionally
uses exact deterministic edits on the ORIGINAL verification JPEG bytes, NOT
AI-generated or inpainted images. A same-size non-number shoulder control is
necessary because masking introduces out-of-distribution appearance.

Commands from the repo root, NHL-FiftyOne-3.12 environment:
  python scripts/reid/g06_exp04_berra_front_number_mask_v1.py preflight
  python scripts/reid/g06_exp04_berra_front_number_mask_v1.py preview
  python -u scripts/reid/g06_exp04_berra_front_number_mask_v1.py run

Review preview output BEFORE run. Preview and run create distinct exclusive,
versioned folders; original crops, V2 model, G01-G05 gallery, and G06
identity labels are unchanged. G07 images are never opened.

This tests only two human-selected correctly recognized Berra crops. It is
an occlusion sensitivity test and does not establish learned digit recognition,
operational tracking accuracy, or a general causal effect of jersey numbers.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.reid import reid_pk_batchhard_v2 as v2

ARCHIVE = Path.home() / "Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1"
SPLITS = ROOT / "local_artifacts/reid/triplet_baseline_v1"
CHECKPOINT = ROOT / "local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt"
BASELINE = ROOT / "scripts/reid/reid_triplet_baseline_v1.py"
EXISTING_GOALIE_RESULTS = (
    ROOT / "local_artifacts/reid/G06_Exp04_two_goalie_frozen_pool_v1/goalie_identity_predictions.csv"
)
PREVIEW_DIR = ROOT / "local_artifacts/reid/G06_Exp04_Berra_NumberMask_v1_preview"
SCORES_DIR = ROOT / "local_artifacts/reid/G06_Exp04_Berra_NumberMask_v1_scores"

EXPECTED_MODEL_SHA = "e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809"
EXPECTED_ARCHIVE_SHA = "c4760bcd303208cfa8f254fc629c14c0208db2f8be597393110a902b48ee24d8"
BERRA = "101791"
AESCHLIMANN = "150983"
FILL = (45, 54, 81)

# Rectangles are (left, top, right, bottom), right/bottom exclusive,
# in ORIGINAL crop JPEG coordinates. Chosen from user-drawn marks:
# number = visible front number; control = similarly sized jersey/shoulder
# region away from the digit. These are human-reviewable proposals.
CASES = {
    "068": {
        "crop": "verified_crops/G06/101791/6afbeb4ad3c912fa45c7340f.jpg",
        "source": "frame_000068.jpg", "size": (123, 111),
        "source_sha256": "187a850ee1a9224228ade4674121ece50365888a178ce78842011033c8177902",
        "number_rect": (85, 23, 107, 42), "control_rect": (56, 14, 78, 33),
        "baseline_berra": 0.706023633, "baseline_aeschlimann": 0.540818155,
    },
    "075": {
        "crop": "verified_crops/G06/101791/6afbeb4ad3c912fa45c73461.jpg",
        "source": "frame_000075.jpg", "size": (109, 117),
        "source_sha256": "65ec7eac9c0b8489405a2c3898b4750d418a143bf66a5262efc9300341228c4c",
        "number_rect": (63, 25, 85, 44), "control_rect": (41, 9, 63, 28),
        "baseline_berra": 0.625746667, "baseline_aeschlimann": 0.430644095,
    },
}
CONDITIONS = ("original", "number_masked", "control_masked")


def require(ok, reason):
    if not ok:
        raise SystemExit("STOP: " + str(reason))


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv(path):
    require(path.is_file(), "Required previous experiment file missing: " + str(path))
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def inputs():
    require(Path.cwd().resolve() == ROOT, "Run from repo root")
    require(CHECKPOINT.is_file() and sha256(CHECKPOINT) == EXPECTED_MODEL_SHA,
            "Frozen V2 checkpoint SHA-256 mismatch")
    splitargs = argparse.Namespace(baseline=BASELINE, splits=SPLITS, archive=ARCHIVE)
    splits, metadata, base = v2.load_inputs(splitargs)
    require(metadata["archive_manifest_sha256"] == EXPECTED_ARCHIVE_SHA,
            "Frozen verified crop archive changed")
    require({r["game_id"] for r in splits["train"]} ==
            {"G01", "G02", "G03", "G04", "G05"}, "Training games changed")
    require({r["game_id"] for r in splits["val"]} == {"G06"}, "Validation game changed")
    require({r["game_id"] for r in splits["test"]} == {"G07"},
            "Reserved G07 split declaration changed")
    saved = {r["source_crop"]: r for r in read_csv(EXISTING_GOALIE_RESULTS)}
    selected = {}
    from PIL import Image
    for frame, case in CASES.items():
        matches = [r for r in splits["val"] if r["crop_file"] == case["crop"]]
        require(len(matches) == 1, f"Expected one exact validated G06 crop: {frame}")
        row = matches[0]
        require(row["sihf_player_id"] == BERRA and
                row["team_id"] == "103138" and
                row["detection_class"] == "goalie" and
                Path(row["source_image"]).name == case["source"],
                "Original Berra validation observation is inconsistent: " + frame)
        source = (ARCHIVE / case["crop"]).resolve()
        require(source.is_relative_to(ARCHIVE.resolve()) and source.is_file(),
                "Source crop missing or outside archive: " + frame)
        digest = sha256(source)
        require(digest == row["sha256"] and digest == case["source_sha256"],
                "Selected original JPEG changed or differs from user-reviewed original: " + frame)
        with Image.open(source) as f:
            require(f.size == case["size"], "Original crop dimensions differ: " + frame)
        for name in ("number_rect", "control_rect"):
            x1, y1, x2, y2 = case[name]
            require(0 <= x1 < x2 <= case["size"][0] and
                    0 <= y1 < y2 <= case["size"][1],
                    "Invalid rectangle " + frame + " " + name)
        a, b = case["number_rect"], case["control_rect"]
        require((a[2]-a[0], a[3]-a[1]) == (b[2]-b[0], b[3]-b[1]),
                "Number/control mask areas must match: " + frame)
        require(a[2] <= b[0] or b[2] <= a[0] or
                a[3] <= b[1] or b[3] <= a[1],
                "Number/control rectangles overlap: " + frame)
        require(case["crop"] in saved, "Missing previous frozen goalie prediction: " + frame)
        p = saved[case["crop"]]
        require(p["true_sihf_id_for_scoring_only"] == BERRA and
                p["two_goalie_top1"] == BERRA and
                p["two_goalie_correct"] == "TRUE" and
                p["probe_detection_id"] == row["detection_id"],
                "Frozen goalie source prediction/identity disagrees: " + frame)
        for field, expected in (("score_berra",case["baseline_berra"]),
                                ("score_aeschlimann",case["baseline_aeschlimann"])):
            require(abs(float(p[field])-expected) < 1e-7,
                    "Previous frozen baseline score changed: " + frame + field)
        selected[frame] = {"row": row, "source": source}
    return splits, metadata, base, selected


def get_variants(source, case):
    from PIL import Image, ImageChops, ImageDraw
    with Image.open(source) as i:
        orig = i.convert("RGB")
    outputs = {"original": orig}
    for name, rect_key in (
        ("number_masked", "number_rect"), ("control_masked", "control_rect")
    ):
        masked = orig.copy()
        x1, y1, x2, y2 = case[rect_key]
        ImageDraw.Draw(masked).rectangle((x1, y1, x2 - 1, y2 - 1), fill=FILL)
        region = ImageChops.difference(orig, masked).getbbox()
        require(region and x1 <= region[0] <= region[2] <= x2 and
                y1 <= region[1] <= region[3] <= y2,
                "Pixel differences outside intended rectangle")
        outputs[name] = masked
    return outputs


def preview(splits, metadata, base, selected):
    require(not PREVIEW_DIR.exists(), "Preview exists; will not overwrite: " + str(PREVIEW_DIR))
    from PIL import Image, ImageDraw, ImageFont

    cellw, cellh = 500, 540
    board = Image.new("RGB", (cellw*3, 120 + cellh*2), (248, 248, 251))
    d = ImageDraw.Draw(board)
    title = ImageFont.load_default()
    d.text((15, 17), "G06 BERRA | ORIGINAL vs PIXEL-EXACT NUMBER MASK vs SAME-AREA CONTROL",
           fill=(20, 25, 33), font=title)
    d.text((15, 44), "Rectangular patches are deliberately visible. No AI synthesis or inpainting.",
           fill=(56, 56, 65), font=title)
    d.text((15, 65), "Inspect these proposed regions BEFORE frozen Re-ID scoring.", 
           fill=(56, 56, 65), font=title)

    variants = {}
    for rr, (frame, case) in enumerate(CASES.items()):
        views = get_variants(selected[frame]["source"], case)
        variants[frame] = views
        for cc, condition in enumerate(CONDITIONS):
            im = views[condition]
            bigger = im.resize((im.width*4, im.height*4), Image.Resampling.NEAREST)
            x = cc*cellw + (cellw-bigger.width)//2
            y = 120 + rr*cellh + 54
            board.paste(bigger, (x,y))
            d.text((cc*cellw+20, 120+rr*cellh+16), 
                   f"Frame {frame} / {condition}", fill=(20,20,20), font=title)
            if condition != "original":
                roi = case["number_rect" if condition == "number_masked" else "control_rect"]
                d.text((cc*cellw+20, 120+rr*cellh+35), 
                       f"Original-pixel ROI: {roi}", fill=(60,60,70), font=title)

    PREVIEW_DIR.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for frame, views in variants.items():
        hashes[frame] = {}
        for condition in ("number_masked", "control_masked"):
            p = PREVIEW_DIR / f"frame_{frame}_{condition}.png"
            views[condition].save(p)
            hashes[frame][condition] = sha256(p)
    png = PREVIEW_DIR / "contact_sheet.png"
    board.save(png)
    manifest = {
        "experiment": "G06_Exp04_Berra_NumberMask_v1_preview",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "checkpoint_sha256": EXPECTED_MODEL_SHA,
        "input_crop_sha256": {frame: case["source_sha256"] for frame,case in CASES.items()},
        "number_rectangles": {f:list(c["number_rect"]) for f,c in CASES.items()},
        "control_rectangles": {f:list(c["control_rect"]) for f,c in CASES.items()},
        "fill_rgb": list(FILL), "masked_variant_png_sha256": hashes,
        "contact_sheet_sha256": sha256(png),
        "no_model_inference": True, "g07_images_accessed": False,
        "notes": "Human-selected two-probe diagnostic; exact source JPEG pixels unchanged outside selected ROI.",
    }
    with (PREVIEW_DIR/"manifest.json").open("x",encoding="utf-8") as f:
        json.dump(manifest,f,indent=2)
        f.write("\n")
    print("PASS: Deterministic G06 mask preview saved; no model inference.")
    print("Preview:", png)
    print("G07 untouched. Open with: open " + str(png))


def score(splits, metadata, base, selected):
    require(PREVIEW_DIR.is_dir() and (PREVIEW_DIR/"manifest.json").is_file(),
            "Preview required BEFORE scoring; inspect and approve number/control masks")
    require(not SCORES_DIR.exists(),
            "Scoring output exists; never overwrite: " + str(SCORES_DIR))
    preview_manifest = json.loads((PREVIEW_DIR/"manifest.json").read_text(encoding="utf-8"))
    require(preview_manifest["experiment"] == "G06_Exp04_Berra_NumberMask_v1_preview" and
            preview_manifest["checkpoint_sha256"] == EXPECTED_MODEL_SHA and
            preview_manifest["fill_rgb"] == list(FILL),
            "Preview configuration changed")
    for frame,case in CASES.items():
        require(preview_manifest["number_rectangles"][frame] == list(case["number_rect"]) and
                preview_manifest["control_rectangles"][frame] == list(case["control_rect"]),
                "Preview ROI changed since creation: " + frame)
        for condition in ("number_masked", "control_masked"):
            p = PREVIEW_DIR / f"frame_{frame}_{condition}.png"
            require(p.is_file() and sha256(p) ==
                    preview_manifest["masked_variant_png_sha256"][frame][condition],
                    "Preview mask file changed: " + str(p))
    import torch
    torch, nn, F, Dataset, DataLoader, models, transforms = v2.tensor_components()
    checkpoint = torch.load(CHECKPOINT,map_location="cpu",weights_only=True)
    require(checkpoint["archive_manifest_sha256"] == metadata["archive_manifest_sha256"] and
            checkpoint["split_sha256"] == metadata["split_sha256"],
            "Frozen checkpoint metadata mismatch")
    all_ids=sorted({r["sihf_player_id"] for r in splits["train"]})
    require(len(all_ids) == 45 and all_ids == checkpoint["train_player_ids"] and
            checkpoint["gallery_cap"] == 24,
            "Frozen model/gallery indexing changed")
    full_gallery = base.gallery_rows(splits["train"],cap=24)
    gallery = [r for r in full_gallery if r["sihf_player_id"] in (BERRA, AESCHLIMANN)]
    counts=Counter(r["sihf_player_id"] for r in gallery)
    require(counts[BERRA] == counts[AESCHLIMANN] == 24 and len(gallery)==48,
            "Expected exactly 24 frozen reference crops per goalie")
    model = v2.make_reid_model(nn,F,models,len(all_ids),pretrained=False)
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    device=v2.device_for(torch)
    model=model.to(device).eval()
    transform=v2.transforms_for(transforms, train=False)

    class EmbeddingOnly(nn.Module):
        def __init__(self,core):
            super().__init__()
            self.core=core
        def forward(self,x):
            return self.core(x)[0]

    print("Computing 48 frozen goalie gallery embeddings + 6 original/masked probes on",device,flush=True)
    from PIL import Image
    with torch.inference_mode():
        ref=base.embeddings_for_rows(
            gallery, ARCHIVE, EmbeddingOnly(model), torch, DataLoader, Dataset, transform, device
        )
        ref=F.normalize(ref.float().to(device),p=2,dim=1)
        centers={}
        for pid in (BERRA,AESCHLIMANN):
            idx=[i for i,r in enumerate(gallery) if r["sihf_player_id"]==pid]
            centers[pid]=F.normalize(ref[idx].mean(0),p=2,dim=0)
        probes=[]
        keys=[]
        for frame,case in CASES.items():
            orig = get_variants(selected[frame]["source"],case)["original"]
            for condition in CONDITIONS:
                if condition == "original":
                    img=orig
                else:
                    p=PREVIEW_DIR/f"frame_{frame}_{condition}.png"
                    with Image.open(p) as opened:
                        img=opened.convert("RGB")
                probes.append(transform(img))
                keys.append((frame,condition))
        x=F.normalize(model(torch.stack(probes).to(device))[0].float(),p=2,dim=1)
        result=(x @ torch.stack([centers[BERRA],centers[AESCHLIMANN]]).T).cpu().tolist()
    rows=[]
    by_frame={}
    for (frame,cond),pair in zip(keys,result):
        berra_score,aesch_score=map(float,pair)
        if cond == "original":
            case=CASES[frame]
            require(abs(berra_score-case["baseline_berra"]) < 5e-4 and
                    abs(aesch_score-case["baseline_aeschlimann"]) < 5e-4,
                    "Original cosine does not reproduce archived frozen two-goalie score: " + frame)
        margin=berra_score-aesch_score
        rows.append({
            "frame":frame,"condition":cond,
            "berra_score":f"{berra_score:.9f}",
            "aeschlimann_score":f"{aesch_score:.9f}",
            "berra_minus_aeschlimann":f"{margin:.9f}",
            "predicted_goalie":BERRA if margin>=0 else AESCHLIMANN,
            "correct_against_human_review":str(margin>=0).upper(),
            "input_file":CASES[frame]["crop"] if cond=="original"
                else f"frame_{frame}_{cond}.png",
        })
        by_frame.setdefault(frame,{})[cond]=margin
        print(f"  frame {frame} {cond}: Berra {berra_score:.4f}, "
              f"Aeschlimann {aesch_score:.4f}, margin {margin:+.4f}",flush=True)
    require(len(rows)==6,"Unexpected paired score count")

    # All checks, including reconstruction of original cosine scores, precede writing.
    SCORES_DIR.mkdir(parents=True,exist_ok=False)
    with (SCORES_DIR/"paired_frozen_cosine_scores.csv").open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader();w.writerows(rows)
    summary = {
        "experiment":"G06_Exp04_Berra_NumberMask_v1_scores",
        "created_utc":datetime.now(timezone.utc).isoformat(),
        "n_original_observations":2, "n_conditions":3, "n_scored_crops":6,
        "checkpoint_sha256":EXPECTED_MODEL_SHA,
        "archive_manifest_sha256":EXPECTED_ARCHIVE_SHA,
        "train_split_sha256":sha256(SPLITS/"train.csv"),
        "val_split_sha256":sha256(SPLITS/"val.csv"),
        "preview_manifest_sha256":sha256(PREVIEW_DIR/"manifest.json"),
        "scoring_method":"unchanged normalized centroid of 24 reference images per goalie",
        "gallery_ids":[BERRA,AESCHLIMANN],
        "original_baseline_reproduced":True,
        "deltas_by_frame":{
            frame: {
                "number_mask_minus_original":round(data["number_masked"]-data["original"],9),
                "control_mask_minus_original":round(data["control_masked"]-data["original"],9)
            } for frame,data in by_frame.items()
        },
        "g07_images_accessed":False, "model_training":False,
        "limitations":[
            "Only two researcher-selected correctly recognized Berra crops",
            "ROI pixel rectangles require human review; not an automatic digit segmenter",
            "Solid-color artificial occlusion may affect representations independently of removed digit content",
            "Matched-area shoulder control is not a perfect perceptual control",
            "Cannot prove the frozen model recognizes jersey numerals as semantic symbols",
            "No independent held-out test or goalie performance generalization",
            "No G07 images opened; original files, weights and scores unchanged",
        ]
    }
    with (SCORES_DIR/"summary.json").open("x",encoding="utf-8") as f:
        json.dump(summary,f,indent=2)
        f.write("\n")
    print("PASS: Six frozen paired scores saved. G07 untouched. No retraining.")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("preflight","preview","run"))
    action=p.parse_args().action
    splits,metadata,base,selected=inputs()
    print("G06 BERRA FROZEN NUMBER-MASK — VERIFIED SOURCE CHECK")
    print("Selected G06 crops: 2; both SHA-256 match original reviewed JPEGs")
    print("Number/control masks: 22 x 19 original pixels each; equal area per frame")
    print("Training gallery and frozen model unchanged; no G07 image access")
    if action=="preflight":
        require(not PREVIEW_DIR.exists(), "Preview already exists; review instead of rerunning")
        print("PREVIEW AVAILABLE:",PREVIEW_DIR)
    elif action=="preview":
        preview(splits,metadata,base,selected)
    else:
        score(splits,metadata,base,selected)


if __name__=="__main__":
    main()
