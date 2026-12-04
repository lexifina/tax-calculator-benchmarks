"""Case builders and property checks of the tax-model property dataset.

Every case is a pure function of grid.json (thresholds, regions, reference wages, probe inputs) and registry.json (the
record keys each model reads); nothing is random, so the same grid gives the same cases bit for bit.
"""
import os, re, json, copy, math, collections

GRID_DIR = os.environ.get('PROPS_GRID_DIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
GRID = json.load(open(os.path.join(GRID_DIR, 'grid.json')))
REGISTRY = json.load(open(os.path.join(GRID_DIR, 'registry.json')))
FXT = json.load(open(os.path.join(GRID_DIR, 'fx.json')))
YEARS = tuple(GRID['years'])
SEED = GRID['seed']
TASK_LINES = GRID['task_lines']
DISP_KINDS = REGISTRY['lists']['DISP_KINDS']
PUR_KINDS = REGISTRY['lists']['PUR_KINDS']
DOC_KINDS = REGISTRY['lists']['DOC_KINDS']
GAMB_KINDS = REGISTRY['lists']['GAMB_KINDS']
GOODS = REGISTRY['lists']['GOODS']
FLOW_AMOUNTS = REGISTRY['lists']['FLOW_AMOUNTS']


def models():
    return sorted(GRID['models'])


def cc_line(d):
    return 'CN-HK' if d == 'HK' else d


def Wy(d, Y):
    return int(GRID['reference_wage'][d][str(Y)])


def regions_of(d):
    r = GRID['regions'].get(d)
    if not r: return None, [None]
    return r['field'], list(r['values'])


def with_region(line, field, val):
    if field and val is not None and isinstance(line.get('household'), dict):
        line['household'][field] = val
    return line


def thr_values(d):
    return [int(x) for x in GRID['thresholds'].get(d, [])]


def probe_inputs(d, Y):
    return list(GRID['probe_inputs'].get(d, {}).get(str(Y), []))


def reg_keys(cc, d):
    return [dict(x) for x in REGISTRY['keys'].get(d, [])]


def jline(o):
    return json.dumps(o, separators=(',', ':'), ensure_ascii=False)


def fx_of(cur, cc):
    v = FXT['currency'].get(cur or '')
    if v: return float(v)
    return float(FXT['model'].get(cc) or 1.0)


def _const(c):
    return '__%s__' % c


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _nan_in(o, depth=0):
    if depth > 6: return False
    if isinstance(o, str): return o in ('__NaN__', '__Infinity__', '__-Infinity__')
    if isinstance(o, float): return not math.isfinite(o)
    if isinstance(o, dict): return any(_nan_in(v, depth + 1) for v in o.values())
    if isinstance(o, list): return any(_nan_in(v, depth + 1) for v in o[:200])
    return False


def compact(o, full=False):
    if 'error' in o and 'total' not in o:
        return {'st': 'error', 'err': str(o.get('error'))[:200]}
    r = {'st': 'ok'}
    for k in ('total', 'benefits', 'net', 'gross', 'currency'):
        r[k] = o.get(k)
    by = o.get('byOecd') or {}
    r['by'] = {str(k): v for k, v in by.items()} if isinstance(by, dict) else {}
    b = o.get('borne') or {}
    r['borne'] = {k: b.get(k) for k in ('entity', 'withheld', 'employer', 'consumer')} if isinstance(b, dict) else {}
    if _nan_in({k: o.get(k) for k in ('total', 'benefits', 'net', 'gross', 'byOecd', 'borne', 'taxes')}):
        r['nan'] = True
    for k in ('total', 'benefits', 'net', 'gross'):
        if r.get(k) is not None and not _num(r[k]): r['nan'] = True
    if full:
        tx = {}
        for t in (o.get('taxes') or [])[:400]:
            if not isinstance(t, dict): continue
            key = '%s [%s] %s' % (str(t.get('tax') or '')[:50], t.get('oecd') or '', t.get('bearer') or 'entity')
            d = t.get('due')
            if _num(d): tx[key] = tx.get(key, 0) + d
        r['taxes'] = tx
        r['unsupported'] = [str(u)[:160] for u in (o.get('unsupported') or [])][:4]
    return r


def adult(age, wages=0, se=0, pension=0, **kw):
    a = {'age': age, 'wages': int(wages), 'selfEmployment': int(se), 'pension': int(pension)}
    a.update(kw)
    return a


def hh_line(cc, Y, ident, adults, married=False, children=(), hh_extra=None, top=None):
    h = {'country': cc, 'year': Y, 'adults': copy.deepcopy(adults), 'married': bool(married),
         'children': [{'age': a} if not isinstance(a, dict) else dict(a) for a in children], 'id': ident}
    if hh_extra: h.update(copy.deepcopy(hh_extra))
    d = {'kind': 'household', 'country': cc, 'year': Y, 'schema': 'global/2.0', 'entity': 'household', 'household': h, 'id': ident}
    if top: d.update(copy.deepcopy(top))
    return d


def co_line(cc, Y, ident, company, top=None):
    d = {'id': ident, 'schema': 'global/2.0', 'entity': 'company', 'country': cc, 'year': Y, 'company': dict(company)}
    if top: d.update(top)
    return d


TEMPLATES = collections.OrderedDict([
    ('S',  lambda x, W: ([adult(45, x)], False, [])),
    ('S1', lambda x, W: ([adult(35, x)], False, [4])),
    ('S3', lambda x, W: ([adult(40, x)], False, [2, 8, 15])),
    ('M0', lambda x, W: ([adult(45, x), adult(43)], True, [])),
    ('M2', lambda x, W: ([adult(40, x), adult(38, W // 2)], True, [3, 12])),
    ('P',  lambda x, W: ([adult(70, pension=x)], False, [])),
    ('SE', lambda x, W: ([adult(45, se=x)], False, [])),
    ('Y',  lambda x, W: ([adult(22, x)], False, [])),
    ('O',  lambda x, W: ([adult(67, x)], False, [])),
])


CANON_NUM = {'interest', 'dividends', 'capitalGains', 'rentalIncome', 'charitable', 'pensionContributions'}


CANON_FLAG = {'married', 'cohabiting'}


ADULT_NUM = {'wages', 'selfEmployment', 'pension'}


KERNEL_INCOME_KINDS = ['wages', 'selfEmployment', 'pension', 'interest', 'dividend', 'rent', 'royalty', 'services', 'other']


ASSET_KINDS = ['home', 'realEstate', 'land', 'listedShares', 'unlistedShares', 'bonds', 'deposits', 'business',
               'pensionFund', 'vehicle', 'other']


PROP_VALUES = ['marketValue', 'assessedValue', 'cadastralValue', 'rentalValue']


LISTGRP = {'incomes': 'incomes', 'disposals': 'disposals', 'transfers': 'transfers', 'purchases': 'purchases',
           'assets': 'assets', 'vehicle': 'assets', 'lessee': 'assets', 'consumption': 'consumption',
           'goodslist': 'consumption', 'documents': 'documents', 'securitiesTrades': 'securitiesTrades', 'gambling': 'gambling'}


MAINF = {'disposals': ['proceeds'], 'purchases': ['price'], 'documents': ['amount'], 'securitiesTrades': ['value'],
         'gambling': ['stakes', 'winnings'], 'ptransfers': ['price']}


def bases(grp, A):
    if grp == 'incomes': return [(k, {'kind': k, 'amount': A}) for k in KERNEL_INCOME_KINDS[3:]]
    if grp == 'disposals': return [(k, {'kind': k, 'proceeds': 2 * A, 'cost': A}) for k in DISP_KINDS[:4]]
    if grp == 'transfers': return [(k, {'kind': k, 'value': A, 'relation': 'child'}) for k in ('gift', 'inheritance')]
    if grp == 'purchases': return [(k, {'kind': k, 'price': A}) for k in PUR_KINDS[:3]]
    if grp in ('assets', 'lessee'): return [(k, {'kind': k, 'value': A}) for k in ASSET_KINDS[:3]]
    if grp == 'vehicle': return [('vehicle', {'kind': 'vehicle', 'value': A})]
    if grp == 'property': return [(k, {k: A}) for k in PROP_VALUES[:2]]
    if grp == 'ptransfers': return [('t', {'price': A})]
    if grp in ('consumption', 'goodslist'): return [(g, {'good': g, 'amount': A}) for g in GOODS[:2]] or [('other', {'good': 'other', 'amount': A})]
    if grp == 'documents': return [(k, {'kind': k, 'amount': A}) for k in DOC_KINDS[:2]]
    if grp == 'securitiesTrades': return [('t', {'value': A})]
    if grp == 'gambling': return [(k, {'kind': k, 'winnings': A}) for k in GAMB_KINDS[:2]]
    if grp == 'flows': return [(k, {k: A}) for k in FLOW_AMOUNTS[:2]]
    if grp.startswith('incomePayers.'): return [('p', {})]
    return [('none', None)]


def guess(name, A, Y):
    n = name
    if n.endswith('Bp'): return 2000
    if re.search(r'Date$', n): return '%d-03-01' % Y
    if re.search(r'Year$', n): return Y - 5
    if re.search(r'(Years|Months|Days|homes|instalments|quotaholders|participants|owners|count|Count)$', n, re.I): return 3
    if re.search(r'(amount|income|spending|monthly|maximum|limit|interest|paid|profit|value|price|cost|rent|deposit|'
                 r'distributed|aftertax|tax|gift|loan|sum|balance|premium)', n, re.I): return A // 2
    return True


def setv(tgt, field, v, braces, A, Y):
    if '.' in field:
        a, b = field.split('.', 1)
        sub = tgt.setdefault(a, {})
        if not isinstance(sub, dict):
            sub = {}; tgt[a] = sub
        setv(sub, b, v, braces, A, Y); return
    tgt[field] = v


def place(top, inner, grp, rec, A):
    if rec is None: return
    if grp in LISTGRP: top.setdefault(LISTGRP[grp], []).append(rec)
    elif grp == 'property': top['property'] = rec
    elif grp == 'ptransfers': top['property'] = {'transfers': [rec]}
    elif grp == 'flows': top.setdefault('flows', {}).update(rec)
    elif grp == 'netWealth': top.setdefault('netWealth', {}).update(rec)
    elif grp.startswith('incomePayers.'):
        x = grp.split('.')[1]
        inner[x] = inner.get(x, 0) + A
        top.setdefault('incomePayers', {})[x] = rec


def count_grid(d, Y):
    k, u = str(d['key']), str(d.get('unit') or '')
    kl = k.lower()
    if kl.endswith('age'): return [0, 5, 17, 18, 23] if d['grp'] == 'child' else [18, 60, 67, 85]
    if kl == 'person': return [0, 1, 5]
    if u == 'years' or 'years' in kl: return [0, 1, 4, 12, 99]
    if u == 'year' or re.search(r'Year$', k): return [Y, Y - 3, Y - 41, Y + 5]
    if (u.startswith('month') and '1-12' in u) or kl.endswith('month'): return [1, 12, 13]
    if u == 'months' or 'months' in kl: return [0, 1, 12, 13, 60, 1200]
    if u == 'days' or 'days' in kl: return [0, 183, 184, 365, 400]
    return [0, 1, 3, 10, 1000]


def value_grid(d, Y, A):
    t = d.get('type')
    if t == 'flag': return [True, False]
    if t == 'enum': return list(d.get('values') or [])[:12] or ['other']
    if t == 'count': return count_grid(d, Y)
    if t == 'bp': return [0, 2500, 10000, 100000]
    if t == 'date': return ['%d-01-01' % Y, '%d-12-31' % Y, '1900-01-01', '%d-06-30' % (Y + 10)]
    if t == 'amount':
        if 'list of {' in str(d.get('description') or ''): return [[{'value': A // 2, 'yearsBefore': 3}]]
        u = str(d.get('unit') or '').lower()
        if 'hour' in u or 'per day' in u or '/ day' in u: return [1, max(1, A // 2000), max(1, A // 200), -max(1, A // 2000)]
        if 'month' in u: return [1, max(1, A // 12), A, 10 * A, -max(1, A // 12)]
        if '%' in u or 'percent' in u or 'share' in u or 'fraction' in u: return [0, 1, 50, 100, 1000, -1]
        return [1, A, 10 * A, 1000 * A, -A]
    return []


CREDITISH = re.compile(r'credit|refund|withh|paid|prepa|loss|deduct|relief|allowance|rebate|offset|carr|exempt|contribution|spent', re.I)


def fuzz_cases(cc, d, Y, W, reg=True):
    out = []
    base1 = ([adult(45, W)], False, [])
    base2 = ([adult(40, W), adult(38, W // 2)], True, [3, 12])

    def add(fam, what, valid, credit=False, added=0, adults=None, married=None, children=None, hh_extra=None, top=None, base='S'):
        b = base1 if base == 'S' else base2
        ad = adults if adults is not None else b[0]
        mr = married if married is not None else b[1]
        ch = children if children is not None else b[2]
        out.append((hh_line(cc, Y, 'x', ad, mr, ch, hh_extra, top),
                    {'fam': fam, 'what': what, 'valid': valid, 'credit': credit, 'added': abs(added), 'base': base}))

    pk = collections.defaultdict(set)
    for what in probe_inputs(d, Y):
        if ':' in what: pk[what.split(':', 1)[0]].add(what.split(':', 1)[1])
        else: pk[what].add('')
    inc_kinds = list(dict.fromkeys(KERNEL_INCOME_KINDS[3:] + sorted(pk['inc'] | pk['incf'] | pk['credit'])))
    for k in inc_kinds:
        for amt in (1, W, 10 * W, 1000 * W):
            add('incomes', 'inc:%s=%s' % (k, amt), True, added=amt, top={'incomes': [{'kind': k, 'amount': amt, 'person': 0}]})
            for wh in (0, amt * 15 // 100):
                add('incomes', 'incf:%s=%s wh=%s' % (k, amt, wh), True, credit=wh > 0, added=amt,
                    top={'incomes': [{'kind': k, 'amount': amt, 'person': 0, 'foreign': True, 'withheld': wh}]})
            add('incomes', 'incf:%s=%s wh=2x' % (k, amt), False, credit=True, added=amt,
                top={'incomes': [{'kind': k, 'amount': amt, 'person': 0, 'foreign': True, 'withheld': 2 * amt}]})
        add('incomes', 'inc:%s=-W' % k, False, credit=True, top={'incomes': [{'kind': k, 'amount': -W, 'person': 0}]})
        add('incomes', 'inc:%s person1' % k, True, added=W, base='M2', top={'incomes': [{'kind': k, 'amount': W, 'person': 1}]})
        add('incomes', 'inc:%s person7' % k, False, added=W, top={'incomes': [{'kind': k, 'amount': W, 'person': 7}]})
    dk = list(dict.fromkeys(sorted(pk['disp'] - {''}) + list(DISP_KINDS) + ['other']))
    for k in dk:
        for (pr, co) in ((2 * W, W), (W, 2 * W), (0, 0), (1000 * W, 1), (10 * W, 9 * W)):
            for hm in (0, 12, 13, 61, 600):
                add('disposals', 'disp:%s p=%s c=%s held=%s' % (k, pr, co, hm), True, credit=co > pr, added=max(pr - co, 0) + pr,
                    top={'disposals': [{'kind': k, 'proceeds': pr, 'cost': co, 'heldMonths': hm, 'person': 0}]})
        add('disposals', 'disp:%s cost<0' % k, False, top={'disposals': [{'kind': k, 'proceeds': W, 'cost': -W, 'heldMonths': 24, 'person': 0}]})
        add('disposals', 'disp:%s p<0' % k, False, credit=True, top={'disposals': [{'kind': k, 'proceeds': -W, 'cost': 0, 'heldMonths': 24, 'person': 0}]})
        add('disposals', 'disp:%s two' % k, True, added=4 * W, top={'disposals': [{'kind': k, 'proceeds': 2 * W, 'cost': W, 'heldMonths': 24, 'person': 0},
                                                                                {'kind': k, 'proceeds': 2 * W, 'cost': W, 'heldMonths': 24, 'person': 0}]})
    for k in PUR_KINDS:
        for pr in (1, W, 10 * W, 100 * W, 10000 * W):
            add('purchases', 'purchase:%s=%s' % (k, pr), True, added=pr, top={'purchases': [{'kind': k, 'price': pr}]})
            add('purchases', 'purchase:%s=%s firstHome' % (k, pr), True, added=pr, top={'purchases': [{'kind': k, 'price': pr, 'firstHome': True}]})
            add('purchases', 'purchase:%s=%s nonResident' % (k, pr), True, added=pr, top={'purchases': [{'kind': k, 'price': pr, 'nonResident': True}]})
        add('purchases', 'purchase:%s=-W' % k, False, credit=True, top={'purchases': [{'kind': k, 'price': -W}]})
    for k in ASSET_KINDS:
        for v in (1, W, 10 * W, 1000 * W):
            add('assets', 'asset:%s=%s' % (k, v), True, added=v, top={'assets': [{'kind': k, 'value': v}]})
        add('assets', 'asset:%s=-W' % k, False, credit=True, top={'assets': [{'kind': k, 'value': -W}]})
    for vk, vals in (('engineCcm', (0, 1000, 2500, 8000)), ('co2GKm', (0, 120, 400, 2000)), ('engineKw', (0, 75, 300, 2000)),
                     ('firstRegYear', (Y, Y - 10, 1950, Y + 3)), ('fuel', ('petrol', 'diesel', 'electric', 'hybrid', 'lpg')),
                     ('massKg', (0, 1500, 3500, 40000)), ('months', (0, 1, 12, 13)), ('seats', (1, 5, 9, 60)), ('listPrice', (0, W, 100 * W))):
        for v in vals:
            add('vehicle', 'vehicle.%s=%s' % (vk, v), True, added=(v if vk == 'listPrice' else 0) + W,
                top={'assets': [{'kind': 'vehicle', 'value': W, vk: v}]})
    for t in ('gift', 'inheritance'):
        for rel in ('child', 'spouse', 'parent', 'sibling', 'grandchild', 'unrelated'):
            for v in (1, W, 10 * W, 1000 * W):
                add('transfers', '%s:%s=%s' % (t, rel, v), True, added=v, top={'transfers': [{'kind': t, 'value': v, 'relation': rel, 'person': 0}]})
        add('transfers', '%s=-W' % t, False, credit=True, top={'transfers': [{'kind': t, 'value': -W, 'relation': 'child', 'person': 0}]})
    for f in sorted(CANON_NUM):
        for v in (1, W, 10 * W, 1000 * W):
            add('household', '%s=%s' % (f, v), True, credit=bool(CREDITISH.search(f)) or f in ('charitable', 'pensionContributions'),
                added=v, hh_extra={f: v})
        add('household', '%s=-W' % f, False, credit=True, hh_extra={f: -W})
    for age in (0, 15, 16, 17, 18, 19, 59, 60, 64, 65, 66, 67, 70, 80, 100, 120):
        add('people', 'adult age=%d' % age, age >= 16, added=W, adults=[adult(age, W)])
    add('people', 'adult age=-1', False, adults=[adult(-1, W)])
    add('people', 'adult age=200', False, adults=[adult(200, W)])
    for n in (1, 2, 3, 4, 6, 8, 12):
        add('people', 'children=%d age 5' % n, True, added=W, children=[5] * n)
    for ca in (0, 1, 15, 16, 17, 18, 19, 21, 24, 25, 30):
        add('people', 'child age=%d' % ca, True, added=W, children=[ca])
    add('people', 'married, one adult', True, added=W, married=True)
    add('people', 'two adults, not married', True, added=1.5 * W, adults=[adult(45, W), adult(43, W // 2)], married=False)
    add('people', 'three adults', False, adults=[adult(45, W), adult(43, W), adult(20, W)], married=True)
    add('people', 'no adults', False, adults=[], married=False)
    add('people', 'both spouses zero income', True, adults=[adult(45), adult(43)], married=True, children=[3])
    add('people', 'pensioner with wages and SE', True, added=1.6 * W, adults=[adult(70, W // 2, se=W // 4, pension=W)])
    for w in (10 ** 6 * W, 10 ** 9 * W):
        add('extreme', 'wages=%s' % w, True, added=w, adults=[adult(45, w)])
    add('extreme', 'wages=-W', False, adults=[adult(45, -W)])
    add('extreme', 'wages fractional', True, added=W, adults=[{'age': 45, 'wages': W + 0.5, 'selfEmployment': 0, 'pension': 0}])
    add('extreme', 'selfEmployment=-W (loss) with wages W', True, credit=True, added=W, adults=[adult(45, W, se=-W)])
    add('extreme', 'wages as string', False, adults=[{'age': 45, 'wages': str(W), 'selfEmployment': 0, 'pension': 0}])
    for dd in (reg_keys(cc, d) if reg else []):
        try: vals = value_grid(dd, Y, W)
        except Exception: vals = []
        for v in vals:
            for base in ('S', 'M2'):
                b = base1 if base == 'S' else base2
                ad = copy.deepcopy(b[0]); inner = {}; top = {}
                hhx = {}
                g, role, f = dd['grp'], dd['role'], dd['field']
                valid = not (isinstance(v, (int, float)) and not isinstance(v, bool) and v < 0)
                amt = v if (isinstance(v, (int, float)) and not isinstance(v, bool) and dd.get('type') == 'amount') else 0
                ch = list(b[2])
                if role == 'top':
                    if g == 'adult':
                        if f in ADULT_NUM and isinstance(v, int): ad[0][f] = ad[0].get(f, 0) + v
                        else: setv(ad[0], f, v, dd['braces'], W, Y)
                    elif g == 'child':
                        ch = [dict(age=c) if not isinstance(c, dict) else c for c in (ch or [10])]
                        setv(ch[0], f, v, dd['braces'], W, Y)
                    else:
                        if f in CANON_FLAG: continue
                        setv(hhx, f, v, dd['braces'], W, Y)
                        setv(top, f, v, dd['braces'], W, Y)
                elif role == 'kind':
                    a = amt if amt else W
                    if g == 'incomes': rec = {'kind': f, 'amount': a}
                    elif g == 'transfers': rec = {'kind': f, 'value': a, 'relation': 'child'}
                    elif g == 'assets': rec = {'kind': f, 'value': a}
                    elif g == 'consumption': rec = {'good': f, 'amount': a}
                    else: rec = {f: a}
                    for bb in dd['braces']:
                        if bb not in rec: rec[bb] = guess(bb, W, Y)
                    place(top, hhx, g, rec, a)
                elif role == 'main':
                    _, b0 = bases(g, W)[0]
                    if b0 is None: continue
                    rec = {k: x for k, x in b0.items() if k not in MAINF.get(g, [])}
                    if f == 'proceeds': rec['proceeds'] = 2 * v if isinstance(v, int) else v; rec['cost'] = v
                    else: rec[f] = v
                    place(top, hhx, g, rec, W)
                elif role == 'kindenum':
                    _, b0 = bases(g, W)[0]
                    if b0 is None: continue
                    rec = dict(b0); rec['kind'] = v
                    place(top, hhx, g, rec, W)
                elif role == 'field':
                    _, b0 = bases(g, W)[0]
                    rec = dict(b0) if b0 is not None else None
                    if rec is not None: setv(rec, f, v, dd['braces'], W, Y)
                    elif not g.startswith('incomePayers.'): continue
                    place(top, hhx, g, rec, W)
                else:
                    continue
                out.append((hh_line(cc, Y, 'x', ad, b[1], ch, hhx, top),
                            {'fam': 'registry', 'what': '%s=%s' % (dd['rk'], jline(v)[:60]), 'valid': valid,
                             'credit': bool(CREDITISH.search(dd['rk'])) or not valid, 'added': abs(amt) if amt else W, 'base': base}))
    for P in (0, 1, W, 10 * W, 1000 * W, -W):
        for T in (max(P, 0), 10 * max(P, 1), 0):
            out.append((co_line(cc, Y, 'x', {'profit': P, 'turnover': T}),
                        {'fam': 'company', 'what': 'company profit=%s turnover=%s' % (P, T), 'valid': T >= 0,
                         'credit': P < 0, 'added': abs(P) + T, 'base': 'CO'}))
    return out


def tax_of(r):
    return (r.get('total') or 0) - (r.get('benefits') or 0)


def norm_err(e):
    return re.sub(r'\d[\d.,]*', 'N', str(e or ''))[:70]


A = adult


THR_CONFIGS = [
    ('S', lambda x, W: ([A(45, x)], False, [])),
    ('S1', lambda x, W: ([A(35, x)], False, [4])),
    ('S4', lambda x, W: ([A(40, x)], False, [1, 6, 11, 17])),
    ('M0', lambda x, W: ([A(45, x), A(43)], True, [])),
    ('M2', lambda x, W: ([A(40, x), A(38, W // 2)], True, [3, 12])),
    ('M2W', lambda x, W: ([A(40, x), A(38, W)], True, [3, 12])),
    ('Y', lambda x, W: ([A(22, x)], False, [])),
    ('O', lambda x, W: ([A(67, x)], False, [])),
    ('P', lambda x, W: ([A(70, pension=x)], False, [])),
    ('MP', lambda x, W: ([A(72, pension=x), A(70, pension=W // 3)], True, [])),
    ('SE', lambda x, W: ([A(45, se=x)], False, [])),
    ('SEW', lambda x, W: ([A(45, W // 2, se=x)], False, [2])),
]


THR_CONFIGS += [
    ('S2', lambda x, W: ([A(30, x)], False, [3, 12])),
    ('S3', lambda x, W: ([A(40, x)], False, [2, 8, 15])),
    ('M1', lambda x, W: ([A(35, x), A(33)], True, [0])),
    ('M4', lambda x, W: ([A(42, x), A(40, W // 3)], True, [1, 6, 11, 17])),
    ('M0W2', lambda x, W: ([A(50, x), A(48, 2 * W)], True, [])),
    ('MS', lambda x, W: ([A(45, x), A(44, se=W // 2)], True, [5])),
    ('MO', lambda x, W: ([A(66, x), A(68, pension=W // 2)], True, [])),
    ('YP', lambda x, W: ([A(25, x)], False, [1])),
    ('P1', lambda x, W: ([A(80, pension=x)], False, [])),
    ('PW', lambda x, W: ([A(68, W // 3, pension=x)], False, [])),
    ('SE2', lambda x, W: ([A(35, se=x)], False, [3, 12])),
    ('SEM', lambda x, W: ([A(45, se=x), A(43, W // 2)], True, [4])),
]
THR_OTHER = ('interest', 'dividends', 'rentalIncome', 'capitalGains')


AGES = (22, 35, 45, 60, 67, 75)


KIDS = ((), (0,), (4,), (17,), (3, 12), (1, 6, 11), (2, 8, 15, 17), (5, 18))


MARITAL = ('single', 'one-earner', 'two-earner', 'equal')


MIXES = ('wage', 'se', 'pension', 'wage+se', 'wage+pension')


LEVELS = (0, 0.1, 0.25, 0.4, 0.5, 0.6, 0.75, 0.9, 1, 1.25, 1.5, 2, 3, 5, 10, 20)


THR_K = (1, 2, 3, 4, 5, 7, 10, 15, 20, 30, 50, 75, 100, 150)


THR_KX = (6, 8, 12, 25, 40, 60, 125, 200, 300, 500, 750, 1000)


LEVELS_X = (0.05, 0.15, 0.3, 0.7, 1.1, 1.75, 2.5, 4, 7, 15)


def thr_points(t, ks=THR_K, base=True):
    s = max(1, int(round(t / 2000)))
    pts = {t - 1, t, t + 1} if base else set()
    for k in ks:
        pts.add(t - k * s); pts.add(t + k * s)
    return sorted(p for p in pts if p >= 0)


def mix_adult(age, amt, mix):
    a = int(amt)
    if mix == 'wage': return A(age, a)
    if mix == 'se': return A(age, se=a)
    if mix == 'pension': return A(age, pension=a)
    if mix == 'wage+se': return A(age, a * 7 // 10, se=a - a * 7 // 10)
    return A(age, a // 2, pension=a - a // 2)


def shape_cases(W, levels=None, ages=None):
    out = []
    for age in (ages or AGES):
        for kids in KIDS:
            for mar in MARITAL:
                for mix in MIXES:
                    for lv in (levels or LEVELS):
                        amt = lv * W
                        p = mix_adult(age, amt, mix)
                        sa = max(18, age - 2)
                        if mar == 'single': ads, m = [p], False
                        elif mar == 'one-earner': ads, m = [p, A(sa)], True
                        elif mar == 'two-earner': ads, m = [p, A(sa, amt // 2)], True
                        else: ads, m = [p, mix_adult(sa, amt, mix)], True
                        out.append(('%d/%s/%s/%s/%g' % (age, '-'.join(map(str, kids)) or 'none', mar, mix, lv), ads, m, list(kids),
                                    mar == 'two-earner'))
    return out


class Task:
    def __init__(self, tid, tier, d, field, region, spec):
        self.tid, self.tier, self.d, self.field, self.region, self.spec = tid, tier, d, field, region, spec

    def key(self):
        return dict(tid=self.tid, tier=self.tier, d=self.d, field=self.field, region=self.region, spec=self.spec)


def plan_ext():
    tasks = []; ds = models(); n = 100000
    per_thr = len(THR_CONFIGS) * 24
    for d in ds:
        fld, regs = regions_of(d)
        ts = thr_values(d)
        step = max(1, TASK_LINES // (2 * per_thr))
        for i in range(0, len(ts), step):
            tasks.append(Task(n, 'T1x-threshold-fine', d, fld, regs[0], {'thr': ts[i:i + step]})); n += 1
    nsh = len(AGES) * len(KIDS) * len(MARITAL) * len(MIXES) * len(LEVELS_X)
    for d in ds:
        fld, regs = regions_of(d)
        for r in regs:
            for i in range(0, nsh, TASK_LINES // 2):
                tasks.append(Task(n, 'T3x-shapes', d, fld, r, {'lo': i, 'hi': min(nsh, i + TASK_LINES // 2)})); n += 1
    for d in ds:
        fld, regs = regions_of(d)
        tasks.append(Task(n, 'T4x-probes', d, fld, regs[0], {})); n += 1
    return tasks


def plan():
    tasks = []
    ds = models()
    n = 0
    per_thr = len(THR_CONFIGS) * 31 + len(THR_OTHER) * 3
    for d in ds:
        fld, regs = regions_of(d)
        ts = thr_values(d)
        step = max(1, TASK_LINES // (2 * per_thr))
        for i in range(0, len(ts), step):
            tasks.append(Task(n, 'T1-threshold', d, fld, regs[0], {'thr': ts[i:i + step]})); n += 1
    for d in ds:
        fld, regs = regions_of(d)
        tasks.append(Task(n, 'T4-probes', d, fld, regs[0], {})); n += 1
    nsh = len(AGES) * len(KIDS) * len(MARITAL) * len(MIXES) * len(LEVELS)
    for d in ds:
        fld, regs = regions_of(d)
        for r in regs:
            for i in range(0, nsh, TASK_LINES // 2):
                tasks.append(Task(n, 'T3-shapes', d, fld, r, {'lo': i, 'hi': min(nsh, i + TASK_LINES // 2)})); n += 1
    for d in ds:
        fld, regs = regions_of(d)
        for r in regs:
            for tpl in TEMPLATES:
                tasks.append(Task(n, 'T5-scans', d, fld, r, {'tpl': tpl, 'div': 2000})); n += 1
    for d in ds:
        fld, regs = regions_of(d)
        for r in regs:
            for tpl in ('S1', 'S3', 'M2', 'M0', 'SE', 'P'):
                tasks.append(Task(n, 'T6-finescans', d, fld, r, {'tpl': tpl, 'div': 8000, 'top': 2})); n += 1
    return tasks


def build(t):
    d, cc = t.d, cc_line(t.d)
    groups = []

    def L(Y, adults, married, children, hh_extra=None, top=None):
        return with_region(hh_line(cc, Y, 'x', adults, married, children, hh_extra, top), t.field, t.region)

    if t.tier == 'T1x-threshold-fine':
        for th in t.spec['thr']:
            for Y in YEARS:
                W = Wy(d, Y)
                tY = th if Y == 2026 or Wy(d, 2025) == Wy(d, 2026) else int(round(th * Wy(d, 2025) / max(1, Wy(d, 2026))))
                pts = thr_points(tY, THR_KX, base=False)
                for name, fn in THR_CONFIGS:
                    g = {'kind': 'scan', 'name': 'thrx:%s:%d' % (name, th), 'var': name, 'lines': []}
                    for x in pts:
                        ad, mr, ch = fn(x, W)
                        g['lines'].append((Y, L(Y, ad, mr, ch), {'x': x}))
                    groups.append(g)
    if t.tier == 'T1-threshold':
        for th in t.spec['thr']:
            for Y in YEARS:
                W = Wy(d, Y)
                tY = th if Y == 2026 or Wy(d, 2025) == Wy(d, 2026) else int(round(th * Wy(d, 2025) / max(1, Wy(d, 2026))))
                pts = thr_points(tY)
                for name, fn in THR_CONFIGS:
                    g = {'kind': 'scan', 'name': 'thr:%s:%d' % (name, th), 'var': name, 'lines': []}
                    for x in pts:
                        ad, mr, ch = fn(x, W)
                        g['lines'].append((Y, L(Y, ad, mr, ch), {'x': x}))
                    groups.append(g)
                for f in THR_OTHER:
                    g = {'kind': 'scan', 'name': 'thr:%s:%d' % (f, th), 'var': f, 'lines': []}
                    for x in (tY - 1, tY, tY + 1):
                        if x >= 0: g['lines'].append((Y, L(Y, [A(45, W)], False, [], {f: x}), {'x': x}))
                    groups.append(g)
    elif t.tier in ('T3-shapes', 'T3x-shapes'):
        sc = None
        for Y in YEARS:
            W = Wy(d, Y)
            sc = shape_cases(W, LEVELS_X if t.tier == 'T3x-shapes' else None)[t.spec['lo']:t.spec['hi']]
            for name, ads, mr, ch, sw in sc:
                lines = [(Y, L(Y, ads, mr, ch), {'shape': name})]
                if sw:
                    lines.append((Y, L(Y, ads[::-1], mr, ch), {'shape': name, 'swapped': True}))
                    groups.append({'kind': 'pair', 'name': 'shape:' + name, 'lines': lines})
                else:
                    groups.append({'kind': 'single', 'name': 'shape:' + name, 'lines': lines})
    elif t.tier in ('T5-scans', 'T6-finescans'):
        tpl = t.spec['tpl']; fn = TEMPLATES[tpl]
        for Y in YEARS:
            W = Wy(d, Y)
            st_ = max(1, W // t.spec['div'])
            xs = list(range(0, t.spec.get('top', 4) * W + 1, st_))
            if tpl == 'S' and t.tier == 'T5-scans':
                xs += list(range(4 * W + max(1, W // 100), 30 * W + 1, max(1, W // 100)))
            g = {'kind': 'scan', 'name': 'scan:' + tpl, 'var': tpl, 'lines': []}
            for x in xs:
                ad, mr, ch = fn(x, W)
                g['lines'].append((Y, L(Y, ad, mr, ch), {'x': x}))
            groups.append(g)
    elif t.tier in ('T4-probes', 'T4x-probes'):
        AMTS = (lambda W: (1, W // 10, W, 10 * W, 100 * W)) if t.tier == 'T4-probes' else (lambda W: (W // 2, 2 * W, 5 * W, 1000 * W))
        for Y in YEARS:
            W = Wy(d, Y)
            bases = {'S': L(Y, [A(45, W)], False, []), 'M2': L(Y, [A(40, W), A(38, W // 2)], True, [3, 12]),
                     'Z': L(Y, [A(45)], False, []), 'P': L(Y, [A(70, pension=W)], False, [])}
            groups.append({'kind': 'base', 'name': 'base', 'lines': [(Y, bases[k], {'base': k}) for k in sorted(bases)]})
            whats = sorted(set(probe_inputs(d, Y)))
            for what in whats:
                g = {'kind': 'probe', 'name': 'probe:' + what, 'lines': []}
                for bk in sorted(bases):
                    for amt in AMTS(W):
                        top, credit = probe_input(what, amt, W, Y)
                        if top is None: continue
                        ln = copy.deepcopy(bases[bk]); ln.update(top) if top.get('_company') is None else None
                        if top.get('_company') is not None:
                            ln = co_line(cc, Y, 'x', top['_company'])
                        g['lines'].append((Y, ln, {'base': bk if top.get('_company') is None else None, 'what': what, 'amt': amt,
                                                   'credit': credit, 'valid': True, 'added': amt}))
                groups.append(g)
            if t.tier == 'T4x-probes': continue
            try:
                cases = fuzz_cases(cc, d, Y, W)
            except Exception:
                cases = fuzz_cases(cc, d, Y, W, reg=False)
            g = {'kind': 'probe', 'name': 'fuzz', 'lines': []}
            for ln, m in cases:
                with_region(ln, t.field, t.region)
                g['lines'].append((Y, ln, dict(m, base=m.get('base'))))
            groups.append(g)
    return groups


def probe_input(what, amt, W, Y):
    k, _, sub = what.partition(':')
    if k == 'inc': return {'incomes': [{'kind': sub, 'amount': amt, 'person': 0, 'foreign': False, 'withheld': 0}]}, False
    if k == 'incf': return {'incomes': [{'kind': sub, 'amount': amt, 'person': 0, 'foreign': True, 'withheld': 0}]}, False
    if k == 'credit': return {'incomes': [{'kind': sub, 'amount': amt, 'person': 0, 'foreign': True, 'withheld': amt // 10}]}, True
    if k == 'disp':
        return {'disposals': [{'kind': sub or 'other', 'proceeds': 2 * amt, 'cost': amt, 'heldMonths': 30, 'person': 0}]}, False
    if k == 'citbp': return {'_company': {'profit': amt, 'turnover': 2 * amt}}, False
    return None, False


def jl(o):
    return json.dumps(o, separators=(',', ':'), ensure_ascii=False)


def credits_of(c):
    return sum(-v for v in (c.get('by') or {}).values() if _num(v) and v < 0)


def drop_heads(lo, hi, drop):
    hs = []
    for h in sorted(set(lo.get('by') or {}) | set(hi.get('by') or {})):
        if h == '2200': continue
        dv = ((hi.get('by') or {}).get(h) or 0) - ((lo.get('by') or {}).get(h) or 0)
        if dv > 0.2 * drop: hs.append(h)
    if (hi.get('benefits') or 0) - (lo.get('benefits') or 0) < -0.2 * drop: hs.append('benefits')
    return '+'.join(sorted(hs)) or '?'
