"""Recompute the probabilities of a test history from Table 2 and compare with the codec.

Usage: history_model.py DUMP.csv, where DUMP.csv is the output of code/history_model.cpp.
Written from the definitions in the paper. Standard library only.
"""
import csv, sys
from collections import defaultdict

ONE = 2 ** 14


def refine(counter, prior, weight):                      # Equation (6)
    h, n = counter
    return (ONE * h + weight * prior + (n + weight) // 2) // (n + weight)


def update(counter, accepted):                           # halve first, then add the new reply
    h, n = counter
    if n == 3500:
        h, n = (h + 1) // 2, 1750
    counter[:] = [h + accepted, n + 1]


tables = [defaultdict(lambda: [0, 0]) for _ in range(8)]
replies, run, last_test, last_reject, last_layout, seen, extremes = 0, 0, -1, -1, None, 0, [ONE, 0]
length = lambda value, cap: min(cap, value.bit_length())
with open(sys.argv[1], newline='') as f:
    for row in csv.DictReader(f):
        t, layout, changes, changed, reject, reference = (int(row[k]) for k in
            ('record', 'layout', 'change_bits', 'changed_channels', 'reply', 'probability'))
        a = length(run, 31)                              # accept run since the last rejection
        g = length(t - last_test - 1, 7)                 # records strictly between two tests
        r = length(t - last_reject, 31)                  # records since the last rejection
        moved = int(layout != last_layout)               # layout differs from the previous test
        b2, b3, b7 = replies % 4, replies % 8, replies % 128
        key = (layout * 2654435761 % 2 ** 32) >> 24      # eight-bit layout hash
        context = [(), a, b7, (a, g, b2), (r, g, b2), (changes, min(7, changed), b2), (changes, moved, b2, a), (key, moved, b3)]
        used = [table[c] for table, c in zip(tables, context)]
        q = refine(used[0], ONE // 2, 1)
        q = refine(used[1], q, 3)
        q = refine(used[2], q, 8)
        q = (refine(used[3], q, 12) + refine(used[4], q, 12) + 1) // 2
        q = refine(used[6], (3 * q + refine(used[5], q, 12) + 2) // 4, 18)
        q = refine(used[7], q, 24)
        q = min(ONE - 1, max(1, q))
        assert q == reference, (t, q, reference)
        for counter in used:
            update(counter, 1 - reject)
        replies, last_test, last_layout = replies * 2 + reject, t, layout
        run, last_reject = (0, t) if reject else (run + 1, last_reject)
        seen, extremes = seen + 1, [min(extremes[0], q), max(extremes[1], q)]
assert seen > 7000, 'the dump must exercise the halving rule'
print(f'PASS {seen} probabilities equal the codec, range {extremes[0]} to {extremes[1]} of {ONE}')
