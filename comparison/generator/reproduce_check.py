#!/usr/bin/env python3
"""reproduce_check.py STORED REGENERATED -- compare every regenerated Parquet file with the stored file of the same path: same columns,
same rows, same values. Exit status 0 when every regenerated file is identical to the stored one."""
import glob, os, sys
import pyarrow.parquet as pq
stored, regen = sys.argv[1], sys.argv[2]
files = sorted(glob.glob(os.path.join(regen, '**', '*.parquet'), recursive=True))
same = diff = rows = 0
for p in files:
    rel = os.path.relpath(p, regen); s = os.path.join(stored, rel)
    a = pq.read_table(p); b = pq.read_table(s) if os.path.exists(s) else None
    rows += a.num_rows
    if b is not None and a.column_names == b.column_names and a.equals(b):
        same += 1
    else:
        diff += 1
        if b is None: print('not in stored data:', rel)
        else:
            cols = [c for c in a.column_names if c not in b.column_names or not a.column(c).equals(b.column(c))]
            print('differs:', rel, 'columns', cols[:10] or (set(b.column_names) ^ set(a.column_names)))
print('%d files, %d rows: %d identical to the stored files, %d different' % (len(files), rows, same, diff))
sys.exit(0 if diff == 0 and files else 1)
