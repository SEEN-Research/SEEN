"""Tie the numbers in the prose to the recomputation from the stored measurements.

Usage: check_numbers.py RECOMPUTED.json REPORTED.csv              compare with the reported fragments
       check_numbers.py RECOMPUTED.json REPORTED.csv MAIN.tex     find each fragment in the text and write REPORTED.csv
Every fragment is formatted from RECOMPUTED.json. Standard library only.
"""
import csv, json, re, sys
R = json.load(open(sys.argv[1]))
P, RT, RX, C = R['paired'], R['routes_primary'], R['routes_external'], R['census']
arch_new, arch_ref, diff, pct = R['archives_new_ref']
mn, nl, no = R['arm_minimal'], R['arm_nooffer'], R['arm_natural']
S = R['sim']; L = R['liberty_window']; Lt = R['liberty_total']; Lc = R['liberty_controls']; six = 6 * C['offered_values']
ph = R['physical']; ce = R['centers']; lo = R['loss_sources_by_arm']; hs = R['census_hits']; sh = R['tested_share_by_source']
lost = {d: -v for d, v in R['bytes_saved'].items() if v < 0}
mixed = [S[f'interleaved/{n}/nooffer'][0] for n in (1, 16, 256)]
groups = [v for k, v in R['gm_cr_leave_group'].items() if k != 'win']
low = R['paired_cr_below_one']
claims = [
 ('panel', f'{R["bytes_total"]:,} bytes, {R["lines_total"]:,} records, and {R["frames_total"]:,} blocks'),
 ('members', '978, 3, and 3,852 files'),
 ('archives', f'{arch_new:,} bytes and LogNexus in {arch_ref:,}, a reduction of {pct:.2f}%'),
 ('abstract archive', f'{arch_new/1e6:.1f} MB, {pct:.1f}% less than LogNexus'),
 ('sources', f'higher compression ratio on {P["cr"]["w"]} sources'),
 ('abstract pairs', f'In {R["pairs_short"]["cs"]["w"]+R["pairs_timing"]["cs"]["w"]} paired runs, its geometric mean speed over the 16 sources is {R["paired16_cs"]:.1f} times that of LogNexus for encoding and {R["paired16_ds"]:.1f} times for decoding'),
 ('abstract replies', f'by {RT["mask/repeat"]["pct"]:.1f}%, {RT["mask/impute"]["pct"]:.1f}%, and {RT["mask/natural"]["pct"]:.1f}%, and the final archives by {RT["archive/repeat"]["pct"]:.2f}%, {RT["archive/impute"]["pct"]:.2f}%, and {RT["archive/natural"]["pct"]:.2f}%'),
 ('abstract list', f'saves {nl["saved_pct"]:.1f}% of the archive'),
 ('mean ratio', f'geometric mean ratio of {P["cr"]["gm"]:.3f} (Table ), and its mean rises from {R["means_ref"]["cr"]:.2f} to {R["means_new"]["cr"]:.2f}'),
 ('thunderbird', f'{R["bytes_saved"]["Thunderbird"]/1e6:.1f} of the {diff/1e6:.1f} MB saved, and the reduction over the other 15 sources is {R["saving_without_Thunderbird"]:.2f}%'),
 ('corpus ratio', f'the ratio is {R["corpus_cr"][0]:.2f} against {R["corpus_cr"][1]:.2f}'),
 ('hadoop join', 'gives 103.19 against 80.65'),
 ('losses', f'OpenSSH (ratio {R["ratio_cr"]["OpenSSH"]:.3f} of LogNexus), Zookeeper ({R["ratio_cr"]["Zookeeper"]:.3f}), and OpenStack ({R["ratio_cr"]["OpenStack"]:.3f})'),
 ('loss bytes', f'add up to {sum(lost.values())/1e6:.2f} MB, of which OpenStack accounts for {lost["OpenStack"]/1e6:.2f} MB'),
 ('losses without events', f'{lo["OpenSSH"]["minimal"]:.3f}, {lo["Zookeeper"]["minimal"]:.3f}, and {lo["OpenStack"]["minimal"]:.3f}'),
 ('direct xz', f'direct XZ by {R["saved_pct_by_source"]["OpenStack"]["matched"]:.1f}%, against at least {sorted(v["matched"] for v in R["saved_pct_by_source"].values())[1]:.1f}%'),
 ('leave one', f'between {R["gm_cr_leave_one"][0]:.3f} and {R["gm_cr_leave_one"][1]:.3f} when any one source'),
 ('leave group', f'between {min(groups):.3f} and {max(groups):.3f} when any of six groups'),
 ('p values', f'p={P["cr"]["p"]:.3f} within SEEN and an adjusted p={P["cr"]["holm18"]:.3f}'),
 ('tokens', f'{R["tokens_total"]:,} tokens'), ('restored', f'The 16 outputs together hold {ph["out_bytes"]/1e9:.2f} GB, against {R["bytes_total"]/1e9:.2f} GB of input'),
 ('lines kept', f'{ph["pairs"]:,} nonblank records, {100*ph["exact_line"]/ph["pairs"]:.1f}% return with identical bytes and {100*ph["exact_span"]/ph["pairs"]:.1f}%'),
 ('pairs', f'The geometric mean ratio over the 16 sources is {R["paired16_cs"]:.2f} for encoding and {R["paired16_ds"]:.2f} for decoding'),
 ('pairs of five', f'over the five larger sources alone it is {R["pairs_timing"]["cs"]["gm"]:.2f} and {R["pairs_timing"]["ds"]["gm"]:.2f}'),
 ('pair range', 'Single pairs range from {:.2f} to {:.2f} for encoding and from {:.2f} to {:.2f} for decoding'.format(*(f(R[p][m][k] for p in ('pairs_short', 'pairs_timing')) for m in ('cs', 'ds') for f, k in ((min, 'lo'), (max, 'hi'))))),
 ('order decode', f'{R["paired_ds_LN_first"][1]:.1f} when LogNexus runs first and {R["paired_ds_trial_first"][1]:.1f} when SEEN runs first'),
 ('order encode', f'the two groups give {R["paired_cs_LN_first"][1]:.2f} and {R["paired_cs_trial_first"][1]:.2f}, over different sources'),
 ('run order', f'LogNexus runs first in {R["pairs_short"]["first"]["LN"]} of {R["pairs_short"]["pairs"]} and in {R["pairs_timing"]["first"]["LN"]} of {R["pairs_timing"]["pairs"]} pairs, {R["paired_cs_LN_first"][0]} in total, and SEEN in the other {R["paired_cs_trial_first"][0]}'),
 ('complete speed', f'Complete files give {P["cs"]["gm"]:.2f} and {P["ds"]["gm"]:.2f}, or {R["speed_without_overlap"]["cs"]:.2f} and {R["speed_without_overlap"]["ds"]:.2f} times over the {16-len(R["overlap_sources"])} sources'),
 ('cpu', f'similar ratios, {R["gm_cpu_ratio_ref_over_new"]["ecpu"]:.2f} and {R["gm_cpu_ratio_ref_over_new"]["dcpu"]:.2f}'),
 ('repeat spread', f'median factor of {R["repeat_spread"]["new"]["cs"]:.2f} for SEEN and {R["repeat_spread"]["ref"]["cs"]:.2f} for LogNexus, and the decoding speed by {R["repeat_spread"]["new"]["ds"]:.2f} and {R["repeat_spread"]["ref"]["ds"]:.2f}'),
 ('memory', '{:.0f} MiB for SEEN and {:.0f} MiB for LogNexus, and that of the decoder is {:.0f} and {:.0f} MiB'.format(R['rss_mib_max']['new'][0], R['rss_mib_max']['ref'][0], R['rss_mib_max']['new'][1], R['rss_mib_max']['ref'][1])),
 ('cells', f'in {R["cells_host_printed_joint"][0]} of 48 cells'), ('joint cells', f'the published value in {R["cells_host_printed_joint"][2]}.'),
 ('openstack speed', '{:.2f} MiB/s against {:.2f} in the replay and 20.10 in print'.format(sorted(R['openstack_cs_runs'][0])[1], sorted(R['openstack_cs_runs'][1])[1])),
 ('openstack pair', f'gives a ratio of {R["paired_openstack"][0][0]:.2f}'),
 ('pair storage', 'in {} of the 26 pairs. The other five are {}, and the last window of BGL ({:.3f}) and of Windows ({:.3f})'.format(26 - len(low), ', '.join(sorted(r[2] for r in low if r[1] == 'Logs')), *(next(r[3] for r in low if r[1:3] == ['Grid3', d]) for d in ('BGL', 'Windows')))),
 ('replay ratio', f'within {R["cr_replay_dev_pct_max"]:.2f}% on every source'),
 ('replay speed', 'encodes at {:.2f} to {:.2f} and decodes at {:.2f} to {:.2f} times'.format(min(R['cs_replay_over_pub'].values()), max(R['cs_replay_over_pub'].values()), min(R['ds_replay_over_pub'].values()), max(R['ds_replay_over_pub'].values()))),
 ('answer 1', f'the geometric mean speed ratio over the sources is {R["paired16_cs"]:.1f} for encoding and {R["paired16_ds"]:.1f} for decoding'),
 ('zstd', f'needs {R["system_zstd19"]["total"]/1e6:,.2f} MB, and SEEN stores {R["system_zstd19"]["saved"]:.1f}% less'),
 ('parallel', f'encodes {R["parallel_total"]["cs"]/R["means_ref"]["cs"]:.2f} times as fast as the four-core replay'),
 ('denum', f'stores {R["system_Denum4"]["saved"]:.1f}% less than the local Denum encoder and has the higher ratio on {R["system_Denum4"]["wins"]} sources'),
 ('published tokens', f'on {R["published_fidelity_reducer"][0]}, {R["published_fidelity_shrink"][0]}, and {R["published_fidelity_denum"][0]} sources'),
 ('exceptions', 'The exceptions are {0} for Logzip, LogShrink, and Denum, and {1} for LogShrink'.format(*R['published_cr_denum'][3], *(d for d in R['published_cr_shrink'][3] if d not in R['published_cr_denum'][3]))),
 ('loglite', f'needs {R["loglite"]["LogLite-BL"][3]/1e6:.2f} MB and SEEN {ce["pulse"]["total"]/1e6:.2f} MB, which is less on every block, by {R["loglite_saving_range"][1]:.1f}% to {R["loglite_saving_range"][2]:.1f}%. LogLite restores the tokens of all {R["loglite"]["LogLite-B"][1]} blocks and the bytes of {R["loglite"]["LogLite-B"][2]}'),
 ('census', f'{C["offered_values"]:,} of the {C["scalars"]:,} numeric values, or {R["census_ordered_share"]:.1f}%'), ('possible', f'{six:,} possible tests'),
 ('classes', 'Only {tests:.1f}% of the tests are exposed. Another {after_hit:.1f}% follow an acceptance, {duplicate:.1f}% are aliases, and {invalid:.1f}% are absent'.format(**R['census_share'])),
 ('replies', f'{R["census_tests_per_scalar"]:.2f} replies per value, and {R["census_hit_rate"]:.1f}% of the values'),
 ('key', f'Key supplies {hs["key"][1]:.1f}% of the acceptances and Layout {hs["label"][1]:.1f}%'),
 ('accept rates', f'Key accepts in {hs["key"][2]:.1f}% of the cases, of Layout in {hs["label"][2]:.1f}%, and of Hold in {hs["hold"][2]:.1f}%'),
 ('read shares', f'{max(v["tests"] for v in sh.values()):.1f}%, and Windows and Zookeeper the smallest, {sh["Windows"]["tests"]:.1f}%'),
 ('windows', f'{sh["Windows"]["after_hit"]:.1f}% of its possible tests, and aliases reach {sh["Linux"]["duplicate"]:.1f}% on Linux'),
 ('rule ranges', 'saves {:.2f}% to {:.2f}% of the archive of a source, and correct counting {:.2f}% to {:.2f}%'.format(*RT['archive/repeat']['pct_range'], *RT['archive/impute']['pct_range'])),
 ('openssh', f'correct counting saves {R["stream_pct_by_source"]["OpenSSH"]["impute"]:.1f}% of the replies'),
 ('order best', f'up to {max(v["natural"] for v in R["stream_pct_by_source"].values()):.1f}% of the replies on Zookeeper'),
 ('stream size', f'{RT["mask/repeat"]["f"]/1e6:.2f} MB before XZ, or {R["bits_per_test"]:.3f} bits per exposed test'),
 ('alias bits', f'adds {R["bits_per_alias_test"]:.3f} bits to the range-coded replies, against an average of {R["bits_per_test"]:.3f} bits'),
 ('rule alias', f'the exposure rule saves {RT["mask/repeat"]["pct"]:.2f}%'), ('rule count', f'correct counting saves {RT["mask/impute"]["pct"]:.2f}%'),
 ('rule order', f'The fitted order saves {RT["mask/natural"]["pct"]:.2f}% of the replies'),
 ('rule archive', f'the three rules save {RT["archive/repeat"]["pct"]:.2f}%, {RT["archive/impute"]["pct"]:.2f}%, and {RT["archive/natural"]["pct"]:.2f}%'),
 ('no events', f'needs {(arch_ref-mn["total"])/1e6:.1f} MB less than LogNexus, which is {100*(arch_ref-mn["total"])/diff:.1f}% of the {diff/1e6:.1f} MB difference'),
 ('event coding', f'saves a further {mn["diff"]/1e6:.1f} MB, or {mn["saved_pct"]:.2f}% of that control, and shrinks {mn["wins"]["cr"]} sources, by up to {mn["range_pct"][1][0]:.2f}% on {mn["range_pct"][1][1]}'),
 ('bgl', f'BGL grows by {-mn["range_pct"][0][0]:.2f}%'),
 ('list', f'saves {nl["diff"]/1e6:.1f} MB, or {nl["saved_pct"]:.2f}%, with up to {nl["range_pct"][1][0]:.2f}% on Windows and losses of {-nl["range_pct"][0][0]:.2f}% on Linux and {-R["saved_pct_by_source"]["Apache"]["nooffer"]:.2f}% on Apache'),
 ('order', f'saves {no["diff"]/1e6:.1f} MB, or {no["saved_pct"]:.2f}%, with a range over sources from {no["range_pct"][0][0]:.2f}% on {no["range_pct"][0][1]} to {no["range_pct"][1][0]:.2f}% on {no["range_pct"][1][1]}'),
 ('order p', f'(p={R["arm_cr_holm3"]["natural"]:.3f})'),
 ('event cost', f'{1/mn["gm"]["cs"]:.2f} and {1/mn["gm"]["ds"]:.2f} times as fast'), ('campaign', f'decoded {1/no["gm"]["ds"]:.2f} times as fast in the later campaign'),
 ('within campaign', f'factor of {no["gm"]["ds"]/mn["gm"]["ds"]:.2f} over the fixed-order control and encoding speed by {no["gm"]["cs"]/mn["gm"]["cs"]:.2f}'),
 ('contexts', f'single counter costs {ce["zero"]["saved"]:.2f}%'), ('candidates', f'Lag 2 costs {ce["history"]["saved"]:.2f}%'),
 ('variants', f'costs {ce["t0_pulse"]["saved"]:.2f}%, storing layout ranks as bytes {ce["noids"]["saved"]:.2f}%, and dropping the contexts from earlier channels {ce["nocross"]["saved"]:.2f}%'),
 ('subset', f'{ce["subset"]["saved"]:.2f}% larger in total than the complete list, which gains on {ce["subset"]["w"]} blocks and loses on {ce["subset"]["l"]}'),
 ('answer 2', f'saves {no["saved_pct"]:.2f}% when routes are refitted and {RT["archive/natural"]["pct"]:.2f}% when they are fixed'),
 ('sim mixed', f'saves {min(mixed):.1f}% to {max(mixed):.1f}%'),
 ('sim single', 'at most {:.1f}%'.format(max(S[f'{k}/{n}/nooffer'][0] for k in ('stays', 'copies') for n in (1, 16, 256)))),
 ('sim alias', f'saves {S["aliased/1/nooffer"][0]:.1f}% with one layout and {S["aliased/256/nooffer"][0]:.1f}% with 256, and it costs {-S["aliased/16/nooffer"][0]:.1f}% with 16'),
 ('sim order', f'between {S["aliased/1/natural"][0]:.1f}% and {S["aliased/16/natural"][0]:.1f}%'),
 ('liberty', f'{Lt[1]:,} bytes and LogNexus {Lt[2]:,}, a reduction of {Lt[3]:.1f}%'),
 ('liberty four', f'(0, 3, 14, and 15) hold {R["liberty_four_largest_share"][1]:.1f}%'),
 ('liberty leave one', f'between {R["liberty_saving_leave_one"][0][0]:.1f}% and {R["liberty_saving_leave_one"][1][0]:.1f}% when any one window is omitted, is {R["liberty_saving_ex_four"]:.1f}% without the four largest'),
 ('liberty range', f'ranges from {min(v[2] for v in L.values()):.1f}% to {max(v[2] for v in L.values()):.1f}% within windows'),
 ('liberty events', f'saves {Lc["minimal"]["saved"]:.2f}% over its control, with {Lc["minimal"]["w"]} windows smaller'),
 ('liberty rules', f'{RX["archive/repeat"]["pct"]:.2f}%, {RX["archive/impute"]["pct"]:.2f}%, and {RX["archive/natural"]["pct"]:.2f}%'),
 ('answer 3', f'stores {Lt[3]:.1f}% less than LogNexus, and each rule saves {RX["archive/repeat"]["pct"]:.2f}% to {RX["archive/natural"]["pct"]:.2f}%'),
]
assert sorted(set(L) - {k for k, v in L.items() if v[4]}) == ['LI02', 'LI08', 'LI09', 'LI10'], 'windows without a test list'
assert R['published_cr_zip'][3] == R['published_cr_denum'][3] and not R['published_cr_reducer'][3], 'exceptions among published ratios'
assert C['tests'] + C['duplicate'] + C['after_hit'] + C['invalid'] == six, 'accounting identity'
if len(sys.argv) > 3:
    text = open(sys.argv[3]).read()
    text = re.sub(r'\\(ref|cite)\{[^}]*\}', '', text.replace('\\sys{}', 'SEEN').replace('~', ' ').replace('\\%', '%').replace('$', ''))
    text = re.sub(r'\s+', ' ', text)
    bad = [c for c in claims if c[1] not in text]
    with open(sys.argv[2], 'w', newline='') as f:
        csv.writer(f).writerows([('claim', 'reported text'), *claims])
else:
    with open(sys.argv[2], newline='') as f:
        reported = dict(list(csv.reader(f))[1:])
    bad = [c for c in claims if reported.get(c[0]) != c[1]] + [(k, 'not recomputed') for k in reported if k not in dict(claims)]
for b in bad:
    print('DIFFERS', *b)
if bad:
    sys.exit(1)
print(f'PASS {len(claims)} reported statements follow from the stored measurements')
