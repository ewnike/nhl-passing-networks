#!/usr/bin/env python3
"""G06 P1: frozen V2 triplet embeddings for track-fragment reconciliation.

Runs on *existing* G06 10s saved BoT-SORT observations; no HockeyAI inference.
Does not train, rewrite tracks, assign an unverified SIHF player ID, open G07
images, or modify FiftyOne/S3. Writes only to a new, exclusive output folder.

Actions:
    python scripts/reid/g06_track_reconciliation_triplet_v1.py preflight
    python -u scripts/reid/g06_track_reconciliation_triplet_v1.py run
    python scripts/reid/g06_track_reconciliation_triplet_v1.py self-test

This is a development diagnostic, NOT an identity-switch accuracy benchmark.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

EXPECTED_V2_SHA = 'e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809'
EXPECTED_ARCHIVE_SHA = 'c4760bcd303208cfa8f254fc629c14c0208db2f8be597393110a902b48ee24d8'
DEFAULT_RUN = Path('local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec')
DEFAULT_ARCHIVE = Path.home()/'Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1'
DEFAULT_OUTPUT = Path('local_artifacts/reid/g06_track_reconciliation_triplet_v1')
FRAME = re.compile(r'frame_\d{4,6}\.jpe?g$', re.I)
COLORS = {'FRI': {'hue': (180., 260.), 's': .24, 'v': .10},
          'HCD': {'hue': (38., 78.), 's': .30, 'v': .26}}
TEAM_TO_SIHF = {'FRI': '103138', 'HCD': '101151'}


def require(flag, message):
    if not flag:
        raise RuntimeError('STOP: '+message)


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(2*1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def load_module(path, name):
    require(path.is_file(), f'Missing existing research script: {path}')
    spec=importlib.util.spec_from_file_location(name,path)
    require(spec is not None and spec.loader is not None, f'Cannot load {path}')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_csv(path):
    require(path.is_file(), f'Missing tracking data: {path}')
    with path.open(newline='',encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))


def load_tracks(run, min_obs):
    """Read the actual 06D3 tracker schema from the prior frozen G06 run."""
    path=run/'tracking/track_observations.csv'
    rows=read_csv(path)
    columns=('frame_index','frame','track_uid','class_name','confidence',
             'x1','x2','y1','y2')
    require(rows and all(c in rows[0] for c in columns),
            'Saved tracker schema has changed; inspect track_observations.csv')
    meta_path=run/'tracking/tracking_metadata.json'
    require(meta_path.is_file(),f'Missing source timing metadata: {meta_path}')
    meta=json.loads(meta_path.read_text())
    start=float(meta.get('source_video_start_seconds',-1))
    end=float(meta.get('source_video_end_seconds',-1))
    require(abs(start-3.0)<0.1 and abs(end-13.0)<0.1,
            f'Unexpected video time range: {start}..{end} (expected 3.0..13.0)')
    fps=float(meta.get('fps',30.0))
    require(24.0<=fps<=60.0, f'Unexpected G06 FPS {fps}')
    frames=run/'tracking_source_frames'
    require(frames.is_dir(),f'Missing saved tracker input frames: {frames}')
    grouped=defaultdict(list)
    skipped=Counter()
    for row in rows:
        cls=row['class_name'].strip().lower()
        if cls != 'player':
            skipped['non_skater_observation']+=1
            continue
        uid=row['track_uid'].strip()
        require(uid and ':' in uid, f'Invalid track UID {uid}')
        idx=int(row['frame_index'])
        require(0<=idx<round((end-start)*fps)+2, f'Invalid frame index {idx}')
        name=row['frame']
        require(FRAME.fullmatch(name) is not None, f'Unsafe or unexpected frame filename {name}')
        box=tuple(float(row[k]) for k in ('x1','y1','x2','y2'))
        if not all(math.isfinite(v) for v in box) or box[2]<=box[0] or box[3]<=box[1]:
            skipped['invalid_box']+=1;continue
        row['_frame_idx']=idx
        row['_bbox']=box
        grouped[uid].append(row)
    kept={}
    for uid,items in grouped.items():
        unique={int(x['_frame_idx']):x for x in items}
        clean=sorted(unique.values(),key=lambda r:r['_frame_idx'])
        if len(clean)<min_obs:
            skipped['short_tracks']+=1
        else:
            kept[uid]=clean
    return kept,meta,frames,skipped,path


def select_stratified(items, count):
    """Spread samples over time; choose higher-confidence box within each bin."""
    count=min(count,len(items))
    selected=[]
    for i in range(count):
        lo=i*len(items)//count
        hi=(i+1)*len(items)//count
        chunk=items[lo:hi]
        best=max(chunk,key=lambda r:float(r['confidence']))
        selected.append(best)
    assert len({r['_frame_idx'] for r in selected})==len(selected)
    return selected


def jersey_color(pil_image):
    """Same fixed G06 torso HSV policy as previous uniform-color experiment."""
    import numpy as np
    w,h=pil_image.size
    if w<20 or h<35:
        return 'UNKNOWN',{'FRI':0.,'HCD':0.}
    im=pil_image.convert('RGB').crop((int(.18*w),int(.20*h),max(int(.18*w)+1,int(.82*w)),
                                      max(int(.20*h)+1,int(.62*h))))
    hsv=np.asarray(im.convert('HSV'),dtype=np.float32)
    hue=hsv[:,:,0]*(360./255.)
    sat=hsv[:,:,1]/255.
    val=hsv[:,:,2]/255.
    votes={}
    for team,b in COLORS.items():
        votes[team]=float(((hue>=b['hue'][0])&(hue<=b['hue'][1])&
                           (sat>=b['s'])&(val>=b['v'])).mean())
    top=max(votes,key=votes.get)
    other='HCD' if top=='FRI' else 'FRI'
    if (votes[top]<.085 or votes[top]-votes[other]<.055 or
        votes[top]<1.9*max(votes[other],.01)):
        return 'UNKNOWN',votes
    return top,votes


def read_track_crops(tracks,frame_dir,n_per_track):
    """Only saved G06 frames; never reads source MP4 or crop archive here."""
    from PIL import Image
    chosen={}; crops=[]; crop_owners=[]; vote_map={}; end_box={}
    for uid,observations in sorted(tracks.items()):
        sample=select_stratified(observations,n_per_track)
        selected=[]; colors=Counter()
        for obs in sample:
            source=frame_dir/obs['frame']
            require(source.is_file(),f'Missing saved source frame: {source}')
            with Image.open(source) as im:
                w,h=im.size
                x1,y1,x2,y2=obs['_bbox']
                # Discard crops too small for robust V2 resizing.
                left,upper,right,lower=max(0,int(x1)),max(0,int(y1)),min(w,int(x2)),min(h,int(y2))
                if right-left<20 or lower-upper<35:
                    continue
                patch=im.convert('RGB').crop((left,upper,right,lower))
            team,_=jersey_color(patch)
            colors[team]+=1
            crops.append(patch)
            crop_owners.append(uid)
            selected.append(obs)
        if not selected:
            continue
        chosen[uid]=selected
        vote_map[uid]=colors
        end_box[uid]=(observations[0]['_bbox'],observations[-1]['_bbox'])
    return chosen,crops,crop_owners,vote_map,end_box


def infer_team(votes):
    # Conservative aggregation; special top-scorer jersey may be misclassified.
    good={x:n for x,n in votes.items() if x!='UNKNOWN'}
    if not good:return 'UNKNOWN'
    winner=max(good,key=good.get)
    runner='HCD' if winner=='FRI' else 'FRI'
    if good[winner] >= 2 and good[winner]>=2*good.get(runner,0):return winner
    return 'UNKNOWN'


def segment_gap(a,b,fps):
    """Only strictly non-overlapping chronological segments can be linked."""
    if a[1] < b[0]:return a[1],b[0],(b[0]-a[1]-1)/fps,True
    if b[1] < a[0]:return b[1],a[0],(a[0]-b[1]-1)/fps,False
    return None  # simultaneous tracks must NEVER automatically merge


def centroid(vectors, F):
    return F.normalize(vectors.mean(0),p=2,dim=0)


def start_model(root, archive):
    import argparse as ap
    v2=load_module(root/'scripts/reid/reid_pk_batchhard_v2.py','nhl_frozen_v2_reid')
    v1=load_module(root/'scripts/reid/reid_triplet_baseline_v1.py','nhl_v1_archive_validation')
    checkpoint_file=root/'local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt'
    require(checkpoint_file.is_file(),f'Missing V2 checkpoint: {checkpoint_file}')
    require(sha(checkpoint_file)==EXPECTED_V2_SHA,'Frozen V2 checkpoint digest changed')
    args=ap.Namespace(baseline=root/'scripts/reid/reid_triplet_baseline_v1.py',
                       splits=root/'local_artifacts/reid/triplet_baseline_v1',archive=archive)
    splits,summary,base=v2.load_inputs(args)
    require(summary['archive_manifest_sha256']==EXPECTED_ARCHIVE_SHA,
            'Archive manifest mismatch; stop rather than modify data')
    require(set(r['game_id'] for r in splits['train'])=={'G01','G02','G03','G04','G05'},
            'Unexpected training partition')
    require(set(r['game_id'] for r in splits['val'])=={'G06'},
            'Unexpected validation partition')
    torch,nn,F,Dataset,DataLoader,models,tfs=v2.tensor_components()
    ck=torch.load(checkpoint_file,map_location='cpu',weights_only=True)
    require(all(ck[k]==summary[k] for k in ('archive_manifest_sha256','split_sha256')),
            'Checkpoint no longer matches frozen split metadata')
    ids=sorted({r['sihf_player_id'] for r in splits['train']})
    require(ids==ck['train_player_ids'],'Identity ordering differs from checkpoint')
    net=v2.make_reid_model(nn,F,models,len(ids),pretrained=False)
    net.load_state_dict(ck['model_state_dict'],strict=True)
    device=v2.device_for(torch)
    net=net.to(device).eval()
    tfm=v2.transforms_for(tfs,train=False)
    return torch, F, v2, base, splits, net, tfm, device, Dataset,DataLoader


def vectorize_crops(crops,model,transform,torch,F,device,batch_size=24):
    if not crops:return torch.empty((0,256))
    tensors=[]
    with torch.inference_mode():
        for begin in range(0,len(crops),batch_size):
            sample=torch.stack([transform(im) for im in crops[begin:begin+batch_size]])
            embeddings,_=model(sample.to(device))
            tensors.append(embeddings.detach().cpu())
    result=torch.cat(tensors,dim=0)
    require(result.shape[1]==256,'Unexpected Re-ID embedding dimension')
    return result


def load_gallery_embeddings(base,splits,archive,model,tfm,torch,F,device,Dataset,DataLoader,cap):
    gallery=base.gallery_rows(splits['train'],cap=cap)
    require(gallery, 'Gallery selection empty')
    class EmbeddingWrapper(torch.nn.Module):
        def __init__(self,net):
            super().__init__();self.net=net
        def forward(self,x):return self.net(x)[0]
    with torch.inference_mode():
        vecs=base.embeddings_for_rows(gallery,archive,EmbeddingWrapper(model),torch,
                                      DataLoader,Dataset,tfm,device)
    byid=defaultdict(list);teams={}
    for i,row in enumerate(gallery):
        pid=row['sihf_player_id'];byid[pid].append(i)
        if pid in teams:require(teams[pid]==row['team_id'],'Gallery SIHF ID has conflicting teams')
        teams[pid]=row['team_id']
    protos={pid:centroid(vecs[index],F) for pid,index in sorted(byid.items())}
    return protos,teams,len(gallery)


def bbox_center(box):
    return ((box[0]+box[2])/2.,box[3])


def displacement(box_a,box_b):
    xa,ya=bbox_center(box_a);xb,yb=bbox_center(box_b)
    return math.hypot(xa-xb,ya-yb)


def write_csv_x(path,items,fieldnames):
    with path.open('x',newline='',encoding='utf-8') as stream:
        wr=csv.DictWriter(stream,fieldnames=fieldnames,extrasaction='ignore')
        wr.writeheader();wr.writerows(items)


def preflight(args):
    tracks,meta,frames,skipped,track_csv=load_tracks(args.tracking_run,args.min_observations)
    existing=read_csv(args.tracking_run/'tracking/track_summary.csv')
    assert set(tracks).issubset({r['track_uid'] for r in existing})
    print('G06 TRACK RECONCILIATION V1 — READ-ONLY PREFLIGHT')
    print('Source run:',args.tracking_run)
    print('Tracking observations:',track_csv)
    print('Frame images:',frames)
    print('FPS:',meta.get('fps'),'| source MP4:',meta.get('source_video'))
    print('Long-enough skater tracks:',len(tracks), '| tracker listed tracks:',len(existing))
    print('Skipped:',dict(skipped))
    for uid in sorted(tracks,key=lambda id:-len(tracks[id]))[:8]:
        rows=tracks[uid]
        print(' ',uid, len(rows),'frames',rows[0]['_frame_idx'],'..',rows[-1]['_frame_idx'])
    checkpoint=args.repo/'local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt'
    require(checkpoint.is_file(),f'Missing frozen V2 checkpoint: {checkpoint}')
    require(sha(checkpoint)==EXPECTED_V2_SHA,'Frozen checkpoint checksum mismatch')
    require((args.archive/'STAGING_VERIFIED.json').is_file(),'Missing verified G01–G07 archive marker')
    require((args.repo/'scripts/reid/reid_pk_batchhard_v2.py').is_file(),'Missing existing V2 code')
    require((args.repo/'scripts/reid/reid_triplet_baseline_v1.py').is_file(),'Missing original v1 loader')
    require(not args.output.exists(),f'Output directory already exists: {args.output}')
    print('V2 checkpoint SHA-256: PASS')
    print('Will use G01–G05 gallery only; G06 frames only; NEVER opens G07 images.')
    print('Output location is new and does not exist:',args.output)
    print('STATUS: PREFLIGHT PASS — no images/models loaded, no files written')


def run(args):
    preflight(args)
    tracks,meta,frames,skipped,track_csv=load_tracks(args.tracking_run,args.min_observations)
    selected,crops,owners,votes,endbox=read_track_crops(tracks,frames,args.crops_per_track)
    require(selected, 'No valid skater track crops')
    print('Extracted in-memory crops:',len(crops),'from',len(selected),'tracks')
    torch,F,v2,base,splits,model,tfm,device,Dataset,DataLoader=start_model(args.repo,args.archive)
    print('Frozen V2 model loaded on',device,'| 256D embeddings | no training',flush=True)
    e=vectorize_crops(crops,model,tfm,torch,F,device)
    byuid=defaultdict(list)
    for i,uid in enumerate(owners):byuid[uid].append(i)
    proto={uid:centroid(e[idxs],F) for uid,idxs in byuid.items()}
    assert set(proto)==set(selected)
    gallery, gallery_team, n_ref=load_gallery_embeddings(base,splits,args.archive,model,tfm,
        torch,F,device,Dataset,DataLoader,args.gallery_cap)
    print('Cross-game G01–G05 appearance gallery:',n_ref,'reference crops,',len(gallery),'identities')
    tracks_csv=[]; registry=[]
    for uid,vec in sorted(proto.items()):
        records=tracks[uid]
        cteam=infer_team(votes[uid])
        scores=sorted(((pid,float((vec*centroid_).sum().item())) for pid,centroid_ in gallery.items()),
                      key=lambda x:(-x[1],x[0]))
        allowed=[(pid,s) for pid,s in scores if gallery_team[pid]==TEAM_TO_SIHF.get(cteam)]
        team_rank=allowed or scores
        common={
            'game':'G06','period':1,'track_uid':uid,
            'start_video_s':f"{3.+records[0]['_frame_idx']/float(meta['fps']):.3f}",
            'end_video_s':f"{3.+records[-1]['_frame_idx']/float(meta['fps']):.3f}",
            'observed_frames':len(records),'sampled_crops':len(selected[uid]),
            'color_vote_FRI':votes[uid]['FRI'],'color_vote_HCD':votes[uid]['HCD'],
            'color_vote_UNKNOWN':votes[uid]['UNKNOWN'],'predicted_team_or_UNKNOWN':cteam,
            'gallery_top1_all_teams':scores[0][0], 'gallery_top1_similarity':f'{scores[0][1]:.6f}',
            'gallery_top1_matching_predicted_team':team_rank[0][0],
            'gallery_top1_team_similarity':f'{team_rank[0][1]:.6f}',
            'gallery_top3_all_teams':';'.join(f'{pid}:{score:.4f}' for pid,score in scores[:3]),
            'gallery_top3_matching_predicted_team':';'.join(f'{pid}:{score:.4f}' for pid,score in team_rank[:3]),
        }
        tracks_csv.append(common)
        registry.append({**common,'human_verified_sihf_player_id':'','identity_status':'unassigned',
                         'verification_evidence':'','reviewer_notes':'',
                         'human_verified_jersey_number':'',
                         'human_verified_team':''})
    candidates=[]
    uid_list=sorted(proto)
    rejected_overlap=0
    for i,aa in enumerate(uid_list):
        for bb in uid_list[i+1:]:
            a=tracks[aa]; b=tracks[bb]
            sep=segment_gap((a[0]['_frame_idx'],a[-1]['_frame_idx']),
                            (b[0]['_frame_idx'],b[-1]['_frame_idx']),float(meta['fps']))
            if sep is None:
                rejected_overlap+=1
                continue
            oldend,newbegin,gap,ab=sep
            if gap>args.max_gap_seconds:continue
            earlier,later=(aa,bb) if ab else (bb,aa)
            c1=infer_team(votes[earlier]);c2=infer_team(votes[later])
            team_ok=(c1==c2 or 'UNKNOWN' in (c1,c2))
            score=float((proto[earlier]*proto[later]).sum().item())
            candidates.append({
                'game':'G06','period':1,
                'earlier_track_uid':earlier,'later_track_uid':later,
                'gap_seconds':f'{gap:.3f}',
                'cosine_similarity':f'{score:.6f}',
                'color_team_earlier':c1,'color_team_later':c2,
                'color_team_compatible_or_unknown':str(team_ok),
                'displacement_pixels':f'{displacement(endbox[earlier][1],endbox[later][0]):.1f}',
                'review_status':'unreviewed','same_physical_player':'',
                'reviewed_sihf_player_id':'','review_notes':'',
            })
    candidates.sort(key=lambda c:(c['color_team_compatible_or_unknown']!='True',
                                  -float(c['cosine_similarity']),float(c['gap_seconds']),
                                  c['earlier_track_uid'],c['later_track_uid']))
    # Preserve all candidates; do NOT implement automated merges or confidence thresholds.
    args.output.mkdir(parents=True,exist_ok=False)
    write_csv_x(args.output/'track_identity_registry_review.csv',registry,list(registry[0]))
    write_csv_x(args.output/'track_gallery_candidates.csv',tracks_csv,list(tracks_csv[0]))
    link_fields=['game','period','earlier_track_uid','later_track_uid','gap_seconds',
                 'cosine_similarity','color_team_earlier','color_team_later',
                 'color_team_compatible_or_unknown','displacement_pixels',
                 'review_status','same_physical_player','reviewed_sihf_player_id','review_notes']
    write_csv_x(args.output/'track_link_candidates_review.csv',candidates,link_fields)
    report={
        'status':'CANDIDATE_RETRIEVAL_ONLY_NOT_ACCURACY',
        'game':'G06','period':1,'video_seconds':[3,13],
        'checkpoint_sha256':sha(args.repo/'local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt'),
        'tracking_observations_sha256':sha(track_csv),
        'training_game_ids':['G01','G02','G03','G04','G05'],
        'gallery_crop_count':n_ref,'gallery_player_count':len(gallery),
        'g06_tracks_sampled':len(selected),'g06_crops_embedded':len(crops),
        'candidate_link_pairs':len(candidates),
        'temporal_overlap_pairs_excluded':rejected_overlap,
        'existing_track_ids_unchanged':True,
        'human_verified_sihf_assignments_created':0,
        'g07_images_opened':False,
        'interpretation':['Cosine is a similarity score, NOT a probability or confidence.',
          'Jersey color is a fallible suggestion; top-scorer jerseys can be atypical.',
          'Tracks may switch physical identities internally; long duration != correct identity.',
          'Track pair matching is not yet evaluated against independently verified same/different labels.',
          'Same-person simultaneous detections are not considered for linking in this conservative baseline.',
          'G01 examples belong to V2 training data and are NOT a held-out evaluation.'],
    }
    with (args.output/'run_report.json').open('x') as stream:
        json.dump(report,stream,indent=2,sort_keys=True);stream.write('\n')
    print('\nG06 TRACK RECONCILIATION EXPERIMENT — FINISHED')
    print('Tracks with appearance embeddings:',len(selected))
    print('Nonoverlap candidate track links:',len(candidates),
          '| pairs rejected for simultaneous overlap:',rejected_overlap)
    print('Proposed links with compatible/unknown color: ',
          sum(c['color_team_compatible_or_unknown']=='True' for c in candidates))
    for row in [c for c in candidates if c['color_team_compatible_or_unknown']=='True'][:10]:
        print('  ',row['earlier_track_uid'],'->',row['later_track_uid'],
              'cos=',row['cosine_similarity'],'gap_s=',row['gap_seconds'])
    for uid in ('S000:6','S000:5','S000:11'):
        r=next((r for r in tracks_csv if r['track_uid']==uid),None)
        if r:print('Track',uid,'team color',r['predicted_team_or_UNKNOWN'],
                   'gallery top 3:',r['gallery_top3_all_teams'])
    print('Persistent identity registry: ',args.output/'track_identity_registry_review.csv')
    print('Candidate fragment links: ',args.output/'track_link_candidates_review.csv')
    print('No automatic ID merges; no identity accuracy claims; no G07 images opened.')
    print('STATUS: PASS — proposal files created; human review required')


def self_test():
    # Pure-function tests; no project files, model or images.
    a=(0,30);b=(31,52);c=(25,39)
    assert segment_gap(a,b,30.) == (30,31,0.,True)
    assert segment_gap(b,a,30.) == (30,31,0.,False)
    assert segment_gap(a,c,30.) is None
    assert segment_gap((0,5),(9,14),30.)[2]==3/30
    items=[{'_frame_idx':i,'confidence':str(.5)} for i in range(24)]
    sel=select_stratified(items,6)
    assert len(sel)==6 and [s['_frame_idx'] for s in sel]==[0,4,8,12,16,20]
    assert infer_team(Counter(FRI=4,HCD=0,UNKNOWN=1))=='FRI'
    assert infer_team(Counter(FRI=1,HCD=1))=='UNKNOWN'
    print('SELF TEST PASS — chronology, overlap rejection, sampling, team abstention')


def main():
    ap=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action',choices=('preflight','run','self-test'))
    ap.add_argument('--repo',type=Path,default=Path.cwd())
    ap.add_argument('--archive',type=Path,default=DEFAULT_ARCHIVE)
    ap.add_argument('--tracking-run',type=Path,default=DEFAULT_RUN)
    ap.add_argument('--output',type=Path,default=DEFAULT_OUTPUT)
    ap.add_argument('--min-observations',type=int,default=15)
    ap.add_argument('--crops-per-track',type=int,default=6)
    ap.add_argument('--gallery-cap',type=int,default=8)
    ap.add_argument('--max-gap-seconds',type=float,default=2.0)
    args=ap.parse_args()
    args.repo=args.repo.expanduser().resolve()
    for attr in ('archive','tracking_run','output'):
        p=getattr(args,attr).expanduser()
        setattr(args,attr,p if p.is_absolute() else args.repo/p)
    if args.action=='self-test':
        self_test();return
    require(args.min_observations>=2 and 2<=args.crops_per_track<=24 and
            2<=args.gallery_cap<=24 and .1<=args.max_gap_seconds<=10.,
            'Invalid experiment limits')
    require(args.repo.is_dir(),'Repository root missing')
    require(args.tracking_run.is_dir(),'Saved G06 10-second tracking run not found')
    require(not args.output.exists(),'Output already exists: '+str(args.output))
    if args.action=='preflight':preflight(args)
    else:run(args)

if __name__=='__main__':
    main()
