"""common.py -- shared helpers: settings from arguments or environment, shard discovery, progress lines."""
import argparse, glob, os, sys


def parser(doc, threads=True):
    ap = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', default=os.environ.get('BENCH_WORK', 'work'), help='working folder (env BENCH_WORK; default ./work)')
    if threads:
        ap.add_argument('--threads', type=int, default=int(os.environ.get('BENCH_THREADS', os.cpu_count() or 1)),
                        help='worker processes (env BENCH_THREADS; default: all CPUs)')
    ap.add_argument('shards', nargs='*', help='household files (default: every file under WORK/households for the country)')
    return ap


def shards(work, country, given):
    if given: return sorted(os.path.abspath(s) for s in given)
    pre = {'US': 'us_', 'UK': 'uk_', 'FR': 'fr_'}[country]
    return sorted(p for p in glob.glob(os.path.join(work, 'households', pre + '*', '*', '*.jsonl')))


def rel(work, path):
    """(name, partition, file) of a household file WORK/households/<name>/<partition>/<file>.jsonl"""
    r = os.path.relpath(path, os.path.join(work, 'households'))
    name, part, f = r.split(os.sep)
    return name, part, f


def out_path(work, kind, path, ext='.jsonl'):
    name, part, f = rel(work, path)
    d = os.path.join(work, kind, name, part)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, f[:-len('.jsonl')] + ext)


def progress(label, done, total, errors=0):
    sys.stderr.write('%s %d/%d (errors %d)\n' % (label, done, total, errors))
