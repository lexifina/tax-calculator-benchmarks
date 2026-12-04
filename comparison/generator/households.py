#!/usr/bin/env python3
"""households.py -- the households of the benchmark, deterministic: the same set, size and seed give the same households bit for bit.

  python households.py --set us_rand --size 1020000 --seed 501 --work WORK
  python households.py --set us_cps  --size 500000  --seed 0   --work WORK          (needs taxcalc installed: its bundled cps.csv.gz)
  python households.py --set us_cps  --size 500000  --seed 17  --work WORK --name us_cps17
  python households.py --set us_grid --work WORK      (also uk_grid, fr_grid; size and seed unused)
  python households.py --set uk_rand --size 600000  --seed 503 --work WORK
  python households.py --set fr_rand --size 600000  --seed 505 --work WORK      (and --seed 506 --name fr_rand506)

Writes WORK/households/<name>/<partition>/<name>-NNNNN.jsonl, 2,000 households per file. Partition: state=XX (US), region=england|scotland
(UK), all (France). One household per line:
 {"id","set","seed","country","year":2026,"state"(US)|"region"(UK),"married","adults":[{"age","wages","selfEmployment","pension"}],
  "children":[ages],"inc":{household-level amounts},"grid"(grid sets),"cps_recid"(CPS set)}
US "inc" keys: interest (taxable), dividends (qualified), capitalGains (long-term), shortTermGains, rentalIncome, unemployment, charitable
(cash), mortgageInterest, medicalExpenses, childCareExpenses. UK: interest (savings), dividends. France: none."""
import argparse, csv, gzip, json, os, random

Y = 2026
ST = 'AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split()
SHARD = 2000


def money(R, scale):
    return int(round(R.lognormvariate(0, 1.0) * scale))


def adult(age, w=0, se=0, p=0):
    return {'age': int(age), 'wages': int(max(0, w)), 'selfEmployment': int(max(0, se)), 'pension': int(max(0, p))}


def us_rand(R, i, state):
    married = R.random() < 0.5
    older = R.random() < 0.2
    age = R.randint(65, 85) if older else R.randint(19, 64)
    ages = [age] + ([max(19, age + R.randint(-6, 6))] if married else [])
    nk = 0 if older else R.choices([0, 1, 2, 3], [0.4, 0.25, 0.2, 0.15])[0]
    kids = sorted(R.randint(0, 17) for _ in range(nk))
    band = R.choices([4000, 12000, 25000, 50000, 100000, 200000, 500000, 1500000], [8, 14, 20, 22, 18, 10, 6, 2])[0]
    ads = []
    for j, a in enumerate(ages):
        w = 0 if (a >= 65 and R.random() < 0.7) or (j == 1 and R.random() < 0.35) else money(R, band * (1 if j == 0 else 0.6))
        se = money(R, band * 0.4) if R.random() < 0.12 else 0
        p = money(R, 20000) if a >= 60 and R.random() < 0.6 else 0
        ads.append(adult(a, w, se, p))
    inc = {}
    if R.random() < 0.35: inc['interest'] = money(R, 800 + band * 0.01)
    if R.random() < 0.25: inc['dividends'] = money(R, 1500 + band * 0.02)
    if R.random() < 0.15: inc['capitalGains'] = money(R, 5000 + band * 0.05)
    if R.random() < 0.05: inc['shortTermGains'] = money(R, 2000 + band * 0.01)
    if R.random() < 0.06: inc['rentalIncome'] = money(R, 6000)
    if R.random() < 0.04: inc['unemployment'] = money(R, 5000)
    if R.random() < 0.35: inc['charitable'] = money(R, 1000 + band * 0.02)
    if R.random() < 0.25: inc['mortgageInterest'] = money(R, 9000 + band * 0.02)
    if R.random() < 0.08: inc['medicalExpenses'] = money(R, 6000)
    if any(k < 13 for k in kids) and R.random() < 0.35: inc['childCareExpenses'] = money(R, 4000)
    return {'married': married, 'adults': ads, 'children': kids, 'inc': {k: v for k, v in inc.items() if v > 0}, 'state': state}


