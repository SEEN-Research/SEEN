"""Rewrite the measured table bodies in main.tex from the stored observations.

Usage: python3 make_tables.py RESULTS_DIR PUBLISHED_CSV MAIN_TEX [--check]
Each body sits between '% table NAME begin' and '% table NAME end'. With '-' as MAIN_TEX the
bodies are printed instead. Standard library only.
"""
import csv, math, statistics, sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

res, published, tex = map(Path, sys.argv[1:4])
MIB = 2 ** 20
M = ('cr', 'cs', 'ds')


def read(name):
    with (res / (name + '.csv')).open(newline='') as f:
        return list(csv.DictReader(f))


def cell(r):
    ds = r.get('decode_ext_s')
    return dict(archive=int(r['archive']), input=int(r['input']), cr=int(r['input']) / int(r['archive']),
                cs=int(r['input']) / MIB / float(r['encode_ext_s']),
                ds=int(float(r['restored'])) / MIB / float(ds) if ds else None, exact=r['byte_match'] == 'True')


def medians(rows):
    g = defaultdict(list)
    for r in rows:
        g[r['dataset']].append(cell(r))
    return {d: {k: (statistics.median(x[k] for x in v) if v[0][k] is not None else None) for k in v[0]} for d, v in g.items()}


def gm(v):
    v = list(v)
    return math.exp(sum(map(math.log, v)) / len(v))


def sign_p(w, l):
    return min(1.0, 2 * sum(math.comb(w + l, i) for i in range(min(w, l) + 1)) / 2 ** (w + l))


def row(*c):
    return ' & '.join(map(str, c)) + ' \\\\'


runs = read('reference_runs')
new, ref = medians(read('replications')), medians([r for r in runs if r['mode'] == 'LN'])
par = medians([r for r in runs if r['mode'] == 'LNP'])
names = sorted(new, key=str.lower)
with published.open(newline='') as f:
    pub = {r['dataset']: r for r in csv.DictReader(f)}
kept = {r['dataset']: 100 * int(r['exact_span']) / int(r['pairs']) for r in read('physical_rows')}
total = lambda t: sum(t[d]['archive'] for d in names)
mean = lambda t, m: statistics.fmean(t[d][m] for d in names)
above = lambda d, m, v: Fraction(v) > Fraction(pub[d]['ln_' + m]) + Fraction(1, 2000)


def full():
    out = []
    for d in names:
        c = [d, f'{new[d]["input"] / MIB:,.0f}']
        for m in M:
            a, b = ref[d][m], new[d][m]
            star = '' if above(d, m, b) else '$^{\\ast}$'
            c += [f'\\textbf{{{a:.2f}}}' if a > b else f'{a:.2f}', (f'\\textbf{{{b:.2f}}}' if b > a else f'{b:.2f}') + star]
        out.append(row(*c, f'{kept[d]:.1f}'))
    return out + ['\\midrule', row('Mean', '', *(f'{mean(t, m):.2f}' for m in M for t in (ref, new)), '')]


def effects():
    boot = {r['endpoint']: r for r in read('paired')}
    fam = {r['metric']: float(r['p_holm_all']) for r in read('family')}
    raw = {m: sign_p(sum(new[d][m] > ref[d][m] for d in names), sum(new[d][m] < ref[d][m] for d in names)) for m in M}
    h3, run = {}, 0
    for i, m in enumerate(sorted(M, key=raw.get)):
        run = max(run, min(1, (3 - i) * raw[m]))
        h3[m] = run
    P = lambda p: f'{p:.4f}' if p >= 1e-4 else '$<$0.0001'
    out = []
    for m, n in zip(M, ('Compression ratio', 'Encoding speed', 'Decoding speed')):
        r = [new[d][m] / ref[d][m] for d in names]
        w = sum(x > 1 for x in r)
        out.append(row(n, f'{w}/{16 - w}', f'{gm(r):.3f}', f'[{float(boot[m]["low"]):.3f}, {float(boot[m]["high"]):.3f}]',
                       f'{min(r):.2f}--{max(r):.2f}', P(raw[m]), P(h3[m]), P(fam[m])))
    return out


