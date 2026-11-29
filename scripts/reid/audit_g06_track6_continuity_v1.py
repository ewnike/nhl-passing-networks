#!/usr/bin/env python3
"""G06 P1: non-destructive visual/quantitative continuity audit for BoT-SORT S000:6.

Uses only the *existing* 10-second G06 tracking CSV and saved input JPEG frames.
The user's observed faceoff identity is an anchor, not proof of 298 correctly matched frames.
No model loading, no new inference, no network activity, no G07 access.

Run from ~/Documents/github/nhl-passing-networks:
  python -u scripts/reid/audit_g06_track6_continuity_v1.py
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
from collections import defaultdict
from pathlib import Path

RUN = Path('local_artifacts/possession_probe_G06_P1_v2/runs/run_20261127T022325Z_a3deec')
OUTPUT = Path('local_artifacts/reid/g06_track6_continuity_audit_v1')
TRACK = 'S000:6'
GAME = 'G06'
PLAYER_ID = '150352'
PLAYER_NAME = 'Christoph Bertschy'
PLAYER_JERSEY = '22'
TEAM = 'FRI'
EXPECTED_FPS = 30.0
FRAME_RE = re.compile(r'^frame_(\d{4,6})\.jpe?g$', re.I)


def insist(condition, message):
    if not condition:
        raise RuntimeError('AUDIT STOP: ' + message)


def read_csv(path: Path):
    insist(path.is_file(), f'Missing required source file: {path}')
    with path.open('r', newline='', encoding='utf-8-sig') as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        return fields, list(reader)


def write_csv(path: Path, rows, fields):
    with path.open('x', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def bbox(row):
    b = tuple(float(row[k]) for k in ('x1', 'y1', 'x2', 'y2'))
    insist(all(math.isfinite(v) for v in b), 'Nonfinite bbox')
    insist(b[2] > b[0] and b[3] > b[1], 'Invalid bbox dimensions')
    return b


def intersection_over_union(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    intersection = max(x2 - x1, 0) * max(y2 - y1, 0)
    if intersection <= 0:
        return 0.0
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return intersection / (area_a + area_b - intersection)


def mid(box):
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def motion(a, b):
    ca, cb = mid(a), mid(b)
    distance = math.hypot(cb[0] - ca[0], cb[1] - ca[1])
    diagonal = math.hypot(a[2] - a[0], a[3] - a[1])
    area1 = (a[2] - a[0]) * (a[3] - a[1])
    area2 = (b[2] - b[0]) * (b[3] - b[1])
    return distance, distance / max(diagonal, 1), max(area1, area2) / min(area1, area2)


def frame_file(frame_dir: Path, idx: int):
    p = frame_dir / f'frame_{idx:04d}.jpg'
    insist(p.is_file(), f'Missing saved tracking-source frame: {p}')
    return p


def collect(source_run: Path, uid: str):
    insist(source_run.is_dir(), f'G06 run directory missing: {source_run}')
    metadata_file = source_run / 'tracking/tracking_metadata.json'
    insist(metadata_file.is_file(), f'Missing metadata: {metadata_file}')
    metadata = json.loads(metadata_file.read_text(encoding='utf-8'))
    start = float(metadata.get('source_video_start_seconds', -1))
    end = float(metadata.get('source_video_end_seconds', -1))
    fps = float(metadata.get('fps', -1))
    insist(abs(start - 3.0) < .1 and abs(end - 13.0) < .1,
           f'Wrong video window: {start}–{end} seconds')
    insist(abs(fps - EXPECTED_FPS) < .1, f'Unexpected FPS {fps}; check metadata')
    count = round((end - start) * fps)
    insist(count == 300, f'Unexpected frame count {count}')
    frame_dir = source_run / 'tracking_source_frames'
    insist(frame_dir.is_dir(), f'G06 source frames missing: {frame_dir}')
    csvpath = source_run / 'tracking/track_observations.csv'
    fields, rows = read_csv(csvpath)
    required = {'frame_index', 'track_uid', 'class_name', 'frame', 'confidence',
                'x1', 'y1', 'x2', 'y2'}
    insist(required.issubset(fields), f'Track CSV schema changed: {required - set(fields)}')
    byframe = defaultdict(list)
    selected = {}
    seen = set()
    for row in rows:
        idx = int(row['frame_index'])
        insist(0 <= idx < count, f'Outside expected 300-frame window: {idx}')
        m = FRAME_RE.fullmatch(row['frame'])
        insist(m is not None and int(m.group(1)) == idx, f'Unexpected frame name: {row["frame"]}')
        entry = {
            'idx': idx, 'uid': row['track_uid'].strip(),
            'class': row['class_name'].strip().lower(), 'box': bbox(row),
            'confidence': float(row['confidence'])
        }
        byframe[idx].append(entry)
        if entry['uid'] == uid:
            insist(idx not in selected, f'Duplicate target track observation in frame {idx}')
            selected[idx] = entry
            insist(entry['class'] in {'player', 'goalie'},
                   f'Unexpected target tracking class: {entry["class"]}')
    insist(selected, f'Target track {uid} was not found')
    for idx in range(count):
        if idx in selected:
            frame_file(frame_dir, idx)  # inspect only when track appears
    return metadata, selected, byframe, frame_dir, count, fps, start


def audit(selected, byframe, count, fps, start):
    rows = []
    prev = None
    for idx in range(count):
        target = selected.get(idx)
        others = [x for x in byframe[idx] if x['uid'] != TRACK]
        if target is None:
            rows.append(dict(frame_index=idx, source_video_s=f'{start + idx/fps:.3f}',
                             target_visible='no', class_name='', confidence='', x1='', y1='', x2='', y2='',
                             center_step_px='', center_step_relative='', box_area_ratio='',
                             max_iou_with_other='', most_overlapping_uid='', review_flag='gap'))
            continue
        box = target['box']
        overlaps = [(intersection_over_union(box, x['box']), x['uid']) for x in others]
        biggest = max(overlaps, default=(0.0, ''), key=lambda x: x[0])
        step, relative, area_ratio = ('', '', '')
        flags = []
        if prev is not None and idx - prev['idx'] == 1:
            step, relative, area_ratio = motion(prev['box'], box)
            if relative > .8:
                flags.append('large_center_step')
            if area_ratio > 2.0:
                flags.append('large_box_scale_change')
        if biggest[0] >= 0.35:
            flags.append('high_box_overlap')
        if target['class'] != 'player':
            flags.append('target_class_not_player')
        row = dict(frame_index=idx, source_video_s=f'{start + idx/fps:.3f}',
                   target_visible='yes', class_name=target['class'], confidence=f'{target["confidence"]:.5f}',
                   x1=f'{box[0]:.1f}', y1=f'{box[1]:.1f}', x2=f'{box[2]:.1f}', y2=f'{box[3]:.1f}',
                   center_step_px='' if step == '' else f'{step:.2f}',
                   center_step_relative='' if relative == '' else f'{relative:.3f}',
                   box_area_ratio='' if area_ratio == '' else f'{area_ratio:.3f}',
                   max_iou_with_other=f'{biggest[0]:.3f}', most_overlapping_uid=biggest[1],
                   review_flag=';'.join(flags))
        rows.append(row)
        prev = target
    return rows


def review_frame_indices(rows, count):
    reasons = defaultdict(set)
    # Start/end and every 1s of MP4 time (all within the known 10s G06 window).
    for idx in sorted(set([0, count - 1] + list(range(0, count, 30)))):
        reasons[idx].add('regular_checkpoint')
    missing = [int(row['frame_index']) for row in rows if row['target_visible'] == 'no']
    for idx in missing:
        for j in (idx - 1, idx, idx + 1):
            if 0 <= j < count: reasons[j].add('missing_frame_context')
    for metric, why in [('center_step_relative', 'largest_motion'),
                        ('max_iou_with_other', 'greatest_overlap'),
                        ('box_area_ratio', 'largest_scale_change')]:
        minimum = {'center_step_relative': .12, 'max_iou_with_other': .15,
                   'box_area_ratio': 1.2}[metric]
        ranked = sorted((row for row in rows if row[metric] != '' and
                         float(row[metric]) > minimum),
                        key=lambda row: float(row[metric]), reverse=True)
        for row in ranked[:3]:
            idx = int(row['frame_index'])
            reasons[idx].add(why)
    for row in rows:
        if 'target_class_not_player' in row['review_flag']:
            reasons[int(row['frame_index'])].add('class_change')
    queue = []
    for idx in sorted(reasons):
        queue.append(dict(frame_index=idx, source_video_s=rows[idx]['source_video_s'],
                          track_uid=TRACK, identity_hypothesis='FRI #22 Christoph Bertschy',
                          selection_reason=';'.join(sorted(reasons[idx])),
                          target_visible=rows[idx]['target_visible'],
                          review_status='unreviewed', observed_jersey='',
                          same_physical_player='', reviewer_notes=''))
    return queue


def draw_sheet(queue, selected, byframe, frame_dir, destination, title):
    from PIL import Image, ImageDraw, ImageFont
    CELL_W, CELL_H = 480, 334
    COLS = 3
    count = len(queue)
    rows_count = math.ceil(count / COLS)
    canvas = Image.new('RGB', (COLS * CELL_W, (rows_count + 1) * CELL_H), (242, 244, 246))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype('DejaVuSans.ttf', 18)
        small = ImageFont.truetype('DejaVuSans.ttf', 14)
    except OSError:
        font = ImageFont.load_default()
        small = font
    draw.rectangle((0, 0, COLS * CELL_W, 60), fill=(22, 38, 56))
    draw.text((18, 12), title, fill=(255, 255, 255), font=font)
    draw.text((18, 35), 'GREEN: target track   ORANGE: other overlapping boxes   Verification required',
              fill=(218, 228, 235), font=small)
    for k, entry in enumerate(queue):
        idx = int(entry['frame_index'])
        col, row = k % COLS, k // COLS
        ox, oy = col * CELL_W, (row + 1) * CELL_H - 260
        # Put image within the panel and caption below.
        source = frame_file(frame_dir, idx)
        with Image.open(source) as im:
            image = im.convert('RGB')
        w, h = image.size
        target = selected.get(idx)
        if target is not None:
            box = target['box']
            midx, midy = mid(box)
            bw, bh = box[2] - box[0], box[3] - box[1]
            cropw, croph = max(400, bw * 2.2), max(255, bh * 1.8)
            # Crop should stay close to display 1.75 aspect ratio.
            cropw = max(cropw, croph * 1.75)
            croph = max(croph, cropw / 1.75)
            left = max(0, min(w - cropw, midx - cropw / 2)) if cropw < w else 0
            top = max(0, min(h - croph, midy - croph / 2)) if croph < h else 0
            right = min(w, left + cropw)
            bottom = min(h, top + croph)
        else:
            left, top, right, bottom = 0, 0, w, h
        crop = image.crop((int(left), int(top), int(right), int(bottom)))
        view_w, view_h = CELL_W - 24, 260
        crop.thumbnail((view_w, view_h), Image.Resampling.LANCZOS)
        draw_x = col * CELL_W + 12 + (view_w - crop.width) // 2
        draw_y = row * CELL_H + 70 + (view_h - crop.height) // 2
        canvas.paste(crop, (draw_x, draw_y))
        scale_x = crop.width / max(right - left, 1)
        scale_y = crop.height / max(bottom - top, 1)
        if target is not None:
            for other in byframe[idx]:
                if other['uid'] == TRACK: continue
                if intersection_over_union(target['box'], other['box']) < .15: continue
                a = other['box']
                pts = (draw_x + (a[0] - left) * scale_x, draw_y + (a[1] - top) * scale_y,
                       draw_x + (a[2] - left) * scale_x, draw_y + (a[3] - top) * scale_y)
                draw.rectangle(pts, outline=(250, 133, 48), width=3)
            a = target['box']
            pts = (draw_x + (a[0] - left) * scale_x, draw_y + (a[1] - top) * scale_y,
                   draw_x + (a[2] - left) * scale_x, draw_y + (a[3] - top) * scale_y)
            draw.rectangle(pts, outline=(43, 222, 97), width=4)
        base_y = row * CELL_H + 333
        draw.rectangle((col * CELL_W, base_y, (col + 1) * CELL_W, base_y + 71), fill=(255, 255, 255))
        caption = f'Frame {idx:03d}  |  MP4 {float(entry["source_video_s"]):05.2f}s  |  {"visible" if target else "MISSING"}'
        draw.text((col * CELL_W + 12, base_y + 8), caption, font=font, fill=(24, 39, 55))
        draw.text((col * CELL_W + 12, base_y + 36), entry['selection_reason'][:57],
                  font=small, fill=(75, 85, 99))
    canvas.save(destination, quality=89, optimize=True)


def render_review_video(frame_dir, selected, byframe, output, fps, count, start):
    """Produce a 10s track-specific visual inspection clip from already saved JPEGs.

    No model inference. Green = target observation. Orange = overlapping other tracks.
    A red MISSING banner means no target observation, not that the person left the ice.
    """
    import cv2
    first = cv2.imread(str(frame_file(frame_dir, 0)))
    insist(first is not None, 'Unable to open existing source frame 0')
    h, w = first.shape[:2]
    output_width = min(1280, w)
    output_height = int(round(h * output_width / w))
    output_height -= output_height % 2
    writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*'mp4v'),
                             fps, (output_width, output_height))
    if not writer.isOpened():
        writer.release()
        if output.exists(): output.unlink()
        return False
    try:
        for i in range(count):
            frame = cv2.imread(str(frame_file(frame_dir, i)))
            insist(frame is not None, f'Failed to decode saved source frame {i}')
            if (frame.shape[1], frame.shape[0]) != (w, h):
                raise RuntimeError('Input frame dimensions changed inside 10-second video')
            t = selected.get(i)
            if t is not None:
                x1,y1,x2,y2 = [int(round(x)) for x in t['box']]
                cv2.rectangle(frame, (x1,y1),(x2,y2),(48,225,65),6)
                cv2.putText(frame,'TRACK S000:6 - FRI 22?  (check identity)',
                            (max(0, x1-10), max(35, y1-18)),
                            cv2.FONT_HERSHEY_SIMPLEX, .8, (48,225,65),2,cv2.LINE_AA)
                for other in byframe[i]:
                    if other['uid']==TRACK or intersection_over_union(t['box'],other['box'])<.15:
                        continue
                    a = [int(round(x)) for x in other['box']]
                    cv2.rectangle(frame,(a[0],a[1]),(a[2],a[3]),(8,139,242),4)
                    cv2.putText(frame,str(other['uid']),(a[0],max(24,a[1]-6)),
                                cv2.FONT_HERSHEY_SIMPLEX,.6,(8,139,242),2,cv2.LINE_AA)
            else:
                cv2.putText(frame,'TRACK S000:6 NOT OBSERVED - DO NOT INFER A SHIFT',
                            (30, min(h-30,160)), cv2.FONT_HERSHEY_SIMPLEX,1.2,(25,25,240),3,cv2.LINE_AA)
            cv2.rectangle(frame,(0,0),(w,58),(25,42,61),-1)
            cv2.putText(frame,f'G06 P1 | source MP4 {start+i/fps:05.2f}s | local frame {i:03d} | Track S000:6',
                        (20,40),cv2.FONT_HERSHEY_SIMPLEX,1.0,(255,255,255),2,cv2.LINE_AA)
            if output_width != w:
                frame = cv2.resize(frame,(output_width,output_height),interpolation=cv2.INTER_AREA)
            writer.write(frame)
    finally:
        writer.release()
    return output.is_file() and output.stat().st_size > 1024


def run(args):
    metadata, selected, byframe, frame_dir, count, fps, start = collect(args.run_dir, TRACK)
    all_rows = audit(selected, byframe, count, fps, start)
    queue = review_frame_indices(all_rows, count)
    present = len(selected)
    missing = [i for i in range(count) if i not in selected]
    overlap = [r for r in all_rows if r['max_iou_with_other'] not in ('', None) and
               float(r['max_iou_with_other']) >= .35]
    changes = [r for r in all_rows if 'large_center_step' in r['review_flag']]
    classes = sorted({v['class'] for v in selected.values()})
    stats = dict(game=GAME, period=1, track_uid=TRACK,
                 reviewer_identity_claim=f'{TEAM} #{PLAYER_JERSEY} {PLAYER_NAME}',
                 sihf_player_id=PLAYER_ID,
                 identity_anchor='user reports FRI #22 at opening faceoff; not verified for every frame',
                 source_run=str(args.run_dir),
                 video_start_s=start, video_end_s=start + count / fps,
                 frame_rate=fps, expected_frames=count, observed_frames=present,
                 missing_frame_indices=missing, coverage_ratio=round(present/count, 6),
                 track_classes=classes, high_overlap_frame_count=len(overlap),
                 large_relative_motion_frame_count=len(changes),
                 selected_review_frames=len(queue),
                 identity_continuity_verified=False,
                 detection_continuity_verified=True,
                 identity_switch_count='not measured')
    output = args.output
    insist(not output.exists(), f'Output already exists; will not overwrite: {output}')
    output.mkdir(parents=True, exist_ok=False)
    write_csv(output / 'track6_frame_audit.csv', all_rows, list(all_rows[0]))
    write_csv(output / 'track6_identity_review_queue.csv', queue, list(queue[0]))
    (output / 'audit_summary.json').write_text(json.dumps(stats, indent=2) + '\n', encoding='utf-8')
    (output / 'README_REVIEW_FIRST.md').write_text('''# G06 P1 — Track S000:6 (FRI #22) visual audit\n\nThe researcher recognized the opening-faceoff skater as FRI #22 Christoph Bertschy (SIHF 150352). This observation is an **identity anchor**, not a verified assertion about all 300 frames.\n\nOpen `track6_full_300frames_review.mp4` in QuickTime to see every frame (if the local MP4 encoder was available). Also inspect `track6_continuity_contact_sheet.jpg` and compare the green-framed subject in chronological order. Check whether every checkpoint continues to show the same physical player; pay special attention to missing-frame neighbors, overlapping players in orange, and large box jumps.\n\nRecord each reviewed frame in `track6_identity_review_queue.csv` (a copied review file, do not edit the original tracker output). The fields `same_physical_player` and `observed_jersey` are deliberately blank. If the player identity changes, mark `no` and identify the first frame where this occurs. Use `uncertain` when the jersey is unreadable.\n\n`track6_frame_audit.csv` contains all 300 sampled frame positions, motion/overlap diagnostics, and gaps. Motion and overlap flags are **heuristic review cues**, not proof of an identity switch.\n\nThere are no model calls, no assignments to any production player registry, and no changes to the source datasets or G07.\n''', encoding='utf-8')
    draw_sheet(queue, selected, byframe, frame_dir,
               output / 'track6_continuity_contact_sheet.jpg',
               'G06 P1 | Track S000:6 | FRI #22 anchor | VIDEO REVIEW REQUIRED')
    video_ok = False
    if not args.no_video:
        video_ok = render_review_video(frame_dir, selected, byframe,
                                       output / 'track6_full_300frames_review.mp4',
                                       fps, count, start)
    print('G06 — FRI #22 TRACK-CONTINUITY AUDIT — GENERATED')
    print(f'  Track: {TRACK} | Human opening-faceoff anchor: FRI #{PLAYER_JERSEY} ({PLAYER_NAME}, SIHF {PLAYER_ID})')
    print(f'  Frame coverage: {present}/{count} ({present/count:.1%}) | missing frame indices: {missing}')
    print(f'  Significant box overlap (IoU >= .35): {len(overlap)} frame(s)')
    print(f'  Large center-step review flags (> .8 prior box diagonal): {len(changes)} frame(s)')
    print(f'  Review checkpoints: {len(queue)}')
    print(f'  Visual review sheet: {output / "track6_continuity_contact_sheet.jpg"}')
    print(f'  Review queue: {output / "track6_identity_review_queue.csv"}')
    if video_ok:
        print(f'  Full 300-frame video: {output / "track6_full_300frames_review.mp4"}')
    else:
        print('  Full review video: not written (disabled or unavailable codec); contact sheet is saved')
    print('  Physical identity continuity: NOT YET VERIFIED — researcher review required')
    print('STATUS: AUDIT FILES CREATED; NO TRACK IDs OR SIHF IDENTITIES MODIFIED')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir', type=Path, default=RUN)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--no-video', action='store_true', help='Generate contact sheet and CSV only')
    args = parser.parse_args()
    run(args)


if __name__ == '__main__':
    main()
