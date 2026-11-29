#!/usr/bin/env python3
"""Download explicitly selected HLS .ts segments from an authorized VOD playlist.

Requires Python 3.9+; standard library only. Dry-run by default.
"""
import argparse
import csv
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

MASTER = 'https://d17cyqyz9yhmep.cloudfront.net/streams/355873/playlist_vo_1776533346000_1776545365973.m3u8'
NUMBER = re.compile(r'_([0-9]+)\.ts$', re.I)


def fetch(url, timeout=30):
    with urlopen(Request(url, headers={'User-Agent': 'NHL-Research-Playlist-Client/1.0'}), timeout=timeout) as response:
        return response.read()


def media_url(master, bitrate):
    content = fetch(master).decode('utf-8-sig')
    lines = [s.strip() for s in content.splitlines() if s.strip()]
    if '#EXT-X-STREAM-INF' not in content:
        return master
    for i, line in enumerate(lines[:-1]):
        if line.startswith('#EXT-X-STREAM-INF:') and f'BANDWIDTH={bitrate}' in line:
            return urljoin(master, lines[i + 1])
    raise ValueError(f'No variant with BANDWIDTH={bitrate} found')


def segments(playlist):
    lines = fetch(playlist).decode('utf-8-sig').splitlines()
    entries = []
    duration = None
    for raw in lines:
        line = raw.strip()
        if line.startswith('#EXTINF:'):
            duration = float(line.split(':', 1)[1].split(',', 1)[0])
        elif line and not line.startswith('#'):
            url = urljoin(playlist, line)
            match = NUMBER.search(urlparse(url).path)
            if match:
                entries.append((int(match.group(1)), duration, url))
            duration = None
    return entries


def download(url, path, retries):
    partial = path.with_suffix(path.suffix + '.part')
    for attempt in range(retries + 1):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'NHL-Research-Playlist-Client/1.0'}), timeout=60) as src, partial.open('wb') as dst:
                while True:
                    block = src.read(1024 * 1024)
                    if not block:
                        break
                    dst.write(block)
            if partial.stat().st_size == 0:
                raise IOError('Empty response')
            partial.replace(path)
            return path.stat().st_size
        except (HTTPError, URLError, OSError) as exc:
            partial.unlink(missing_ok=True)
            if attempt == retries:
                raise exc
            time.sleep(min(2 ** attempt, 8))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--playlist', default=MASTER)
    parser.add_argument('--bandwidth', type=int, default=8000000)
    parser.add_argument('--start', type=int, required=True)
    parser.add_argument('--end', type=int, required=True)
    parser.add_argument('--output', type=Path, default=Path('local_artifacts/flohockey/swiss_nl_2026_finals/G01/segments'))
    parser.add_argument('--download', action='store_true', help='Actually download; default is read-only preview')
    parser.add_argument('--retries', type=int, default=3)
    args = parser.parse_args()
    if args.start > args.end or args.start < 0:
        parser.error('--start must be nonnegative and <= --end')
    playlist = media_url(args.playlist, args.bandwidth)
    all_entries = segments(playlist)
    selected = [(n, d, u) for n, d, u in all_entries if args.start <= n <= args.end]
    expected = set(range(args.start, args.end + 1))
    present = {n for n, _, _ in selected}
    missing = sorted(expected - present)
    print(f'Media playlist: {playlist}')
    print(f'Playlist entries: {len(all_entries)}; selected: {len(selected)}; missing sequence numbers: {len(missing)}')
    print(f'Estimated selected duration: {sum(d or 0 for _, d, _ in selected):.2f}s')
    if missing:
        print('Not present in playlist:', ', '.join(map(str, missing[:30])), '...' if len(missing) > 30 else '')
    if not args.download:
        print('DRY RUN: No files written. Add --download to proceed.')
        for n, d, u in selected[:5]:
            print(f'  {n} ({d}s): {u}')
        return 0
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = args.output / f'manifest_{args.start}_{args.end}.csv'
    failed = 0
    with manifest.open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['sequence', 'duration_seconds', 'filename', 'source_url', 'bytes', 'status'])
        for i, (n, d, url) in enumerate(selected, 1):
            name = Path(urlparse(url).path).name
            path = args.output / name
            if path.exists() and path.stat().st_size > 0:
                size, status = path.stat().st_size, 'existing'
            else:
                try:
                    size, status = download(url, path, args.retries), 'downloaded'
                except (HTTPError, URLError, OSError) as exc:
                    size, status = 0, f'ERROR: {exc}'
                    failed += 1
            writer.writerow([n, d, name, url, size, status])
            f.flush()
            print(f'[{i}/{len(selected)}] {n}: {status} ({size} bytes)')
    print(f'Manifest: {manifest}; failed: {failed}; absent from playlist: {len(missing)}')
    return 1 if failed or missing else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (HTTPError, URLError, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(2)
