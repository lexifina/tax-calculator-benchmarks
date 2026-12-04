#!/usr/bin/env python3
"""Generate the cases of the property dataset, run them through model executables, check the properties and write
Parquet files laid out like the published data.

  python run.py --model-map MODELS.tsv --out DIR [--jobs N] [--tiers T1,T3] [--models CH,US] [--tasks 1,2] [--limit N]
  python run.py --list [--tiers ...] [--models ...]          list the tasks (id, tier, model, region, planned cases)

--model-map is a tab-separated file `model<TAB>path-to-executable` (or give --model CC=PATH, repeatable). Any program
that follows the interface in runner.py can stand in for a model, so the same cases and checks apply to any calculator.
--check-sha compares every executable with the frozen build hashes in models.tsv before running.
"""
import argparse, hashlib, os, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from taxprops import cases, runner, records  # noqa: E402


def all_tasks():
    return cases.plan() + cases.plan_ext()


def select(ts, a):
    if a.tiers: ts = [t for t in ts if t.tier.split('-')[0] in a.tiers.split(',') or t.tier in a.tiers.split(',')]
    if a.models: ts = [t for t in ts if t.d in a.models.split(',')]
    if a.tasks: ts = [t for t in ts if t.tid in {int(x) for x in a.tasks.split(',')}]
    if a.limit: ts = ts[:a.limit]
    return ts


def model_map(a):
    m = {}
    if a.model_map:
        for line in open(a.model_map):
            p = line.rstrip('\n').split('\t')
            if len(p) >= 2 and p[0] and not p[0].startswith('#') and p[0] != 'model': m[p[0]] = p[1]
    for x in a.model or []:
        k, v = x.split('=', 1); m[k] = v
    return m


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def one(t, exe, out):
    rows = runner.run_task(t, exe)
    path = records.part_path(out, cases.cc_line(t.d), t.region, t.tier, t.tid)
    return t.tid, records.write_rows(rows, path), path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--model-map'); ap.add_argument('--model', action='append')
    ap.add_argument('--out'); ap.add_argument('--jobs', type=int, default=os.cpu_count())
    ap.add_argument('--tiers'); ap.add_argument('--models'); ap.add_argument('--tasks'); ap.add_argument('--limit', type=int)
    ap.add_argument('--list', action='store_true'); ap.add_argument('--check-sha', action='store_true')
    a = ap.parse_args()
    ts = select(all_tasks(), a)
    if a.list:
        for t in ts: print('%d\t%s\t%s\t%s' % (t.tid, t.tier, t.d, t.region))
        return 0
    mm = model_map(a)
    miss = sorted({t.d for t in ts} - set(mm))
    if miss: sys.exit('no executable for: %s' % ' '.join(miss))
    if a.check_sha:
        want = {}
        for line in open(os.path.join(cases.GRID_DIR, 'models.tsv')):
            p = line.rstrip('\n').split('\t')
            if len(p) >= 3 and p[0] != 'model': want[p[0]] = p[2]
        bad = [d for d in sorted({t.d for t in ts}) if sha256(mm[d]) != want.get(d)]
        if bad: sys.exit('executable differs from the frozen build: %s' % ' '.join(bad))
    t0 = time.time(); n = 0
    with ProcessPoolExecutor(a.jobs) as ex:
        futs = [ex.submit(one, t, mm[t.d], a.out) for t in ts]
        for f in as_completed(futs):
            tid, rows, path = f.result(); n += rows
            print('task %d: %d rows -> %s' % (tid, rows, path), flush=True)
    print('%d tasks, %d rows, %.0f s' % (len(ts), n, time.time() - t0))
    return 0


if __name__ == '__main__':
    sys.exit(main())
