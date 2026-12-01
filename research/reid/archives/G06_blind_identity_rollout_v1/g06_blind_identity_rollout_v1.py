#!/usr/bin/env python3
"""G06 blind tracklet-level Re-ID ranking using a seed lineup, NOT future on/off events.

PRE-FLIGHT: checks local files only, writes NOTHING.
RUN: computes frozen V2 gallery and G06 tracklet crop embeddings; writes NEW output.
       NEVER loads any pilot events after the one timestamp frozen in seed_0202.json.
       Candidate IDs are proposals, NOT established track/person identity.
SELFTEST: offline logic checks, no Mac data required.

Use from nhl-passing-networks repo root:
  python ~/Downloads/G06_blind_identity_rollout_v1/g06_blind_identity_rollout_v1.py preflight
  python -u ~/Downloads/G06_blind_identity_rollout_v1/g06_blind_identity_rollout_v1.py run
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import importlib.util
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROLE_FILE = HERE / 'inputs/G06_player_linemates_roles_TOI_visual_v3.csv'
SEED_FILE = HERE / 'inputs/seed_0202.json'
TRACKS = Path('local_artifacts/reid/G06_P1_cached_player_tracklets_v1/track_observations.csv')
TRACK_AUDIT = TRACKS.parent / 'audit_summary.json'
FRAME_DIR = Path('local_artifacts/possession_probe_G06_P1_puck_10fps_v1/frames')
DETECT_AUDIT = FRAME_DIR.parent / 'audit_summary.json'
MODEL_CHECKPOINT = Path('local_artifacts/reid/reid_pk_batchhard_v2/best_model.pt')
ROSTER = Path('data/sihf/swiss_nl_2026_finals_game_rosters_v1.csv')
EVAL_SCRIPT = Path('scripts/reid/evaluate_reid_v2_g06_roster_toi_v1.py')
V2_SCRIPT = Path('scripts/reid/reid_pk_batchhard_v2.py')
BASE_SCRIPT = Path('scripts/reid/reid_triplet_baseline_v1.py')
SPLITS = Path('local_artifacts/reid/triplet_baseline_v1')
ARCHIVE = Path.home()/'Documents/nhl-research-backups/S3_staging/g01_g07_post_qc_20261126_v1'
OUTPUT = Path('local_artifacts/reid/G06_blind_identity_rollout_v1')
FPS=10
WINDOW=(122.0,154.0)
FRAME_COUNT=320
TEAM_IDS={'101151':'HCD','103138':'FRI'}
MIN_SEGMENT_OBSERVATIONS=3
EXPECTED_CHECKPOINT_SHA='e7b829adfffe1d0edbe3b10407e2171d2a59b00f9490549915b30c70f272b809'
EXPECTED_ARCHIVE_SHA='c4760bcd303208cfa8f254fc629c14c0208db2f8be597393110a902b48ee24d8'


def stop(s): raise SystemExit('STOP: '+s)
def hashfile(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(4*1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def read_csv(p):
    if not p.is_file():stop('Missing input: '+str(p))
    with p.open(newline='',encoding='utf-8-sig') as f:
        r=csv.DictReader(f)
        if not r.fieldnames:stop('Missing CSV header: '+str(p))
        return list(r),set(r.fieldnames)
def csv_out(p,rows,cols):
    with p.open('x',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=cols,lineterminator='\n',extrasaction='ignore');w.writeheader();w.writerows(rows)
def group(role):
    s=(role or '').upper().strip()
    if s.startswith(('LD','RD')):return 'D'
    if s.startswith(('LW','RW')) or (s.startswith('C') and s[1:].isdigit()):return 'F'
    if s in ('G','GOALIE'):return 'G'
    return '?'
def import_file(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    if spec is None or spec.loader is None:stop('Cannot import '+str(path))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod


def inputs(check_imgs=False):
    # Deliberately no path to the held-out human event file in this function.
    for p in (ROLE_FILE,SEED_FILE,TRACKS,TRACK_AUDIT,DETECT_AUDIT,MODEL_CHECKPOINT,ROSTER,
              EVAL_SCRIPT,V2_SCRIPT,BASE_SCRIPT):
        if not p.is_file():stop('Missing prerequisite: '+str(p))
    if not ARCHIVE.is_dir():stop('Missing preserved Re-ID archive: '+str(ARCHIVE))
    roles,_=read_csv(ROLE_FILE)
    if len(roles)!=44:stop('Expected 44 G06 roster/role rows')
    active={}
    for r in roles:
        if r['research_game_id']!='G06':stop('Unexpected game in role reference')
        if r['participation_status'].startswith('positive_'):
            team=TEAM_IDS.get(r['team_id'])
            if not team or group(r['game_line_role'])=='?':stop('Unknown team/role')
            key=r['sihf_player_id']
            if key in active:stop('Duplicate SIHF ID '+key)
            active[key]={'team':team,'jersey':str(int(r['player_number'])),
                        'role':r['game_line_role'],'group':group(r['game_line_role']),
                        'name':r['player_name'],'mates':[
                          v for v in (r['listed_linemate_1_number'],
                                      r['listed_linemate_2_number'],r['listed_partner_number']) if v],
                        'top_scorer':r['g06_postfinance_top_scorer'].upper()=='TRUE'}
    if len(active)!=38 or Counter((v['team'],v['group']) for v in active.values()) != Counter({
      ('FRI','F'):12,('FRI','D'):6,('FRI','G'):1,
      ('HCD','F'):12,('HCD','D'):6,('HCD','G'):1}):
        stop('Unexpected positive-TOI role breakdown')
    seed=json.loads(SEED_FILE.read_text())
    if seed.get('game')!='G06' or seed.get('period')!=1 or seed.get('video_time_seconds_nominal')!=122.0:
        stop('Seed metadata wrong')
    for team in ('FRI','HCD'):
        js=seed[team]
        if len(js)!=5 or len(set(js))!=5 or any(not any(
            a['team']==team and a['jersey']==j and a['group']!='G' for a in active.values()) for j in js):
            stop('Invalid initial seed '+team)
    track_audit=json.loads(TRACK_AUDIT.read_text())
    det_audit=json.loads(DETECT_AUDIT.read_text())
    if track_audit.get('experiment')!='G06_P1_cached_player_tracklets_v1':stop('Wrong track source')
    if det_audit.get('experiment')!='G06_P1_puck_probe_v1':stop('Wrong detection source')
    if (det_audit.get('source_frame_mapping'),det_audit.get('sampled_frames'),det_audit.get('sampling_fps')) != (
        'source_frame_index = 3660 + sample_frame_index * 3',320,10):stop('Unexpected frame mapping')
    track_rows,cols=read_csv(TRACKS)
    need={'track_uid','detector_class','sample_frame_index','source_video_time_seconds',
          'image_filename','source_frame_index','x1','y1','x2','y2'}
    if not need.issubset(cols):stop('Missing track columns '+str(need-cols))
    by_track=defaultdict(list)
    for r in track_rows:
        fi=int(r['sample_frame_index'])
        if not 0<=fi<320 or abs(float(r['source_video_time_seconds'])-(122+fi/10))>1e-4:
            stop('Unexpected source frame/time mapping')
        if r['image_filename']!=f'frame_{fi:06d}.jpg' or int(r['source_frame_index'])!=3660+fi*3:
            stop('Bad source filename/frame mapping')
        if r['detector_class']=='player':by_track[r['track_uid']].append(r)
    if check_imgs:
        used={int(r['sample_frame_index']) for v in by_track.values() for r in v}
        for fi in sorted(used):
            if not (FRAME_DIR/f'frame_{fi:06d}.jpg').is_file():stop('Missing source image at '+str(fi))
    return active,seed,by_track,track_rows,track_audit,det_audit


def segments(by_track):
    # One-second partitions are deliberately NOT assumed to be one identity.
    by_seg=defaultdict(list)
    for uid,obs in by_track.items():
        for r in obs:
            fi=int(r['sample_frame_index'])
            by_seg[(uid,fi//10)].append(r)
    return [(uid,sec,sorted(rows,key=lambda r:int(r['sample_frame_index'])))
            for (uid,sec),rows in sorted(by_seg.items(),key=lambda x:(x[0][1],x[0][0]))
            if len(rows)>=MIN_SEGMENT_OBSERVATIONS]


def representative(rows,max_n=3):
    if len(rows)<=max_n:return list(rows)
    ix=sorted(set(round(i*(len(rows)-1)/(max_n-1)) for i in range(max_n)))
    return [rows[i] for i in ix]


def jersey_colour(image,box):
    """Approximate central torso hue, NOT a validated team classifier."""
    import cv2
    import numpy as np
    h,w=image.shape[:2];x1,y1,x2,y2=box
    a=max(0,min(w,int(x1+.25*(x2-x1))));b=max(0,min(w,int(x1+.75*(x2-x1))))
    c=max(0,min(h,int(y1+.27*(y2-y1))));d=max(0,min(h,int(y1+.60*(y2-y1))))
    patch=image[c:d,a:b]
    if patch.shape[0]<8 or patch.shape[1]<6:return 'unknown',0.0,0.0
    hsv=cv2.cvtColor(patch,cv2.COLOR_BGR2HSV)
    H,S,V=hsv[:,:,0],hsv[:,:,1],hsv[:,:,2]
    yellow=float(np.mean((H>=15)&(H<=40)&(S>75)&(V>100)))
    dark=float(np.mean((V<100)&(S<210)))
    if yellow>=0.30 and dark<0.30:return 'HCD',yellow,dark
    if dark>=0.38 and yellow<0.10:return 'FRI',yellow,dark
    return 'unknown',yellow,dark


def score_ranking(scores,active,seed,colour_team):
    """Heuristic soft context. No team or role is taken from ground-truth crop labels."""
    present={(team,j) for team in ('HCD','FRI') for j in seed[team]}
    ranked=[]
    for pid,score in scores.items():
        p=active[pid]
        bonus=0.020 if (p['team'],p['jersey']) in present else 0.0
        # Color is imperfect; use a small soft adjustment, NEVER a hard restriction.
        color_adj=0.025 if colour_team==p['team'] else (-0.025 if colour_team in ('HCD','FRI') else 0.0)
        ranked.append((pid,float(score)+bonus+color_adj,float(score),bonus,color_adj))
    return sorted(ranked,key=lambda row:(-row[1],row[0]))


def gallery_model():
    import torch
    eval_src=import_file(EVAL_SCRIPT,'g06_blind_source_eval')
    v2=eval_src.load_module(V2_SCRIPT,'g06_blind_v2')
    base=eval_src.load_module(BASE_SCRIPT,'g06_blind_base')
    if eval_src.sha256_file(MODEL_CHECKPOINT)!=EXPECTED_CHECKPOINT_SHA:
        stop('Frozen checkpoint SHA-256 mismatch')
    opts=argparse.Namespace(baseline=BASE_SCRIPT.resolve(),splits=SPLITS.resolve(),
                            archive=ARCHIVE.resolve())
    parts,meta,base=v2.load_inputs(opts)
    if meta.get('archive_manifest_sha256')!=EXPECTED_ARCHIVE_SHA:
        stop('Frozen archive manifest SHA mismatch')
    if set(r['game_id'] for r in parts['train'])!=set(('G01','G02','G03','G04','G05')):
        stop('Training split changed')
    if set(r['game_id'] for r in parts['val'])!={'G06'}:
        stop('Validation split changed')
    t,nn,F,Dataset,DataLoader,models,transforms=v2.tensor_components()
    checkpoint=t.load(MODEL_CHECKPOINT,map_location='cpu',weights_only=True)
    train_ids=sorted({r['sihf_player_id'] for r in parts['train']})
    if checkpoint.get('train_player_ids')!=train_ids:
        stop('Frozen model identity ordering mismatch')
    if any(checkpoint.get(k)!=meta.get(k) for k in ('archive_manifest_sha256','split_sha256')):
        stop('Frozen checkpoint provenance mismatch')
    model=v2.make_reid_model(nn,F,models,num_players=len(train_ids),pretrained=False)
    model.load_state_dict(checkpoint['model_state_dict'],strict=True)
    device=v2.device_for(t)
    model=model.to(device).eval()
    transform=v2.transforms_for(transforms,train=False)
    gallery=base.gallery_rows(parts['train'],cap=int(checkpoint['gallery_cap']))
    if len(gallery)!=1045 or len({r['sihf_player_id'] for r in gallery})!=45:
        stop('Gallery size/player IDs differ from verified G06 experiment')
    class Embedder(nn.Module):
        def __init__(self,net):super().__init__();self.net=net
        def forward(self,im):return self.net(im)[0]
    print('Computing frozen V2 gallery embeddings (G01–G05 only) ...',flush=True)
    with t.inference_mode():
        gallery_embeddings=base.embeddings_for_rows(gallery,opts.archive,Embedder(model),t,
                                                    DataLoader,Dataset,transform,device)
    if not hasattr(gallery_embeddings,'detach'):
        gallery_embeddings=t.as_tensor(gallery_embeddings)
    gal=F.normalize(gallery_embeddings.to(device).float(),dim=1)
    if gal.ndim!=2 or gal.shape[0]!=len(gallery):stop('Unexpected gallery embedding shape')
    by_pid=defaultdict(list)
    for i,r in enumerate(gallery):by_pid[r['sihf_player_id']].append(i)
    return model,transform,t,F,device,gal,by_pid


def perform():
    active,seed,by_track,track_rows,track_audit,det_audit=inputs(check_imgs=True)
    if OUTPUT.exists():stop('Output already exists; no overwrite: '+str(OUTPUT))
    model,transform,torch,F,device,gal,by_pid=gallery_model()
    keys=segments(by_track)
    print(f'G06 BLIND V1: {len(keys)} one-second tracklet segments (>=3 observations each)',flush=True)
    from PIL import Image
    import cv2
    import numpy as np
    crops=[];meta=[];img_cache={}
    for uid,sec,obs in keys:
        for row in representative(obs):
            fi=int(row['sample_frame_index'])
            if fi not in img_cache:
                img=cv2.imread(str(FRAME_DIR/f'frame_{fi:06d}.jpg'))
                if img is None:stop('Cannot read source image frame '+str(fi))
                img_cache[fi]=img
            im=img_cache[fi]
            x1,y1,x2,y2=(float(row[k]) for k in ('x1','y1','x2','y2'))
            box=(x1,y1,x2,y2)
            h,w=im.shape[:2]
            pad=.04*max(y2-y1,x2-x1)
            left=max(0,int(x1-pad));top=max(0,int(y1-pad));right=min(w,int(x2+pad));bottom=min(h,int(y2+pad))
            if right-left<12 or bottom-top<15:continue
            crop=Image.fromarray(cv2.cvtColor(im[top:bottom,left:right],cv2.COLOR_BGR2RGB))
            tensor=transform(crop)
            if not hasattr(tensor,'shape') or len(tensor.shape)!=3:
                stop('Frozen model transformation returned unexpected shape')
            cteam,yellow,dark=jersey_colour(im,box)
            crops.append(tensor)
            meta.append((uid,sec,fi,cteam,yellow,dark))
    if not crops:stop('No valid tracklet crops')
    # Bounded batches; gallery input and weights remain frozen.
    embeddings=[]
    batch=32
    for i in range(0,len(crops),batch):
        with torch.inference_mode():
            output=model(torch.stack(crops[i:i+batch]).to(device))[0]
            output=F.normalize(output.float(),dim=1)
            embeddings.append(output.detach().cpu())
        if i and i % 320==0:print(f'Embedded {i}/{len(crops)} crops',flush=True)
    em=torch.cat(embeddings,dim=0).to(device)
    matrix=(em@gal.T).detach().cpu().numpy()
    by_segment=defaultdict(list)
    for idx,(uid,sec,fi,team,yellow,dark) in enumerate(meta):
        by_segment[(uid,sec)].append((matrix[idx],team,yellow,dark))
    # Derived from the 38 G06 participating identities only.
    rankings=[]
    for (uid,sec),rows in sorted(by_segment.items(),key=lambda x:(x[0][1],x[0][0])):
        score_by_pid={}
        for pid,indices in by_pid.items():
            if pid not in active:continue
            cand=[]
            for scores,*_ in rows:
                a=sorted((float(scores[ix]) for ix in indices),reverse=True)
                cand.append(sum(a[:min(3,len(a))])/min(3,len(a)))
            score_by_pid[pid]=sum(cand)/len(cand)
        # Use only measured jersey pixels, NOT any true G06 crop team/role labels.
        labels=[r[1] for r in rows if r[1]!='unknown']
        label=Counter(labels).most_common(1)[0][0] if len(labels)>=2 and Counter(labels).most_common(1)[0][1]>len(labels)/2 else 'unknown'
        ordered=score_ranking(score_by_pid,active,seed,label)
        raw=sorted(score_by_pid,key=lambda p:(-score_by_pid[p],p))
        for rank, rec in enumerate(ordered[:5],1):
            pid,score,visual,seed_bonus,color_bonus=rec
            p=active[pid]
            rankings.append({'game':'G06','period':1,'track_uid':uid,
                'source_second':122+sec,'window_start_video_seconds':f'{122+sec:.1f}',
                'team_color_hint':label,'team_color_hint_is_verified':'NO',
                'proposal_rank':rank,'candidate_sihf_id':pid,'candidate_team':p['team'],
                'candidate_jersey':p['jersey'],'candidate_name':p['name'],
                'candidate_role_group':p['group'],'candidate_game_role':p['role'],
                'frozen_visual_similarity':f'{visual:.6f}',
                'seed_roster_bonus_heuristic':f'{seed_bonus:.3f}',
                'color_bonus_heuristic':f'{color_bonus:.3f}',
                'contextual_score_uncalibrated':f'{score:.6f}',
                'raw_visual_top1_sihf_id':raw[0],
                'n_crops_in_segment':len(rows),
                'physical_identity_confirmed':'NO','future_lineup_used':'NO'})
    top1=[r for r in rankings if r['proposal_rank']==1]
    groups=defaultdict(list)
    for r in top1:groups[r['track_uid']].append(r)
    alerts=[]
    for uid,seg in groups.items():
        for first,next_ in zip(seg,seg[1:]):
            if int(next_['source_second'])-int(first['source_second'])!=1:continue
            if first['candidate_sihf_id']!=next_['candidate_sihf_id']:
                alerts.append({'track_uid':uid,'source_second':next_['source_second'],
                    'from_candidate':first['candidate_sihf_id'],'to_candidate':next_['candidate_sihf_id'],
                    'type':'CANDIDATE_CHANGE_REVIEW_NOT_SUBSTITUTION',
                    'reason':'within-track appearance ranking changed; could be occlusion or model noise'})
    # No confirmed on/off changes are created by tracklet start/end.
    result={'experiment':'G06_blind_identity_rollout_v1','created_utc':datetime.now(timezone.utc).isoformat(),
        'frozen_checkpoint_sha256':hashfile(MODEL_CHECKPOINT),
        'role_reference_sha256':hashfile(ROLE_FILE),'seed_sha256':hashfile(SEED_FILE),
        'track_observations_sha256':hashfile(TRACKS),
        'source_time_window':[122,154],'sample_fps':10,
        'seed_only_teams':seed['HCD']+seed['FRI'],
        'future_on_off_files_read':False,'ground_truth_G06_probes_used':False,
        'n_ranked_tracklet_seconds':len(by_segment),'n_tracklets_ranked':len(set(x[0] for x in by_segment)),
        'n_crop_embeddings':len(crops),'n_unverified_candidate_rank_rows':len(rankings),
        'n_within_track_rank_change_alerts':len(alerts),
        'official_shift_prediction_count':0,
        'limitations':['No independently verified jersey-to-bounding-box seed map',
           'Role of an unknown box is not independently identified; role is only a property of each proposed candidate',
           'Uniform team-color cue is a heuristic, not a validated team classifier',
           'No entries/exits inferred from tracklet starts/stops',
           'No true identity-accuracy claim until independently verified box/person labels exist',
           'Source-video / handwritten log film-time alignment is not yet independently verified',
           'Candidate rankings over fragmented tracks may contain switches (T10:0005 has one known switch)',
           'No future lineup entries are supplied to the predictor']}
    if OUTPUT.exists():stop('Output became occupied; no overwrite: '+str(OUTPUT))
    OUTPUT.mkdir(parents=True,exist_ok=False)
    try:
        csv_out(OUTPUT/'blind_tracklet_candidate_rankings.csv',rankings,list(rankings[0]) if rankings else [])
        csv_out(OUTPUT/'within_track_identity_warning_cues.csv',alerts,
                ['track_uid','source_second','from_candidate','to_candidate','type','reason'])
        (OUTPUT/'audit_summary.json').write_text(json.dumps(result,indent=2)+'\n')
        (OUTPUT/'COMPLETE.marker').write_text('G06 blind rankings frozen; no future on/off data read.\n')
    except Exception:
        print('INCOMPLETE RUN: output preserved; do not overwrite')
        raise
    print('BLIND RANKING RUN COMPLETE — no future lineups or oracle G06 probes read')
    print('Ranked tracklet-seconds:',len(by_segment))
    print('Unique provisional tracklets ranked:',result['n_tracklets_ranked'])
    print('Candidate-ranking rows:',len(rankings))
    print('Within-track identity warning cues:',len(alerts))
    print('No substitutes confirmed; no player identity automatically assigned.')
    print('Saved:',OUTPUT)


def selftest():
    act={'x':dict(team='HCD',jersey='6'), 'y':dict(team='HCD',jersey='90'),
         'z':dict(team='FRI',jersey='23')}
    seed={'HCD':['6'],'FRI':['23']}
    ranks=score_ranking({'x':.5,'y':.51,'z':.3},act,seed,'unknown')
    assert ranks[0][0]=='x' # known seed nudges a close ranking
    assert group('LD2')=='D' and group('C3')=='F' and group('RW1')=='F'
    assert [x['sample_frame_index'] for x in representative([
        {'sample_frame_index':str(i)} for i in range(20)])]==['0','10','19']
    artificial={'T10:XYZ':[{'sample_frame_index':str(i)} for i in range(20)]}
    assert len(segments(artificial))==2
    print('SELFTEST PASS — ranking priors, segmentation, role handling, no hidden future-lineup read')


def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('action',choices=('preflight','run','selftest'))
    args=a.parse_args()
    if args.action=='selftest':return selftest()
    active,seed,by_track,track_rows,track_audit,det_audit=inputs(check_imgs=False)
    if OUTPUT.exists():stop('Output already exists; no overwrite: '+str(OUTPUT))
    print('G06 BLIND IDENTITY ROLLOUT V1 — '+args.action.upper())
    print('Seed: 02:02; HCD '+', '.join(seed['HCD'])+' | FRI '+', '.join(seed['FRI']))
    print('G06 active player identities:',len(active),'| provisional skater tracklets:',len(by_track))
    print('Tracklet-seconds >=3 observations:',len(segments(by_track)))
    print('No future on/off entries, annotated team/role or crop SIHF IDs read by predictor.')
    if args.action=='preflight':
        print('PREFLIGHT PASS — no output files written')
        return
    return perform()

if __name__=='__main__':main()
