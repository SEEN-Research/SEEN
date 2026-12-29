"""Independent recomputation of every reported quantity.

Standard library and NumPy only. It shares no function with the measurement
programs. Input: the results/ and protocols/ directories. Output: one
JSON document of recomputed values and a readable log on standard output.
"""
import csv, json, math, statistics, sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
import numpy as np

root = Path(sys.argv[1])
out = Path(sys.argv[2])
R = {}
MIB = 2 ** 20


def table(name, folder='results'):
    with (root / folder / (name + '.csv')).open(newline='') as f:
        return list(csv.DictReader(f))


def show(key, value):
    R[key] = value
    print(f'{key}: {value}')


def gm(v):
    return math.exp(sum(math.log(x) for x in v) / len(v))


def sign_p(w, l):
    n, k = w + l, min(w, l)
    return float(min(Fraction(1), Fraction(2 * sum(math.comb(n, i) for i in range(k + 1)), 2 ** n)))


def holm(p):
    order = sorted(range(len(p)), key=lambda i: p[i])
    adj, run = [0.0] * len(p), 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(p) - r) * p[i]))
        adj[i] = run
    return adj


def med(rows, keys, ks):
    g = defaultdict(list)
    for r in rows:
        g[r['dataset']].append(r)
    return {d: {k: statistics.median(ks[k](r) for r in g[d]) for k in keys} for d in g}, g


I = lambda k: (lambda r: int(float(r[k])))
F = lambda k: (lambda r: float(r[k]))
own = {
    'cr': lambda r: int(r['input']) / int(r['archive']),
    'cs': lambda r: int(r['input']) / MIB / float(r['encode_ext_s']),
    'ds': lambda r: int(r['restored']) / MIB / float(r['decode_ext_s']),
    'archive': I('archive'), 'input': I('input'),
    'ecpu': lambda r: float(r['encode_usr_s']) + float(r['encode_sys_s']),
    'dcpu': lambda r: float(r['decode_usr_s']) + float(r['decode_sys_s']),
}
M = ('cr', 'cs', 'ds')

# ---------------------------------------------------------------- primary cells
raw = table('replications')
new, newg = med(raw, own, own)
ref_all = table('reference_runs')
old, oldg = med([r for r in ref_all if r['mode'] == 'LN'], own, own)
par, _ = med([r for r in ref_all if r['mode'] == 'LNP'], own, own)
names = sorted(new)
pub = {r['dataset']: r for r in table('published_rq1', 'protocols')}
inp = {r['dataset']: r for r in table('inputs', 'protocols')}
show('sources', len(names))
show('runs_new_ref', [len(raw), sum(r['mode'] == 'LN' for r in ref_all)])
show('repeats', {d: len(newg[d]) for d in names})
show('bytes_total', sum(int(inp[d]['size']) for d in names))
show('lines_total', sum(int(inp[d]['lines']) for d in names))
show('frames_total', sum(math.ceil(int(inp[d]['lines']) / 100000) for d in names))
show('members_total', sum(int(inp[d]['sources']) for d in names))
assert all(new[d]['input'] == old[d]['input'] == int(inp[d]['size']) for d in names)
assert all(r['input_id'] == inp[r['dataset']]['sha256'] for r in raw + ref_all)
assert all(r['byte_match'] == 'True' and r['input'] == r['restored'] for r in raw)
assert all(len({r['archive'] for r in newg[d]}) == 1 for d in names)
cells, host, both, prn = {}, 0, 0, 0
for d in names:
    for m in M:
        x, y, p = new[d][m], old[d][m], Fraction(pub[d]['ln_' + m]) + Fraction(1, 2000)
        a, b = x > y, Fraction(x) > p
        cells[d, m] = (x, y, float(pub[d]['ln_' + m]), a, b)
        host += a; prn += b; both += a and b
