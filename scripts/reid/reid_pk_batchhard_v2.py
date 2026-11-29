#!/usr/bin/env python3
"""G01–G06 hockey player Re-ID v2: ID-balanced, same-team batch-hard triplet + CE.

Commands (from the NHL repository root):
  python -u scripts/reid/reid_pk_batchhard_v2.py preflight
  python -u scripts/reid/reid_pk_batchhard_v2.py train --epochs 6 --steps-per-epoch 120

Reads the immutable G01–G05/G06/G07 split and local verified-crop archive.
G07 CSV provenance is checked by the v1 loader, but G07 image files are NEVER opened.
G01–G05 are the only training games; G06 is the only validation game.
Creates a separate, exclusive v2 output directory. Never edits FiftyOne/S3.
This is a research baseline, not a production-quality person identifier.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import random
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_ARCHIVE = Path.home() / "Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1"
DEFAULT_SPLITS = Path("local_artifacts/reid/triplet_baseline_v1")
DEFAULT_OUTPUT = Path("local_artifacts/reid/reid_pk_batchhard_v2")
DEFAULT_BASELINE = Path("scripts/reid/reid_triplet_baseline_v1.py")


def require(condition, message):
    if not condition:
        raise RuntimeError("STOP: " + str(message))


def sha256_file(path):
    obj = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for data in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            obj.update(data)
    return obj.hexdigest()


def load_inputs(args):
    """Reuse v1's frozen-manifest/split SHA-256 checks without editing v1."""
    require(args.baseline.is_file(), f"Missing original baseline: {args.baseline}")
    spec = importlib.util.spec_from_file_location("nhl_reid_baseline_v1_frozen", args.baseline)
    require(spec is not None and spec.loader is not None, "Cannot load original baseline module")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    proxy = argparse.Namespace(workdir=args.splits, archive=args.archive)
    rows, summary = mod.require_splits(proxy)
    require(len(rows["train"]) == 5444 and len(rows["val"]) == 1045,
            "Unexpected v1 split counts; inspect before proceeding")
    require(set(x['game_id'] for x in rows['train']) == {"G01","G02","G03","G04","G05"},
            "Training partition contains unexpected games")
    require(set(x['game_id'] for x in rows['val']) == {"G06"}, "Validation partition is not G06")
    require(set(x['game_id'] for x in rows['test']) == {"G07"}, "Reserved test partition is not G07")
    train_ids = {r['sihf_player_id'] for r in rows['train']}
    require(len(train_ids) == 45, "Expected 45 distinct training players")
    require({r['sihf_player_id'] for r in rows['val']}.issubset(train_ids),
            "Some validation identities are absent from training")
    return rows, summary, mod


def player_info(rows):
    by_player = defaultdict(list)
    teams = {}
    for i, row in enumerate(rows):
        pid = row["sihf_player_id"]
        by_player[pid].append(i)
        team = row['team_id']
        require(bool(team), f"Empty team ID: {pid}")
        if pid in teams:
            require(teams[pid] == team, f"Conflicting teams for player {pid}")
        teams[pid] = team
    return by_player, teams


