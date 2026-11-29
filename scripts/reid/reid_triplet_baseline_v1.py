#!/usr/bin/env python3
"""NHL G01-G07: auditable game-held-out Re-ID triplet baseline.

USAGE (run from NHL repository root):
    python scripts/reid/reid_triplet_baseline_v1.py split
    python scripts/reid/reid_triplet_baseline_v1.py train --epochs 2 --steps-per-epoch 40
    python scripts/reid/reid_triplet_baseline_v1.py test

Source: frozen, checksum-verified November 26 S3 *staging* archive.
This script NEVER edits FiftyOne datasets, original QC annotations, or videos.
No player tracking or game-clock event inference is performed here.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT_DEFAULT = Path.home() / "Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1"
WORK_DEFAULT = Path("local_artifacts/reid/triplet_baseline_v1")
TRAIN_GAMES = {"G01", "G02", "G03", "G04", "G05"}
VAL_GAMES = {"G06"}
TEST_GAMES = {"G07"}
# Exclusion concerns APPEARANCE TRAINING SUITABILITY, not the correctness
# of the saved SIHF identity. Originals remain available in the S3 archive.
EXCLUDE_TAGS = {
    "qc_overlap", "qc_on_bench", "qc_player_on_bench", "qc_exclude_bench",
    "qc_exclude_severe_blur", "qc_review_bbox", "qc_video_occl",
    "qc_timeclock", "qc_identity_review", "qc_keep_challenging",
}
FIELDS = ["game_id", "period", "sample_id", "detection_id", "detection_class",
          "sihf_player_id", "player_name", "team_id", "jersey_number", "qc_tags",
          "source_image", "crop_file", "image_width", "image_height",
          "bbox_normalized", "bbox_pixels", "clipped_at_image_edge", "sha256"]


def die(message):
    raise SystemExit("STOP: " + message)


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_archive(archive):
    marker = archive / "STAGING_VERIFIED.json"
    manifest = archive / "archive_manifest.json"
    csv_path = archive / "verified_crops_manifest.csv"
    for path in (marker, manifest, csv_path):
        if not path.is_file():
            die(f"Missing archive file: {path}")
    status = json.loads(marker.read_text(encoding="utf-8"))
    manifest_hash = sha256_file(manifest)
    if status.get("status") != "PASS" or status.get("archive_manifest_sha256") != manifest_hash:
        die("Local S3 archive verification marker does not match archive manifest")
    doc = json.loads(manifest.read_text(encoding="utf-8"))
    entries = {r['path']: r for r in doc['files']}
    item = entries.get('verified_crops_manifest.csv')
    if item is None or item['sha256'] != sha256_file(csv_path):
        die("Verified crops manifest checksum differs from archive manifest")
    if doc.get("verified_crops") != 8510:
        die("Archive did not declare expected 8,510 crops")
    return csv_path, manifest_hash


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_csv_exclusive(path, rows, fieldnames):
    with path.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def save_json_exclusive(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write("\n")


def split_data(args):
    archive = args.archive.resolve()
    manifest_path, archive_sha = verify_archive(archive)
    rows = read_csv(manifest_path)
    if len(rows) != 8510 or set(rows[0]) != set(FIELDS):
        die("Unexpected archive crop manifest rows or fields")
    if args.workdir.exists():
        die(f"Split output directory already exists. No overwrite: {args.workdir}")
    retained = {"train": [], "val": [], "test": []}
    omitted = Counter()
    all_detection_ids = set()
    games_seen = Counter()
    for row in rows:
        did = row['detection_id'].strip()
        if not did or did in all_detection_ids:
            die("Missing/duplicate detection ID in archive")
        all_detection_ids.add(did)
        game = row['game_id'].strip()
        games_seen[game] += 1
        if game in TRAIN_GAMES:
            portion = "train"
        elif game in VAL_GAMES:
            portion = "val"
        elif game in TEST_GAMES:
            portion = "test"
        else:
            die(f"Unknown game: {game}")
        tags = {s.strip() for s in row['qc_tags'].split(';') if s.strip()}
        flagged = sorted(tags & EXCLUDE_TAGS)
        if flagged:
            omitted['tag:' + flagged[0]] += 1
            continue
        if row['clipped_at_image_edge'].strip().lower() == "true":
            omitted['clipped_at_edge'] += 1
            continue
        pid = row['sihf_player_id'].strip()
        if not pid:
            die(f"Missing SIHF ID for {did}")
        rel = Path(row['crop_file'])
        if rel.is_absolute() or '..' in rel.parts:
            die(f"Unsafe crop path: {rel}")
        image = (archive / rel).resolve()
        if not image.is_relative_to(archive) or not image.is_file():
            die(f"Missing or outside-archive crop: {rel}")
        if args.verify_crop_hashes and sha256_file(image) != row['sha256']:
            die(f"Crop SHA-256 mismatch: {rel}")
        retained[portion].append(row)
    if set(games_seen) != TRAIN_GAMES | VAL_GAMES | TEST_GAMES:
        die("Not all seven games are represented in source manifest")
    for part in ("train", "val", "test"):
        if not retained[part]:
            die(f"No eligible crops remain in {part}")
        retained[part].sort(key=lambda r: (r['game_id'], r['sihf_player_id'], r['detection_id']))
    if not any(v >= 2 for v in Counter(r['sihf_player_id'] for r in retained['train']).values()):
        die("Training split needs at least one identity with two images")
    # At least two identities are needed to construct negatives.
    if len({r['sihf_player_id'] for r in retained['train']}) < 2:
        die("Training split needs at least two identities")
    args.workdir.mkdir(parents=True, exist_ok=False)
    split_sha = {}
    for part, records in retained.items():
        dest = args.workdir / f"{part}.csv"
        save_csv_exclusive(dest, records, FIELDS)
        split_sha[part] = sha256_file(dest)
    train_ids = {r['sihf_player_id'] for r in retained['train']}
    covered = {part: sum(r['sihf_player_id'] in train_ids for r in records)
               for part, records in retained.items() if part != 'train'}
    summary = {
        "archive": str(archive), "archive_manifest_sha256": archive_sha,
        "training_games": sorted(TRAIN_GAMES), "validation_games": sorted(VAL_GAMES),
        "test_games": sorted(TEST_GAMES), "excluded_qc_tags": sorted(EXCLUDE_TAGS),
        "exclusions": dict(sorted(omitted.items())),
        "input_crops": len(rows),
        "split_counts": {p: len(rs) for p, rs in retained.items()},
        "split_distinct_players": {p: len({r['sihf_player_id'] for r in rs}) for p, rs in retained.items()},
        "heldout_crops_with_training_gallery_identity": covered,
        "split_sha256": split_sha,
        "notes": ["Fixed game-held-out partition avoids adjacent-frame leakage across splits.",
                  "Test game G07 must not be used to tune model hyperparameters.",
                  "This partitions appearance crops only; it does NOT mark live/replay game intervals.",
                  "Gallery coverage for held-out players must be checked before scoring."],
        "created_utc": datetime.now(timezone.utc).isoformat(),
    }
    save_json_exclusive(args.workdir / "split_summary.json", summary)
    print("\nG01–G07 — Re-ID PILOT SPLIT COMPLETE (NO TRAINING)")
    print("Input verified crops:", len(rows))
    print("Excluded from clean pilot:", sum(omitted.values()))
    for part in ['train', 'val', 'test']:
        print(f"{part:5}: {len(retained[part]):5} crops | {summary['split_distinct_players'][part]} player IDs")
    print("Held-out crops with train gallery player ID:", covered)
    print("Split metadata:", args.workdir / "split_summary.json")
    print("STATUS: PASS — SPLIT FILES WRITTEN; NO FIFTYONE DATA MODIFIED")


def require_splits(args):
    info_path = args.workdir / "split_summary.json"
    if not info_path.is_file():
        die(f"Missing split summary: {info_path}; run 'split' first")
    doc = json.loads(info_path.read_text(encoding="utf-8"))
    if str(args.archive.resolve()) != doc['archive']:
        die("Archive path differs from the frozen split summary")
    _, archive_sha = verify_archive(args.archive)
    if archive_sha != doc['archive_manifest_sha256']:
        die("Archive manifest differs from the frozen split summary")
    rows = {}
    for part in ("train", "val", "test"):
        path = args.workdir / f"{part}.csv"
        if sha256_file(path) != doc['split_sha256'][part]:
            die(f"Split CSV has changed since freeze: {path}")
        rows[part] = read_csv(path)
        if len(rows[part]) != doc['split_counts'][part]:
            die(f"Split count changed: {part}")
    return rows, doc


def torch_components():
    try:
        import torch
        from torch import nn
        from torch.nn import functional as F
        from torch.utils.data import Dataset, DataLoader
        from torchvision import models, transforms
    except ImportError as exc:
        die(f"PyTorch/torchvision not available: {exc}")
    return torch, nn, F, Dataset, DataLoader, models, transforms


def make_transform(transforms):
    return transforms.Compose([
        transforms.Resize((256, 128)),
        transforms.ToTensor(),
        transforms.Normalize(mean=(.485, .456, .406), std=(.229, .224, .225)),
    ])


def make_model(torch, nn, F, models, pretrained):
    if pretrained:
        weights = models.ResNet18_Weights.DEFAULT
        backbone = models.resnet18(weights=weights)
    else:
        backbone = models.resnet18(weights=None)
    n_features = backbone.fc.in_features
    backbone.fc = nn.Linear(n_features, 128)
    class EmbeddingModel(nn.Module):
        def __init__(self):
            super().__init__()
            self.backbone = backbone
        def forward(self, images):
            return F.normalize(self.backbone(images), p=2, dim=1)
    return EmbeddingModel()


def image_to_tensor(archive, row, transform):
    from PIL import Image
    img = archive / row['crop_file']
    with Image.open(img) as opened:
        return transform(opened.convert('RGB'))


def gallery_rows(train_rows, cap=8):
    """Choose a small, deterministic training-gallery prototype across games."""
    grouped = defaultdict(list)
    for row in train_rows:
        grouped[row['sihf_player_id']].append(row)
    chosen = []
    for pid, items in sorted(grouped.items()):
        if len(items) < 2:
            continue  # not eligible for training a positive pair
        by_game = defaultdict(list)
        for row in items:
            by_game[row['game_id']].append(row)
        for game in by_game:
            by_game[game].sort(key=lambda r: r['detection_id'])
        this_id = []
        for index in range(max(map(len, by_game.values()))):
            for game in sorted(by_game):
                if index < len(by_game[game]):
                    this_id.append(by_game[game][index])
                if len(this_id) >= cap:
                    break
            if len(this_id) >= cap:
                break
        chosen.extend(this_id)
    return chosen


def embeddings_for_rows(rows, archive, model, torch, DataLoader, Dataset, transform, device):
    class Images(Dataset):
        def __len__(self):
            return len(rows)
        def __getitem__(self, idx):
            return image_to_tensor(archive, rows[idx], transform)
    loader = DataLoader(Images(), batch_size=32, shuffle=False, num_workers=0)
    all_embeds = []
    model.eval()
    with torch.no_grad():
        for batch in loader:
            all_embeds.append(model(batch.to(device)).cpu())
    return torch.cat(all_embeds, dim=0) if all_embeds else torch.empty(0, 128)


def evaluate_rows(train_rows, probe_rows, archive, model, comps, device, gallery_cap=8, return_predictions=False):
    torch, _, F, Dataset, DataLoader, _, transforms = comps
    transform = make_transform(transforms)
    gallery = gallery_rows(train_rows, cap=gallery_cap)
    gal_embeddings = embeddings_for_rows(gallery, archive, model, torch, DataLoader, Dataset, transform, device)
    ids = sorted({r['sihf_player_id'] for r in gallery})
    prototypes = []
    for pid in ids:
        selection = [i for i,r in enumerate(gallery) if r['sihf_player_id']==pid]
        mean = gal_embeddings[selection].mean(dim=0)
        prototypes.append(F.normalize(mean, p=2, dim=0))
    centroids = torch.stack(prototypes)
    probes = embeddings_for_rows(probe_rows, archive, model, torch, DataLoader, Dataset, transform, device)
    sims = probes @ centroids.T
    best_scores, best_indices = sims.max(dim=1)
    pred = [ids[i] for i in best_indices.tolist()]
    known = [r['sihf_player_id'] in ids for r in probe_rows]
    correct = [r['sihf_player_id'] == p for r,p in zip(probe_rows,pred)]
    eligible = sum(known)
    acc = (sum(k and c for k,c in zip(known, correct)) / eligible) if eligible else None
    report = {
        'total_probe_crops':len(probe_rows),
        'known_identity_probe_crops':eligible,
        'unknown_identity_probe_crops':len(probe_rows)-eligible,
        'identity_coverage_fraction':eligible/len(probe_rows) if probe_rows else 0,
        'top1_accuracy_on_known_identities':acc,
        'gallery_distinct_player_ids':len(ids),
        'gallery_crop_count':len(gallery),
        'warning':'Closed-set cross-game identity retrieval; not continuous tracking or open-set identification.'
    }
    if return_predictions:
        predictions=[]
        for row,p,score,k,c in zip(probe_rows,pred,best_scores.tolist(),known,correct):
            predictions.append({
                'game_id':row['game_id'], 'detection_id':row['detection_id'],
                'true_sihf_id':row['sihf_player_id'],
                'predicted_sihf_id':p if k else '', 'cosine_similarity':f'{score:.6f}' if k else '',
                'identity_in_training_gallery':str(k), 'correct_top1':str(c) if k else '',
                'crop_file':row['crop_file']
            })
        return report, predictions
    return report


def train(args):
    rows, split_meta = require_splits(args)
    if args.workdir.joinpath('best_model.pt').exists():
        die('Model file already exists. Training will not overwrite it; use new workdir/version.')
    comps = torch_components()
    torch, nn, F, Dataset, DataLoader, models, transforms = comps
    torch.manual_seed(args.seed)
    random.seed(args.seed)
    device = torch.device('mps' if torch.backends.mps.is_available()
                          else 'cuda' if torch.cuda.is_available() else 'cpu')
    transform = make_transform(transforms)
    train_rows=rows['train']
    by_id=defaultdict(list)
    for idx,r in enumerate(train_rows):
        by_id[r['sihf_player_id']].append(idx)
    usable_ids=[pid for pid, idxs in by_id.items() if len(idxs)>=2]
    if len(usable_ids)<2:
        die('Need at least two identities with >=2 training crops each')
    valid_indices=[i for pid in usable_ids for i in by_id[pid]]
    by_team=defaultdict(list)
    for pid in usable_ids:
        by_team[train_rows[by_id[pid][0]]['team_id']].append(pid)
    class Triplets(Dataset):
        def __len__(self):
            return len(valid_indices)
        def __getitem__(self, j):
            idx=valid_indices[j]
            anchor=train_rows[idx]
            pid=anchor['sihf_player_id']
            pos_choices=[k for k in by_id[pid] if k != idx]
            across_games=[k for k in pos_choices if train_rows[k]['game_id'] != anchor['game_id']]
            pos_idx=random.choice(across_games or pos_choices)
            negatives=[x for x in by_team[anchor['team_id']] if x!=pid]
            if not negatives or random.random()>=0.7:
                negatives=[x for x in usable_ids if x!=pid]
            neg_pid=random.choice(negatives)
            neg_idx=random.choice(by_id[neg_pid])
            return tuple(image_to_tensor(args.archive, x, transform) for x in
                         (anchor,train_rows[pos_idx],train_rows[neg_idx]))
    loader=DataLoader(Triplets(),batch_size=args.batch_size,shuffle=True,num_workers=0)
    try:
        model=make_model(torch,nn,F,models,pretrained=not args.no_pretrained).to(device)
    except Exception as exc:
        die(f'Could not load pretrained ResNet18 weights: {exc}. Check internet/cache.')
    optimizer=torch.optim.AdamW(model.parameters(),lr=args.learning_rate)
    loss_fn=nn.TripletMarginLoss(margin=0.3,p=2)
    best=-1.0
    print('\nTRIPLET PILOT — TRAINING (PyTorch)')
    print('Device:', device)
    print('Train: G01-G05 | validation: G06 | reserved test: G07')
    print('Eligible training identities with >=2 crops:', len(usable_ids))
    print('Epochs:', args.epochs, '| max steps/epoch:', args.steps_per_epoch)
    for epoch in range(args.epochs):
        model.train()
        loss_sum=0.0
        steps=0
        for a,p,n in loader:
            a,p,n=a.to(device),p.to(device),n.to(device)
            optimizer.zero_grad(set_to_none=True)
            loss=loss_fn(model(a),model(p),model(n))
            loss.backward()
            optimizer.step()
            loss_sum+=float(loss.detach().cpu())
            steps+=1
            if steps>=args.steps_per_epoch:
                break
        val=evaluate_rows(train_rows,rows['val'],args.archive,model,comps,device,
                          gallery_cap=args.gallery_cap)
        score=val['top1_accuracy_on_known_identities']
        if score is None:
            die('Cannot validate: no G06 identities found in training gallery')
        print(f"epoch {epoch+1}/{args.epochs} | loss={loss_sum/max(1,steps):.4f} | "
              f"G06 val top1={score:.3f} | eval coverage={val['known_identity_probe_crops']}/{val['total_probe_crops']}",flush=True)
        if score>best:
            best=score
            torch.save({
                'model_state_dict':model.state_dict(),
                'epoch':epoch+1,'validation_top1':score,
                'archive_manifest_sha256':split_meta['archive_manifest_sha256'],
                'split_sha256':split_meta['split_sha256'],
                'embedding_dim':128, 'backbone':'resnet18', 'image_hw':[256,128],
            },args.workdir/'best_model.pt')
    print('Best validation top1:', best)
    print('Saved:',args.workdir/'best_model.pt')
    print('G07 test has NOT been evaluated during training.')


def test(args):
    rows, split_meta=require_splits(args)
    path=args.workdir/'best_model.pt'
    if not path.is_file():
        die('Missing best_model.pt; run train first')
    comps=torch_components()
    torch,nn,F,Dataset,DataLoader,models,transforms=comps
    device=torch.device('mps' if torch.backends.mps.is_available() else
                        'cuda' if torch.cuda.is_available() else 'cpu')
    checkpoint=torch.load(path,map_location='cpu',weights_only=True)
    if checkpoint.get('archive_manifest_sha256')!=split_meta['archive_manifest_sha256'] or checkpoint.get('split_sha256')!=split_meta['split_sha256']:
        die('Model metadata does not match frozen archive/splits')
    model=make_model(torch,nn,F,models,pretrained=False)
    model.load_state_dict(checkpoint['model_state_dict'])
    model=model.to(device)
    report,preds=evaluate_rows(rows['train'],rows['test'],args.archive,model,
                                comps,device,gallery_cap=args.gallery_cap,
                                return_predictions=True)
    if (args.workdir/'test_metrics.json').exists() or (args.workdir/'test_predictions.csv').exists():
        die('Test report already exists; refuse to overwrite previous evaluation')
    report.update({'test_game':'G07','training_games':sorted(TRAIN_GAMES),
                   'validation_game':'G06','model_file_sha256':sha256_file(path),
                   'created_utc':datetime.now(timezone.utc).isoformat()})
    save_json_exclusive(args.workdir/'test_metrics.json',report)
    save_csv_exclusive(args.workdir/'test_predictions.csv',preds,
                       ['game_id','detection_id','true_sihf_id','predicted_sihf_id',
                        'cosine_similarity','identity_in_training_gallery','correct_top1','crop_file'])
    print('\nG07 HELD-OUT TEST (PyTorch embeddings)')
    print('Gallery identities:',report['gallery_distinct_player_ids'])
    print('Probe crop coverage:',report['known_identity_probe_crops'],'/',report['total_probe_crops'])
    print('Top-1 accuracy on covered identities:', report['top1_accuracy_on_known_identities'])
    print('Predictions:',args.workdir/'test_predictions.csv')
    print('STATUS: PASS — HELD-OUT TEST RESULTS WRITTEN')


def main():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action',choices=['split','train','test'])
    parser.add_argument('--archive',type=Path,default=ROOT_DEFAULT)
    parser.add_argument('--workdir',type=Path,default=WORK_DEFAULT)
    parser.add_argument('--verify-crop-hashes',action='store_true',help='SHA-256 check every crop during split')
    parser.add_argument('--epochs',type=int,default=2)
    parser.add_argument('--steps-per-epoch',type=int,default=40)
    parser.add_argument('--batch-size',type=int,default=12)
    parser.add_argument('--learning-rate',type=float,default=0.0001)
    parser.add_argument('--seed',type=int,default=42)
    parser.add_argument('--gallery-cap',type=int,default=8)
    parser.add_argument('--no-pretrained',action='store_true',help='Diagnostic only; not recommended for actual training')
    args=parser.parse_args()
    if args.epochs<1 or args.steps_per_epoch<1 or args.batch_size<1 or args.gallery_cap<1:
        parser.error('positive epochs, steps-per-epoch, batch-size, and gallery-cap required')
    if args.action=='split':
        split_data(args)
    elif args.action=='train':
        train(args)
    else:
        test(args)


if __name__=='__main__':
    main()
