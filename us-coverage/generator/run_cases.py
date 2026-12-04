#!/usr/bin/env python3
"""Run cases.parquet through a model executable and compare with the expected figures.

Usage:
  python run_cases.py --cases cases.parquet --exe MODEL [--args "--global"] [--out results.csv] [--batch 400]

The executable reads one JSON input per line on stdin and writes one JSON result per line on stdout; each result has a
`taxes` list whose lines carry `tax` (heading), `level`, `oecd`, `statute` and `due`. The figure a case checks is the sum of
`due` over the lines selected by the case's `output_check` (see SCHEMA.md). A case matches when the figure is within
max(1, 0.5 % of the expected figure). Needs pyarrow.
"""
import argparse, csv, json, shlex, subprocess, sys
import pyarrow.parquet as pq


def figure(out, check):
    tot = 0.0
    for t in out.get('taxes') or []:
        if check.get('levels') and t.get('level') not in check['levels']: continue
        if check.get('oecd') and str(t.get('oecd')) not in check['oecd']: continue
        name = str(t.get('tax', '')).lower()
        if check.get('name_contains') and check['name_contains'].lower() not in name: continue
        if check.get('exclude_contains') and check['exclude_contains'].lower() in (name + str(t.get('name', '')).lower()): continue
        if check.get('statute_contains') and check['statute_contains'] not in str(t.get('statute', '')): continue
        v = t.get('due')
        if v is None: v = t.get('gross', 0)
        tot += float(v or 0)
    return tot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cases', required=True); ap.add_argument('--exe', required=True)
    ap.add_argument('--args', default='--global'); ap.add_argument('--out', default='results.csv')
    ap.add_argument('--batch', type=int, default=400)
    a = ap.parse_args()
    rows = pq.read_table(a.cases).to_pylist()
    res = {}
    for k in range(0, len(rows), a.batch):
        part = rows[k:k + a.batch]
        p = subprocess.run([a.exe] + shlex.split(a.args), input='\n'.join(r['input_json'] for r in part) + '\n',
                           capture_output=True, text=True, timeout=3600)
        for j, o in enumerate(p.stdout.splitlines()):
            try:
                d = json.loads(o)
            except ValueError:
                continue
            cid = d.get('id') or (part[j]['case_id'] if j < len(part) else None)
            res[cid] = d
    n = ok = 0
    with open(a.out, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['case_id', 'provision_ids', 'output_heading', 'expected', 'model', 'match'])
        for r in rows:
            d = res.get(r['case_id'])
            g = None if d is None else round(figure(d, json.loads(r['output_check'])), 2)
            m = g is not None and abs(g - r['expected']) <= max(1.0, 0.005 * abs(r['expected']))
            n += 1; ok += m
            w.writerow([r['case_id'], r['provision_ids'], r['output_heading'], r['expected'], g, 'yes' if m else 'no'])
    print('%d cases, %d match, %d differ or gave no output; details in %s' % (n, ok, n - ok, a.out))


if __name__ == '__main__':
    main()
