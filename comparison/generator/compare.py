#!/usr/bin/env python3
"""compare.py -- join each household's inputs, the Lexifina model's output and each engine's output, heading by heading, and write the
cases as zstd Parquet (the dataset's tables). Needs pyarrow (requirements.txt).

  python compare.py --country US [--work WORK] [--out DATA] [--threads N] [household files...]

A heading agrees when |ours - engine| <= max(1, 0.5 % of the larger figure). Writes
DATA/country=CC/engine=E/<partition>/<file>.parquet, one row per household and engine; columns in SCHEMA.md."""
import json, os, sys
from multiprocessing import Pool
import pyarrow as pa, pyarrow.parquet as pq
import common
CC = WORK = OUT = None
INC = {'US': ['interest', 'dividends', 'capitalGains', 'shortTermGains', 'rentalIncome', 'unemployment', 'charitable', 'mortgageInterest',
              'medicalExpenses', 'childCareExpenses'], 'UK': ['interest', 'dividends'], 'FR': []}


def hs(o, *n):
    return sum(v for k, v in o['heads'].items() if k.split('|')[0] in n)


def us_heads(L):
    d = L['detail']
    # once a state is set, the model's 2100 also holds state employee contributions (disability, paid leave): the federal head only
    H = {'fed_income_tax': hs(L, 'incomeTax', 'NIIT', 'localIncomeTax'), 'payroll_employee': hs(L, 'employeeSocial'),
         'payroll_employer': hs(L, 'OASDI (employer)', 'Hospital insurance (employer)'), 'state_income_tax': L.get('state_income_tax')}
    S = {'agi': d.get('agi'), 'se_tax': d.get('seTax'), 'standard_deduction': d.get('standardDeduction'), 'itemized': d.get('itemized'),
         'taxable_income': d.get('taxableIncome'), 'tax_before_credits': (d.get('regularTax') or 0) + (d.get('amt') or 0), 'eitc': d.get('eitc'),
         'ctc_odc': (d.get('ctc') or 0) + (d.get('actc') or 0) + (d.get('odc') or 0),
         'cdcc': (d.get('nonrefundableCredits') or 0) - (d.get('ctc') or 0) - (d.get('odc') or 0)}
    return H, S


def peus_heads(v):
    H = {'fed_income_tax': v['income_tax'], 'payroll_employee': v['employee_social_security_tax'] + v['employee_medicare_tax'] + v['additional_medicare_tax'] + v['self_employment_tax'],
         'payroll_employer': v['employer_social_security_tax'] + v['employer_medicare_tax'], 'state_income_tax': v.get('state_income_tax')}
    S = {'agi': v['adjusted_gross_income'], 'se_tax': v['self_employment_tax'], 'standard_deduction': v['standard_deduction'],
         'itemized': v.get('itemized_taxable_income_deductions'), 'taxable_income': v['taxable_income'], 'tax_before_credits': v['income_tax_before_credits'],
         'eitc': v['eitc'], 'ctc_odc': v['non_refundable_ctc'] + v['refundable_ctc'], 'cdcc': v.get('cdcc')}
    return H, S


def tc_heads(v):
    H = {'fed_income_tax': v['iitax'], 'payroll_employee': v['ptax_was'] / 2 + v['setax'] + v['ptax_amc'], 'payroll_employer': v['ptax_was'] / 2}
    S = {'agi': v['c00100'], 'se_tax': v['setax'], 'standard_deduction': v['standard'], 'itemized': v['c04470'], 'taxable_income': v['c04800'],
         'tax_before_credits': v['taxbc'] + v['c09600'], 'eitc': v['eitc'], 'ctc_odc': v['c07220'] + v['c11070'] + v['odc'], 'cdcc': v['c07180']}
    return H, S


def uk_heads(L):
    d = L['detail']
    return {'income_tax': hs(L, 'incomeTax', 'localIncomeTax'), 'hicbc': d.get('hicbc', 0), 'wfp_charge': 0,
            'ni_employee': L['byOecd'].get('2100', 0), 'ni_employer': L['byOecd'].get('2200', 0)}, \
           {'child_benefit': d.get('childBenefit'), 'class1': d.get('sum_class1'), 'class4': d.get('sum_class4')}


