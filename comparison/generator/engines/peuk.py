#!/usr/bin/env python3
"""engines/peuk.py -- PolicyEngine-UK (see requirements), tax year 2026-27. Run with requirements-peuk.txt installed.

  python engines/peuk.py [--work WORK] [--threads N] [household files...]

Input mapping: one benefit unit and household; wages -> employment_income, selfEmployment -> self_employment_income, pension ->
private_pension_income; couples are married (is_married) and claim the marriage allowance where it lowers tax (the Lexifina UK model
makes that election whenever it does); child benefit claimed; region SCOTLAND for Scottish taxpayers, else LONDON; household interest
-> savings_interest_income and dividends -> dividend_income, split equally between the adults (as the Lexifina UK model does).
Writes WORK/engines/peuk/<name>/<partition>/<file>.jsonl: {"id","v":{variable: value rounded to pence}}."""
import json, os, sys
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common
Y = '2026'
OUT = ['income_tax_before_winter_fuel_payment_charge', 'winter_fuel_payment_charge', 'CB_HITC', 'ni_class_1_employee', 'ni_class_2', 'ni_class_4',
       'ni_class_1_employer', 'child_benefit', 'marriage_allowance', 'adjusted_net_income', 'savings_interest_income', 'dividend_income', 'is_married']
WORK = None


def situation(h, p):
    people, members = {}, []
    n = len(h['adults']); inc = h.get('inc') or {}
    for i, a in enumerate(h['adults']):
        nm = p + 'ad%d' % i
        people[nm] = {'age': {Y: a['age']}, 'employment_income': {Y: a['wages']}, 'self_employment_income': {Y: a['selfEmployment']},
                      'private_pension_income': {Y: a['pension']}, 'would_claim_marriage_allowance': {Y: bool(h['married'])},
                      'savings_interest_income': {Y: inc.get('interest', 0) / n}, 'dividend_income': {Y: inc.get('dividends', 0) / n}}
        members.append(nm)
    for i, age in enumerate(h['children']):
        nm = p + 'ch%d' % i; people[nm] = {'age': {Y: age}}; members.append(nm)
    return people, {p + 'b': {'members': members, 'is_married': {Y: bool(h['married'])}, 'would_claim_child_benefit': {Y: True}}}, \
        {p + 'h': {'members': members, 'region': {Y: 'SCOTLAND' if h.get('region') == 'scotland' else 'LONDON'}}}


def calc_chunk(chunk):
    from policyengine_uk import Simulation
    from policyengine_uk.system import system
    outs = [v for v in OUT if v in system.variables]
    sit = {'people': {}, 'benunits': {}, 'households': {}}
    for j, h in enumerate(chunk):
        pe, bu, hh = situation(h, 'h%d_' % j); sit['people'].update(pe); sit['benunits'].update(bu); sit['households'].update(hh)
    s = Simulation(situation=sit)
    cols = {v: s.calculate(v, int(Y), map_to='household') for v in outs}
    return [{'id': h['id'], 'v': {v: round(float(cols[v][j]), 2) for v in outs}} for j, h in enumerate(chunk)]


def run_file(path):
    hs = [json.loads(l) for l in open(path)]
    out = []
    for i in range(0, len(hs), 100):
        ch = hs[i:i + 100]
        try: out += calc_chunk(ch)
        except Exception:
            for h in ch:
                try: out += calc_chunk([h])
                except Exception as e: out.append({'id': h['id'], 'error': str(e)[:200]})
    with open(common.out_path(WORK, os.path.join('engines', 'peuk'), path), 'w') as f:
        for r in out: f.write(json.dumps(r) + '\n')
    return len(out), sum(1 for r in out if 'error' in r)


def main():
    global WORK
    a = common.parser(__doc__).parse_args(); WORK = os.path.abspath(a.work)
    files = common.shards(WORK, 'UK', a.shards)
    total = sum(sum(1 for _ in open(f)) for f in files); done = errs = 0
    with Pool(max(1, min(a.threads, len(files)))) as pool:
        for n, e in pool.imap_unordered(run_file, files):
            done += n; errs += e; common.progress('peuk', done, total, errs)


if __name__ == '__main__':
    main()
