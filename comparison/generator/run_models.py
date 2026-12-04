#!/usr/bin/env python3
"""run_models.py -- run the Lexifina tax model of one country on household files.

  python run_models.py --country US --model /path/to/usglobal [--work WORK] [--threads N] [household files...]

Model interface: an executable per country (environment BENCH_MODEL_US / _UK / _FR, or --model), started as `<executable> --global`;
it reads one JSON input line per household on stdin and writes one JSON output line per household on stdout, matched by "id".
Input line: {"kind":"household","country":CC,"year":2026,"schema":"global/2.0","entity":"household","id":ID,
             "household":{"country","year","id","adults":[{"age","wages","selfEmployment","pension"}],"married","children":[{"age"}],
                          <household amounts>, "usState" (US), "region":"scotland" (UK, Scottish taxpayers)}}
(US lines leave out zero amounts and empty lists, as the US model's state rules read only the keys a household has.)
Model version used for the stored results (sha256 of the executables): see DATASET.md.
Writes WORK/models/<name>/<partition>/<file>.out.jsonl (every output line, verbatim) and <file>.flat.jsonl (headings and
intermediate figures used by compare.py)."""
import json, os, subprocess, sys
from multiprocessing import Pool
import common

NO_PIT = set('AK FL NV NH SD TN TX WA WY'.split())     # US states with no tax on wage income: state income tax 0
FED = {'incomeTax', 'NIIT', 'localIncomeTax'}
CC = EXE = WORK = None


def to_line(h):
    ads = [({k: v for k, v in a.items() if k == 'age' or v} if CC == 'US' else dict(a)) for a in h['adults']]
    hh = {'country': CC, 'year': h['year'], 'adults': ads, 'married': h['married'], 'children': [{'age': x} for x in h['children']], 'id': h['id']}
    hh.update(h.get('inc') or {})
    if CC == 'US':
        hh['usState'] = h['state']
        hh = {k: v for k, v in hh.items() if k in ('id', 'year', 'adults', 'usState') or v not in (0, 0.0, False, [], {}, '', None)}
    if CC == 'UK' and h.get('region') == 'scotland': hh['region'] = 'scotland'
    return {'kind': 'household', 'country': CC, 'year': h['year'], 'schema': 'global/2.0', 'entity': 'household', 'household': hh, 'id': h['id']}


def num(d):
    return {k: v for k, v in (d or {}).items() if isinstance(v, (int, float)) and not isinstance(v, bool)}


def extract(o, h):
    if 'error' in o: return {'id': o.get('id'), 'error': str(o['error'])[:200]}
    heads = {}
    for t in o.get('taxes') or []:
        k = '%s|%s' % (t.get('tax'), t.get('oecd')); heads[k] = heads.get(k, 0) + (t.get('due') or 0)
    pit = o.get('pit') or {}; det = pit.get('detail') or {}; d = num(det)
    for p in det.get('persons') or []:
        for k in ('class1', 'class4', 'class2', 'marriageAllowanceReduction', 'adjustedNetIncome', 'liability'):
            if isinstance(p.get(k), (int, float)): d['sum_' + k] = d.get('sum_' + k, 0) + p[k]
    if isinstance(det.get('parts'), list) and det['parts']:
        try: d['parts'] = float(det['parts'][0])
        except Exception: pass
    if isinstance(det.get('filing'), list) and det['filing']: d['filing'] = det['filing'][0]
    r = {'id': o.get('id'), 'byOecd': o.get('byOecd') or {}, 'heads': heads, 'detail': d, 'benefits': o.get('benefits'),
         'unsupported': [str(u)[:160] for u in (pit.get('unsupported') or [])] + [str(u)[:160] for u in (o.get('unsupported') or [])][:6],
         'gross': o.get('gross'), 'net': o.get('net')}
    if CC == 'US':
        st = [(t.get('tax'), t.get('due') or 0) for t in o.get('taxes') or [] if t.get('oecd') == '1100' and t.get('tax') not in FED]
        pit_heads = [v for n, v in st if 'income tax' in str(n).lower()]
        r['state_income_tax'] = sum(pit_heads) if pit_heads else (0 if h['state'] in NO_PIT else None)
        r['state_other_1100'] = sum(v for n, v in st if 'income tax' not in str(n).lower())
        r['state_heads'] = [n for n, v in st]
    return r


def run_file(path):
    hs = [json.loads(l) for l in open(path)]
    p = subprocess.run([EXE, '--global'], input='\n'.join(json.dumps(to_line(h)) for h in hs) + '\n', capture_output=True, text=True, timeout=3600)
    got = {}
    with open(common.out_path(WORK, 'models', path, '.out.jsonl'), 'w') as f:
        for raw in p.stdout.splitlines():
            try: o = json.loads(raw)
            except Exception: continue
            if o.get('id') is not None:
                got[str(o['id'])] = (o, raw); f.write(raw + '\n')
    errs = 0
    with open(common.out_path(WORK, 'models', path, '.flat.jsonl'), 'w') as f:
        for h in hs:
            o = got.get(h['id'])
            r = extract(o[0], h) if o else {'id': h['id'], 'error': 'no output: ' + p.stderr[-150:]}
            errs += 'error' in r
            f.write(json.dumps(r) + '\n')
    return len(hs), errs


def main():
    global CC, EXE, WORK
    ap = common.parser(__doc__)
    ap.add_argument('--country', required=True, choices=['US', 'UK', 'FR'])
    ap.add_argument('--model', default=None, help='model executable (default: env BENCH_MODEL_<COUNTRY>)')
    a = ap.parse_args()
    CC, WORK = a.country, os.path.abspath(a.work)
    EXE = os.path.abspath(a.model or os.environ.get('BENCH_MODEL_' + CC, ''))
    if not os.path.isfile(EXE): sys.exit('no model executable for %s: pass --model or set BENCH_MODEL_%s' % (CC, CC))
    files = common.shards(WORK, CC, a.shards)
    total = sum(sum(1 for _ in open(f)) for f in files); done = errs = 0
    with Pool(max(1, min(a.threads, len(files)))) as pool:
        for n, e in pool.imap_unordered(run_file, files):
            done += n; errs += e; common.progress('model ' + CC, done, total, errs)
    print('model', CC, done, 'households,', errs, 'errors')


if __name__ == '__main__':
    main()
