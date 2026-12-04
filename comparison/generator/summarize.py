#!/usr/bin/env python3
"""summarize.py DATA -- agreement per country, engine and heading (and per US state for PolicyEngine-US), from the Parquet tables."""
import glob, os, re, sys, collections
import pyarrow.parquet as pq
data = sys.argv[1]
tot = collections.defaultdict(lambda: [0, 0]); st = collections.defaultdict(lambda: [0, 0])
for p in glob.glob(os.path.join(data, 'country=*', 'engine=*', '*', '*.parquet')):
    cc, en, part = re.search(r'country=(\w+)/engine=(\w+)/([^/]+)/', p.replace(os.sep, '/')).groups()
    t = pq.read_table(p, columns=None)
    for c in t.column_names:
        if not c.startswith('agree_'): continue
        v = [x for x in t.column(c).to_pylist() if x is not None]
        k = (cc, en, c[6:]); tot[k][0] += len(v); tot[k][1] += sum(v)
        if en == 'peus': s = st[(part, c[6:])]; s[0] += len(v); s[1] += sum(v)
for (cc, en, h), (n, a) in sorted(tot.items()):
    print('%s %-5s %-20s %10d cases  %6.2f %% agree' % (cc, en, h, n, 100.0 * a / max(1, n)))
for (part, h), (n, a) in sorted(st.items()):
    if h in ('state_income_tax', 'fed_income_tax'): print('US %-9s %-18s %8d cases  %6.2f %% agree' % (part, h, n, 100.0 * a / max(1, n)))
