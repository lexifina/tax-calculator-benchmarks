"""Runs the cases of one task through a model executable and computes the property verdicts of every case.

Model interface: the executable is started as `<exe> --global`, reads one JSON case per line on stdin and writes one
JSON line per case (same "id") with at least total, benefits, gross, net, byOecd and currency, or {"error": ..., "id": ...}.
"""
import os, re, json, time, resource, subprocess, collections
from .cases import *  # noqa: F401,F403  (case builders, compact(), tax_of(), fx_of() ...)
from .cases import _const, _num, cc_line, compact, fx_of, norm_err, tax_of, jl, credits_of, drop_heads, build, Wy, GRID
from .records import make_row
import tempfile
WORKDIR = os.environ.get('PROPS_WORKDIR') or tempfile.gettempdir()

MEM_LIMIT = int(os.environ.get('PROPS_MEM_LIMIT_GB', '16')) << 30
NONREAL = {(r['model'], r['value']) for r in GRID.get('region_flags', [])}


def region_is_real(d, region):
    return region is None or (d, region) not in NONREAL


def _limits():
    try:
        resource.setrlimit(resource.RLIMIT_AS, (MEM_LIMIT, MEM_LIMIT))
    except Exception:
        pass


def gives_of(c, cur):
    return ''


def run_raw(exe, lines, chunk=2000):
    res = [None] * len(lines)
    for s in range(0, len(lines), chunk):
        _rng(exe, lines, list(range(s, min(len(lines), s + chunk))), res)
    return res


def _rng(exe, lines, idx, res):
    batch = [lines[i] for i in idx]
    to = 60.0 if len(batch) == 1 else 40.0 + 0.03 * len(batch)
    inp = ''.join(lines[i][1] + '\n' for i in idx)
    try:
        p = subprocess.run([exe, '--global'], input=inp.encode(), capture_output=True, timeout=to, cwd=WORKDIR, preexec_fn=_limits)
        out, err, rc, timed = p.stdout.decode('utf-8', 'replace'), p.stderr.decode('utf-8', 'replace'), p.returncode, False
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b'').decode('utf-8', 'replace') if isinstance(e.stdout, bytes) else (e.stdout or '')
        err, rc, timed = '', None, True
    byid, bad = {}, []
    for raw in out.splitlines():
        if not raw.strip(): continue
        m = re.search(r'"id":"([^"]*)"', raw[-200:]) or re.search(r'"id":"([^"]*)"', raw)
        if m and m.group(1): byid[m.group(1)] = raw
        else: bad.append(raw[:300])
    missing = []
    for i in idx:
        r = byid.get(lines[i][0])
        if r is None: missing.append(i)
        else: res[i] = ('ok', r)
    if not missing: return
    if len(idx) == 1:
        i = idx[0]
        if timed: res[i] = ('timeout', 'no answer within %ds' % to)
        elif bad: res[i] = ('non-json', bad[0])
        elif rc not in (0, None): res[i] = ('crash', 'exit %s %s' % (rc, err[-200:]))
        else: res[i] = ('no-output', 'exit %s %s' % (rc, err[-200:]))
        return
    if not timed:
        _rng(exe, lines, [missing[0]], res)
        if missing[1:]: _rng(exe, lines, missing[1:], res)
        return
    h = len(missing) // 2
    _rng(exe, lines, missing[:h], res); _rng(exe, lines, missing[h:], res)