show('cells_host_printed_joint', [host, prn, both])
show('cells_lost_host', [k for k, v in cells.items() if not v[3]])
show('cells_lost_printed', [k for k, v in cells.items() if not v[4]])
show('means_new', {m: statistics.fmean(new[d][m] for d in names) for m in M})
show('means_ref', {m: statistics.fmean(old[d][m] for d in names) for m in M})
show('means_pub', {m: statistics.fmean(float(pub[d]['ln_' + m]) for d in names) for m in M})
show('cr_replay_dev_pct_max', max(abs(100 * (old[d]['cr'] / float(pub[d]['ln_cr']) - 1)) for d in names))
show('cs_replay_over_pub', {d: round(old[d]['cs'] / float(pub[d]['ln_cs']), 3) for d in names})
show('ds_replay_over_pub', {d: round(old[d]['ds'] / float(pub[d]['ln_ds']), 3) for d in names})
# unit reconciliation: does the reference tool's own MB/s counter use 2^20?
q = [float(r['cs_native']) / own['cs'](r) for r in ref_all if r['mode'] == 'LN']
show('native_over_external_MiB_LN', [min(q), statistics.median(q), max(q)])

rows = {d: {m: (new[d][m], old[d][m]) for m in M} for d in names}
show('ratio_cr', {d: new[d]['cr'] / old[d]['cr'] for d in names})
rng = np.random.default_rng(268317)
idx = rng.integers(0, 16, size=(32768, 16))
idx2 = np.random.default_rng(1).integers(0, 16, size=(200000, 16))
pap = {r['endpoint']: r for r in table('paired')}
order16 = [r['dataset'] for r in table('reference')]
stats = {}
for j, m in enumerate(M):
    r = [new[d][m] / old[d][m] for d in order16]
    w, l = sum(x > 1 for x in r), sum(x < 1 for x in r)
    lg = np.log(r)
    ci = np.exp(np.quantile(lg[idx].mean(axis=1), [.025, .975])).tolist()
    ci2 = np.exp(np.quantile(lg[idx2].mean(axis=1), [.025, .975])).tolist()
    stats[m] = dict(w=w, l=l, gm=gm(r), ci=ci, ci_other_seed=ci2, p=sign_p(w, l), lo=min(r), hi=max(r),
                    lo_at=order16[int(np.argmin(r))], hi_at=order16[int(np.argmax(r))], median=statistics.median(r))
    np.testing.assert_allclose(ci, [float(pap[m]['low']), float(pap[m]['high'])], rtol=1e-9)
h3 = holm([stats[m]['p'] for m in M])
fam = {r['metric']: r for r in table('family')}
for j, m in enumerate(M):
    stats[m]['holm3'] = h3[j]
    assert abs(float(fam[m]['p_sign']) - stats[m]['p']) < 1e-15
    stats[m]['holm18'] = min(1.0, int(fam[m]['holm_multiplier']) * stats[m]['p'])
show('paired', stats)
an, ao = sum(new[d]['archive'] for d in names), sum(old[d]['archive'] for d in names)
tot = sum(new[d]['input'] for d in names)
show('archives_new_ref', [an, ao, ao - an, 100 * (1 - an / ao)])
show('corpus_cr', [tot / an, tot / ao])
save = {d: old[d]['archive'] - new[d]['archive'] for d in names}
show('bytes_saved', save)
show('archive_share', {d: round(100 * new[d]['archive'] / an, 2) for d in names})
for drop in (['Thunderbird'], ['Windows'], ['Thunderbird', 'Windows']):
    a = sum(new[d]['archive'] for d in names if d not in drop)
    b = sum(old[d]['archive'] for d in names if d not in drop)
    show('saving_without_' + '+'.join(drop), 100 * (1 - a / b))
show('mean_cr_gain_pct', 100 * (R['means_new']['cr'] / R['means_ref']['cr'] - 1))
groups = {'cluster': 'HDFS Hadoop Spark', 'hosts': 'Mac Linux Windows', 'mobile': 'HealthApp Android',
       'HPC': 'HPC BGL Thunderbird', 'network': 'Apache OpenSSH Proxifier', 'services': 'Zookeeper OpenStack', 'win': 'Windows'}
