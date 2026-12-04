#!/usr/bin/env python3
"""Rerun the tasks of one or more partitions (country and region) and compare their digests with the published ones.

  python verify.py --partition DE/none --partition US/AK --model-map MODELS.tsv [--jobs N]
  python verify.py --list                       published partitions: rows, tasks, digest

A partition passes when every task digest and the partition digest equal those in digests/ (see taxprops/digest.py
for the exact serialisation). Exit status 0 only if every partition passes.
"""
import argparse, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import pyarrow.parquet as pq
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run as R  # noqa: E402
from taxprops import cases, runner, digest  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DIGESTS = os.environ.get('PROPS_DIGESTS', os.path.join(HERE, '..', 'digests'))


def published():
    parts = {(r['country'], r['region']): r for r in pq.read_table(os.path.join(DIGESTS, 'partitions.parquet')).to_pylist()}
    tasks = {}
    for r in pq.read_table(os.path.join(DIGESTS, 'tasks.parquet')).to_pylist():
        tasks[r['task']] = r
    return parts, tasks


def one(t, exe):
    rows = runner.run_task(t, exe)
    return t.tid, digest.task_digest(rows), len(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--partition', action='append', default=[]); ap.add_argument('--model-map'); ap.add_argument('--model', action='append')
    ap.add_argument('--jobs', type=int, default=os.cpu_count()); ap.add_argument('--list', action='store_true')
    a = ap.parse_args()
    parts, tasks = published()
    if a.list:
        for (c, r), p in sorted(parts.items()): print('%s/%s\t%d rows\t%d tasks\t%s' % (c, r, p['rows'], p['tasks'], p['sha256']))
        return 0
    plan = {t.tid: t for t in R.all_tasks()}
    mm = R.model_map(argparse.Namespace(model_map=a.model_map, model=a.model))
    ok = True
    for spec in a.partition:
        c, r = spec.split('/', 1)
        p = parts.get((c, r))
        if not p: print('%s: not a published partition' % spec); ok = False; continue
        tids = sorted(t for t, x in tasks.items() if x['country'] == c and x['region'] == r)
        t0 = time.time()
        with ProcessPoolExecutor(a.jobs) as ex:
            res = list(ex.map(one, [plan[t] for t in tids], [mm[plan[t].d] for t in tids]))
        got = {tid: d for tid, d, _ in res}
        bad = [tid for tid in tids if got[tid] != tasks[tid]['sha256']]
        pd = digest.partition_digest(got)
        good = not bad and pd == p['sha256']
        ok = ok and good
        print('%s: %d tasks, %d rows rerun in %.0f s; partition digest %s %s%s' % (
            spec, len(tids), sum(n for _, _, n in res), time.time() - t0, pd, 'MATCHES' if good else 'DIFFERS',
            (' (tasks differing: %s)' % ','.join(map(str, bad[:10]))) if bad else ''))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