class PKBatchSampler:
    """Sample P unique player IDs x K images each with a same-team emphasis.

    Every other batch is drawn entirely from one team. Other batches have
    balanced representation across teams. The same player may repeat an image
    in a batch only if that player has fewer than K distinct training crops;
    independent mild image transforms are still applied to each occurrence.
    """
    def __init__(self, rows, players_per_batch, images_per_player, steps, seed):
        self.by_player, self.teams = player_info(rows)
        self.rows = rows
        self.p = players_per_batch
        self.k = images_per_player
        self.steps = steps
        self.seed = seed
        self.epoch = 0
        self.by_team = defaultdict(list)
        for pid, team in self.teams.items():
            self.by_team[team].append(pid)
        self.team_ids = sorted(self.by_team)
        require(len(self.team_ids) == 2, "Expected two competing teams")
        require(all(len(self.by_team[t]) >= self.p for t in self.team_ids),
                "Each team must have at least P training players")
        require(self.p >= 4 and self.p % 2 == 0 and self.k >= 2, "Use even P>=4 and K>=2")
        require(self.steps >= 1, "Need at least one training step")

    def set_epoch(self, epoch):
        self.epoch = epoch

    def __len__(self):
        return self.steps

    def _images_for(self, pid, rng):
        ids = self.by_player[pid]
        groups = defaultdict(list)
        for idx in ids:
            groups[self.rows[idx]['game_id']].append(idx)
        # Start with images from different games when possible.
        choices = [rng.choice(v) for _, v in sorted(groups.items())]
        rng.shuffle(choices)
        selected = choices[:self.k]
        remaining = [idx for idx in ids if idx not in selected]
        rng.shuffle(remaining)
        selected.extend(remaining[:max(0, self.k-len(selected))])
        if len(selected) < self.k:
            selected.extend(rng.choices(ids, k=self.k-len(selected)))
        return selected

    def __iter__(self):
        rng = random.Random(self.seed + 100003 * self.epoch)
        for step in range(self.steps):
            if step % 2 == 0:
                # Entire batch within one team: challenging jersey-matched negatives.
                team = self.team_ids[(self.epoch + step // 2) % len(self.team_ids)]
                chosen = rng.sample(self.by_team[team], self.p)
            else:
                half = self.p // 2
                chosen = []
                for team in self.team_ids:
                    chosen.extend(rng.sample(self.by_team[team], half))
                rng.shuffle(chosen)
            batch = []
            for pid in chosen:
                batch.extend(self._images_for(pid, rng))
            require(len(batch) == self.p * self.k, "Unexpected PK batch size")
            yield batch


def tensor_components():
    import torch
    from torch import nn
    from torch.nn import functional as F
    from torch.utils.data import Dataset, DataLoader
    from torchvision import models, transforms
    return torch, nn, F, Dataset, DataLoader, models, transforms


def transforms_for(tfs, train):
    prep = [tfs.Resize((256, 128))]
    if train:
        # Preserve jersey-number orientation and colors: no horizontal flip/hue jitter.
        prep += [
            tfs.RandomAffine(degrees=4, translate=(0.02, 0.02), scale=(0.95, 1.05)),
            tfs.ColorJitter(brightness=0.12, contrast=0.12, saturation=0.06),
        ]
    prep += [tfs.ToTensor(), tfs.Normalize((.485, .456, .406), (.229, .224, .225))]
    return tfs.Compose(prep)


def make_reid_model(nn, F, models, num_players, pretrained):
    import torch
    backbone = models.resnet18(weights=(models.ResNet18_Weights.DEFAULT if pretrained else None))
    features = backbone.fc.in_features
    backbone.fc = nn.Identity()

    class ReIDModel(nn.Module):
        def __init__(self):
            super().__init__()
            self.backbone = backbone
            self.embedding = nn.Linear(features, 256)
            self.bn = nn.BatchNorm1d(256)
            self.classifier = nn.Linear(256, num_players, bias=False)

        def forward(self, x):
            z = self.bn(self.embedding(self.backbone(x)))
            norm = F.normalize(z, p=2, dim=1)
            return norm, self.classifier(z)

    return ReIDModel()


def batch_hard_same_team(torch, F, embedding, labels, team_ids, margin=0.3):
    """Each anchor: farthest same-ID positive vs nearest different-ID same-team.

    A within-batch metric loss. Every PK batch has >=2 distinct players/team.
    """
    same = labels[:, None] == labels[None, :]
    same_team = team_ids[:, None] == team_ids[None, :]
    diag = torch.eye(len(labels), dtype=torch.bool, device=labels.device)
    positives = same & ~diag
    negatives = ~same & same_team
    require(bool(positives.any(dim=1).all().item()), "Anchor missing positive in batch")
    require(bool(negatives.any(dim=1).all().item()), "Anchor missing same-team negative in batch")
    # Unit-norm embeddings: Euclidean distance computed by cosine identity.
    similarities = embedding @ embedding.T
    distances = (2 - 2 * similarities).clamp(min=1.e-8).sqrt()
    hardest_pos = distances.masked_fill(~positives, float('-inf')).max(dim=1).values
    hardest_neg = distances.masked_fill(~negatives, float('inf')).min(dim=1).values
    return F.relu(hardest_pos - hardest_neg + margin).mean()


def device_for(torch):
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device('mps')
    if torch.cuda.is_available():
        return torch.device('cuda')
    return torch.device('cpu')


def validate_model(base, rows, archive, model, torch, F, Dataset, DataLoader, transforms, device, cap):
    """Closed-set top1/top5 against G01-G05, G06 probes ONLY; no team oracle."""
    gallery = base.gallery_rows(rows['train'], cap=cap)
    require(len(gallery) > 0, "Empty gallery")
    ids = sorted({r['sihf_player_id'] for r in gallery})
    per_id = defaultdict(list)
    for idx, item in enumerate(gallery):
        per_id[item['sihf_player_id']].append(idx)
    xform = transforms_for(transforms, train=False)

    class EmbeddingWrapper(torch.nn.Module):
        def __init__(self, core):
            super().__init__()
            self.core = core
        def forward(self, x):
            return self.core(x)[0]

    wrapped = EmbeddingWrapper(model)
    model.eval()
    with torch.inference_mode():
        g = base.embeddings_for_rows(gallery, archive, wrapped, torch, DataLoader, Dataset, xform, device)
        probes = base.embeddings_for_rows(rows['val'], archive, wrapped, torch, DataLoader, Dataset, xform, device)
        centroids = torch.stack([F.normalize(g[per_id[pid]].mean(0),p=2,dim=0) for pid in ids])
        scores = probes @ centroids.T
        top = scores.topk(k=min(5, len(ids)), dim=1).indices.tolist()
    correct1 = correct5 = 0
    for row, choices in zip(rows['val'], top):
        actual = row['sihf_player_id']
        require(actual in per_id, "Validation identity missing from training gallery")
        correct1 += ids[choices[0]] == actual
        correct5 += actual in [ids[j] for j in choices]
    n = len(rows['val'])
    return dict(top1=correct1/n, top5=correct5/n, correct_top1=correct1,
                val_crops=n, gallery_crops=len(gallery), gallery_ids=len(ids))


def preflight(args):
    rows, summary, base = load_inputs(args)
    by_player, teams = player_info(rows['train'])
    sampler = PKBatchSampler(rows['train'], args.players_per_batch, args.images_per_player, 4, args.seed)
    for j, batch in enumerate(sampler):
        labels = Counter(rows['train'][i]['sihf_player_id'] for i in batch)
        require(len(labels) == args.players_per_batch and
                set(labels.values()) == {args.images_per_player}, "PK sampler shape wrong")
        assert len(batch) == args.players_per_batch * args.images_per_player
    # Test batch-hard loss and the network's backprop with synthetic data (no new weights).
    torch, nn, F, _, _, models, _ = tensor_components()
    torch.manual_seed(args.seed)
    net = make_reid_model(nn, F, models, num_players=4, pretrained=False).cpu()
    net.train()
    fake = torch.randn(8, 3, 128, 64)
    emb, logits = net(fake)
    labs = torch.tensor([0,0,1,1,2,2,3,3])
    team = torch.tensor([0,0,0,0,1,1,1,1])
    objective = F.cross_entropy(logits, labs) + 0.5*batch_hard_same_team(torch,F,emb,labs,team)
    require(bool(torch.isfinite(objective).item()), "Synthetic objective nonfinite")
    objective.backward()
    require(net.embedding.weight.grad is not None and
            bool(torch.isfinite(net.embedding.weight.grad).all().item()), "No valid gradient")
    print("\nG01–G06 — RE-ID V2 PREFLIGHT (READ-ONLY)")
    print("="*76)
    print("Archive manifest:", summary['archive_manifest_sha256'])
    print("Train crops:", len(rows['train']), "| train identities:", len(by_player))
    print("G06 validation crops:",len(rows['val']),"| reserved G07 crops (NOT opened):",len(rows['test']))
    print("Training crops per player: minimum",min(map(len,by_player.values())),
          "| maximum",max(map(len,by_player.values())))
    print("Player identities with fewer than K distinct crops:",
          sum(len(v)<args.images_per_player for v in by_player.values()))
    print("PK minibatch:",args.players_per_batch,"players x",args.images_per_player,
          "images =",args.players_per_batch*args.images_per_player,"images/step")
    print("PK sampler: PASS | within-team hard-negative objective: PASS")
    print("Synthetic model gradient: PASS | Data/model files modified: NONE")
    print("Device available:",device_for(torch))
    print("STATUS: PASS — V2 READY FOR CONTROLLED TRAINING")


def train(args):
    rows, summary, base = load_inputs(args)
    require(args.output.resolve() != args.splits.resolve(), "v2 output cannot equal v1 directory")
    require(not args.output.exists() and not args.output.is_symlink(),
            f"Output already exists: {args.output}. No overwrite allowed")
    require(args.epochs >= 1 and args.steps_per_epoch >= 1 and args.gallery_cap >= 1,
            "Invalid training configuration")
    torch, nn, F, Dataset, DataLoader, models, transforms = tensor_components()
    torch.manual_seed(args.seed)
    random.seed(args.seed)
    device = device_for(torch)
    ids = sorted({r['sihf_player_id'] for r in rows['train']})
    labels_by_id = {pid: idx for idx, pid in enumerate(ids)}
    team_ids = sorted({r['team_id'] for r in rows['train']})
    team_to_idx = {team: idx for idx,team in enumerate(team_ids)}
    sampler = PKBatchSampler(rows['train'], args.players_per_batch,
                             args.images_per_player, args.steps_per_epoch, args.seed)
    transform = transforms_for(transforms, train=True)

    class Images(Dataset):
        def __len__(self):
            return len(rows['train'])
        def __getitem__(self, index):
            item = rows['train'][index]
            return (base.image_to_tensor(args.archive, item, transform),
                    labels_by_id[item['sihf_player_id']],
                    team_to_idx[item['team_id']])

    loader = DataLoader(Images(), batch_sampler=sampler, num_workers=0)
    try:
        model = make_reid_model(nn, F, models, num_players=len(ids), pretrained=True).to(device)
    except Exception as exc:
        raise RuntimeError("Could not load pretrained ResNet18 weights; no random fallback") from exc
    opt = torch.optim.AdamW([
        {'params':model.backbone.parameters(), 'lr':args.backbone_lr},
        {'params':list(model.embedding.parameters())+list(model.bn.parameters())+
                  list(model.classifier.parameters()), 'lr':args.head_lr},
    ], weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.epochs, eta_min=1e-6)
    args.output.mkdir(parents=True, exist_ok=False)
    cfg = {
        'description': 'G01-G05 PK balanced same-team batch-hard + cross-entropy ReID baseline',
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'archive_manifest_sha256': summary['archive_manifest_sha256'],
        'split_sha256': summary['split_sha256'],
        'train_game_ids': ['G01','G02','G03','G04','G05'],
        'validation_game_id':'G06', 'reserved_test_game_id':'G07',
        'test_images_opened':False,
        'model':'ImageNet ResNet18 + 256D embedding + 45-class softmax',
        'loss':'CrossEntropyLoss + 0.5 * same-team batch-hard triplet margin=0.3',
        'players_per_batch':args.players_per_batch,
        'images_per_player':args.images_per_player,
        'epochs':args.epochs,'steps_per_epoch':args.steps_per_epoch,
        'gallery_cap':args.gallery_cap,'backbone_lr':args.backbone_lr,
        'head_lr':args.head_lr,'seed':args.seed,
        'validation_matching':'24-reference (default) all-team centroid; no oracle',
    }
    with (args.output/'run_config.json').open('x',encoding='utf-8') as f:
        json.dump(cfg,f,indent=2);f.write('\n')
    history_file = args.output/'training_history.jsonl'
    best = -1.0
    bad_epochs = 0
    print("\nG01–G06 RE-ID V2 TRAINING — G07 WITHHELD")
    print("="*74)
    print("Device:",device,"| player identities:",len(ids))
    print("Batch:",args.players_per_batch,'x',args.images_per_player,
          "| epochs:",args.epochs,"| steps/epoch:",args.steps_per_epoch)
    print("G06 gallery cap:",args.gallery_cap,"| original v1 24-cap reference: top1=10.0%")
    for epoch in range(args.epochs):
        model.train()
        sampler.set_epoch(epoch)
        loss_ce_sum = loss_trip_sum = 0.0
        steps = 0
        for imgs, labels, teams in loader:
            imgs=imgs.to(device);labels=labels.to(device);teams=teams.to(device)
            opt.zero_grad(set_to_none=True)
            emb, logits = model(imgs)
            ce = F.cross_entropy(logits, labels, label_smoothing=0.05)
            trip = batch_hard_same_team(torch, F, emb, labels, teams, margin=0.3)
            total = ce + 0.5 * trip
            require(bool(torch.isfinite(total).item()), 'Non-finite training loss')
            total.backward()
            opt.step()
            loss_ce_sum += float(ce.detach().cpu())
            loss_trip_sum += float(trip.detach().cpu())
            steps += 1
        scheduler.step()
        scores = validate_model(base,rows,args.archive,model,torch,F,Dataset,DataLoader,
                                transforms,device,args.gallery_cap)
        state = {'epoch':epoch+1,'ce_loss':loss_ce_sum/steps,
                 'triplet_loss':loss_trip_sum/steps, **scores}
        with history_file.open('a',encoding='utf-8') as f:
            f.write(json.dumps(state,sort_keys=True)+'\n')
            f.flush(); os.fsync(f.fileno())
        print(f"epoch {epoch+1}/{args.epochs} | CE={state['ce_loss']:.4f} | "
              f"batch-hard={state['triplet_loss']:.4f} | "
              f"G06 top1={scores['top1']:.1%} top5={scores['top5']:.1%}",flush=True)
        if scores['top1'] > best:
            best = scores['top1']; bad_epochs = 0
            ckpt = {
                'model_state_dict': {k:v.detach().cpu() for k,v in model.state_dict().items()},
                'epoch':epoch+1,'val_top1':best,'val_top5':scores['top5'],
                'train_player_ids':ids,
                'archive_manifest_sha256':summary['archive_manifest_sha256'],
                'split_sha256':summary['split_sha256'],
                'model_name':'resnet18_256d_id_ce_batchhard_v2',
                'gallery_cap':args.gallery_cap,
            }
            tmp = args.output/'best_model.pt.tmp'
            torch.save(ckpt,tmp)
            os.replace(tmp,args.output/'best_model.pt')
        else:
            bad_epochs += 1
        if bad_epochs >= args.patience:
            print(f'Validation plateau; early stop after epoch {epoch+1}.')
            break
    print("\nV2 TRAINING COMPLETE")
    print("Best G06 top1:",f'{best:.1%}')
    print("Best model:",args.output/'best_model.pt')
    print("Training history:",history_file)
    print("G07 test images were NOT opened or evaluated.")
    print("Original v1 model, source crops, FiftyOne datasets and S3: UNCHANGED")


def main():
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action',choices=['preflight','train'])
    p.add_argument('--baseline',type=Path,default=DEFAULT_BASELINE)
    p.add_argument('--archive',type=Path,default=DEFAULT_ARCHIVE)
    p.add_argument('--splits',type=Path,default=DEFAULT_SPLITS)
    p.add_argument('--output',type=Path,default=DEFAULT_OUTPUT)
    p.add_argument('--players-per-batch',type=int,default=8)
    p.add_argument('--images-per-player',type=int,default=4)
    p.add_argument('--steps-per-epoch',type=int,default=120)
    p.add_argument('--epochs',type=int,default=6)
    p.add_argument('--gallery-cap',type=int,default=24)
    p.add_argument('--patience',type=int,default=4)
    p.add_argument('--backbone-lr',type=float,default=3e-5)
    p.add_argument('--head-lr',type=float,default=3e-4)
    p.add_argument('--seed',type=int,default=42)
    args=p.parse_args()
    require(args.players_per_batch>=4 and args.players_per_batch%2==0 and
            args.images_per_player>=2 and args.epochs>=1 and
            args.steps_per_epoch>=1 and args.patience>=1,"Invalid training parameters")
    args.archive=args.archive.expanduser().resolve()
    args.baseline=args.baseline.resolve()
    args.splits=args.splits.resolve()
    args.output=args.output.resolve()
    if args.action=='preflight':
        preflight(args)
    else:
        train(args)


if __name__=='__main__':
    main()
