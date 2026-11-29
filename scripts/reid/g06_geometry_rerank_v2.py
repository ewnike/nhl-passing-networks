#!/usr/bin/env python3
"""Read-only-input G06 track-fragment geometry diagnostic, version 2.

Reads existing G06 tracking and triplet-loss candidate CSVs, computes purely
image-plane geometry/kinematics, and writes a NEW review-only experiment folder.
Preserves the verified 7->74 same-referee pair as a skater Re-ID exclusion.
Does NOT merge tracks, assign player IDs, mutate prior experiment outputs,
use a possession model, or access G07. Standard library only.

Usage:
  python scripts/reid/g06_geometry_rerank_v2.py self-test
  python scripts/reid/g06_geometry_rerank_v2.py preflight
  python scripts/reid/g06_geometry_rerank_v2.py run
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, statistics
from collections import defaultdict, Counter
from pathlib import Path

DEFAULT_TRACKING_RUN = Path('local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec')
DEFAULT_REID_RUN = Path('local_artifacts/reid/g06_track_reconciliation_triplet_v1')
DEFAULT_OUTPUT = Path('local_artifacts/reid/g06_track_geometry_rerank_v2')
CONFIRMED_REFEREE_PAIR = ('S000:7','S000:74')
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


def scene_motion_proxy(tracks, fa, fb, skip_uids=()):
    """Median frame-to-frame visible-player flow; NOT a calibrated camera transform.

    Skater movement is mixed with camera motion. Use only as a diagnostic.
    """
    if fb <= fa:
        return {'scene_flow_dx_px': 0.0, 'scene_flow_dy_px': 0.0,
                'scene_flow_valid_fraction': 0.0, 'scene_flow_median_tracks': 0,
                'scene_flow_quality': 'unavailable'}
    skip = set(skip_uids)
    frames = defaultdict(dict)
    for uid, seq in tracks.items():
        if uid in skip: continue
        for f, box in seq:
            if fa <= f <= fb:
                frames[f][uid] = foot(box)
    dx_total = dy_total = 0.0
    num_ok = 0
    counts = []
    for f in range(fa + 1, fb + 1):
        uids = set(frames.get(f-1, {})) & set(frames.get(f, {}))
        deltas = []
        for uid in uids:
            x0,y0=frames[f-1][uid]
            x1,y1=frames[f][uid]
            # Large per-frame jumps may indicate an ID switch or scene change.
            if math.hypot(x1-x0,y1-y0) <= 125:
                deltas.append((x1-x0,y1-y0))
        if len(deltas) >= 3:
            dx_total += statistics.median(p[0] for p in deltas)
            dy_total += statistics.median(p[1] for p in deltas)
            num_ok += 1
            counts.append(len(deltas))
    total = fb-fa
    frac = num_ok/total
    quality = 'usable_proxy' if frac>=0.8 and num_ok>=3 else 'insufficient_proxy'
    return {'scene_flow_dx_px': dx_total,'scene_flow_dy_px': dy_total,
            'scene_flow_valid_fraction': frac,
            'scene_flow_median_tracks': statistics.median(counts) if counts else 0,
            'scene_flow_quality': quality}


def screen_geometry(row, g):
    """Risk tiers for human review, never a same-person decision.

    All thresholds are exploratory, in *screen pixels* and box-diagonal units;
    camera movement, zoom and rapidly moving skaters can mimic jumps.
    The decision deliberately never calls a candidate physically impossible.
    """
    reasons=[]
    color = str(row.get('color_team_compatible_or_unknown','')).lower() in ('true','1','yes')
    a,b=row['earlier_track_uid'],row['later_track_uid']
    if not color: reasons.append('team_color_conflict_check_special_jersey')
    if (a,b)==REVIEWER_OFFICIAL_CONCERN:
        reasons.append('REVIEWER_FLAGGED_POSSIBLE_OFFICIAL_check_both_tracks')
    if (a,b)==CONFIRMED_REFEREE_PAIR:
        reasons.append('CONFIRMED_SAME_REFEREE_EXCLUDE_SKATER_REID')
    delta=g['time_delta_seconds']
    diag_rate=g['endpoint_box_diagonals_per_s']
    diag_dist=g['endpoint_displacement_box_diagonals']
    speed=g['apparent_min_speed_px_per_s']
    # No special immunity for longer gaps. v1 ignored 1+ second camera-scale jumps.
    severe = ((diag_rate > 5 and diag_dist > 2.0) or diag_dist > 7.0 or
              (speed > 1200 and diag_dist > 2.0))
    substantial = ((diag_rate > 2.5 and diag_dist > 1.5) or diag_dist > 4.0 or
                   (speed > 600 and diag_dist > 1.5))
    if severe: reasons.append('severe_apparent_motion_check_camera_or_wrong_link')
    elif substantial: reasons.append('substantial_apparent_motion_check_camera_or_wrong_link')
    if g['endpoint_area_ratio'] > 4: reasons.append('large_box_scale_change')
    if delta > 1.0: reasons.append('long_gap_motion_uncertain')
    if g['scene_flow_quality'] != 'usable_proxy':
        reasons.append('insufficient_scene_flow_proxy')
    elif (severe or substantial):
        # The proxy can support a camera-motion hypothesis, not prove it.
        reasons.append('scene_flow_proxy_available_not_camera_calibration')
    if not reasons: reasons=['no_screening_red_flags_not_identity_verified']

    if (a,b)==CONFIRMED_REFEREE_PAIR:
        tier='exclude_confirmed_referee'
    elif (a,b)==REVIEWER_OFFICIAL_CONCERN:
        tier='review_object_class_first'
    elif severe: tier='severe_motion_or_camera_review'
    elif substantial: tier='substantial_motion_or_camera_review'
    elif not color: tier='team_color_review'
    elif g['endpoint_area_ratio'] > 4: tier='scale_change_review'
    elif delta>1.0 or g['scene_flow_quality']!='usable_proxy': tier='insufficient_geometry_evidence'
    else: tier='geometry_candidate_review'
    return tier,';'.join(reasons)


def enriched_geometry(t1,t2,fps,tracks,skip=()):
    g=geometry(t1,t2,fps)
    flow=scene_motion_proxy(tracks,g['last_frame'],g['first_frame'],skip)
    g.update(flow)
    g['endpoint_box_diagonals_per_s']=(
        g['endpoint_displacement_box_diagonals']/g['time_delta_seconds'])
    dx=foot(t2[0][1])[0]-foot(t1[-1][1])[0]
    dy=foot(t2[0][1])[1]-foot(t1[-1][1])[1]
    residual=math.hypot(dx-flow['scene_flow_dx_px'],dy-flow['scene_flow_dy_px'])
    g['residual_displacement_after_scene_proxy_px']=(
        residual if flow['scene_flow_quality']=='usable_proxy' else None)
    # The proxy is mixed camera + skater motion. Never use it as a hard rejection.
    return g


def evaluate(track_run,reid_run,output,execute=False):
    fps,tracks,pairs,source=load_data(track_run,reid_run)
    print('G06 GEOMETRY RERANK — '+('RUN' if execute else 'READ-ONLY PREFLIGHT'))
    print('Saved pairs:',len(pairs),'| observation tracks:',len(tracks),'| FPS:',fps)
    print('Verified same-referee pair: S000:7 -> S000:74 (exclude skater Re-ID)')
    print('Referee concern: S000:49 -> S000:79 (do not treat as skater match without review)')
    if output.exists():raise RuntimeError('Output exists; no overwrite: '+str(output))
    out=[]
    for rank,r in enumerate(pairs,1):
        a,b=r['earlier_track_uid'],r['later_track_uid']
        if a not in tracks or b not in tracks:raise RuntimeError(f'Pair missing tracker observations: {a},{b}')
        g=enriched_geometry(tracks[a],tracks[b],fps,tracks,skip=(a,b))
        cat,reasons=screen_geometry(r,g)
        same='human_verified_same_referee' if (a,b)==CONFIRMED_REFEREE_PAIR else 'unverified'
        o={**r, **{k:f'{v:.3f}' if isinstance(v,float) else ('' if v is None else v) for k,v in g.items()},
           'appearance_rank_v1':rank,'geometry_review_tier':cat,'geometry_flags':reasons,
           'external_human_review_status':same,
           'skater_reid_eligibility':('excluded_confirmed_referee' if (a,b)==CONFIRMED_REFEREE_PAIR else 'unverified'),
           're_review_status':'unreviewed',
           're_review_notes':''}
        out.append(o)
    # Re-rank *review priorities*, NOT calibrated identity probabilities. No file writes in preflight.
    tier_order={'geometry_candidate_review':0,'insufficient_geometry_evidence':1,'scale_change_review':2,
                'team_color_review':3,'substantial_motion_or_camera_review':4,
                'severe_motion_or_camera_review':5,'review_object_class_first':6,'exclude_confirmed_referee':7}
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
    summary={'study':'G06 P1 00:03-00:13 track reconciliation geometry screen v2',
        'n_candidates':len(out),'n_tracking_tracks':len(tracks),'frames_per_second':fps,
        'tiers':dict(Counter(x['geometry_review_tier'] for x in out)),
        'human_verified_same_referee_pair':['S000:7','S000:74'],
         'skater_reid_exclusion_pairs':[['S000:7','S000:74']],
        'screen_method':'version2: any-gap apparent motion flags, box-size normalization, scene-flow proxy (not homography)',
        'human_verified_stable_track':{'track_uid':'S000:6','player_id':'150352','jersey':22,'team':'FRI'},
        'high_cosine_referee_concern':['S000:49','S000:79'],
        'limitations':['Pixel displacement is camera-dependent, NOT physical rink distance.',
                       'Scene-motion proxy mixes collective skater movement with camera motion; not rink calibration.',
                       'Motion tiers flag review priority only; cannot prove different people.',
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
    near=[(64+i,bb(46+2*i,30)) for i in range(15)] # deliberate long 1.5sec gap
    far=[(65+i,bb(1900+2*i,30)) for i in range(15)]
    ref=[(i,bb(100+i,40)) for i in range(90)]
    tracks={'ref1':ref,'ref2':[(i,bb(200+i,50)) for i in range(90)],
            'ref3':[(i,bb(300+i,30)) for i in range(90)],'A':a,'B':near}
    gp=enriched_geometry(a,near,30,tracks,('A','B'))
    gf=enriched_geometry(a,far,30,tracks,('A','B'))
    assert gp['scene_flow_quality']=='usable_proxy'
    assert gp['endpoint_displacement_px']<gf['endpoint_displacement_px']
    good={'color_team_compatible_or_unknown':'True','earlier_track_uid':'S000:22','later_track_uid':'S000:34'}
    assert screen_geometry(good,gp)[0]=='insufficient_geometry_evidence'
    referee=dict(good,earlier_track_uid='S000:7',later_track_uid='S000:74')
    assert screen_geometry(referee,gp)[0]=='exclude_confirmed_referee'
    bad=dict(good,earlier_track_uid='S000:4',later_track_uid='S000:66')
    assert screen_geometry(bad,gf)[0]=='severe_motion_or_camera_review'
    official=dict(good,earlier_track_uid='S000:49',later_track_uid='S000:79')
    assert screen_geometry(official,gp)[0]=='review_object_class_first'
    print('SELF TEST PASS — motion screening, confirmed referee exclusion, official review warning')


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
