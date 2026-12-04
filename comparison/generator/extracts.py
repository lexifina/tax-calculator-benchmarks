#!/usr/bin/env python3
"""extracts.py DATA OUT -- the published extracts of the comparison tables (zstd Parquet, every file under 50 MB):

  OUT/summary/summary.parquet        agreement counts per country, engine, partition (state) and heading
  OUT/disagreements/<CC>-<engine>[-<heading>].parquet   every heading comparison that disagrees: inputs, both values, difference,
                                     the first intermediate step that differs (cause) and the group id
  OUT/disagreements/groups.parquet   one row per disagreement group (country, engine, heading, cause, sign; US state income tax per
                                     state): cases, money at stake, the simplest household (and its model input line)

A heading disagrees when |ours - engine| > max(1, 0.5 % of the larger). The cause is the first step, in pipeline order, where the two
sides differ by more than 1; for the US federal income tax a cause of eitc or tax_before_credits within 25 (the size of a $50 table band,
taxable income under 100,000) is marked as such."""
import glob, hashlib, json, os, re, sys, collections
from multiprocessing import Pool
import pyarrow as pa, pyarrow.parquet as pq
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify import HEADS, STEPS
REL = {'payroll_employee': {'se_tax'}, 'payroll_employer': set(), 'state_income_tax': {'agi'}, 'ni_employee': {'class1', 'class4'},
       'ni_employer': set(), 'contrib_employee': {'employee_contributions', 'csg_crds_wages'}}
INPUTS = ['in_state', 'in_region', 'in_married', 'in_n_adults', 'in_n_children', 'in_children_ages', 'in_adult1_age', 'in_adult1_wages',
          'in_adult1_self_employment', 'in_adult1_pension', 'in_adult2_age', 'in_adult2_wages', 'in_adult2_self_employment', 'in_adult2_pension',
          'in_interest', 'in_dividends', 'in_capitalGains', 'in_shortTermGains', 'in_rentalIncome', 'in_unemployment', 'in_charitable',
          'in_mortgageInterest', 'in_medicalExpenses', 'in_childCareExpenses']
LIMIT = 45_000_000


def differs(a, b):
    return a is not None and b is not None and abs(a - b) > max(1.0, 0.005 * max(abs(a), abs(b)))


def cause_of(r, cc, hd):
    cand = [s for s in STEPS[cc] if (hd not in REL or s in REL[hd]) and r.get('ours_step_' + s) is not None and r.get('eng_step_' + s) is not None
            and abs(r['ours_step_' + s] - r['eng_step_' + s]) > 1.0]
    c = cand[0] if cand else 'no intermediate step differs'
    if cc == 'US' and hd == 'fed_income_tax':
        if c == 'eitc' and abs(r['ours_step_eitc'] - r['eng_step_eitc']) <= 25: c = 'eitc (within 25: $50 table band)'
        if c == 'tax_before_credits' and (r.get('ours_step_taxable_income') or 0) < 100000 and abs(r['ours_step_tax_before_credits'] - r['eng_step_tax_before_credits']) <= 25:
            c = 'tax_before_credits (within 25: $50 table band)'
    if hd == 'state_income_tax': c = r['part'].split('=')[-1] + ': ' + c
    return c, (r.get('ours_step_' + cand[0]) if cand else None), (r.get('eng_step_' + cand[0]) if cand else None)


def gid(cc, en, hd, cause, sign):
    return 'g' + hashlib.sha256('|'.join([cc, en, hd, cause, sign]).encode()).hexdigest()[:10]


