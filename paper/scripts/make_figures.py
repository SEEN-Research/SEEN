"""Write the data figures as editable TikZ/pgfplots sources and compile them to vector PDF.

Usage: python3 make_figures.py RESULTS_DIR FIGURE_DIR [--compile] [--font-dir DIR]
Needs the Python standard library, LuaLaTeX with pgfplots, and Times New Roman. The font is
found by family name, or in DIR as "Times New Roman.ttf".
All coordinates come from the measurement tables in RESULTS_DIR.
"""
import csv, math, os, shutil, statistics, subprocess, sys, tempfile
from collections import defaultdict
from pathlib import Path

res, figs = Path(sys.argv[1]), Path(sys.argv[2])
font = sys.argv[sys.argv.index('--font-dir') + 1].rstrip('/') + '/' if '--font-dir' in sys.argv else None
src = figs / 'src'
MIB = 2 ** 20
HEAD = '\\documentclass[tikz,border=0pt]{standalone}\n\\input{figstyle}\n\\begin{document}\n\\begin{tikzpicture}[x=1pt,y=1pt]\n'
TAIL = '\\end{tikzpicture}\n\\end{document}\n'


def read(name):
    with (res / (name + '.csv')).open(newline='') as f:
        return list(csv.DictReader(f))


def medians(rows):
    g = defaultdict(list)
    for r in rows:
        g[r['dataset']].append((int(r['input']) / int(r['archive']), int(r['input']) / MIB / float(r['encode_ext_s']),
                                int(r['restored']) / MIB / float(r['decode_ext_s'])))
    return {d: [statistics.median(c) for c in zip(*v)] for d, v in g.items()}


new = medians(read('replications'))
ref = medians([r for r in read('reference_runs') if r['mode'] == 'LN'])
full = {d: [a / b for a, b in zip(new[d], ref[d])] for d in new}
ORDER = sorted(full, key=lambda d: -full[d][0])          # same source order in every per-source panel
Y = {d: len(ORDER) - 1 - i for i, d in enumerate(ORDER)}
pairs = defaultdict(list)
for part in ('short_pairs', 'timing_pairs'):
    for r in read(part):
        pairs[r['dataset']].append([float(r[k + '_test']) / float(r[k + '_reference']) for k in ('cr', 'cs', 'ds')])


def yaxis(first):
    if first:
        return 'ytick={%s},yticklabels={%s}' % (','.join(str(Y[d]) for d in ORDER), ','.join(ORDER))
    return 'ytick={%s},yticklabels={}' % ','.join(str(Y[d]) for d in ORDER)


def points(style, xy):
    return '\\addplot[only marks,%s] coordinates {%s};\n' % (style, ' '.join(f'({x:.6g},{y:.6g})' for x, y in xy))


def whiskers(color, rows, off=0):
    return ''.join(f'\\draw[{color},line width=.9pt] (axis cs:{lo:.6g},{y + off}) -- (axis cs:{hi:.6g},{y + off});\n' for lo, hi, y in rows)


def legend(cx, y, items):
    """One centred, unboxed legend row. Each item is (kind, style, label)."""
    cells = []
    for kind, style, label in items:
        if kind == 'mark':
            key = f'\\tikz[baseline=-2.6pt]{{\\draw plot[only marks,{style}] coordinates {{(0,0)}};}}'
        elif kind == 'fill':
            key = f'\\tikz[baseline=-2.6pt]{{\\filldraw[{style}] (-4.5pt,-3.2pt) rectangle (4.5pt,3.2pt);}}'
        else:
            key = f'\\tikz[baseline=-2.6pt]{{\\draw[{style}] (-7pt,0)--(7pt,0);}}'
        cells.append(key + '\\hspace{3pt}' + label)
    return f'\\node[anchor=base,inner sep=0pt] at ({cx},{y}) {{' + '\\hspace{10pt}'.join(cells) + '};\n'


def ticks(axis, values, fmt='{:g}'):
    """Tick positions with upright text labels and a true minus sign."""
    lab = ','.join('{' + fmt.format(v).replace('-', '\u2212') + '}' for v in values)
    return f'{axis}tick={{{",".join(map(str, values))}}},{axis}ticklabels={{{lab}}}'


