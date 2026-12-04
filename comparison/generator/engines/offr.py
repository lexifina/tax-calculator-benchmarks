#!/usr/bin/env python3
"""engines/offr.py -- OpenFisca-France (see requirements), income of 2026. Run with requirements-offr.txt installed (Python 3.11).

  python engines/offr.py [--work WORK] [--threads N] [household files...]

Input mapping: wages -> salaire_de_base (gross salary, private sector, non-executive, full time, spread over 12 months); pension ->
retraite_imposable; dates of birth 1 July so that the age on 1 January 2026 is the household's; married couples form one foyer fiscal
(statut_marital marie); a single parent is case T; children are personnes à charge.
Writes WORK/engines/offr/<name>/<partition>/<file>.jsonl: {"id","v":{variable: value rounded to cents}}."""
import json, os, sys
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common
Y = 2026
MONTHS = ['%d-%02d' % (Y, m) for m in range(1, 13)]
FOY = ['impot_revenu_restant_a_payer', 'ip_net', 'decote', 'rni', 'rfr', 'nbptr', 'ir_plaf_qf', 'contribution_differentielle_hauts_revenus',
       'contribution_exceptionnelle_hauts_revenus']
IND = ['salaire_imposable', 'csg_deductible_salaire', 'csg_imposable_salaire', 'crds_salaire', 'cotisations_salariales', 'retraite_imposable']
TBS = None
WORK = None


def born(age):
    return '%d-07-01' % (Y - age - 1)


def build(hs):
    ind, foy, fam, men = {}, {}, {}, {}
    for j, h in enumerate(hs):
        p = 'h%d_' % j; ads = []
        for i, a in enumerate(h['adults']):
            n = p + 'a%d' % i; ads.append(n)
            ind[n] = {'date_naissance': {'ETERNITY': born(a['age'])}, 'salaire_de_base': {m: a['wages'] / 12.0 for m in MONTHS},
                      'retraite_imposable': {m: a['pension'] / 12.0 for m in MONTHS},
                      'statut_marital': {m: ('marie' if h['married'] else 'celibataire') for m in MONTHS}}
        kids = []
        for i, age in enumerate(h['children']):
            n = p + 'k%d' % i; kids.append(n); ind[n] = {'date_naissance': {'ETERNITY': born(age)}}
        f = {'declarants': ads, 'personnes_a_charge': kids}
        if not h['married'] and kids: f['caseT'] = {str(Y): True}
        foy[p + 'f'] = f; fam[p + 'fa'] = {'parents': ads, 'enfants': kids}
        m = {'personne_de_reference': ads[:1], 'enfants': kids}
        if len(ads) > 1: m['conjoint'] = ads[1:]
        men[p + 'm'] = m
    return {'individus': ind, 'foyers_fiscaux': foy, 'familles': fam, 'menages': men}


def run(hs):
    global TBS
    from openfisca_core.simulation_builder import SimulationBuilder
    if TBS is None:
        from openfisca_france import FranceTaxBenefitSystem
        TBS = FranceTaxBenefitSystem()
    sim = SimulationBuilder().build_from_entities(TBS, build(hs))
    fv = {v: sim.calculate(v, str(Y)) for v in FOY}; iv = {v: sim.calculate_add(v, str(Y)) for v in IND}
    out, k = [], 0
    for j, h in enumerate(hs):
        n = len(h['adults']) + len(h['children'])
        r = {v: round(float(fv[v][j]), 2) for v in FOY}
        for v in IND: r[v] = round(float(sum(iv[v][k:k + n])), 2)
        k += n; out.append({'id': h['id'], 'v': r})
    return out


def run_file(path):
    hs = [json.loads(l) for l in open(path)]
    out = []
    for i in range(0, len(hs), 250):
        ch = hs[i:i + 250]
        try: out += run(ch)
        except Exception:
            for h in ch:
                try: out += run([h])
                except Exception as e: out.append({'id': h['id'], 'error': str(e)[:200]})
    with open(common.out_path(WORK, os.path.join('engines', 'offr'), path), 'w') as f:
        for r in out: f.write(json.dumps(r) + '\n')
    return len(out), sum(1 for r in out if 'error' in r)


def main():
    global WORK
    a = common.parser(__doc__).parse_args(); WORK = os.path.abspath(a.work)
    files = common.shards(WORK, 'FR', a.shards)
    total = sum(sum(1 for _ in open(f)) for f in files); done = errs = 0
    with Pool(max(1, min(a.threads, len(files)))) as pool:
        for n, e in pool.imap_unordered(run_file, files):
            done += n; errs += e; common.progress('offr', done, total, errs)


if __name__ == '__main__':
    main()