show('gm_cr_leave_group', {k: gm([new[d]['cr'] / old[d]['cr'] for d in names if d not in v.split()]) for k, v in groups.items()})
show('gm_cr_leave_one', [min(gm([new[d]['cr'] / old[d]['cr'] for d in names if d != e]) for e in names),
                          max(gm([new[d]['cr'] / old[d]['cr'] for d in names if d != e]) for e in names)])
show('gm_cpu_ratio_ref_over_new', {k: gm([old[d][k] / new[d][k] for d in names]) for k in ('ecpu', 'dcpu')})
show('cpu_seconds_total', {n: {k: sum(t[d][k] for d in names) for k in ('ecpu', 'dcpu')} for n, t in (('new', new), ('ref', old))})
show('rss_mib_max', {n: [max(float(r[k]) for r in rr) / 1024 for k in ('encode_rss_kib', 'decode_rss_kib')]
                     for n, rr in (('new', raw), ('ref', [r for r in ref_all if r['mode'] == 'LN']))})
show('parallel_cells', sum(new[d][m] > par[d][m] for d in names for m in M))
short = [d for d in names if len(newg[d]) == 3]
spread = lambda g, m: statistics.median(max(own[m](r) for r in g[d]) / min(own[m](r) for r in g[d]) for d in short)
show('repeat_spread', {n: {m: spread(g, m) for m in ('cs', 'ds')} for n, g in (('new', newg), ('ref', oldg))})
show('openstack_cs_runs', [[own['cs'](r) for r in g['OpenStack']] for g in (newg, oldg)])
flag = {r['dataset'] for r in ref_all if r['mode'] == 'LN' and r['paired_mode_overlap'] == 'True'}
show('overlap_sources', sorted(flag))
show('speed_without_overlap', {m: gm([new[d][m] / old[d][m] for d in names if d not in flag]) for m in ('cs', 'ds')})
tok = {r['dataset']: int(r['tokens']) for r in ref_all if r['mode'] == 'LN'}
show('tokens_total', sum(tok.values()))
ph = table('physical_rows')
P = lambda k: sum(int(r[k]) for r in ph)
show('physical', {k: P(k) for k in ('rows', 'blank', 'pairs', 'token_rows', 'exact_line', 'exact_span', 'bytes', 'out_bytes')})
show('ref_byte_exact', [d for d in names if all(r['byte_match'] == 'True' for r in oldg[d])])

# ------------------------------------------------------- removals with new pilot
ab = defaultdict(list)
for r in table('ablation_observations'):
    ab[r['mode']].append(r)
arms = {}
for k, rr in ab.items():
    t, g = med(rr, own, own)
    arms[k] = t
    assert all(r['byte_match'] == 'True' for r in rr)
    a = sum(t[d]['archive'] for d in names)
    r = {m: [new[d][m] / t[d][m] for d in names] for m in M}
    e = dict(runs=len(rr), total=a, diff=a - an, saved_pct=100 * (1 - an / a),
             wins={m: sum(x > 1 for x in r[m]) for m in M}, losers=[d for d in names if new[d]['archive'] > t[d]['archive']],
             gm={m: gm(r[m]) for m in M}, p_cr=sign_p(sum(x > 1 for x in r['cr']), sum(x < 1 for x in r['cr'])),
             means={m: statistics.fmean(t[d][m] for d in names) for m in M},
             cpu={c: gm([new[d][c] / t[d][c] for d in names]) for c in ('ecpu', 'dcpu')},
             cpu_total={c: sum(t[d][c] for d in names) for c in ('ecpu', 'dcpu')},
             range_pct=[min((100 * (1 - new[d]['archive'] / t[d]['archive']), d) for d in names),
                        max((100 * (1 - new[d]['archive'] / t[d]['archive']), d) for d in names)],
             vs_ref=dict(host=sum(t[d][m] > old[d][m] for d in names for m in M),
                         joint=sum(t[d][m] > old[d][m] and Fraction(t[d][m]) > Fraction(pub[d]['ln_' + m]) + Fraction(1, 2000)
                                   for d in names for m in M),
                         crwins=sum(t[d]['cr'] > old[d]['cr'] for d in names), saved_vs_ref=100 * (1 - a / ao)))
    show('arm_' + k, e)
