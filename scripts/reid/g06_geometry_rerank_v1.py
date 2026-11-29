#!/usr/bin/env python3
"""Read-only-input G06 track-fragment geometry diagnostic.

Reads existing G06 tracking and triplet-loss candidate CSVs, computes purely
image-plane geometry/kinematics, and writes a NEW review-only experiment folder.
Preserves the verified 7->74 positive example independently from ranking.
Does NOT merge tracks, assign player IDs, mutate prior experiment outputs,
use a possession model, or access G07. Standard library only.

Usage:
  python scripts/reid/g06_geometry_rerank_v1.py self-test
  python scripts/reid/g06_geometry_rerank_v1.py preflight
  python scripts/reid/g06_geometry_rerank_v1.py run
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, statistics
from collections import defaultdict, Counter
from pathlib import Path

DEFAULT_TRACKING_RUN = Path('local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec')
DEFAULT_REID_RUN = Path('local_artifacts/reid/g06_track_reconciliation_triplet_v1')
DEFAULT_OUTPUT = Path('local_artifacts/reid/g06_track_geometry_rerank_v1')
REVIEWED_POSITIVE_PAIR = ('S000:7','S000:74')
REVIEWER_OFFICIAL_CONCERN = ('S000:49','S000:79')


def sha256(path):
    d=hashlib.sha256()
    with path.open('rb') as f:
        for x in iter(lambda:f.read(1024*1024),b''):d.update(x)
    return d.hexdigest()


def read_csv(path):
    if not path.is_file():raise RuntimeError('Missing source: '+str(path))
    with path.open(newline='',encoding='utf-8-sig') as f:
        rd=csv.DictReader(f)
        return rd.fieldnames or [],list(rd)


def check_columns(columns, required, label):
    missing=[c for c in required if c not in columns]
    if missing:raise RuntimeError(label+' missing columns: '+','.join(missing))


def load_data(track_run, reid_run):
    p=track_run/'tracking/track_observations.csv'
    q=reid_run/'track_link_candidates_review.csv'
    meta_path=track_run/'tracking/tracking_metadata.json'
    fields,obs=read_csv(p)
    check_columns(fields,('frame_index','track_uid','class_name','x1','y1','x2','y2'),str(p))
    cols,pairs=read_csv(q)
    check_columns(cols,('earlier_track_uid','later_track_uid','gap_seconds',
                        'cosine_similarity','color_team_earlier','color_team_later',
                        'color_team_compatible_or_unknown','displacement_pixels'),str(q))
    if not meta_path.is_file():raise RuntimeError('Missing tracking metadata: '+str(meta_path))
    meta=json.loads(meta_path.read_text())
    fps=float(meta.get('fps',0))
    if not (24<=fps<=60):raise RuntimeError('Unexpected FPS')
    if abs(float(meta.get('source_video_start_seconds',-1))-3)>0.1 or abs(float(meta.get('source_video_end_seconds',-1))-13)>0.1:
        raise RuntimeError('Different video interval; refuse this G06 pilot')
    tracks=defaultdict(list)
    for r in obs:
        if r['class_name'].strip().lower() != 'player':continue
        frame=int(r['frame_index'])
        b=tuple(float(r[k]) for k in ('x1','y1','x2','y2'))
        if not (0<=frame<=300 and all(map(math.isfinite,b)) and b[2]>b[0] and b[3]>b[1]):continue
        tracks[r['track_uid']].append((frame,b))
    for uid in tracks:
        tracks[uid] = sorted(dict(tracks[uid]).items())
    if not pairs:raise RuntimeError('No saved Re-ID pair candidates')
    return fps,tracks,pairs,{'tracking_csv':p,'candidate_csv':q,'meta':meta_path}


def foot(b):return ((b[0]+b[2])/2,b[3])
def box_center(b):return ((b[0]+b[2])/2,(b[1]+b[3])/2)
def diag(b):return math.hypot(b[2]-b[0],b[3]-b[1])
def area(b):return (b[2]-b[0])*(b[3]-b[1])
def dist(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])


def geometry(t1,t2,fps):
    a=t1[-1]; b=t2[0]
    if a[0]>=b[0]:raise ValueError('Track intervals overlap; no physical linking')
    delta=(b[0]-a[0])/fps
    endpoint=dist(foot(a[1]),foot(b[1]))
    normalized=endpoint/max(1.0,(diag(a[1])+diag(b[1]))/2.0)
    speed=endpoint/delta
    ratio=max(area(a[1]),area(b[1]))/min(area(a[1]),area(b[1]))
    # Extrapolation from final and initial positions; diagnostic only and especially unreliable for long gaps.
    def recent_v(tail, at_end):
        pts=(tail[-10:] if at_end else tail[:10])
        if len(pts)<2:return (0.,0.)
        first,last=pts[0],pts[-1]
        sec=(last[0]-first[0])/fps
        if sec==0:return (0.,0.)
        x0,y0=foot(first[1]);x1,y1=foot(last[1]);return ((x1-x0)/sec,(y1-y0)/sec)
    va=recent_v(t1,True);vb=recent_v(t2,False)
    pa=foot(a[1]);pb=foot(b[1])
    predicted=(pa[0]+va[0]*delta, pa[1]+va[1]*delta)
    backward=(pb[0]-vb[0]*delta,pb[1]-vb[1]*delta)
    prediction_error=dist(predicted,pb)
    backward_error=dist(backward,pa)
    return {'last_frame':a[0],'first_frame':b[0],
            'time_delta_seconds':delta,'endpoint_displacement_px':endpoint,
            'apparent_min_speed_px_per_s':speed,
            'endpoint_displacement_box_diagonals':normalized,
            'endpoint_area_ratio':ratio,
            'forward_linear_prediction_error_px':prediction_error,
            'backward_linear_prediction_error_px':backward_error}


def categorize(row,g):
    reasons=[]
    if row['color_team_compatible_or_unknown'] != 'True':reasons.append('team_color_conflict_check_special_jersey')
    if (row['earlier_track_uid'],row['later_track_uid'])==REVIEWER_OFFICIAL_CONCERN:
        reasons.append('REVIEWER_FLAGGED_POSSIBLE_REFEREE_NOT_VALID_SKATER_GT')
    # Large apparent displacement across a short span is high-risk, not a mathematically impossible move:
    # broadcast camera translation or a cut may explain some excursions.
    if g['time_delta_seconds']<=0.5 and g['apparent_min_speed_px_per_s']>900:
        reasons.append('severe_short_gap_motion_anomaly')
    elif g['time_delta_seconds']<=0.7 and g['apparent_min_speed_px_per_s']>550:
        reasons.append('moderate_short_gap_motion_anomaly')
    if g['endpoint_area_ratio']>4:reasons.append('large_box_scale_change')
    if g['time_delta_seconds']>1.0:reasons.append('long_gap_motion_prediction_unreliable')
    if not reasons:reasons=['no_geometry_red_flag']
    if any(x.startswith('REVIEWER_FLAGGED') for x in reasons):priority='review_class_before_reid'
    elif 'severe_short_gap_motion_anomaly' in reasons:priority='high_motion_risk'
    elif 'team_color_conflict_check_special_jersey' in reasons:priority='team_color_review'
    elif 'moderate_short_gap_motion_anomaly' in reasons or 'large_box_scale_change' in reasons:priority='geometry_caution'
    else:priority='geometry_plausible_review'
    return priority,';'.join(reasons)


def evaluate(track_run,reid_run,output,execute=False):
    fps,tracks,pairs,source=load_data(track_run,reid_run)
    print('G06 GEOMETRY RERANK — '+('RUN' if execute else 'READ-ONLY PREFLIGHT'))
    print('Saved pairs:',len(pairs),'| observation tracks:',len(tracks),'| FPS:',fps)
    print('Verified positive anchor: S000:7 -> S000:74 (same person, SIHF ID not confirmed)')
    print('Referee concern: S000:49 -> S000:79 (do not treat as skater match without review)')
    if output.exists():raise RuntimeError('Output exists; no overwrite: '+str(output))
    out=[]
    for rank,r in enumerate(pairs,1):
        a,b=r['earlier_track_uid'],r['later_track_uid']
        if a not in tracks or b not in tracks:raise RuntimeError(f'Pair missing tracker observations: {a},{b}')
        g=geometry(tracks[a],tracks[b],fps)
        cat,reasons=categorize(r,g)
        same='human_verified_same_physical_player' if (a,b)==REVIEWED_POSITIVE_PAIR else 'unverified'
        o={**r, **{k:f'{v:.3f}' if isinstance(v,float) else v for k,v in g.items()},
           'appearance_rank_v1':rank,'geometry_review_tier':cat,'geometry_flags':reasons,
           'external_human_review_status':same,'re_review_status':'unreviewed',
           're_review_notes':''}
        out.append(o)
    # Re-rank *review priorities*, NOT calibrated identity probabilities. No file writes in preflight.
    tier_order={'geometry_plausible_review':0,'geometry_caution':1,'team_color_review':2,
                'high_motion_risk':3,'review_class_before_reid':4}
    out.sort(key=lambda x:(tier_order[x['geometry_review_tier']],
        -float(x['cosine_similarity']),float(x['time_delta_seconds'])))
    for i,r in enumerate(out,1):r['geometry_review_rank']=i
    for r in out[:12]:
        print(f"  {r['earlier_track_uid']:8} -> {r['later_track_uid']:8} cos={float(r['cosine_similarity']):.3f} "
              f"distance={float(r['endpoint_displacement_px']):.1f}px "
              f"delta={float(r['time_delta_seconds']):.3f}s "
              f"tier={r['geometry_review_tier']}")
    if not execute:
        print('STATUS: PREFLIGHT PASS — all input files read; no output written')
        return
    output.mkdir(parents=True,exist_ok=False)
    fn=output/'geometry_reranked_track_pairs.csv'
    fields=list(out[0]);
    with fn.open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(out)
    summary={'study':'G06 P1 00:03-00:13 track reconciliation geometry screen',
        'n_candidates':len(out),'n_tracking_tracks':len(tracks),'frames_per_second':fps,
        'tiers':dict(Counter(x['geometry_review_tier'] for x in out)),
        'human_verified_positive_track_pair':['S000:7','S000:74'],
        'human_verified_stable_track':{'track_uid':'S000:6','player_id':'150352','jersey':22,'team':'FRI'},
        'high_cosine_referee_concern':['S000:49','S000:79'],
        'limitations':['Pixel displacement is camera-dependent, NOT physical rink distance.',
                       'Geometry risk tiers are uncalibrated diagnostics, NOT identity probabilities.',
                       'A referee can be classified as player; manual class review required.',
                       'No independent negative-link labels yet; no precision/recall claim.',
                       'No original tracks or SIHF identities changed.',
                       'No original video, photos, S3, FiftyOne or G07 images accessed.'],
        'source_sha256':{key:sha256(value) for key,value in source.items()}}
    with (output/'audit_summary.json').open('x',encoding='utf-8') as f:json.dump(summary,f,indent=2);f.write('\n')
    print('Output:',fn)
    print('STATUS: REVIEW CANDIDATES WRITTEN — NO IDENTITIES AUTOMATICALLY MERGED')


def self_test():
    def bb(x,y,w=30,h=60):return (x,y,x+w,y+h)
    a=[(i,bb(i*2,30)) for i in range(20)]
    near=[(24+i,bb(46+2*i,30)) for i in range(15)]
    far=[(21+i,bb(700+2*i,30)) for i in range(15)]
    gp=geometry(a,near,30);gb=geometry(a,far,30)
    assert gp['endpoint_displacement_px']<gb['endpoint_displacement_px']
    assert gp['apparent_min_speed_px_per_s']<gb['apparent_min_speed_px_per_s']
    row={'color_team_compatible_or_unknown':'True','earlier_track_uid':'S000:7','later_track_uid':'S000:74'}
    assert categorize(row,gp)[0]=='geometry_plausible_review'
    row['later_track_uid']='S000:55';assert categorize(row,gb)[0]=='high_motion_risk'
    row['earlier_track_uid']='S000:49';row['later_track_uid']='S000:79';assert categorize(row,gp)[0]=='review_class_before_reid'
    print('SELF TEST PASS — endpoint geometry, short-gap motion flag, referee-review flag')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['preflight','run','self-test'])
    p.add_argument('--tracking-run',type=Path,default=DEFAULT_TRACKING_RUN)
    p.add_argument('--reid-run',type=Path,default=DEFAULT_REID_RUN)
    p.add_argument('--output',type=Path,default=DEFAULT_OUTPUT)
    args=p.parse_args()
    if args.action=='self-test':self_test();return
    evaluate(args.tracking_run,args.reid_run,args.output,execute=args.action=='run')

if __name__=='__main__':main()