def peuk_heads(v):
    return {'income_tax': v['income_tax_before_winter_fuel_payment_charge'] - v['CB_HITC'], 'hicbc': v['CB_HITC'], 'wfp_charge': v['winter_fuel_payment_charge'],
            'ni_employee': v['ni_class_1_employee'] + v['ni_class_4'] + v.get('ni_class_2', 0), 'ni_employer': v['ni_class_1_employer']}, \
           {'child_benefit': v['child_benefit'], 'class1': v['ni_class_1_employee'], 'class4': v['ni_class_4']}


def fr_heads(L):
    d = L['detail']
    return {'impot_revenu': hs(L, 'incomeTax'), 'cehr_cdhr': hs(L, 'CEHR', 'CDHR'), 'contrib_employee': L['byOecd'].get('2100', 0)}, \
           {'employee_contributions': d.get('sscWages'), 'csg_crds_wages': d.get('csgCrdsWages'), 'taxable_salaries': d.get('taxableSalaries'),
            'parts': d.get('parts'), 'rni': d.get('rni'), 'decote': d.get('decote')}


def offr_heads(v):
    return {'impot_revenu': -v['impot_revenu_restant_a_payer'] - v['contribution_exceptionnelle_hauts_revenus'] - abs(v['contribution_differentielle_hauts_revenus']),
            'cehr_cdhr': v['contribution_exceptionnelle_hauts_revenus'] + abs(v['contribution_differentielle_hauts_revenus']),
            'contrib_employee': -(v['cotisations_salariales'] + v['csg_deductible_salaire'] + v['csg_imposable_salaire'] + v['crds_salaire'])}, \
           {'employee_contributions': -v['cotisations_salariales'], 'csg_crds_wages': -(v['csg_deductible_salaire'] + v['csg_imposable_salaire'] + v['crds_salaire']),
            'taxable_salaries': v['salaire_imposable'], 'parts': v['nbptr'], 'rni': v['rni'], 'decote': v['decote']}


CFG = {'US': (us_heads, {'peus': peus_heads, 'tc': tc_heads},
              ['agi', 'se_tax', 'standard_deduction', 'itemized', 'taxable_income', 'tax_before_credits', 'eitc', 'ctc_odc', 'cdcc']),
       'UK': (uk_heads, {'peuk': peuk_heads}, ['child_benefit', 'class1', 'class4']),
       'FR': (fr_heads, {'offr': offr_heads}, ['employee_contributions', 'csg_crds_wages', 'taxable_salaries', 'parts', 'rni', 'decote'])}


# rows sit in each file sorted by their inputs (similar households together), then by case_id
SORT = ['in_married', 'in_n_adults', 'in_n_children', 'in_children_ages', 'in_adult1_age', 'in_adult1_wages', 'in_adult1_self_employment',
        'in_adult1_pension', 'in_adult2_age', 'in_adult2_wages', 'in_adult2_self_employment', 'in_adult2_pension', 'case_id']


def write(t, path):
    if 'ours_output' in t.column_names and t.schema.field('ours_output').type != pa.string():   # all null (Tax-Calculator rows): keep it a string column
        t = t.set_column(t.column_names.index('ours_output'), 'ours_output', t.column('ours_output').cast(pa.string()))
    keys = [(k, 'ascending') for k in SORT if k in t.column_names]
    pq.write_table(t.sort_by(keys), path, compression='zstd', compression_level=19, use_dictionary=True)


def differs(a, b):
    return a is not None and b is not None and abs(a - b) > max(1.0, 0.005 * max(abs(a), abs(b)))


def load(p):
    out = {}
    if os.path.exists(p):
        for l in open(p):
            o = json.loads(l); out[o['id']] = o
    return out


def raw_lines(p):
    out = {}
    if os.path.exists(p):
        for l in open(p):
            l = l.rstrip('\n')
            try: out[str(json.loads(l)['id'])] = l
            except Exception: pass
    return out