show('arm_cr_holm3', dict(zip(('minimal', 'nooffer', 'natural'), holm([R['arm_' + k]['p_cr'] for k in ('minimal', 'nooffer', 'natural')]))))
show('loss_sources_by_arm', {d: {k: round(arms[k][d]['cr'] / old[d]['cr'], 4) for k in arms} | {'full': round(new[d]['cr'] / old[d]['cr'], 4)}
                             for d in ('OpenSSH', 'OpenStack', 'Zookeeper')})
show('saved_pct_by_source', {d: {k: round(100 * (1 - new[d]['archive'] / arms[k][d]['archive']), 3) for k in arms} for d in names})

# --------------------------------------------------------------- fixed channels
for part in ('primary', 'external'):
    t = table(part + '_routes')
    e = {}
    for unit in ('mask', 'archive'):
        f = [int(r[unit + '_factual']) for r in t]
        for k in ('repeat', 'impute', 'natural'):
            c = [int(r[f'{unit}_{k}']) for r in t]
            e[unit, k] = dict(f=sum(f), c=sum(c), d=sum(c) - sum(f), pct=100 * (1 - sum(f) / sum(c)),
                              w=sum(a < b for a, b in zip(f, c)), t=sum(a == b for a, b in zip(f, c)), l=sum(a > b for a, b in zip(f, c)),
                              losers=[r['dataset'] for r, a, b in zip(t, f, c) if a > b],
                              pct_range=[min(100 * (1 - a / b) for a, b in zip(f, c) if b), max(100 * (1 - a / b) for a, b in zip(f, c) if b)],
                              pct_median=statistics.median(100 * (1 - a / b) for a, b in zip(f, c) if b))
    show('routes_' + part, {'/'.join(k): v for k, v in e.items()})
rp = {r['dataset']: r for r in table('primary_routes')}
show('stream_pct_by_source', {d: {k: round(100 * (1 - int(rp[d]['mask_factual']) / int(rp[d]['mask_' + k])), 2) for k in ('repeat', 'impute', 'natural')} for d in names})
show('stream_share_of_archive', sum(int(rp[d]['mask_factual']) for d in names) / an)

# ----------------------------------------------------------------------- census
ce = {r['dataset']: {k: int(v) for k, v in r.items() if k != 'dataset'} for r in table('census')}
S = {k: sum(c[k] for c in ce.values()) for k in next(iter(ce.values()))}
show('census', S)
six = 6 * S['offered_values']
assert S['tests'] + S['invalid'] + S['after_hit'] + S['duplicate'] == six
show('census_share', {k: 100 * S[k] / six for k in ('tests', 'duplicate', 'after_hit', 'invalid')})
show('census_ordered_share', 100 * S['offered_values'] / S['scalars'])
show('census_tests_per_scalar', S['tests'] / S['offered_values'])
show('census_hit_rate', 100 * S['hits'] / S['offered_values'])
show('census_hits', {k[4:]: [S[k], 100 * S[k] / S['hits'], 100 * S[k] / S['test_' + k[4:]]] for k in S if k.startswith('hit_')})
show('census_reject_share', 100 * (S['tests'] - S['hits']) / S['tests'])
show('census_open_available', [S['tests'] + S['duplicate'], 100 * S['duplicate'] / (S['tests'] + S['duplicate'])])
mk = R['routes_primary']['mask/repeat']
show('bits_per_test', 8 * mk['f'] / S['tests'])
show('bits_per_alias_test', 8 * mk['d'] / S['duplicate'])
show('unread_per_read', (six - S['tests']) / S['tests'])
show('ordered_share_by_source', {d: round(100 * ce[d]['offered_values'] / ce[d]['scalars'], 1) for d in names})
show('tested_share_by_source', {d: {k: round(100 * ce[d][k] / (6 * ce[d]['offered_values']), 1) for k in ('tests', 'duplicate', 'after_hit', 'invalid')} for d in names})
show('ordered_channels', [S['ordered_channels'], S['channels']])

