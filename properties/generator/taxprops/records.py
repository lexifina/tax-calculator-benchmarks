"""Rows of the property dataset: one per evaluated case, built the same way whether the case was just run (run.py) or
taken from the published results, so a rerun can be compared with the stored files column by column.

The model's answer is kept as figures, codes and names: typed columns, the tax by OECD heading, the numeric fields of
every tax line and of the income tax detail, each tax line's name and codes, the headings covered, not modelled and not
levied. Free-text fields of the answer (legal-basis notes, reasons, model notes, messages) are not kept."""
import json, os
import pyarrow as pa
import pyarrow.parquet as pq

LABEL_KEYS = ('tax', 'oecd', 'bearer', 'level', 'event')     # the name and codes of a tax line
ECHO = ('id', 'country', 'schema')
DROPPED = ('notes', 'unsupported')                            # free text only
SCHEMA = pa.schema([
    ('case_id', pa.string()), ('tier', pa.string()), ('year', pa.int16()), ('group', pa.string()), ('seq', pa.int32()),
    ('region_is_real', pa.bool_()), ('meta', pa.string()), ('input', pa.string()), ('status', pa.string()),
    ('violations', pa.string()), ('verdicts', pa.string()),
    ('currency', pa.string()), ('total', pa.float64()), ('benefits', pa.float64()), ('gross', pa.float64()), ('net', pa.float64()),
    ('borne_entity', pa.float64()), ('borne_employer', pa.float64()), ('borne_withheld', pa.float64()), ('borne_consumer', pa.float64()),
    ('tax_year', pa.int32()), ('event_date', pa.string()), ('by_oecd', pa.string()), ('covered', pa.string()),
    ('not_modelled', pa.string()), ('not_levied', pa.string()), ('rules_of', pa.string()),
    ('taxes_values', pa.string()), ('taxes_labels', pa.string()), ('pit_values', pa.string()), ('output_other', pa.string()),
])
DICT_COLS = ['tier', 'group', 'status', 'violations', 'currency', 'event_date', 'covered', 'not_modelled', 'not_levied',
             'rules_of', 'output_other', 'meta', 'taxes_labels']


def _num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float('inf') else None


def _int(x):
    try: return int(x)
    except (TypeError, ValueError): return None


def jdump(o):
    return json.dumps(o, separators=(',', ':'), ensure_ascii=False, sort_keys=False)


def numbers(o):
    """the same JSON value with every string removed (dicts drop string fields, lists keep their length)"""
    if isinstance(o, dict):
        return {k: numbers(x) for k, x in o.items() if not isinstance(x, str)}
    if isinstance(o, list):
        return [None if isinstance(x, str) else numbers(x) for x in o]
    return None if isinstance(o, str) else o


def tax_labels(taxes):
    return [{k: t[k] for k in LABEL_KEYS if isinstance(t, dict) and isinstance(t.get(k), str)} if isinstance(t, dict) else {}
            for t in (taxes if isinstance(taxes, list) else [])]


def levied_codes(nl):
    return [x.get('oecd') for x in (nl if isinstance(nl, list) else []) if isinstance(x, dict) and x.get('oecd') is not None]


def clean_verdicts(s):
    try: v = json.loads(s)
    except Exception: return s
    if isinstance(v, dict): v.pop('error', None)
    return jdump(v)


def strip_id(input_json):
    o = json.loads(input_json)
    o.pop('id', None)
    if isinstance(o.get('household'), dict): o['household'].pop('id', None)
    return jdump(o)


def make_row(case_id, tier, year, group, seq, meta_json, input_json, status, output_json, verdicts_json, region_real):
    """all arguments are the exact strings / values of one case"""
    row = {'case_id': case_id, 'tier': tier, 'year': int(year), 'group': group, 'seq': int(seq), 'region_is_real': bool(region_real),
           'meta': meta_json, 'input': strip_id(input_json), 'status': status, 'verdicts': clean_verdicts(verdicts_json)}
    try: row['violations'] = ','.join(json.loads(verdicts_json).get('fail') or [])
    except Exception: row['violations'] = ''
    for f in SCHEMA.names:
        row.setdefault(f, None)
    try:
        o = json.loads(output_json)
    except Exception:
        o = {}
    if not isinstance(o, dict): o = {}
    rest = {}
    for k, v in o.items():
        if k in ECHO or k in DROPPED: continue
        if k == 'currency' and isinstance(v, str): row['currency'] = v
        elif k in ('total', 'benefits', 'gross', 'net') and _num(v) is not None: row[k] = _num(v)
        elif k == 'taxYear' and _int(v) is not None: row['tax_year'] = _int(v)
        elif k == 'eventDate' and isinstance(v, str): row['event_date'] = v
        elif k == 'borne' and isinstance(v, dict) and set(v) <= {'entity', 'employer', 'withheld', 'consumer'} and all(_num(x) is not None for x in v.values()):
            for b in ('entity', 'employer', 'withheld', 'consumer'):
                row['borne_' + b] = _num(v.get(b)) if b in v else None
        elif k == 'byOecd': row['by_oecd'] = jdump(v)
        elif k == 'covered': row['covered'] = jdump(v)
        elif k == 'notModelled': row['not_modelled'] = jdump(v)
        elif k == 'notLevied': row['not_levied'] = jdump(levied_codes(v))
        elif k == 'rulesOf': row['rules_of'] = jdump(v)
        elif k == 'taxes':
            row['taxes_values'] = jdump(numbers(v)); row['taxes_labels'] = jdump(tax_labels(v))
        elif k == 'pit': row['pit_values'] = jdump(numbers(v))
        elif not isinstance(v, str):
            rest[k] = numbers(v)
    row['output_other'] = jdump(rest) if rest else None
    return row


def write_rows(rows, path, level=19):
    """one Parquet file; rows sorted so that similar cases sit together"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rows = sorted(rows, key=lambda r: (r['year'], r['tier'], r['input'], r['case_id']))
    cols = {f.name: [r[f.name] for r in rows] for f in SCHEMA}
    t = pa.Table.from_pydict(cols, schema=SCHEMA)
    tmp = path + '.tmp'
    pq.write_table(t, tmp, compression='zstd', compression_level=level, row_group_size=1 << 20, use_dictionary=DICT_COLS,
                   write_statistics=['year', 'tier', 'status', 'violations', 'currency', 'total', 'net'])
    os.replace(tmp, path)
    return t.num_rows


def part_path(root, country, region, tier, tid):
    reg = (region if region is not None else 'none').replace('/', '_').replace(' ', '_')
    return '%s/country=%s/region=%s/%s-%06d.parquet' % (root, country, reg, tier.split('-')[0], tid)
