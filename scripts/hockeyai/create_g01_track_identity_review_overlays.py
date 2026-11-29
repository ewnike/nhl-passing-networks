#!/usr/bin/env python3
"""Experiment 06D4: read-only, collision-reduced track review overlays.

Run from the nhl-passing-networks repository root. Requires opencv-python.
Original frames and Stage 6D3 tracking outputs are never modified.
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

import cv2

BASE = Path('local_artifacts/flohockey/swiss_nl_2026_finals/G01/frames/P1_experiment_06d_300_330')
TRACKS = Path('local_artifacts/hockeyai_test/swiss_nl_2026_finals/G01/experiment_06/stage_6d/camera_cut_aware_baseline/track_observations.csv')
OUTPUT = Path('local_artifacts/hockeyai_test/swiss_nl_2026_finals/G01/experiment_06/stage_6d/identity_validation/track_review_overlays')
COLORS = {'player': (180, 70, 25), 'goalie': (40, 175, 55)}  # OpenCV BGR


def parse_frames(spec):
    frames = set()
    for token in spec.split(','):
        token = token.strip()
        if '-' in token:
            start, end = map(int, token.split('-', 1))
            if start > end:
                raise ValueError(f'Invalid frame range: {token}')
            frames.update(range(start, end + 1))
        else:
            frames.add(int(token))
    if not frames or min(frames) < 0 or max(frames) > 749:
        raise ValueError('Frames must be between 0 and 749')
    return sorted(frames)


def load_rows(path, frames, selected):
    grouped = defaultdict(list)
    with path.open(newline='') as handle:
        reader = csv.DictReader(handle)
        required = {'frame_index', 'track_uid', 'class_name', 'x1', 'y1', 'x2', 'y2'}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f'Missing CSV fields: {sorted(required - set(reader.fieldnames or []))}')
        for row in reader:
            index = int(row['frame_index'])
            if index in frames and (not selected or row['track_uid'] in selected):
                grouped[index].append(row)
    return grouped


def render(frame, rows, index):
    height, width = frame.shape[:2]
    # Dedicated label area ABOVE the video ensures labels never obscure play.
    label_h, line_h, margin = 32, 27, 12
    label_w = 165
    columns = max(1, (width - 2 * margin) // label_w)
    label_rows = max(1, (len(rows) + columns - 1) // columns)
    band_h = 42 + label_rows * line_h
    canvas = cv2.copyMakeBorder(frame, band_h, 0, 0, 0, cv2.BORDER_CONSTANT, value=(36, 36, 36))
    cv2.putText(canvas, f'G01 | frame {index:04d} | {index / 25:.2f}s | {len(rows)} tracks',
                (margin, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2, cv2.LINE_AA)
    # Sort spatially to keep adjacent labels near their subjects; use separate rows to prevent collisions.
    rows = sorted(rows, key=lambda r: ((float(r['x1']) + float(r['x2'])) / 2, r['track_uid']))
    for n, row in enumerate(rows):
        x1, y1, x2, y2 = (round(float(row[k])) for k in ('x1', 'y1', 'x2', 'y2'))
        x1, x2 = sorted((max(0, min(width - 1, x1)), max(0, min(width - 1, x2))))
        y1, y2 = sorted((max(0, min(height - 1, y1)), max(0, min(height - 1, y2))))
        color = COLORS.get(row['class_name'], (190, 190, 190))
        cv2.rectangle(canvas, (x1, y1 + band_h), (x2, y2 + band_h), color, 2)
        col, r = n % columns, n // columns
        label_x = margin + col * label_w
        label_y = 42 + r * line_h
        label = f"{row['track_uid']} {row['class_name']}"
        cv2.rectangle(canvas, (label_x - 3, label_y - 17),
                      (label_x + label_w - 8, label_y + 7), color, -1)
        cv2.putText(canvas, label[:22], (label_x, label_y), cv2.FONT_HERSHEY_SIMPLEX,
                    0.48, (255, 255, 255), 1, cv2.LINE_AA)
        # Connect label to upper-center of corresponding bounding box.
        start = (label_x + label_w // 2 - 5, label_y + 8)
        end = ((x1 + x2) // 2, y1 + band_h)
        cv2.arrowedLine(canvas, start, end, color, 1, cv2.LINE_AA, tipLength=0.025)
    return canvas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frames', default='568,573,579', help='Comma-separated frames/ranges, e.g. 558-580')
    parser.add_argument('--tracks', default='', help='Optional comma-separated UIDs, e.g. C:10,C:142,C:87')
    parser.add_argument('--source', type=Path, default=BASE)
    parser.add_argument('--csv', type=Path, default=TRACKS)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    frames = parse_frames(args.frames)
    selected = {v.strip() for v in args.tracks.split(',') if v.strip()}
    if not args.csv.is_file():
        parser.error(f'CSV not found: {args.csv}')
    for index in frames:
        if not (args.source / f'frame_{index:04d}.jpg').is_file():
            parser.error(f'Missing original frame {index:04d} in {args.source}')
    grouped = load_rows(args.csv, set(frames), selected)
    # Refuse to overwrite any prior review artifact.
    destinations = [args.output / f'frame_{index:04d}_review.jpg' for index in frames]
    for destination in destinations:
        if destination.exists():
            parser.error(f'Output already exists (will not overwrite): {destination}')
    args.output.mkdir(parents=True, exist_ok=True)
    for index, destination in zip(frames, destinations):
        image = cv2.imread(str(args.source / f'frame_{index:04d}.jpg'))
        if image is None:
            raise RuntimeError(f'Cannot decode original frame {index:04d}')
        annotated = render(image, grouped[index], index)
        if not cv2.imwrite(str(destination), annotated):
            raise RuntimeError(f'Cannot write {destination}')
        print(f'Saved {destination} ({len(grouped[index])} tracks)')
    print('Done. Source frames and tracking CSV unchanged.')


if __name__ == '__main__':
    main()