def run_task(t, exe):
    t0 = time.time()
    d, cc = t.d, cc_line(t.d)
    groups = build(t)
    flat = []
    for gi, g in enumerate(groups):
        for li, (Y, ln, m) in enumerate(g['lines']):
            cid = 'p50-%d-%d-%d' % (t.tid, gi, li)
            ln['id'] = cid
            if isinstance(ln.get('household'), dict): ln['household']['id'] = cid
            flat.append((cid, jl(ln), gi, li, Y, m))
    res = run_raw(exe, [(f[0], f[1]) for f in flat])
    comp = []
    for (cid, s, gi, li, Y, m), (st, raw) in zip(flat, res):
        c = None
        if st == 'ok':
            try:
                o = json.loads(raw, parse_constant=_const)
                c = compact(o)
            except Exception:
                st, c = 'non-json', None
        comp.append((st, raw, c))
    fails = collections.defaultdict(list)
    nfail = collections.Counter(); nchk = collections.Counter()
    verd = [dict() for _ in flat]
    fx = lambda Y: fx_of((comp_cur.get(Y)), cc)
    comp_cur = {}
    for (cid, s, gi, li, Y, m), (st, raw, c) in zip(flat, comp):
        if c and c.get('currency'): comp_cur.setdefault(Y, c['currency'])

    def usd(v, Y): return abs(v or 0) / (fx(Y) or 1)

    def fail(i, prop, cause, money, extra=None):
        verd[i].setdefault('fail', []).append(prop)
        key = (prop, cause)
        nfail[prop] += 1
        if len(fails[key]) < 6:
            e = {'cid': flat[i][0], 'line': flat[i][1], 'year': flat[i][4], 'money': money, 'usd': round(usd(money, flat[i][4]), 2),
                 'gives': gives_of(comp[i][2], comp_cur.get(flat[i][4])) if comp[i][2] else comp[i][1][:300]}
            if extra: e.update(extra)
            fails[key].append(e)
        else:
            fails[key][0]['n_more'] = fails[key][0].get('n_more', 0) + 1
            if usd(money, flat[i][4]) > fails[key][0].get('max_usd', 0): fails[key][0]['max_usd'] = round(usd(money, flat[i][4]), 2)

    gidx = collections.defaultdict(list)
    for i, (cid, s, gi, li, Y, m) in enumerate(flat):
        gidx[gi].append(i)
        st, raw, c = comp[i]
        valid = m.get('valid', True)
        nchk['line'] += 1
        if st in ('crash', 'timeout', 'non-json', 'no-output'):
            fail(i, st, '%s|%s' % (t.tier, m.get('fam') or groups[gi]['kind']), 0); continue
        if c is None: continue
        if c.get('st') == 'error':
            verd[i]['error'] = c.get('err')[:120]
            if valid and t.tier != 'T4-probes' and not (t.field and t.region is not None and 'region' in str(c.get('err')).lower()):
                fail(i, 'error-line', '%s|%s' % (t.tier, norm_err(c.get('err'))), 0)
            continue
        if c.get('nan'):
            fail(i, 'nan', '%s|%s' % (t.tier, m.get('fam') or groups[gi]['kind']), 0); continue
        g_, n_, b_ = c.get('gross'), c.get('net'), c.get('benefits') or 0
        if valid and _num(g_) and _num(n_) and _num(b_):
            ex = n_ - g_ - b_ - credits_of(c)
            verd[i]['net_excess'] = round(ex, 2)
            nchk['net>gross+benefits'] += 1
            if ex > 1 + 1e-6 * abs(g_):
                neg = sorted(h for h, v in (c.get('by') or {}).items() if _num(v) and v < 0)
                fail(i, 'net>gross+benefits', 'beyond credits' + ((' (negative ' + '+'.join(neg) + ')') if neg else ''), ex)
    yr = {'pairs': 0, 'same': 0, 'big': 0}
    rate = Wy(d, 2026) / max(1, Wy(d, 2025))
    for gi, g in enumerate(groups):
        ii = gidx[gi]
        if g['kind'] == 'scan':
            nchk['take-home-drop'] += max(0, len(ii) - 1)
            for a, b in zip(ii, ii[1:]):
                ca, cb = comp[a][2], comp[b][2]
                if not ca or not cb or ca.get('st') != 'ok' or cb.get('st') != 'ok': continue
                if flat[a][5].get('x', 0) >= flat[b][5].get('x', 0): continue
                if not (_num(ca.get('net')) and _num(cb.get('net'))): continue
                drop = ca['net'] - cb['net']
                verd[b]['drop_from_prev'] = round(drop, 2) if drop > 0 else 0
                Y = flat[b][4]
                if drop > max(1.0, 0.01 * (fx(Y) or 1)) and usd(drop, Y) >= 1.0:
                    fail(b, 'take-home-drop', 'drop:' + drop_heads(ca, cb, drop), drop,
                         {'lo_line': flat[a][1], 'x_lo': flat[a][5].get('x'), 'x_hi': flat[b][5].get('x'), 'var': g.get('var')})
        elif g['kind'] == 'pair':
            a, b = ii[0], ii[1]
            ca, cb = comp[a][2], comp[b][2]
            nchk['spouse-swap'] += 1
            if ca and cb and ca.get('st') == 'ok' and cb.get('st') == 'ok':
                dd = tax_of(ca) - tax_of(cb)
                verd[b]['swap_diff'] = round(dd, 2)
                Y = flat[a][4]
                if abs(dd) > max(1.0, 0.01 * (fx(Y) or 1)):
                    hs = sorted(h for h in set(ca['by']) | set(cb['by']) if abs((ca['by'].get(h) or 0) - (cb['by'].get(h) or 0)) > 1) or ['benefits']
                    fail(a, 'spouse-swap', 'swap:' + '+'.join(hs), abs(dd), {'swapped_line': flat[b][1]})
        elif g['kind'] == 'probe':
            base = {}
            for gj, gg in enumerate(groups):
                if gg['kind'] == 'base':
                    for j in gidx[gj]:
                        base[(flat[j][4], flat[j][5].get('base'))] = comp[j][2]
            for i in ii:
                st, raw, c = comp[i]; m = flat[i][5]; Y = flat[i][4]
                if not c or c.get('st') != 'ok' or not m.get('valid', True): continue
                b = base.get((Y, m.get('base')))
                if not b or b.get('st') != 'ok': continue
                nchk['negative-tax'] += 1
                if not m.get('credit') and m.get('fam') not in ('people', 'registry'):
                    for h, v in sorted((c.get('by') or {}).items()):
                        if _num(v) and v < -1 and not ((b.get('by') or {}).get(h, 0) < -1):
                            fail(i, 'negative-tax', 'fuzz|%s|%s' % (m.get('fam') or 'probe', h), -v); break
                W = Wy(d, Y)
                gross = c.get('gross') or 0
                inputs = abs(gross) + (m.get('added') or 0) + W
                dt = tax_of(c) - tax_of(b)
                dben = (c.get('benefits') or 0) - (b.get('benefits') or 0)
                big = [abs(x) for x in [c.get('total'), c.get('benefits'), c.get('net'), c.get('gross')] + list((c.get('by') or {}).values()) if _num(x)]
                crit = ('magnitude' if (big and max(big) > 1000 * inputs) else
                        ('tax' if dt > 1.5 * inputs else ('benefits' if dben > 20 * W + 1.5 * (m.get('added') or 0) else None)))
                if crit:
                    fail(i, 'absurd-magnitude', 'fuzz|%s|%s' % (m.get('fam') or 'probe', crit), min(max(dt, dben), 1e7 * W))
    by_key = collections.defaultdict(dict)
    for i, (cid, s, gi, li, Y, m) in enumerate(flat):
        k = (groups[gi]['name'], li if groups[gi]['kind'] != 'scan' else li)
        by_key[k][Y] = i
    for k, yy in by_key.items():
        if 2025 not in yy or 2026 not in yy: continue
        a, b = comp[yy[2025]][2], comp[yy[2026]][2]
        if not a or not b or a.get('st') != 'ok' or b.get('st') != 'ok': continue
        yr['pairs'] += 1
        eq = all(abs((a.get(f) or 0) * rate - (b.get(f) or 0)) <= max(0.5, (0.006 if rate != 1 else 0) * abs(b.get(f) or 0))
                 for f in ('total', 'benefits', 'net'))
        if eq: yr['same'] += 1
        dlt = tax_of(b) - tax_of(a) * rate
        verd[yy[2026]]['year_delta'] = round(dlt, 2)
        base_ = max(abs(tax_of(a) * rate), 0.02 * (b.get('gross') or 1), 1)
        if abs(dlt) / base_ > 0.30 and usd(dlt, 2026) >= 300 and t.tier in ('T3-shapes', 'T5-scans'):
            hd = sorted(((h, (b['by'].get(h) or 0) - (a['by'].get(h) or 0) * rate) for h in set(a['by']) | set(b['by'])), key=lambda z: -abs(z[1]))
            mover = hd[0] if hd else ('?', 0)
            yr['big'] += 1
            fail(yy[2026], 'year-change', 'year:%s%s' % (mover[0], '+' if mover[1] > 0 else '-'), abs(dlt),
                 {'line_2025': flat[yy[2025]][1]})
    rows = []
    for i, (cid, s, gi, li, Y, m) in enumerate(flat):
        st, raw, c = comp[i]
        rows.append(make_row(cid, t.tier, Y, groups[gi]['name'], li,
                             jl({k: v for k, v in m.items() if k in ('x', 'shape', 'what', 'amt', 'fam', 'swapped', 'base', 'valid')}),
                             s, st, raw if st == 'ok' and c is not None else jl({'error': raw}), jl(verd[i]), region_is_real(d, t.region)))
    return rows