# Plot heights in points. They set the row pitch and let each figure fill its page.
HEIGHT = dict(system=210.5, accounting=234.5, regimes=120, liberty=102.5)


FULL = 'mark=*,mark size=2.2pt,mark options={fill=main,draw=main}'
PAIR = 'mark=diamond*,mark size=3pt,mark options={fill=white,draw=warm!85!black,line width=.8pt}'


def system():
    w, h, xs = 90, HEIGHT['system'], (66, 181, 296)
    spec = [('Relative compression ratio', 'xmin=.65,xmax=1.65,' + ticks('x', [.75, 1, 1.25, 1.5])),
            ('Relative encoding speed', 'xmode=log,xmin=.85,xmax=9,minor xtick={},' + ticks('x', [1, 2, 4, 8])),
            ('Relative decoding speed', 'xmode=log,xmin=.85,xmax=80,minor xtick={},' + ticks('x', [1, 4, 16, 64]))]
    t = HEAD + '\\useasboundingbox (0,.95) rectangle (395.8,' + f'{h + 52.2:g}' + ');\n'
    t += legend(226, h + 45.5, [('mark', FULL, 'complete files'), ('mark', PAIR, 'paired runs, median'), ('line', 'warm!85!black,line width=.9pt', 'range over three windows')])
    for j, (label, ax) in enumerate(spec):
        t += (f'\\begin{{axis}}[at={{({xs[j]}pt,39pt)}},anchor=south west,width={w}pt,height={h}pt,{ax},minor tick num=0,'
              f'ymin=-.6,ymax=15.6,{yaxis(j == 0)},xlabel={{{label}}},xlabel style={{yshift=-1pt}}]\n')
        t += '\\draw[line,densely dashed] (axis cs:1,-.6)--(axis cs:1,15.6);\n'
        t += whiskers('warm!85!black', [(min(p[j] for p in pairs[d]), max(p[j] for p in pairs[d]), Y[d]) for d in ORDER if len(pairs[d]) == 3], -.17)
        t += points(PAIR, [(statistics.median(p[j] for p in pairs[d]), Y[d] - .17) for d in ORDER])
        t += points(FULL, [(full[d][j], Y[d] + .17) for d in ORDER])
        t += f'\\end{{axis}}\n\\node[anchor=base,inner sep=0pt] at ({xs[j] + w / 2},3) {{({"abc"[j]})}};\n'
    return t + TAIL


FILLS = [('tests', 'draw=main,fill=main', 'read'), ('duplicate', 'draw=warm,fill=warm', 'alias'),
         ('after_hit', 'draw=pale,fill=pale', 'stopped'), ('invalid', 'draw=line,line width=.3pt,fill=white', 'absent')]
RULES = [('repeat', 'mark=square*,mark size=2pt,mark options={fill=warm,draw=warm!80!black}', 'aliases skipped', .22),
         ('impute', 'mark=*,mark size=2.1pt,mark options={fill=main,draw=main}', 'only read tests counted', 0),
         ('natural', 'mark=triangle*,mark size=2.7pt,mark options={fill=white,draw=ink,line width=.7pt}', 'order fitted', -.22)]