# ------------------------------------------------------------------ paired runs
allp = []
for part in ('short', 'timing', 'join', 'external'):
    t = table(part + '_pairs')
    g = defaultdict(list)
    for r in t:
        g[r['dataset']].append(r)
    e = dict(pairs=len(t), units=len(g))
    for m in M:
        v = [float(r[m + '_test']) / float(r[m + '_reference']) for r in t]
        e[m] = dict(w=sum(x > 1 for x in v), gm=gm([statistics.median(float(r[m + '_test']) / float(r[m + '_reference']) for r in u) for u in g.values()]), lo=min(v), hi=max(v))
    e['first'] = {k: sum(r['first'] == k for r in t) for k in {r['first'] for r in t}}
    show('pairs_' + part, e)
    if part in ('short', 'timing'):
        allp += t
g = defaultdict(list)
for r in allp:
    g[r['dataset']].append(r)
for m in ('cs', 'ds'):
    show('paired16_' + m, gm([statistics.median(float(r[m + '_ratio']) for r in u) for u in g.values()]))
    for f in ('LN', 'trial'):
        show(f'paired_{m}_{f}_first', [sum(r['first'] == f for r in allp), gm([float(r[m + '_ratio']) for r in allp if r['first'] == f])])
show('paired_cr_below_one', [(r['id'], r['role'], r['dataset'], float(r['cr_ratio'])) for r in allp if float(r['cr_ratio']) < 1])
show('paired_openstack', [(float(r['cs_ratio']), float(r['ds_ratio'])) for r in allp if r['dataset'] == 'OpenStack'])

# ----------------------------------------------------------- other full replays
def system(n):
    t = {r['dataset']: r for r in table(n + '_summary')}
    f = lambda d, k: float(t[d][k]) if t[d][k] else float('nan')
    a = sum(int(t[d]['archive']) for d in names)
    return dict(total=a, saved=100 * (1 - an / a), cr=statistics.fmean(int(t[d]['input']) / int(t[d]['archive']) for d in names),
                cs=statistics.fmean(f(d, 'cs') for d in names), ds=statistics.fmean(f(d, 'ds') for d in names),
                wins=sum(new[d]['archive'] < int(t[d]['archive']) for d in names), exact=sum(t[d]['byte_match'] == 'True' for d in names),
                losers=[d for d in names if new[d]['archive'] > int(t[d]['archive'])],
                gm={m: (gm([new[d][m] / f(d, m) for d in names]) if f(names[0], m) == f(names[0], m) else None) for m in M},
                runs=sum(int(t[d].get('repeats') or 1) for d in names))
for n in ('Denum4', 'zstd3', 'zstd19', 'xz6', 'gzip6', 'lz4'):
    show('system_' + n, system(n))
show('parallel_total', dict(total=sum(par[d]['archive'] for d in names), **{m: statistics.fmean(par[d][m] for d in names) for m in M},
                            wins=sum(new[d]['cr'] > par[d]['cr'] for d in names)))
dn = {r['dataset']: r for r in table('Denum4_summary')}
show('denum_local_vs_published_pct', {d: round(100 * (int(dn[d]['input']) / int(dn[d]['archive']) / float(pub[d]['denum_cr']) - 1), 2) for d in names})
for k in ('zip', 'reducer', 'shrink', 'denum', 'ln'):
    v = [(d, float(pub[d][k + '_cr'])) for d in names if pub[d][k + '_cr']]
    show('published_cr_' + k, [len(v), statistics.fmean(x for _, x in v), sum(new[d]['cr'] > x + .0005 for d, x in v), [d for d, x in v if new[d]['cr'] <= x + .0005]])
for k in ('reducer', 'shrink', 'denum', 'ln'):
    show('published_fidelity_' + k, [sum(pub[d][k + '_fidelity'] == 'PASS' for d in names), sum(pub[d][k + '_fidelity'] == 'N/R' for d in names)])

# ----------------------------------------------------------------- centre block
c = defaultdict(dict)
for r in table('centers'):
    c[r['mode']][r['dataset']] = int(r['archive'])
