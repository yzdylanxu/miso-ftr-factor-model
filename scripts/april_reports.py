"""Retrieve two daily reports for node gaps inside the April 2023 bulk file."""
import argparse
import csv
from datetime import date
from acquire_miso import ROOT, Downloader, daily, existing, write_csv

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    dest = ROOT / 'data_acquired'
    (ROOT / 'work').mkdir(exist_ok=True)
    manifest = ROOT / 'research/april-sources.csv'
    provenance = {}
    if manifest.exists():
        with manifest.open(newline='') as stream:
            provenance = {r['sha256']: r['source_url'] for r in csv.DictReader(stream)
                          if r['source_evidence'] == 'downloaded'}
    downloader = Downloader(1, 45, 3, ROOT / 'work/april-attempts.jsonl')
    rows = []
    for day in (24, 25):
        report = daily(date(2023, 4, day), 'node_gap')
        cache = {}
        row = existing(report, [dest], cache, provenance)
        if args.fetch and row['status'] == 'missing':
            print(downloader.download(report, dest, cache, provenance))
            row = existing(report, [dest], cache, provenance)
        rows.append(row)
    if any(row['status'] not in {'local', 'downloaded'} for row in rows):
        raise SystemExit('Missing or invalid April daily reports. See work/april-attempts.jsonl.')
    write_csv(manifest, rows)