def accounting():
    c = {r['dataset']: r for r in read('census')}
    rt = {r['dataset']: r for r in read('primary_routes')}
    w, h, xs = 90, HEIGHT['accounting'], (66, 181, 296)
    t = HEAD + '\\useasboundingbox (0,.95) rectangle (395.8,' + f'{h + 67.2:g}' + ');\n'
    t += legend(226, h + 60.5, [('fill', s, n) for _, s, n in FILLS])
    t += legend(226, h + 46.5, [('mark', s, n) for _, s, n, _ in RULES])
    t += (f'\\begin{{axis}}[at={{({xs[0]}pt,39pt)}},anchor=south west,width={w}pt,height={h}pt,xmin=0,xmax=100,{ticks("x", [0, 25, 50, 75, 100])},'
          f'ymin=-.6,ymax=15.6,{yaxis(True)},xlabel={{Possible tests (\\%)}},xlabel style={{yshift=-1pt}}]\n')
    for d in ORDER:
        x, six = 0.0, 6 * int(c[d]['offered_values'])
        for k, s, _ in FILLS:
            v = 100 * int(c[d][k]) / six
            t += f'\\filldraw[{s}] (axis cs:{x:.4f},{Y[d] - .33}) rectangle (axis cs:{x + v:.4f},{Y[d] + .33});\n'
            x += v
        assert abs(x - 100) < 1e-9
    t += f'\\end{{axis}}\n\\node[anchor=base,inner sep=0pt] at ({xs[0] + w / 2},3) {{(a)}};\n'
    for j, (unit, label, ax) in enumerate([('mask', 'Reply saving (\\%)', 'xmin=-16,xmax=36,' + ticks('x', [-15, 0, 15, 30])),
                                           ('archive', 'Archive saving (\\%)', 'xmin=-.95,xmax=2.25,' + ticks('x', [-.5, 0, .5, 1, 1.5, 2]))], 1):
        t += (f'\\begin{{axis}}[at={{({xs[j]}pt,39pt)}},anchor=south west,width={w}pt,height={h}pt,{ax},'
              f'ymin=-.6,ymax=15.6,{yaxis(False)},xlabel={{{label}}},xlabel style={{yshift=-1pt}}]\n')
        t += '\\draw[line,densely dashed] (axis cs:0,-.6)--(axis cs:0,15.6);\n'
        for k, s, _, off in RULES:
            t += points(s, [(100 * (1 - int(rt[d][unit + '_factual']) / int(rt[d][unit + '_' + k])), Y[d] + off) for d in ORDER])
        t += f'\\end{{axis}}\n\\node[anchor=base,inner sep=0pt] at ({xs[j] + w / 2},3) {{({"abc"[j]})}};\n'
    return t + TAIL


def regimes():
    rows = read('simulated_contrasts')
    kinds = ['novel', 'stays', 'copies', 'interleaved', 'aliased']
    marks = [(1, 'mark=*,mark size=2.2pt,mark options={fill=main,draw=main}', '1 layout'),
             (16, 'mark=square*,mark size=2.1pt,mark options={fill=warm,draw=warm!80!black}', '16 layouts'),
             (256, 'mark=triangle*,mark size=2.8pt,mark options={fill=white,draw=ink,line width=.7pt}', '256 layouts')]
    w, h, xs = 155, HEIGHT['regimes'], (35, 235)
    t = HEAD + '\\useasboundingbox (0,.95) rectangle (395.8,' + f'{h + 53.7:g}' + ');\n'
    t += legend(212, h + 47, [('mark', s, n) for _, s, n in marks])
    for j, (base, label, ax) in enumerate([('nooffer', 'List saving (\\%)', 'ymin=-15,ymax=32,' + ticks('y', [-10, 0, 10, 20, 30])),
                                           ('natural', 'Order saving (\\%)', 'ymin=-2.1,ymax=1.1,' + ticks('y', [-2, -1, 0, 1]))]):
        t += (f'\\begin{{axis}}[at={{({xs[j]}pt,39pt)}},anchor=south west,width={w}pt,height={h}pt,{ax},xmin=-.5,xmax=4.5,'
              f'xtick={{0,1,2,3,4}},xticklabels={{new,hold,anchor,mixed,alias}},xlabel={{Source of the value}},xlabel style={{yshift=-1pt}},'
              f'ylabel={{{label}}},ylabel style={{yshift=-1pt}}]\n\\draw[line,densely dashed] (axis cs:-.5,0)--(axis cs:4.5,0);\n')
        for i, (n, s, _) in enumerate(marks):
            pts = []
            for k, kind in enumerate(kinds):
                v = [100 * (1 - int(r['pulse']) / int(r[base])) for r in rows if r['regime'] == kind and int(r['labels']) == n]
                x = k + (i - 1) * .24
                pts.append((x, statistics.fmean(v)))
                t += f'\\draw[line,line width=.8pt] (axis cs:{x},{min(v):.5g})--(axis cs:{x},{max(v):.5g});\n'
            t += points(s, pts)
        t += f'\\end{{axis}}\n\\node[anchor=base,inner sep=0pt] at ({xs[j] + w / 2},3) {{({"ab"[j]})}};\n'
    return t + TAIL


