#!/usr/bin/env python3
"""Score frozen G06 blind candidate rankings against HELD-OUT human on/off log.

This is deliberately separate from g06_blind_identity_rollout_v1.py, which NEVER
loads the holdout file. A candidate jersey appearing among tracklet proposals
is *not* proven to be the correct tracklet or actual skater. This script
reports only weak candidate-list availability near known entrants.

Usage (repo root):
  python ~/Downloads/G06_blind_identity_rollout_v1/g06_blind_score_v1.py
"""
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

HERE=Path(__file__).resolve().parent
TRUTH=HERE/'scoring_only/HOLDOUT_G06_on_off_events.csv'
PRED=Path('local_artifacts/reid/G06_blind_identity_rollout_v1')
TRACKS=Path('local_artifacts/reid/G06_P1_cached_player_tracklets_v1/track_observations.csv')
OUTPUT=Path('local_artifacts/reid/G06_blind_candidate_scoring_v1')


def read_csv(p):
    if not p.is_file():raise RuntimeError('Missing '+str(p))
    with p.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))

def sec(t):
    mm,ss=t.split(':');return int(mm)*60+int(ss)

def hashfile(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()

def main():
    if OUTPUT.exists():raise SystemExit('STOP: output exists, no overwrite: '+str(OUTPUT))
    if not (PRED/'COMPLETE.marker').is_file():raise SystemExit('STOP: blind predictions not complete')
    records=read_csv(PRED/'blind_tracklet_candidate_rankings.csv')
    audit=json.loads((PRED/'audit_summary.json').read_text())
    if audit['future_on_off_files_read'] is not False or audit['ground_truth_G06_probes_used'] is not False:
        raise RuntimeError('Source not confirmed blind')
    truth=read_csv(TRUTH)
    obs=read_csv(TRACKS)
    first={}
    for r in obs:
        if r['detector_class']!='player':continue
        uid=r['track_uid'];t=float(r['source_video_time_seconds'])
        first[uid]=min(t,first.get(uid,t))
    # No known identity of the new tracklet is assumed.
    enter=defaultdict(list)
    for r in truth:
        t=sec(r['Video Clock'])
        if 122<t<154 and r['On/Off']=='On':
            enter[(t,r['Team'])].append(r['Player #'])
    if set(enter)!={(133,'HCD'),(136,'HCD'),(144,'FRI')}:
        raise RuntimeError('Holdout changed; do not score against unexpected events')
    result=[]
    for (when,team), jerseys in sorted(enter.items()):
        for jersey in sorted(jerseys,key=int):
            possible=[]
            for r in records:
                if r['candidate_team']!=team or r['candidate_jersey']!=jersey:continue
                uid=r['track_uid'];t=float(r['window_start_video_seconds'])
                # A detected new tracklet is NOT proof of a new skater.
                if abs(t-when)>2.0 or abs(first.get(uid,-1000)-when)>2.0:continue
                possible.append(r)
            possible.sort(key=lambda r:(int(r['proposal_rank']),abs(float(r['window_start_video_seconds'])-when),r['track_uid']))
            top1=next((r for r in possible if int(r['proposal_rank'])==1),None)
            top3=next((r for r in possible if int(r['proposal_rank'])<=3),None)
            result.append({'team':team,'nominal_video_second':when,'logged_entry_jersey':jersey,
                'new_tracklet_top1_candidate_near_event':'YES' if top1 else 'NO',
                'new_tracklet_top3_candidate_near_event':'YES' if top3 else 'NO',
                'best_matching_tracklet':top3['track_uid'] if top3 else '',
                'best_matching_window':top3['window_start_video_seconds'] if top3 else '',
                'matching_candidate_rank':top3['proposal_rank'] if top3 else '',
                'claim':'CANDIDATE_AVAILABILITY_ONLY_NOT_PLAYER_ID_ACCURACY',
                'independent_box_identity_verified':'NO',
                'timestamp_alignment_verified':'NO'})
    report={'scoring_experiment':'G06_blind_candidate_scoring_v1',
        'prediction_sha256':hashfile(PRED/'blind_tracklet_candidate_rankings.csv'),
        'heldout_sha256':hashfile(TRUTH),
        'heldout_entries_scored':len(result),
        'top1_candidate_available_near_entry_count':sum(r['new_tracklet_top1_candidate_near_event']=='YES' for r in result),
        'top3_candidate_available_near_entry_count':sum(r['new_tracklet_top3_candidate_near_event']=='YES' for r in result),
        'scoring_time_window':[122,154],
        'limitations':['This is NOT independent player-identity accuracy or substitute-detection recall.',
            'New tracklet starts may be occlusion/camera fragmentation, not substitutions.',
            'No verified mapping from a predicted tracklet to a human-confirmed player.',
            'Manual film timestamps have not been independently aligned to reconstructed video.',
            'The 03:15 HCD #51 issue is outside this test and remains uncorrected.']}
    OUTPUT.mkdir(parents=True,exist_ok=False)
    try:
        with (OUTPUT/'heldout_entry_candidate_check.csv').open('x',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=list(result[0]),lineterminator='\n');w.writeheader();w.writerows(result)
        (OUTPUT/'audit_summary.json').write_text(json.dumps(report,indent=2)+'\n')
        (OUTPUT/'COMPLETE.marker').write_text('Held-out candidate-availability check complete. NOT identity accuracy.\n')
    except Exception:
        print('INCOMPLETE: scoring output preserved, never overwrite');raise
    print('HELD-OUT CANDIDATE-AVAILABILITY CHECK COMPLETE')
    for r in result:
        print(r['team'],r['nominal_video_second'], '#'+r['logged_entry_jersey'],
              'top1=',r['new_tracklet_top1_candidate_near_event'],
              'top3=',r['new_tracklet_top3_candidate_near_event'],
              'track=',r['best_matching_tracklet'])
    print('IMPORTANT: not identity accuracy, not confirmed substitutions')
    print('Saved:',OUTPUT)

if __name__=='__main__':main()