def compare_file(path):
    name, part, f = common.rel(WORK, path)
    hhs = [json.loads(l) for l in open(path)]
    L = load(common.out_path(WORK, 'models', path, '.flat.jsonl'))
    RAW = raw_lines(common.out_path(WORK, 'models', path, '.out.jsonl'))
    lf, engs, steps = CFG[CC]
    written = 0
    for en, ef in engs.items():
        E = load(common.out_path(WORK, os.path.join('engines', en), path))
        if not E: continue
        rows = []
        for h in hhs:
            lo, eo = L.get(h['id']), E.get(h['id'])
            ad = h['adults']; inc = h.get('inc') or {}
            r = {'case_id': h['id'], 'set': h['set'], 'seed': h['seed'], 'country': CC, 'engine': en, 'part': part, 'tax_year': 2026,
                 'in_married': h['married'], 'in_n_adults': len(ad), 'in_n_children': len(h['children']), 'in_children_ages': ','.join(map(str, h['children']))}
            if CC == 'US': r['in_state'] = h['state']
            if CC == 'UK': r['in_region'] = h.get('region', 'england')
            for i in (0, 1):
                a = ad[i] if i < len(ad) else {}
                for k, c in (('age', 'age'), ('wages', 'wages'), ('selfEmployment', 'self_employment'), ('pension', 'pension')):
                    r['in_adult%d_%s' % (i + 1, c)] = a.get(k)
            for k in INC[CC]: r['in_' + k] = inc.get(k, 0)
            r['in_json'] = json.dumps(h, sort_keys=True)
            r['ours_error'] = lo.get('error') if lo else 'no output'
            r['eng_error'] = eo.get('error') if eo else 'no output'
            r['has_engine_result'] = bool(eo and 'error' not in eo)
            # the model's output line, verbatim; every figure of ours_* is taken from it. A US household's line is stored once, in its
            # PolicyEngine-US row (the Tax-Calculator row has the same case_id)
            r['ours_output'] = None if (CC == 'US' and en == 'tc') else RAW.get(h['id'])
            r['eng_json'] = json.dumps(eo.get('v') if eo else None, sort_keys=True)
            ok = lo and 'error' not in lo and eo and 'error' not in eo
            if ok:
                lh, ls = lf(lo); eh, es = ef(eo['v'])
                for hd in lh:
                    if hd not in eh: continue
                    a, b = lh.get(hd), eh.get(hd)
                    r['ours_' + hd] = a; r['eng_' + hd] = b
                    if a is None or b is None:
                        r['diff_' + hd] = None; r['agree_' + hd] = None; continue
                    r['diff_' + hd] = round(a - b, 2); r['agree_' + hd] = not differs(a, b)
                for x in steps:
                    r['ours_step_' + x] = ls.get(x); r['eng_step_' + x] = es.get(x)
            rows.append(r)
        od = os.path.join(OUT, 'country=' + CC, 'engine=' + en, part); os.makedirs(od, exist_ok=True)
        cols = sorted({k for r in rows for k in r})
        write(pa.Table.from_pylist([{k: r.get(k) for k in cols} for r in rows]), os.path.join(od, f[:-len('.jsonl')] + '.parquet'))
        written += len(rows)
    return written


def main():
    global CC, WORK, OUT
    ap = common.parser(__doc__)
    ap.add_argument('--country', required=True, choices=['US', 'UK', 'FR'])
    ap.add_argument('--out', default=os.environ.get('BENCH_OUT', 'data'), help='dataset folder (env BENCH_OUT; default ./data)')
    a = ap.parse_args()
    CC, WORK, OUT = a.country, os.path.abspath(a.work), os.path.abspath(a.out)
    files = common.shards(WORK, CC, a.shards)
    done = 0
    with Pool(max(1, min(a.threads, len(files)))) as pool:
        for n in pool.imap_unordered(compare_file, files):
            done += n; common.progress('compare ' + CC, done, done)
    print('compare', CC, done, 'rows')


if __name__ == '__main__':
    main()
