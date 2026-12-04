"""Canonical digests of the property dataset: figures and verdicts only.

A task's digest is the sha256 of its rows written as text: rows sorted by case_id, one line per row, the fields below
in this order separated by a tab, the line ended by a newline (UTF-8). Numbers are written with six decimals
('%.6f'), integers in decimal, booleans as 1 / 0, a missing value as an empty field. The JSON columns by_oecd,
taxes_values and pit_values hold only numbers and flags; verdicts is written without its free-text 'error' field, as
JSON with sorted keys. Free-text notes and texts of the answer are not part of the digest: their wording may differ
between builds of the same model while every figure stays the same.
A partition's digest (one country and region) is the sha256 of its task digests, each followed by a newline, in
ascending task id. Anyone who reruns the tasks of a partition with the same models gets the same digest.
"""
import hashlib, json

FIELDS = ('case_id', 'year', 'status', 'currency', 'total', 'benefits', 'gross', 'net', 'borne_entity', 'borne_employer',
          'borne_withheld', 'borne_consumer', 'tax_year', 'by_oecd', 'taxes_values', 'pit_values', 'violations', 'verdicts')


def fmt(v):
    if v is None: return ''
    if isinstance(v, bool): return '1' if v else '0'
    if isinstance(v, int): return str(v)
    if isinstance(v, float): return '%.6f' % v
    return str(v).replace('\t', '\\t').replace('\n', '\\n')


def verdicts_canon(s):
    try:
        v = json.loads(s) if s else {}
    except Exception:
        return ''
    v.pop('error', None)
    return json.dumps(v, sort_keys=True, separators=(',', ':'))


def line(r):
    return '\t'.join(verdicts_canon(r[f]) if f == 'verdicts' else fmt(r[f]) for f in FIELDS)


def task_digest(rows):
    h = hashlib.sha256()
    for r in sorted(rows, key=lambda r: r['case_id']):
        h.update((line(r) + '\n').encode('utf-8'))
    return h.hexdigest()


def partition_digest(task_digests):
    """task_digests: {task id: digest}"""
    h = hashlib.sha256()
    for tid in sorted(task_digests):
        h.update((task_digests[tid] + '\n').encode('ascii'))
    return h.hexdigest()