base = c['pulse']
show('centers', {k: dict(total=sum(v.values()), saved=100 * (1 - sum(base.values()) / sum(v.values())),
                         w=sum(base[d] < v[d] for d in names), t=sum(base[d] == v[d] for d in names), l=sum(base[d] > v[d] for d in names)) for k, v in c.items()})
lite = defaultdict(lambda: [0, 0, 0, 0, []])
for r in table('lite_center'):
    a = lite[r['method']]
    a[0] += 1; a[1] += r['token_match'] == 'True'; a[2] += r['byte_match'] == 'True'
    if r['archive']:
        a[3] += int(float(r['archive'])); a[4].append(base[r['dataset']] < float(r['archive']))
show('loglite', {k: v[:4] + [sum(v[4]), len(v[4])] for k, v in lite.items()})
q = [100 * (1 - base[r['dataset']] / float(r['archive'])) for r in table('lite_center') if r['method'] == 'LogLite-BL']
show('loglite_saving_range', [len(q), min(q), max(q)])

# --------------------------------------------------------------------- Liberty
w = table('LI_windows', 'protocols')
total = int(w[0]['available'])
assert [int(r['start_rank']) for r in w] == [j * (total - 100000) // 15 for j in range(16)]
ex = {(r['mode'], r['dataset']): r for r in table('external_observations')}
modes = {m for m, _ in ex}
L = sorted({d for _, d in ex})
er = {r['dataset']: r for r in table('external_routes')}
ours = {d: int(ex['pulse', d]['archive']) for d in L}
lnx = {d: int(ex['LN', d]['archive']) for d in L}
show('liberty_total', [sum(int(r['size']) for r in w), sum(ours.values()), sum(lnx.values()), 100 * (1 - sum(ours.values()) / sum(lnx.values()))])
show('liberty_exact', {m: sum(ex[m, d]['byte_match'] == 'True' for d in L) for m in modes})
show('liberty_window', {d: [ours[d], lnx[d], round(100 * (1 - ours[d] / lnx[d]), 1), round(100 * ours[d] / sum(ours.values()), 1),
                            int(er[d]['ordered_channels']), int(er[d]['offered_values'])] for d in L})
big = sorted(L, key=lambda d: -ours[d])[:4]
show('liberty_four_largest_share', [big, 100 * sum(ours[d] for d in big) / sum(ours.values()), 100 * sum(lnx[d] for d in big) / sum(lnx.values())])
show('liberty_saving_leave_one', [min((100 * (1 - (sum(ours.values()) - ours[d]) / (sum(lnx.values()) - lnx[d])), d) for d in L),
                                  max((100 * (1 - (sum(ours.values()) - ours[d]) / (sum(lnx.values()) - lnx[d])), d) for d in L)])
show('liberty_saving_ex_four', 100 * (1 - sum(ours[d] for d in L if d not in big) / sum(lnx[d] for d in L if d not in big)))
tc = defaultdict(dict)
for r in table('transfer_controls'):
    tc[r['mode']][r['dataset']] = int(r['archive'])
show('liberty_controls', {k: dict(total=sum(v.values()), saved=100 * (1 - sum(ours.values()) / sum(v.values())),
                                  w=sum(ours[d] < v[d] for d in L), t=sum(ours[d] == v[d] for d in L), l=sum(ours[d] > v[d] for d in L)) for k, v in tc.items()})

# ----------------------------------------------------------------- simulations
sim = table('simulated_contrasts')
g = defaultdict(list)
for r in sim:
    for k in ('minimal', 'nooffer', 'natural', 'subset', 'zero', 'nocross'):
        g[r['regime'], int(r['labels']), k].append(100 * (1 - int(r['pulse']) / int(r[k])))
show('sim_cases', [len(sim), len({r['seed'] for r in sim})])
show('sim', {'/'.join(map(str, k)): [round(statistics.fmean(v), 3), round(min(v), 3), round(max(v), 3)] for k, v in sorted(g.items())})

dev = table('development')
show('development', [len(dev), sum(int(r['archive']) for r in dev), sum(int(r['input']) for r in dev)])

out.write_text(json.dumps(R, indent=1, default=str) + '\n')