def one(path):
    cc, en, part = re.search(r'country=(\w+)[/\\]engine=(\w+)[/\\]([^/\\]+)[/\\]', path).groups()
    rows = pq.read_table(path, columns=None).to_pylist()
    summ = collections.defaultdict(lambda: [0, 0, 0.0]); dis = []
    for r in rows:
        for hd in HEADS[cc]:
            a, b = r.get('ours_' + hd), r.get('eng_' + hd)
            if a is None or b is None: continue
            s = summ[(cc, en, part, hd)]; s[0] += 1
            if not differs(a, b): s[1] += 1; continue
            s[2] += abs(a - b)
            cause, co, ce = cause_of(r, cc, hd); sign = 'ours higher' if a > b else 'ours lower'
            d = {'group_id': gid(cc, en, hd, cause, sign), 'case_id': r['case_id'], 'set': r['set'], 'seed': r['seed'], 'country': cc,
                 'engine': en, 'partition': part, 'heading': hd, 'ours': float(a), 'engine_value': float(b), 'diff': round(float(a) - float(b), 2),
                 'cause': cause, 'sign': sign, 'cause_ours': None if co is None else float(co), 'cause_engine': None if ce is None else float(ce),
                 'in_json': r['in_json']}
            for k in INPUTS: d[k] = r.get(k)
            dis.append(d)
    return dict(summ), dis


def write(rows, path, cols):
    t = pa.Table.from_pylist([{k: r.get(k) for k in cols} for r in rows])
    pq.write_table(t, path, compression='zstd', compression_level=19, use_dictionary=True)
    return os.path.getsize(path)


def model_line(h):
    cc = h['country']
    ads = [({k: v for k, v in a.items() if k == 'age' or v} if cc == 'US' else dict(a)) for a in h['adults']]
    hh = {'country': cc, 'year': h['year'], 'adults': ads, 'married': h['married'], 'children': [{'age': x} for x in h['children']], 'id': h['id']}
    hh.update(h.get('inc') or {})
    if cc == 'US':
        hh['usState'] = h['state']
        hh = {k: v for k, v in hh.items() if k in ('id', 'year', 'adults', 'usState') or v not in (0, 0.0, False, [], {}, '', None)}
    if cc == 'UK' and h.get('region') == 'scotland': hh['region'] = 'scotland'
    return json.dumps({'kind': 'household', 'country': cc, 'year': h['year'], 'schema': 'global/2.0', 'entity': 'household', 'household': hh, 'id': h['id']})


