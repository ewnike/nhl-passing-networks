#!/usr/bin/env python3
"""G06 P1 Bertschy opening faceoff 00:03–00:13, versioned non-overwriting HockeyAI detection probe.

PRE-FLIGHT: read-only. RUN: new output folder only.
No claim of puck identity, possession, passes, or validated game-clock alignment.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

VIDEO = Path('local_artifacts/flohockey/swiss_nl_2026_finals/G06/reconstructed_periods/G06_P1_normalized_v1.mp4')
MODEL = Path('local_artifacts/models/hockeyai/HockeyAI_model_weight.pt')
OUTPUT = Path('local_artifacts/possession_probe_G06_P1_Bertschy_opening_10fps_v1')
START_SECONDS = 3.0
END_SECONDS = 13.0
SOURCE_FPS = 30
SAMPLE_FPS = 10
SAMPLE_STRIDE = SOURCE_FPS // SAMPLE_FPS
FRAME_COUNT = int((END_SECONDS-START_SECONDS)*SAMPLE_FPS)
INCLUDED_NAMES = ('puck', 'player', 'goalie', 'referee')
CONFIDENCE_THRESHOLD = 0.15
IMG_SIZE = 1280


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def probe_video(video: Path):
    cp = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
        '-show_entries', 'stream=width,height,avg_frame_rate,r_frame_rate,nb_frames,time_base',
        '-show_entries', 'format=duration', '-of', 'json', str(video)],
        capture_output=True, text=True, check=True)
    info = json.loads(cp.stdout)
    streams = info.get('streams') or []
    if not streams: raise RuntimeError('No video stream in source')
    s = streams[0]
    rate = s['avg_frame_rate']
    num, den = (int(x) for x in rate.split('/'))
    fps = num/den
    duration = float(info['format']['duration'])
    if abs(fps-SOURCE_FPS) > 0.001:
        raise RuntimeError(f'Expected {SOURCE_FPS} FPS, found {fps}; stopping to avoid bad timestamps')
    if duration < END_SECONDS:
        raise RuntimeError(f'Source ends at {duration}s, before target end {END_SECONDS}s')
    if (int(s['width']), int(s['height'])) != (1920,1080):
        raise RuntimeError('Unexpected video resolution; do not assume coordinate alignment')
    return {'fps': fps, 'duration': duration, 'width': int(s['width']),
            'height': int(s['height']), 'reported_frames': s.get('nb_frames'),
            'time_base': s.get('time_base')}


def resolve_names(model):
    names = model.names
    if isinstance(names, dict):
        by_name = {str(v).strip().lower(): int(k) for k,v in names.items()}
    else:
        by_name = {str(v).strip().lower(): i for i,v in enumerate(names)}
    missing = [n for n in INCLUDED_NAMES if n not in by_name]
    if missing: raise RuntimeError(f'Model missing necessary classes: {missing}; classes={by_name}')
    return by_name


def prerequisites(verify_model=False):
    print('G06 P1 PUCK/PLAYER DETECTION — READ-ONLY PREFLIGHT')
    print('Input video:', VIDEO)
    print('Model:', MODEL)
    print('Target video time: 00:03 inclusive to 00:13 exclusive')
    print(f'Planned: {FRAME_COUNT} frames at {SAMPLE_FPS} FPS, source video {SOURCE_FPS} FPS')
    print('Output (must not exist):', OUTPUT)
    for cmd in ('ffmpeg','ffprobe'):
        if not shutil.which(cmd): raise RuntimeError(f'{cmd} not on PATH')
    for p in (VIDEO,MODEL):
        if not p.is_file(): raise FileNotFoundError(p)
    if OUTPUT.exists():
        raise FileExistsError(f'Output exists; no overwrite: {OUTPUT}')
    info = probe_video(VIDEO)
    print('Source video:', info)
    print('Source file size:', VIDEO.stat().st_size, 'bytes')
    print('Model file size:', MODEL.stat().st_size, 'bytes')
    # The model can be large and importing ultralytics is expensive: validate if installed.
    import ultralytics
    print('Ultralytics:', ultralytics.__version__)
    if verify_model:
        from ultralytics import YOLO
        model = YOLO(str(MODEL))
        by_name = resolve_names(model)
        print('Model class mapping:', {k:by_name[k] for k in INCLUDED_NAMES})
    print('Source video timestamp is NOT yet verified against manually logged game clock.')
    print('IMPORTANT: Inspect video around 00:03 and verify the opening faceoff.')
    print('PREFLIGHT PASS — original inputs read; no output written.')
    return info


def csv_writer(path: Path, fields):
    f = path.open('x', newline='', encoding='utf-8')
    w = csv.DictWriter(f, fieldnames=fields, lineterminator='\n')
    w.writeheader()
    return f,w


def extract_frames(output: Path):
    frame_dir = output/'frames'
    frame_dir.mkdir()
    # Exact every-third decoded frame, preserving the authoritative 30-FPS
    # frame index: 3660,3663,...,4617. 'select' uses 0-based source n.
    # Decode from beginning to ensure n corresponds to source frame index.
    first = int(round(START_SECONDS*SOURCE_FPS))
    last = int(round(END_SECONDS*SOURCE_FPS))-1
    filt = f"select='between(n,{first},{last})*not(mod(n-{first},{SAMPLE_STRIDE}))'"
    pattern = frame_dir/'frame_%06d.jpg'
    cmd = ['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-i',str(VIDEO),
           '-vf',filt,'-vsync','0','-q:v','2','-start_number','0',str(pattern)]
    print('Extracting exact indexed source frames...')
    subprocess.run(cmd, check=True)
    imgs = sorted(frame_dir.glob('frame_*.jpg'))
    if len(imgs) != FRAME_COUNT:
        raise RuntimeError(f'Expected {FRAME_COUNT} frames, extracted {len(imgs)}. Output left for audit, do not overwrite.')
    return imgs


def run(args):
    info = prerequisites(verify_model=True)
    if not args.confirm_source_window:
        raise RuntimeError('Must provide --confirm-source-window after inspecting P1 video 00:03–00:13; no output written.')
    from ultralytics import YOLO
    model = YOLO(str(MODEL))
    name_to_id = resolve_names(model)
    selected = [name_to_id[n] for n in INCLUDED_NAMES]
    # Atomic no-overwrite reservation, never remove or mutate existing results.
    OUTPUT.mkdir(parents=True, exist_ok=False)
    try:
        imgs = extract_frames(OUTPUT)
        all_fields = ['game','period','source_video_time_seconds','source_frame_index',
                      'sample_frame_index','image_filename','class_id','class_name','confidence',
                      'x1','y1','x2','y2','center_x','center_y','image_width','image_height']
        frame_fields = ['game','period','source_video_time_seconds','source_frame_index',
                        'sample_frame_index','image_filename','puck_candidates','player_candidates',
                        'goalie_candidates','referee_candidates','total_candidates']
        detections_file, detections = csv_writer(OUTPUT/'detections.csv',all_fields)
        puck_file, puck = csv_writer(OUTPUT/'puck_detections.csv',all_fields)
        frames_file, frames = csv_writer(OUTPUT/'frame_inventory.csv',frame_fields)
        stats = Counter()
        try:
            for i,img in enumerate(imgs):
                src_frame = int(START_SECONDS*SOURCE_FPS)+i*SAMPLE_STRIDE
                video_time = src_frame/SOURCE_FPS
                result = model.predict(source=str(img),conf=CONFIDENCE_THRESHOLD,
                              imgsz=IMG_SIZE,classes=selected,device=args.device,
                              save=False,verbose=False)[0]
                counts = Counter()
                for box in result.boxes:
                    cls = int(box.cls.item())
                    cname = str(model.names[cls]).strip().lower()
                    conf = float(box.conf.item())
                    x1,y1,x2,y2 = map(float,box.xyxy[0].tolist())
                    row = dict(game='G06',period=1,source_video_time_seconds=f'{video_time:.6f}',
                        source_frame_index=src_frame,sample_frame_index=i,image_filename=img.name,
                        class_id=cls,class_name=cname,confidence=f'{conf:.7f}',
                        x1=f'{x1:.3f}',y1=f'{y1:.3f}',x2=f'{x2:.3f}',y2=f'{y2:.3f}',
                        center_x=f'{(x1+x2)/2:.3f}',center_y=f'{(y1+y2)/2:.3f}',
                        image_width=info['width'],image_height=info['height'])
                    detections.writerow(row)
                    if cname=='puck': puck.writerow(row)
                    counts[cname] += 1
                    stats[cname] += 1
                frames.writerow(dict(game='G06',period=1,source_video_time_seconds=f'{video_time:.6f}',
                        source_frame_index=src_frame,sample_frame_index=i,image_filename=img.name,
                        puck_candidates=counts['puck'],player_candidates=counts['player'],
                        goalie_candidates=counts['goalie'],referee_candidates=counts['referee'],
                        total_candidates=sum(counts.values())))
                if (i+1)%25==0 or i+1==len(imgs):
                    print(f'{i+1}/{len(imgs)} frames | puck candidates so far: {stats["puck"]}',flush=True)
        finally:
            detections_file.close(); puck_file.close(); frames_file.close()
        summary = {
          'experiment':'G06_P1_Bertschy_puck_pilot_v1','created_utc':datetime.now(timezone.utc).isoformat(),
          'source_video':str(VIDEO),'source_video_size':VIDEO.stat().st_size,
          'source_video_mtime_ns':VIDEO.stat().st_mtime_ns,
          'model':str(MODEL),'model_size':MODEL.stat().st_size,
          'model_sha256':sha256(MODEL),
          'video_stream':info,'source_start_seconds':START_SECONDS,'source_end_seconds_exclusive':END_SECONDS,
          'sampling_fps':SAMPLE_FPS,'source_fps':SOURCE_FPS,'sampled_frames':len(imgs),
          'source_frame_mapping':'source_frame_index = 90 + sample_frame_index * 3',
          'confidence_threshold':CONFIDENCE_THRESHOLD,'imgsz':IMG_SIZE,'device':args.device,
          'class_ids':{n:name_to_id[n] for n in INCLUDED_NAMES},'detections_by_class':dict(stats),
          'frames_with_zero_puck_candidates':sum(1 for _ in []),
          'game_clock_alignment':'unverified; confirm independently before joining game-clock annotations',
          'quality_notes':['Boxes are detections, not possession or ground-truth puck labels.',
                 'Do not bridge camera cuts or replay transitions without checking source footage.',
                 'A 10 FPS sample may miss fast puck motion.']}
        with (OUTPUT/'frame_inventory.csv').open(newline='',encoding='utf-8') as f:
            inv=list(csv.DictReader(f))
        summary['frames_with_zero_puck_candidates']=sum(int(r['puck_candidates'])==0 for r in inv)
        summary['frames_with_one_or_more_puck_candidates']=len(inv)-summary['frames_with_zero_puck_candidates']
        (OUTPUT/'audit_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
        (OUTPUT/'COMPLETE.marker').write_text('Inference and CSV export complete.\n')
        print('RUN COMPLETE — all original inputs unchanged')
        print('Output:',OUTPUT)
        print('Puck candidates:',stats['puck'])
        print('Frames with >=1 puck candidate:',summary['frames_with_one_or_more_puck_candidates'])
        print('Frames with zero puck candidates:',summary['frames_with_zero_puck_candidates'])
    except Exception:
        print('RUN INCOMPLETE — output preserved for inspection; never overwrite this directory.',file=sys.stderr)
        raise


def selftest():
    assert FRAME_COUNT == 100
    assert SAMPLE_STRIDE == 3
    ids = [int(START_SECONDS*SOURCE_FPS)+i*SAMPLE_STRIDE for i in range(FRAME_COUNT)]
    assert ids[0]==90 and ids[-1]==387 and len(set(ids))==100
    assert abs(ids[-1]/30 - 12.9)<1e-9
    print('SELFTEST PASS: unique source frame indices 90–387 in 0.1-second steps; no output written')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=('preflight','run','selftest'))
    ap.add_argument('--confirm-source-window',action='store_true',
                    help='Required for run: user checked the intended scene at reconstructed-video 00:03–00:13')
    ap.add_argument('--device',default='cpu',help='Ultralytics inference device, default cpu')
    args=ap.parse_args()
    if args.action=='selftest':selftest()
    elif args.action=='preflight':prerequisites(verify_model=True)
    else:run(args)

if __name__=='__main__':main()