def systems():
    """Speeds are printed only for systems that restore all 16 sources by bytes or by tokens."""
    tokens = lambda mode: len({r['dataset'] for r in runs if r['mode'] == mode} - {r['dataset'] for r in runs if r['mode'] == mode and r['token_match'] != 'True'})
    def line(name, n, t, exact, token):
        ok = 16 in (exact, token)
        return row(name, n, '--' if exact is None else exact, '--' if token is None else token, f'{total(t) / 1e6:,.2f}', f'{mean(t, "cr"):.2f}',
                   *((f'{mean(t, "cs"):,.2f}', f'{mean(t, "ds"):,.2f}') if ok else ('--', '--')),
                   '--' if t is new else f'{sum(new[d]["archive"] < t[d]["archive"] for d in names)}/16')
    S = lambda n: medians(read(n + '_summary'))
    E = lambda t: sum(t[d]['exact'] for d in names)
    out = ['\\multicolumn{9}{@{}l}{Measured on our host}\\\\', line('SEEN', 38, new, E(new), 16), line('LogNexus~\\cite{lognexus}', 38, ref, E(ref), tokens('LN')),
           line('LogNexus, 16 cores', 16, par, E(par), tokens('LNP')), line('Denum~\\cite{denum}, encoder', 16, S('Denum4'), None, None)]
    for n, k in (('Zstandard, level 19', 'zstd19'), ('XZ, preset 6', 'xz6'), ('Zstandard, level 3', 'zstd3'), ('gzip, level 6', 'gzip6'), ('LZ4', 'lz4')):
        t = S(k)
        out.append(line(n, 38, t, E(t), 16))
    out += ['\\midrule', '\\multicolumn{9}{@{}l}{Published measurements}\\\\']
    for n, k in (('Logzip~\\cite{logzip}', 'zip'), ('LogReducer~\\cite{logreducer}', 'reducer'), ('LogShrink~\\cite{logshrink}', 'shrink'), ('Denum~\\cite{denum}', 'denum'), ('LogNexus~\\cite{lognexus}', 'ln')):
        v = [(d, pub[d][k + '_cr']) for d in names if pub[d][k + '_cr']]
        w = sum(Fraction(new[d]['cr']) > Fraction(x) + Fraction(1, 2000) for d, x in v)
        token = None if k == 'zip' else sum(pub[d][k + '_fidelity'] == 'PASS' for d in names)
        speed = [f'{statistics.fmean(float(pub[d][k + s]) for d in names):.2f}' for s in ('_cs', '_ds')] if token == 16 else ['--', '--']
        out.append(row(n, '--', '--', '--' if token is None else token, '--', f'{statistics.fmean(float(x) for _, x in v):.2f}', *speed, f'{w}/{len(v)}'))
    return out


def controls():
    g = defaultdict(list)
    for r in read('ablation_observations'):
        g[r['mode']].append(r)
    arm = {k: medians(v) for k, v in g.items()}
    p = {k: sign_p(sum(new[d]['cr'] > arm[k][d]['cr'] for d in names), sum(new[d]['cr'] < arm[k][d]['cr'] for d in names)) for k in ('natural', 'nooffer', 'minimal')}
    adj, run = {}, 0
    for i, k in enumerate(sorted(p, key=p.get)):
        run = max(run, min(1, (3 - i) * p[k]))
        adj[k] = run
    out = []
    for n, t, k in (('SEEN', new, None), ('Fixed order', arm['natural'], 'natural'), ('No test list', arm['nooffer'], 'nooffer'),
                    ('No event coding', arm['minimal'], 'minimal'), ('Direct XZ', arm['matched'], 'matched')):
        host = [(d, m) for d in names for m in M if t[d][m] > ref[d][m]]
        joint = sum(above(d, m, t[d][m]) for d, m in host)
        w = sum(new[d]['archive'] < t[d]['archive'] for d in names)
        out.append(row(n, f'{total(t) / 1e6:,.2f}', *(('--',) * 4 if k is None else (f'{100 * (1 - total(new) / total(t)):.2f}', f'{w}/{16 - w}',
                       f'{gm(new[d]["cr"] / t[d]["cr"] for d in names):.3f}', f'{adj[k]:.4f}' if k in adj else '--')),
                       len(host), joint, f'{mean(t, "cs"):.1f}', f'{mean(t, "ds"):.1f}'))
        if k is None:
            out.append('\\midrule')
    return out


def rules():
    out = []
    for part, title in (('primary', 'Loghub, W/T/L over 16 sources'), ('external', 'Liberty, W/T/L over 16 windows of one machine')):
        t = read(part + '_routes')
        out.append(('\\midrule\n' if out else '') + f'\\multicolumn{{6}}{{@{{}}l}}{{{title}}}\\\\')
        for k, n in (('repeat', 'Test aliases again'), ('impute', 'Count every skip as a failure'), ('natural', 'Use the fixed order')):
            m = [(int(r['mask_factual']), int(r['mask_' + k])) for r in t]
            a = [(int(r['archive_factual']), int(r['archive_' + k])) for r in t]
            f, c, fa, ca = (sum(x[i] for x in v) for v in (m, a) for i in (0, 1))
            out.append(row(n, f'{c - f:,}', f'{100 * (1 - f / c):.2f}', f'{ca - fa:,}', f'{100 * (1 - fa / ca):.3f}',
                           f'{sum(x < y for x, y in a)}/{sum(x == y for x, y in a)}/{sum(x > y for x, y in a)}'))
    return out


parts = dict(full=full, effects=effects, systems=systems, controls=controls, rules=rules)
if str(tex) == '-':
    for name, fn in parts.items():
        print(f'% {name}', *fn(), sep='\n')
    sys.exit()
s = tex.read_text()
for name, fn in parts.items():
    a, b = f'% table {name} begin\n', f'% table {name} end'
    i, j = s.index(a) + len(a), s.index(b)
    s = s[:i] + '\n'.join(fn()) + '\n' + s[j:]
if '--check' in sys.argv:
    assert s == tex.read_text(), 'table bodies differ from the measurements'
    print('PASS five table bodies match the measurements')
else:
    tex.write_text(s)
    print('updated', tex.name)