def main():
    data, out = sys.argv[1], sys.argv[2]
    threads = int(os.environ.get('BENCH_THREADS', os.cpu_count() or 1))
    files = sorted(glob.glob(os.path.join(data, 'country=*', 'engine=*', '*', '*.parquet')))
    summ = collections.defaultdict(lambda: [0, 0, 0.0]); dis = []
    with Pool(threads) as pool:
        for s, d in pool.imap_unordered(one, files, chunksize=2):
            for k, v in s.items():
                t = summ[k]; t[0] += v[0]; t[1] += v[1]; t[2] += v[2]
            dis.extend(d)
    os.makedirs(os.path.join(out, 'summary'), exist_ok=True); os.makedirs(os.path.join(out, 'disagreements'), exist_ok=True)
    srows = [{'country': k[0], 'engine': k[1], 'partition': k[2], 'heading': k[3], 'cases': v[0], 'agree': v[1], 'disagree': v[0] - v[1],
              'money_at_stake': round(v[2], 2)} for k, v in sorted(summ.items())]
    write(srows, os.path.join(out, 'summary', 'summary.parquet'), ['country', 'engine', 'partition', 'heading', 'cases', 'agree', 'disagree', 'money_at_stake'])
    # groups
    G = {}
    for d in dis:
        g = G.setdefault(d['group_id'], {'group_id': d['group_id'], 'country': d['country'], 'engine': d['engine'], 'heading': d['heading'],
                                          'cause': d['cause'], 'sign': d['sign'], 'cases': 0, 'money_at_stake': 0.0, 'max_abs_diff': 0.0,
                                          'parts': collections.Counter(), 'min': None})
        g['cases'] += 1; g['money_at_stake'] += abs(d['diff']); g['max_abs_diff'] = max(g['max_abs_diff'], abs(d['diff'])); g['parts'][d['partition']] += 1
        h = json.loads(d['in_json'])
        key = (len(h['adults']), len(h['children']), sum(1 for v in (h.get('inc') or {}).values() if v),
               sum(a['wages'] + a['selfEmployment'] + a['pension'] for a in h['adults']) + sum((h.get('inc') or {}).values()), d['case_id'])
        if g['min'] is None or key < g['min'][0]: g['min'] = (key, d)
    grows = []
    for g in sorted(G.values(), key=lambda x: (x['country'], -x['money_at_stake'], x['group_id'])):
        m = g['min'][1]
        grows.append({'group_id': g['group_id'], 'country': g['country'], 'engine': g['engine'], 'heading': g['heading'], 'cause': g['cause'],
                      'sign': g['sign'], 'cases': g['cases'], 'money_at_stake': round(g['money_at_stake'], 2), 'max_abs_diff': round(g['max_abs_diff'], 2),
                      'partitions': ', '.join('%s %d' % (p.split('=')[-1], n) for p, n in g['parts'].most_common(10)) + (' (+%d more)' % (len(g['parts']) - 10) if len(g['parts']) > 10 else ''),
                      'simplest_case_id': m['case_id'], 'simplest_ours': m['ours'], 'simplest_engine_value': m['engine_value'], 'simplest_diff': m['diff'],
                      'simplest_in_json': m['in_json'], 'simplest_model_input': model_line(json.loads(m['in_json']))})
    write(grows, os.path.join(out, 'disagreements', 'groups.parquet'), list(grows[0].keys()))
    # disagreements, one file per country and engine (per heading when a file would pass the limit)
    cols = ['group_id', 'case_id', 'set', 'seed', 'country', 'engine', 'partition', 'heading', 'ours', 'engine_value', 'diff', 'cause', 'sign',
            'cause_ours', 'cause_engine'] + INPUTS + ['in_json']
    by = collections.defaultdict(list)
    for d in dis: by[(d['country'], d['engine'])].append(d)
    sizes = {}
    for (cc, en), rs in sorted(by.items()):
        rs.sort(key=lambda d: (d['heading'], d['group_id'], d['case_id']))
        drop = {'US': {'in_region'}, 'UK': {'in_state', 'in_capitalGains', 'in_shortTermGains', 'in_rentalIncome', 'in_unemployment', 'in_charitable',
                                           'in_mortgageInterest', 'in_medicalExpenses', 'in_childCareExpenses'}}.get(cc, {k for k in INPUTS if k.startswith('in_') and k not in (
            'in_married', 'in_n_adults', 'in_n_children', 'in_children_ages', 'in_adult1_age', 'in_adult1_wages', 'in_adult1_self_employment',
            'in_adult1_pension', 'in_adult2_age', 'in_adult2_wages', 'in_adult2_self_employment', 'in_adult2_pension')})
        c = [k for k in cols if k not in drop]
        p = os.path.join(out, 'disagreements', '%s-%s.parquet' % (cc, en))
        if write(rs, p, c) > LIMIT:
            os.remove(p)
            for hd in sorted({r['heading'] for r in rs}):
                part = [r for r in rs if r['heading'] == hd]
                n = 1
                while True:
                    chunks = [part[i::n] for i in range(n)] if n > 1 else [part]
                    names = ['%s-%s-%s%s.parquet' % (cc, en, hd, ('-%d' % (i + 1)) if n > 1 else '') for i in range(n)]
                    sz = [write(sorted(ch, key=lambda d: (d['group_id'], d['case_id'])), os.path.join(out, 'disagreements', nm), c) for ch, nm in zip(chunks, names)]
                    if max(sz) <= LIMIT: break
                    for nm in names: os.remove(os.path.join(out, 'disagreements', nm))
                    n += 1
    print('summary rows', len(srows), 'disagreements', len(dis), 'groups', len(grows))


if __name__ == '__main__':
    main()
