"""End-to-end runner. Raw and reconstructible data never enter Git."""
import bz2
import csv
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

from prepare import digest

W, R = Path('work'), Path('results')
A = W/'archives'
PYTHON = sys.executable
CODEC = W/'codec'


def run(*cmd, output=None):
    print(*cmd, flush=True)
    if output:
        with output.open('wb') as f:
            subprocess.run(cmd, stdout=f, check=True)
    else:
        subprocess.run(cmd, check=True)


def verify():
    # Compress the optional supplement separately. Restore it from its
    # compressed form before testing reconstruction, even on a warm cache.
    raw = A/'extra.bin'
    supplement = A/'extra.bin.bz2'
    supplement.write_bytes(bz2.compress(raw.read_bytes(), compresslevel=9))
    decoded = W/'expanded.bin'
    decoded.write_bytes(bz2.decompress(supplement.read_bytes()))
    run('cmp', raw, decoded)
    rows = list(csv.DictReader((W/'bits.csv').read_text().splitlines()))
    if len(rows) != 9 or len({r['file'] for r in rows}) != 9:
        raise ValueError('incomplete model set')
    shortest = min(rows, key=lambda r: int(r['total_bits']))
    for row in rows:
        archive = A/row['file']
        total = archive.stat().st_size*8
        parts = ['header','degree','label','block','histogram','id','topology','weight']
        bits = [int(row[k+'_bits']) for k in parts]
        if (total != int(row['total_bits']) or sum(bits) != total or
                sum(bits[:5]) != int(row['rule_bits']) or sum(bits[5:]) != int(row['residual_bits'])):
            raise ValueError('incorrect archive accounting')
        # Most of each run is spent decoding. Validate pairs and all IDs
        # for every file. The supplement only uses that same canonical output.
        args = [CODEC, 'decode', archive, W/'check.ids', W/'check.pairs']
        if row is shortest:
            args += [decoded, W/'check.rows']
        run(*args)
        run('cmp', W/'ids.tsv', W/'check.ids')
        run('cmp', W/'pairs.tsv', W/'check.pairs')
        if row is shortest:
            run('cmp', W/'original.tsv', W/'check.rows')
        row['sha256'] = digest(archive)
        row['verified'] = 'ids+pairs+regional' if row is shortest else 'ids+pairs'
    with (R/'archives.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    extra = dict(file=supplement.name, sha256=digest(supplement), bits=8*supplement.stat().st_size,
                 verified_with=shortest['file'], combined_bits=int(shortest['total_bits'])+8*supplement.stat().st_size)
    (R/'supplement.json').write_text(json.dumps(extra,indent=2)+'\n')


def main():
    start = time.monotonic()
    A.mkdir(exist_ok=True, parents=True)
    R.mkdir(exist_ok=True)
    for target in ['predict', 'codec', 'transfer_fit', 'transfer_score']:
        run(os.getenv('CXX','c++'), '-O3', '-std=c++17', '-Wall', '-Wextra',
            target+'.cpp', '-o', W/target)
    run(PYTHON, '-m', 'unittest', 'tests', 'test_transfer')
    run(PYTHON, 'prepare.py')
    run(CODEC, 'encode', W/'nodes.tsv', W/'rows.tsv', W/'names.tsv', A, output=W/'bits.csv')
    verify()
    run(W/'predict', W/'nodes.tsv', W/'rows.tsv', output=R/'heldout.csv')
    run(PYTHON, 'transfer.py')
    run(W/'transfer_score', W/'frozen.tsv', W/'male-tags.tsv', W/'male-rows.tsv',
        output=R/'transfer_raw.csv')
    run(PYTHON, 'report.py')
    # ru_maxrss is in bytes on macOS and KiB on Linux. Serial analysis
    # processes. This measures the largest child, not aggregate machine RAM.
    peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    metrics = dict(platform=sys.platform, python=sys.version.split()[0],
                   elapsed_seconds=round(time.monotonic()-start,2),
                   largest_child_rss_bytes=peak if sys.platform=='darwin' else peak*1024)
    (W/'runtime.json').write_text(json.dumps(metrics,indent=2)+'\n')
    print(metrics, flush=True)


if __name__ == '__main__':
    main()