def us_cps(size, seed, out):
    """Tax-Calculator's bundled CPS records (2014 records, amounts as in the file) -> households: single, joint and head-of-household
    units; children at ages 3, 9, 15, 17 from the record's age-band counts; states assigned in turn, shifted by the seed."""
    import importlib.util
    path = os.path.join(os.path.dirname(importlib.util.find_spec('taxcalc').origin), 'cps.csv.gz')
    with gzip.open(path, 'rt') as f:
        n = 0
        for r in csv.DictReader(f):
            g = lambda k: float(r.get(k) or 0)
            mars = int(g('MARS'))
            if mars not in (1, 2, 4): continue
            n06, n13, n24, n18 = int(g('nu06')), int(g('nu13')), int(g('n24')), int(g('nu18'))
            kids = [3] * n06 + [9] * max(0, n13 - n06) + [15] * max(0, n24 - n13) + [17] * max(0, n18 - n24)
            if mars == 4 and not kids: continue
            married = mars == 2
            ads = [adult(max(18, g('age_head')), g('e00200p'), g('e00900p'), g('e01700'))]
            if married: ads.append(adult(max(18, g('age_spouse')), g('e00200s'), g('e00900s'), 0))
            inc = {'interest': g('e00300') + max(0.0, g('e00600') - g('e00650')), 'dividends': g('e00650'), 'capitalGains': max(0.0, g('p23250')),
                   'shortTermGains': max(0.0, g('p22250')), 'rentalIncome': max(0.0, g('e02000')), 'unemployment': g('e02300'),
                   'charitable': g('e19800'), 'mortgageInterest': g('e19200'), 'medicalExpenses': g('e17500'),
                   'childCareExpenses': g('e32800') if any(k < 13 for k in kids) else 0}
            h = {'married': married, 'adults': ads, 'children': kids, 'inc': {k: int(round(v)) for k, v in inc.items() if round(v) > 0},
                 'state': ST[(n + seed) % len(ST)], 'cps_recid': int(g('RECID'))}
            n += 1
            out(h)
            if n >= size: break


def uk_rand(R, i):
    married = R.random() < 0.5
    older = R.random() < 0.2
    age = R.randint(67, 88) if older else R.randint(18, 66)
    ages = [age] + ([max(18, age + R.randint(-6, 6))] if married else [])
    nk = 0 if older else R.choices([0, 1, 2, 3], [0.45, 0.25, 0.2, 0.1])[0]
    kids = sorted(R.randint(0, 15) for _ in range(nk))
    band = R.choices([5000, 15000, 30000, 50000, 90000, 160000, 400000], [8, 16, 24, 22, 16, 9, 5])[0]
    ads = []
    for j, a in enumerate(ages):
        w = 0 if (a >= 67 and R.random() < 0.8) or (j == 1 and R.random() < 0.3) else money(R, band * (1 if j == 0 else 0.6))
        se = money(R, band * 0.5) if R.random() < 0.15 else 0
        p = money(R, 15000) if a >= 60 and R.random() < 0.6 else 0
        ads.append(adult(a, w, se, p))
    inc = {}
    if R.random() < 0.4: inc['interest'] = money(R, 600 + band * 0.02)
    if R.random() < 0.25: inc['dividends'] = money(R, 1000 + band * 0.03)
    return {'married': married, 'adults': ads, 'children': kids, 'inc': {k: v for k, v in inc.items() if v > 0},
            'region': 'scotland' if R.random() < 0.3 else 'england'}


def fr_rand(R, i):
    kind = R.choices(['s', 'm', 'sp'], [35, 50, 15])[0]   # single, married, single parent
    older = kind != 'sp' and R.random() < 0.25
    age = R.randint(65, 90) if older else R.randint(19, 64)
    ages = [age] + ([max(18, age + R.randint(-6, 6))] if kind == 'm' else [])
    nk = 0 if older else (R.choices([1, 2, 3, 4], [40, 35, 18, 7])[0] if kind == 'sp' else R.choices([0, 1, 2, 3, 4], [40, 22, 23, 11, 4])[0])
    kids = sorted(R.randint(0, 17) for _ in range(nk))
    band = R.choices([8000, 20000, 35000, 55000, 90000, 160000, 400000, 1200000], [8, 18, 24, 22, 14, 8, 4, 2])[0]
    ads = []
    for j, a in enumerate(ages):
        w = 0 if a >= 65 or (j == 1 and R.random() < 0.3) else money(R, band * (1 if j == 0 else 0.6))
        p = money(R, 22000) if a >= 62 and R.random() < 0.8 else 0
        ads.append(adult(a, w, 0, p))
    return {'married': kind == 'm', 'adults': ads, 'children': kids, 'inc': {}}


# ---------------------------------------------------------------- deterministic grid (us_grid, uk_grid, fr_grid)
GRID = {
    'US': dict(lo=1000, hi=3_000_000, mixes=['w', 'ws', 'se', 'p', 'wp'], kps={'y': [3, 7, 12], 'o': [17, 15, 10], 'm': [16, 5, 18]}),
    'UK': dict(lo=1000, hi=2_000_000, mixes=['w', 'ws', 'se', 'p', 'wp'], kps={'y': [3, 7, 12], 'm': [1, 10, 15]}),
    'FR': dict(lo=1000, hi=2_000_000, mixes=['w', 'p', 'wp'], kps={'y': [3, 7, 12], 'm': [1, 10, 15]}),
}
SHARES = {'s': [1.0], 'm1': [1.0, 0.0], 'm2': [0.6, 0.4], 'm3': [0.5, 0.5], 'm4': [0.8, 0.2]}


