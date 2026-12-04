#!/usr/bin/env python3
"""engines/peus.py -- PolicyEngine-US (see requirements), tax year 2026: federal income tax, payroll taxes and the state income tax of
the household's state. Run in an environment with requirements-peus.txt installed.

  python engines/peus.py [--work WORK] [--threads N] [household files...]

Input mapping (the same household as every other side): one tax unit; filing status from the household (married: JOINT; children:
HEAD_OF_HOUSEHOLD; else SINGLE); children are dependants; health-insurance premiums 0; the federal state-and-local-tax input pinned at 0
(the federal return then does not depend on the state); the household lives in its state; for Alaska, the adults' Permanent Fund Dividend
(which PolicyEngine-US adds to every resident) is set to 0. Household amounts go to the head: interest -> taxable_interest_income,
dividends -> qualified_dividend_income, capitalGains -> long_term_capital_gains, shortTermGains -> short_term_capital_gains,
rentalIncome -> rental_income, unemployment -> unemployment_compensation, charitable -> charitable_cash_donations, mortgageInterest ->
deductible_mortgage_interest, medicalExpenses -> other_medical_expenses; childCareExpenses -> tax_unit_childcare_expenses.
Writes WORK/engines/peus/<name>/<partition>/<file>.jsonl: {"id","fs" (filing status),"v":{variable: value rounded to cents}}."""
import json, os, sys
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common
YEAR = '2026'
OUT_TU = ['income_tax', 'income_tax_before_credits', 'adjusted_gross_income', 'taxable_income', 'eitc', 'refundable_ctc', 'non_refundable_ctc',
          'self_employment_tax', 'additional_medicare_tax', 'qualified_business_income_deduction', 'standard_deduction',
          'itemized_taxable_income_deductions', 'additional_senior_deduction', 'alternative_minimum_tax', 'net_investment_income_tax',
          'income_tax_capped_non_refundable_credits', 'income_tax_refundable_credits', 'cdcc', 'state_income_tax', 'tax_unit_dependents']
OUT_P = ['employee_social_security_tax', 'employee_medicare_tax', 'employer_social_security_tax', 'employer_medicare_tax']
INC = {'interest': 'taxable_interest_income', 'dividends': 'qualified_dividend_income', 'capitalGains': 'long_term_capital_gains',
       'shortTermGains': 'short_term_capital_gains', 'rentalIncome': 'rental_income', 'unemployment': 'unemployment_compensation',
       'charitable': 'charitable_cash_donations', 'mortgageInterest': 'deductible_mortgage_interest', 'medicalExpenses': 'other_medical_expenses'}
WORK = None


def situation(h, p):
    people, members = {}, []
    def person(name, age, **inc):
        people[p + name] = {'age': {YEAR: age}, **{k: {YEAR: v} for k, v in inc.items() if v or k in ('employment_income', 'medical_expense_health_insurance_premiums')}}
        members.append(p + name)
    a = h['adults']; inc = h.get('inc') or {}
    person('head', a[0]['age'], employment_income=a[0]['wages'], self_employment_income=a[0]['selfEmployment'], taxable_pension_income=a[0]['pension'],
           medical_expense_health_insurance_premiums=0, **{INC[k]: v for k, v in inc.items() if k in INC})
    if len(a) > 1:
        person('spouse', a[1]['age'], employment_income=a[1]['wages'], self_employment_income=a[1]['selfEmployment'],
               taxable_pension_income=a[1]['pension'], medical_expense_health_insurance_premiums=0)
    if h['state'] == 'AK':   # the adults' Alaska Permanent Fund Dividend, which PolicyEngine-US adds to every resident, set to 0
        for n in members: people[n]['ak_permanent_fund_dividend'] = {YEAR: 0}
    nad = len(members)
    for i, age in enumerate(h['children']):
        person('dep%d' % i, age); people[p + 'dep%d' % i]['is_tax_unit_dependent'] = {YEAR: True}
    fs = 'JOINT' if h['married'] else ('HEAD_OF_HOUSEHOLD' if h['children'] else 'SINGLE')
    tu = {'members': members, 'filing_status': {YEAR: fs}, 'state_and_local_sales_or_income_tax': {YEAR: 0}}
    if inc.get('childCareExpenses'): tu['tax_unit_childcare_expenses'] = {YEAR: inc['childCareExpenses']}
    mu = {p + 'm': {'members': members[:nad]}}
    mu.update({p + 'm_' + n: {'members': [n]} for n in members[nad:]})
    return people, {p + 'tu': tu}, {p + 's': {'members': members}}, {p + 'f': {'members': members}}, mu, \
        {p + 'hh': {'members': members, 'state_name': {YEAR: h['state']}}}


def calc_chunk(chunk):
    from policyengine_us import Simulation
    from policyengine_us.system import system
    tv = [v for v in OUT_TU if v in system.variables]; pv = [v for v in OUT_P if v in system.variables]
    sit = {k: {} for k in ('people', 'tax_units', 'spm_units', 'families', 'marital_units', 'households')}
    for j, h in enumerate(chunk):
        for k, part in zip(('people', 'tax_units', 'spm_units', 'families', 'marital_units', 'households'), situation(h, 'h%d_' % j)):
            sit[k].update(part)
    s = Simulation(situation=sit)
    cols = {v: s.calculate(v, int(YEAR), map_to='tax_unit') for v in tv + pv}
    try: fs = list(s.calculate('filing_status', int(YEAR)).decode_to_str())
    except Exception: fs = [None] * len(chunk)
    return [{'id': h['id'], 'fs': fs[j], 'v': {v: round(float(cols[v][j]), 2) for v in cols}} for j, h in enumerate(chunk)]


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
    with open(common.out_path(WORK, os.path.join('engines', 'peus'), path), 'w') as f:
        for r in out: f.write(json.dumps(r) + '\n')
    return len(out), sum(1 for r in out if 'error' in r)


def main():
    global WORK
    a = common.parser(__doc__).parse_args(); WORK = os.path.abspath(a.work)
    files = common.shards(WORK, 'US', a.shards)
    total = sum(sum(1 for _ in open(f)) for f in files); done = errs = 0
    with Pool(max(1, min(a.threads, len(files)))) as pool:
        for n, e in pool.imap_unordered(run_file, files):
            done += n; errs += e; common.progress('peus', done, total, errs)


if __name__ == '__main__':
    main()