def liberty():
    ob = {(r['mode'], r['dataset']): int(r['archive']) for r in read('external_observations')}
    ctl = {r['dataset']: int(r['archive']) for r in read('transfer_controls') if r['mode'] == 'minimal'}
    win = sorted(ctl)
    w, h, xs = 155, HEIGHT['liberty'], (35, 235)
    t = HEAD + '\\useasboundingbox (0,.95) rectangle (395.8,' + f'{h + 53.7:g}' + ');\n'
    A = 'mark=square*,mark size=2.1pt,mark options={fill=warm,draw=warm!80!black}'
    B = 'mark=*,mark size=2.2pt,mark options={fill=main,draw=main}'
    C = 'mark=triangle*,mark size=2.8pt,mark options={fill=white,draw=ink,line width=.7pt}'
    t += legend(xs[0] + w / 2, h + 47, [('mark', B, 'SEEN'), ('mark', A, 'LogNexus')])
    t += legend(xs[1] + w / 2, h + 47, [('mark', B, 'over LogNexus'), ('mark', C, 'over no event coding')])
    t += (f'\\begin{{axis}}[at={{({xs[0]}pt,39pt)}},anchor=south west,width={w}pt,height={h}pt,ymode=log,ymin=.2,ymax=400,'
          'minor ytick={},' + ticks('y', [1, 10, 100]) + ',xmin=-.7,xmax=15.7,' + ticks('x', [0, 3, 6, 9, 12, 15]) + ',xlabel={Window},xlabel style={yshift=-1pt},'
          'ylabel={Archive (kB)},ylabel style={yshift=-1pt}]\n')
    for i, d in enumerate(win):
        t += f'\\draw[line] (axis cs:{i},{ob["pulse", d] / 1000:.6g})--(axis cs:{i},{ob["LN", d] / 1000:.6g});\n'
    t += points(A, [(i, ob['LN', d] / 1000) for i, d in enumerate(win)]) + points(B, [(i, ob['pulse', d] / 1000) for i, d in enumerate(win)])
    t += f'\\end{{axis}}\n\\node[anchor=base,inner sep=0pt] at ({xs[0] + w / 2},3) {{(a)}};\n'
    t += (f'\\begin{{axis}}[at={{({xs[1]}pt,39pt)}},anchor=south west,width={w}pt,height={h}pt,ymin=-3,ymax=82,' + ticks('y', [0, 20, 40, 60, 80]) + ','
          'xmin=-.7,xmax=15.7,' + ticks('x', [0, 3, 6, 9, 12, 15]) + ',xlabel={Window},xlabel style={yshift=-1pt},ylabel={Saving (\\%)},ylabel style={yshift=-1pt}]\n'
          '\\draw[line,densely dashed] (axis cs:-.7,0)--(axis cs:15.7,0);\n')
    t += points(B, [(i, 100 * (1 - ob['pulse', d] / ob['LN', d])) for i, d in enumerate(win)])
    t += points(C, [(i, 100 * (1 - ob['pulse', d] / ctl[d])) for i, d in enumerate(win)])
    t += f'\\end{{axis}}\n\\node[anchor=base,inner sep=0pt] at ({xs[1] + w / 2},3) {{(b)}};\n'
    return t + TAIL


src.mkdir(parents=True, exist_ok=True)
for name, fn in dict(system=system, accounting=accounting, regimes=regimes, liberty=liberty).items():
    (src / (name + '.tex')).write_text(fn())
if '--compile' in sys.argv:
    env = dict(os.environ, SOURCE_DATE_EPOCH='0', FORCE_SOURCE_DATE='1')
    env.setdefault('TEXMFVAR', str(Path(tempfile.gettempdir()) / 'figure-texmf-var'))
    env.setdefault('TEXMFCACHE', env['TEXMFVAR'])
    with tempfile.TemporaryDirectory() as d:
        jobs = {}
        for p in sorted(src.glob('*.tex')):
            if p.stem != 'figstyle':
                jobs[p.stem] = subprocess.Popen(['lualatex', '-interaction=nonstopmode', '-halt-on-error', '-output-directory=' + d, '-jobname=' + p.stem,
                                                 (f'\\def\\FigureFontPath{{{font}}}' if font else '') + f'\\input{{{p.name}}}'],
                                                cwd=src, env=env, stdout=subprocess.DEVNULL)
        for name, job in jobs.items():
            assert job.wait() == 0, name
            shutil.copyfile(Path(d) / (name + '.pdf'), figs / (name + '.pdf'))
            print('wrote', name + '.pdf')
