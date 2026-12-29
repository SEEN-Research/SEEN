"""End-to-end check without external data: regenerate logs of the simulation, encode, decode, compare.

Usage: generated_logs.py STUDY_EXECUTABLE RESULTS_CSV WORK_DIR [--all]
Regenerates the logs of simulated_contrasts.csv from their seeds and checks that every byte returns.
With the library versions of the measurements, every archive size must equal the stored one. Other
versions may choose other codes, so there the size comparison is printed for information only.
Standard library only.
"""
import csv, os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

exe, table, work = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
MEASURED = {'zstd': '1.5.5', 'xz': '5.4.5'}
METHODS = ('pulse', 'nooffer', 'natural', 'minimal')


def generate(seed, labels, style):
    r, previous, by_layout, out = random.Random(seed), None, {}, []
    for _ in range(49152):
        z, u, alias = r.randrange(256) % labels, r.randrange(100), r.randrange(100)
        anchor, fresh, last = r.randrange(10 ** 11, 10 ** 12), r.randrange(10 ** 11, 10 ** 12), by_layout.get(z)
        if style == 'aliased' and alias < 82 and previous is not None:
            anchor = previous
        if style == 'novel':
            x = fresh
        elif style == 'stays':
            x = previous if u < 86 and previous is not None else fresh
        elif style == 'copies':
            x = anchor if u < 86 else fresh
        else:
            x = anchor if u < 55 else last if u < 75 and last is not None else previous if u < 91 and previous is not None else fresh
        out.append(f'group {chr(97 + z // 26)}{chr(97 + z % 26)} event {anchor} destination {x} ok\n')
        by_layout[z] = previous = x
    return ''.join(out).encode('ascii')


def case(row):
    name = f"{row['regime']}_{row['labels']}_{row['seed']}"
    source = work / (name + '.log')
    data = generate(int(row['seed']), int(row['labels']), row['regime'])
    source.write_bytes(data)
    sizes = {}
    for m in METHODS:
        frames, back = work / f'{name}_{m}', work / f'{name}_{m}_back'
        subprocess.run([exe, 'enc', m, '1', '100000', source, frames], check=True, capture_output=True)
        subprocess.run([exe, 'dec', '1', frames, back], check=True, capture_output=True)
        if (back / 'chunk_0.log').read_bytes() != data:
            raise SystemExit(f'restoration differs: {name} {m}')
        sizes[m] = (frames / 'chunk_0.ilc').stat().st_size - int(row[m])
    return name, sizes


with table.open(newline='') as f:
    rows = list(csv.DictReader(f))
if '--all' not in sys.argv:
    rows = [r for r in rows if r['seed'] == rows[0]['seed']]
with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
    results = list(pool.map(case, rows))
runs = len(results) * len(METHODS)
off = [(abs(d), n, m) for n, s in results for m, d in s.items() if d]
print(f'PASS byte restoration of {len(results)} generated logs from {runs} archives')
banner = subprocess.run([exe, 'versions'], check=True, capture_output=True, text=True).stdout
stack = {k: v for k, v in re.findall(r'(\w+)=(\S+)', banner) if k in MEASURED}
if stack == MEASURED:
    if off:
        raise SystemExit(f'{len(off)} of {runs} archive sizes differ from the measurements, first {off[0][1]} {off[0][2]} by {off[0][0]} bytes')
    print(f'PASS archive sizes: all {runs} equal the measurements')
else:
    note = f'{runs - len(off)} of {runs} equal the stored sizes' + (f', largest difference {max(off)[0]} bytes' if off else '')
    print(f'INFO archive sizes, not a test with Zstandard {stack.get("zstd")} and XZ {stack.get("xz")}: {note}')
