#!/usr/bin/env python3
"""engines/tc.py -- Tax-Calculator (see requirements), tax year 2026, current-law policy, exact calculations, EITC and additional
child tax credit take-up forced to 1 (its records otherwise draw non-take-up at random). Run with requirements-tc.txt installed.

  python engines/tc.py [--work WORK] [--threads N] [household files...]

Input mapping: MARS from the household (married 2, children 4, else 1); n24, nu18, nu06, nu13 and EIC from the children's ages; wages,
self-employment and pensions per adult (e00200p/s, e00900p/s, e01500 = e01700); interest -> e00300, dividends -> e00600 = e00650
(qualified), capitalGains -> p23250, shortTermGains -> p22250, rentalIncome -> e02000, unemployment -> e02300, charitable -> e19800,
mortgageInterest -> e19200, medicalExpenses -> e17500, childCareExpenses -> e32800 with f2441 = children under 13 (at most 2).
Writes WORK/engines/tc/<name>/<partition>/<file>.jsonl: {"id","v":{variable: value rounded to cents}}."""
import json, os, sys
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common
Y = 2026
COLS = ['c00100', 'c04800', 'taxbc', 'c09600', 'eitc', 'c11070', 'c07220', 'odc', 'c07100', 'c07180', 'iitax', 'payrolltax', 'ptax_was', 'setax',
        'ptax_amc', 'niit', 'standard', 'c04470', 'qbided', 'refund']
WORK = None


def rows(hs):
    out = []
    for i, h in enumerate(hs):
        a = h['adults']; k = h['children']; inc = h.get('inc') or {}
        sp = a[1] if len(a) > 1 else {'age': 0, 'wages': 0, 'selfEmployment': 0, 'pension': 0}
        g = lambda key: inc.get(key, 0)
        out.append(dict(RECID=i + 1, MARS=2 if h['married'] else (4 if k else 1), XTOT=len(a) + len(k), FLPDYR=Y, age_head=a[0]['age'],
                        age_spouse=sp['age'] if len(a) > 1 else 0, n24=sum(1 for x in k if x < 17), nu18=sum(1 for x in k if x < 18),
                        nu06=sum(1 for x in k if x < 6), nu13=sum(1 for x in k if x < 13), EIC=min(3, sum(1 for x in k if x < 19)),
                        f2441=min(2, sum(1 for x in k if x < 13)) if g('childCareExpenses') else 0,
                        e00200=a[0]['wages'] + sp['wages'], e00200p=a[0]['wages'], e00200s=sp['wages'],
                        e00900=a[0]['selfEmployment'] + sp['selfEmployment'], e00900p=a[0]['selfEmployment'], e00900s=sp['selfEmployment'],
                        e01500=a[0]['pension'] + sp['pension'], e01700=a[0]['pension'] + sp['pension'],
                        e00300=g('interest'), e00600=g('dividends'), e00650=g('dividends'), p23250=g('capitalGains'), p22250=g('shortTermGains'),
                        e02000=g('rentalIncome'), e02300=g('unemployment'), e19800=g('charitable'), e19200=g('mortgageInterest'),
                        e17500=g('medicalExpenses'), e32800=g('childCareExpenses')))
    return out


def run_group(paths):
    import pandas as pd, taxcalc as tc
    hs = [json.loads(l) for p in paths for l in open(p)]
    recs = tc.Records(data=pd.DataFrame(rows(hs)), start_year=Y, gfactors=None, weights=None, adjust_ratios=None, exact_calculations=True)
    pol = tc.Policy(); pol.implement_reform({'eitc_claim_prob_scale': {Y: 9e99}, 'actc_claim_prob_scale': {Y: 9e99}})
    c = tc.Calculator(policy=pol, records=recs, verbose=False)
    if c.current_year != Y: c.advance_to_year(Y)
    c.calc_all()
    df = c.dataframe(COLS).to_dict(orient='records')
    i = 0
    for p in paths:
        n = sum(1 for _ in open(p))
        with open(common.out_path(WORK, os.path.join('engines', 'tc'), p), 'w') as f:
            for h, r in zip(hs[i:i + n], df[i:i + n]):
                f.write(json.dumps({'id': h['id'], 'v': {k: round(float(v), 2) for k, v in r.items()}}) + '\n')
        i += n
    return len(hs)


def main():
    global WORK
    a = common.parser(__doc__).parse_args(); WORK = os.path.abspath(a.work)
    files = common.shards(WORK, 'US', a.shards)
    groups = [files[i:i + 20] for i in range(0, len(files), 20)]
    total = sum(sum(1 for _ in open(f)) for f in files); done = 0
    with Pool(max(1, min(a.threads, len(groups)))) as pool:
        for n in pool.imap_unordered(run_group, groups):
            done += n; common.progress('tc', done, total)


if __name__ == '__main__':
    main()
