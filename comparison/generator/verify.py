#!/usr/bin/env python3
"""verify.py -- canonical digests of the comparison tables, so that a rerun can prove it produced exactly the published results.

  python verify.py DATA                                  check every partition in DATA against digests/DIGESTS.tsv
  python verify.py DATA --write digests/DIGESTS.tsv      write the digests of DATA

DATA is a folder written by compare.py (country=CC/engine=E/<partition>/*.parquet). A partition is one country, engine and state
(US: state=XX; UK: region=england|scotland; France: all). The digests cover figures only, never text: notes in a model's output may
differ in wording between builds of the same model version without any figure changing. For each case, two canonical lines:

  ours:   case_id, 1 or 0 for an error, ours_<heading>..., ours_step_<step>...
  engine: case_id, 1 or 0 for an error, eng_<heading>..., eng_step_<step>..., then every engine variable of eng_json as name=value,
          sorted by name

Headings and steps in the fixed order of HEADS and STEPS below. Fields are separated by TAB. Null is the empty string; a number is
formatted '%.2f' after rounding to 2 decimals (-0.00 written 0.00). Each line is hashed (sha256,
UTF-8), and the partition digest is the sha256 of the lines 'case_id TAB line-hash LF' sorted by case_id. The digests do not depend on
the Parquet bytes, so any pyarrow version gives the same result."""
import argparse, glob, hashlib, json, os, re, sys
from multiprocessing import Pool
import pyarrow.parquet as pq

HEADS = {'US': ['fed_income_tax', 'payroll_employee', 'payroll_employer', 'state_income_tax'],
         'UK': ['income_tax', 'hicbc', 'wfp_charge', 'ni_employee', 'ni_employer'],
         'FR': ['impot_revenu', 'cehr_cdhr', 'contrib_employee']}
STEPS = {'US': ['agi', 'se_tax', 'standard_deduction', 'itemized', 'taxable_income', 'tax_before_credits', 'eitc', 'ctc_odc', 'cdcc'],
         'UK': ['child_benefit', 'class1', 'class4'],
         'FR': ['employee_contributions', 'csg_crds_wages', 'taxable_salaries', 'parts', 'rni', 'decote']}


def fmt(v):
    if v is None: return ''
    if isinstance(v, bool): return '1' if v else '0'
    if isinstance(v, (int, float)):
        s = '%.2f' % round(float(v), 2)
        return '0.00' if s == '-0.00' else s
    return str(v)


def lines(row, cc):
    ours = [row['case_id'], '1' if row.get('ours_error') else '0'] + [fmt(row.get('ours_' + h)) for h in HEADS[cc]] + \
           [fmt(row.get('ours_step_' + s)) for s in STEPS[cc]]
    eng = [row['case_id'], '1' if row.get('eng_error') else '0'] + [fmt(row.get('eng_' + h)) for h in HEADS[cc]] + \
          [fmt(row.get('eng_step_' + s)) for s in STEPS[cc]]
    ej = json.loads(row['eng_json']) if row.get('eng_json') else None
    if isinstance(ej, dict): eng += ['%s=%s' % (k, fmt(ej[k])) for k in sorted(ej)]
    h = lambda xs: hashlib.sha256('\t'.join(xs).encode('utf-8')).hexdigest()
    return h(ours), h(eng)


def file_hashes(path):
    m = re.search(r'country=(\w+)[/\\]engine=(\w+)[/\\]([^/\\]+)[/\\]', path)
    cc, en, part = m.groups()
    t = pq.read_table(path).to_pylist()
    return (cc, en, part), [(r['case_id'],) + lines(r, cc) for r in t]


def digests(data, threads):
    files = sorted(glob.glob(os.path.join(data, 'country=*', 'engine=*', '*', '*.parquet')))
    parts = {}
    with Pool(threads) as pool:
        for key, rows in pool.imap_unordered(file_hashes, files, chunksize=2):
            parts.setdefault(key, []).extend(rows)
    out = {}
    for key, rows in parts.items():
        rows.sort()
        ho = hashlib.sha256(); he = hashlib.sha256()
        for cid, a, b in rows:
            ho.update(('%s\t%s\n' % (cid, a)).encode('utf-8')); he.update(('%s\t%s\n' % (cid, b)).encode('utf-8'))
        out[key] = (len(rows), ho.hexdigest(), he.hexdigest())
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('data')
    ap.add_argument('--digests', default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'digests', 'DIGESTS.tsv'))
    ap.add_argument('--write', default=None, help='write the digests of DATA to this file instead of checking')
    ap.add_argument('--threads', type=int, default=int(os.environ.get('BENCH_THREADS', os.cpu_count() or 1)))
    a = ap.parse_args()
    d = digests(a.data, a.threads)
    if a.write:
        with open(a.write, 'w') as f:
            f.write('country\tengine\tpartition\tcases\tours_sha256\tengine_sha256\n')
            for (cc, en, part), (n, ho, he) in sorted(d.items()):
                f.write('%s\t%s\t%s\t%d\t%s\t%s\n' % (cc, en, part, n, ho, he))
        print('wrote', len(d), 'partition digests to', a.write)
        return
    ref = {}
    for i, l in enumerate(open(a.digests)):
        if i == 0: continue
        cc, en, part, n, ho, he = l.rstrip('\n').split('\t'); ref[(cc, en, part)] = (int(n), ho, he)
    ok = bad = 0
    for key, v in sorted(d.items()):
        r = ref.get(key)
        if r == v: ok += 1; print('match   ', *key, v[0], 'cases')
        else:
            bad += 1
            print('MISMATCH', *key, 'cases %d (published %s)' % (v[0], r[0] if r else '-'),
                  'ours %s' % ('same' if r and r[1] == v[1] else 'differs'), 'engine %s' % ('same' if r and r[2] == v[2] else 'differs'))
    print('%d partitions match the published digests, %d do not' % (ok, bad))
    sys.exit(0 if bad == 0 and ok else 1)


if __name__ == '__main__':
    main()