def grid(cc):
    """single and married (one earner, 60/40, 50/50, 80/20) households, 0-3 children from fixed age sets, income levels in 2 % steps
    (3 significant figures) plus 10 % steps (2 significant figures); mixes: wages, wages + self-employment, self-employment, pension
    (ages 70/68), wages + pension (ages 67/65)"""
    C = GRID[cc]

    def levels(lo, hi, r, sig):
        out, x = [], float(lo)
        while x <= hi * 1.0001:
            v = int(float(('%.' + str(sig) + 'g') % x))
            if not out or v != out[-1]: out.append(v)
            x *= r
        return out

    def gadult(age, w=0, se=0, p=0):
        return {'age': age, 'wages': int(round(w)), 'selfEmployment': int(round(se)), 'pension': int(round(p))}

    LV = sorted(set(levels(C['lo'], C['hi'], 1.02, 3)) | set(levels(2000, C['hi'], 1.1, 2)))
    for lvl in LV:
        for struct, share in SHARES.items():
            for mix in C['mixes']:
                if mix in ('p', 'wp'):
                    kcombos = [(0, '')]; ages = (70, 68) if mix == 'p' else (67, 65)
                else:
                    kcombos = [(0, '')] + [(n, kp) for kp in C['kps'] for n in (1, 2, 3)]; ages = (40, 38)
                for n, kp in kcombos:
                    ads = []
                    for i, sh in enumerate(share):
                        amt = lvl * sh
                        if mix == 'w': a = gadult(ages[i], w=amt)
                        elif mix == 'ws': a = gadult(ages[i], w=amt * 0.7, se=amt * 0.3) if i == 0 else gadult(ages[i], w=amt)
                        elif mix == 'se': a = gadult(ages[i], se=amt) if i == 0 else gadult(ages[i], w=amt)
                        elif mix == 'p': a = gadult(ages[i], p=amt)
                        else: a = gadult(ages[i], w=amt * 0.5, p=amt * 0.5)
                        ads.append(a)
                    yield '%s-%s-%s-%d%s-%d' % (cc, struct, mix, n, kp, lvl), {
                        'married': struct != 's', 'adults': ads, 'children': C['kps'][kp][:n] if n else [],
                        'grid': {'struct': struct, 'mix': mix, 'kids': n, 'kp': kp, 'level': lvl}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--set', required=True, choices=['us_rand', 'us_cps', 'us_grid', 'uk_rand', 'uk_grid', 'fr_rand', 'fr_grid'])
    ap.add_argument('--size', type=int, default=0)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--name', default=None, help='output folder and file prefix (default: the set name)')
    ap.add_argument('--work', default=os.environ.get('BENCH_WORK', 'work'))
    a = ap.parse_args()
    SET, N, SEED, name = a.set, a.size, a.seed, a.name or a.set
    out_dir = os.path.join(a.work, 'households', name)
    cc = SET[:2].upper()
    files, cnt = {}, {}

    def emit(h, idx):
        part = ('state=' + h['state']) if cc == 'US' else ('region=' + h.get('region', 'all') if cc == 'UK' else 'all')
        k = cnt.get(part, 0); cnt[part] = k + 1
        key = (part, k // SHARD)
        if key not in files:
            os.makedirs(os.path.join(out_dir, part), exist_ok=True)
            files[key] = open(os.path.join(out_dir, part, '%s-%05d.jsonl' % (name, key[1])), 'w')
            for (p2, s2), f in list(files.items()):
                if p2 == part and s2 < key[1]: f.close(); del files[(p2, s2)]
        h = dict(h); h.update({'id': '%s-%d-%s' % (SET, SEED, idx), 'set': SET, 'seed': SEED, 'country': cc, 'year': Y})
        files[key].write(json.dumps(h, sort_keys=True) + '\n')

    if SET == 'us_rand':
        per = N // len(ST)
        for s in ST:
            R = random.Random('%d-%s' % (SEED, s))
            for i in range(per): emit(us_rand(R, i, s), '%s%d' % (s, i))
    elif SET == 'us_cps':
        us_cps(N, SEED, lambda h: emit(h, h['cps_recid']))
    elif SET in ('us_grid', 'uk_grid', 'fr_grid'):
        for gid, h in grid(cc):
            h['inc'] = {}
            if cc == 'US': h['state'] = 'TX'
            if cc == 'UK': h['region'] = 'england'
            emit(h, gid)
    else:
        R = random.Random(SEED)
        f = uk_rand if SET == 'uk_rand' else fr_rand
        for i in range(N): emit(f(R, i), i)
    for f in files.values(): f.close()
    print(name, sum(cnt.values()), 'households in', len(cnt), 'partitions')


if __name__ == '__main__':
    main()
