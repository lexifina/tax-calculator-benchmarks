#!/usr/bin/env python3
"""Build the model executables from the public model source and write a model map for run.py / verify.py.

  python build_models.py --repo PATH --out models_local.tsv [--models DE,CH] [--jobs N] [--overrides DIR]

PATH is a checkout of lexifina/lean-tax-models at the commit named in MODEL_SOURCE.md. The files in
generator/model_overrides/ (same relative paths as in the repository) are copied on top of the checkout first. Each
model is built with `lake build <target>` in its project folder (models.tsv: project, target; the Lean toolchain named
in each project's lean-toolchain must be installed, for example with elan). The sha256 of every built executable is
compared with the frozen build in models.tsv and reported; run.py --check-sha stops on a mismatch.
"""
import argparse, hashlib, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def models():
    out = []
    for line in open(os.path.join(HERE, 'models.tsv')):
        p = line.rstrip('\n').split('\t')
        if p[0] == 'model' or len(p) < 5: continue
        out.append({'model': p[0], 'executable': p[1], 'sha256': p[2], 'project': p[3], 'target': p[4]})
    return out


def apply_overrides(repo, ovr):
    n = 0
    for root, _, files in os.walk(ovr):
        for f in files:
            if f == 'README.md' and root == ovr: continue
            src = os.path.join(root, f)
            dst = os.path.join(repo, os.path.relpath(src, ovr))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst); n += 1
    return n


def build(m, repo):
    proj = os.path.join(repo, m['project'])
    p = subprocess.run(['lake', 'build', m['target']], cwd=proj, capture_output=True, text=True)
    exe = os.path.join(proj, '.lake', 'build', 'bin', m['target'])
    if p.returncode or not os.path.exists(exe):
        return m['model'], None, 'build failed: %s' % (p.stderr or p.stdout)[-300:]
    h = sha256(exe)
    return m['model'], exe, 'sha256 matches the frozen build' if h == m['sha256'] else 'sha256 %s differs from the frozen %s' % (h, m['sha256'])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--repo', required=True); ap.add_argument('--out', required=True); ap.add_argument('--models')
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) // 4))
    ap.add_argument('--overrides', default=os.path.join(HERE, 'model_overrides'))
    a = ap.parse_args()
    ms = models()
    if a.models: ms = [m for m in ms if m['model'] in a.models.split(',')]
    if os.path.isdir(a.overrides): print('overrides applied: %d files' % apply_overrides(a.repo, a.overrides))
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(lambda m: build(m, a.repo), ms))
    with open(a.out, 'w') as f:
        for model, exe, note in res:
            print('%s\t%s' % (model, note))
            if exe: f.write('%s\t%s\n' % (model, exe))
    return 0 if all(exe for _, exe, _ in res) else 1


if __name__ == '__main__':
    sys.exit(main())
