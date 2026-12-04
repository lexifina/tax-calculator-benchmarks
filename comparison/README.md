# Comparison: household taxes from the Lexifina tax models and four open-source calculators

This benchmark has 5,154,784 cases for tax year 2026. Each case is one household run through two calculators:

- the Lexifina tax model of its country;
- one of four open-source calculators: PolicyEngine-US, Tax-Calculator, PolicyEngine-UK or OpenFisca-France.

Each case gives both results, heading by heading, and their difference. The countries are the US (federal, plus state income tax in
50 states and DC), the UK and France.

The full case tables are not shipped. They are regenerated with `generator/` and checked against the published digests with
`generator/verify.py`. This folder ships:

| Path | What |
|---|---|
| `generator/` | the code that makes every household, runs every side, builds every table, and checks and summarises it |
| `digests/DIGESTS.tsv` | a canonical sha256 per partition (country × engine × state) of our figures and of the engine's figures |
| `disagreements/` | every heading comparison that disagrees (inputs, both values, difference, group); `groups.parquet`, one row per group |
| `summary/summary.parquet` | agreement counts per country, engine, state and heading |
| `sample/` | a few case tables, in the layout of the regenerated data (their `ours_output` keeps figures, codes and tax names, without free-text notes) |
| `MODEL_SOURCE.md` | the model version: executable sha256 and source commit |
| `DATASET.md`, `SCHEMA.md` | how the cases were made, versions and licences; every column |
| `MANIFEST.sha256` | sha256 of every file in this folder |

All tables are Parquet, compressed with zstd at level 19.

Licence: the data and the generator code are dedicated to the public domain under CC0 1.0 Universal
(https://creativecommons.org/publicdomain/zero/1.0/). The engines keep their own licences, listed in DATASET.md.

## Regenerate the full tables

Requirements:

- Python 3.12;
- Python 3.11 for OpenFisca-France;
- one virtual environment per engine, with the pinned versions in `generator/requirements-<engine>.txt` (`peus`, `tc`, `peuk`, `offr`);
- the core packages in `generator/requirements.txt` (pyarrow);
- the Lexifina model executables of the version in MODEL_SOURCE.md.

The Lexifina model of each country is an executable called as `<executable> --global`, with one JSON line per household in and out. The
interface is documented at the top of `generator/run_models.py`.

Settings are environment variables or arguments; nothing is fixed in the code:

| Variable | Meaning |
|---|---|
| `BENCH_WORK` | working folder |
| `BENCH_OUT` | output folder for the tables |
| `BENCH_THREADS` | worker processes |
| `BENCH_MODEL_US`, `BENCH_MODEL_UK`, `BENCH_MODEL_FR` | model executables |
| `PY`, `PY_PEUS`, `PY_TC`, `PY_PEUK`, `PY_OFFR` | the Python of each environment |

```sh
BENCH_WORK=work BENCH_OUT=data BENCH_MODEL_US=... BENCH_MODEL_UK=... BENCH_MODEL_FR=... \
PY=.venv/bin/python PY_PEUS=.venv-peus/bin/python PY_TC=.venv-tc/bin/python PY_PEUK=.venv-peuk/bin/python PY_OFFR=.venv-offr/bin/python \
  generator/run_all.sh
```

This writes `data/country=CC/engine=E/<partition>/<name>-NNNNN.parquet`: 2,645 files, 1.36 GB.

You can also regenerate only some partitions. The households of every set take seconds to generate. Pass only some household files to
`run_models.py`, the engine runners and `compare.py`.

## Verify

```sh
python generator/verify.py data
```

This computes the canonical digests of every partition present in `data/` and compares them with `digests/DIGESTS.tsv`. A partition
matches when its case count, the digest of our outputs and the digest of the engine's outputs are all equal.

The digests check figures only:

- every heading and every intermediate step of our model;
- every heading, step and variable of the engine.

Free-text notes and the verbatim output are not covered. The note text of a model built from the published source may differ in wording
between builds without any figure changing.

The digests hash a canonical text form of the figures, not the Parquet bytes, so they do not depend on the pyarrow version. The exact
serialisation is at the top of `generator/verify.py`.

`generator/extracts.py data out` rebuilds `disagreements/` and `summary/` from regenerated tables. `generator/summarize.py data` prints
the agreement figures.

**Reproduction check (4 Dec 2026).** The generator was run from this folder in a fresh working folder:

- Every household of every set (3,512,672 households) was regenerated, byte for byte identical to the households of the published tables.
- Three whole partitions were rerun through the models, the engines and `compare.py`: US Alaska with PolicyEngine-US, US Alaska with
  Tax-Calculator, and UK Scotland with PolicyEngine-UK. `verify.py` found all three (30,740, 30,740 and 180,043 cases) identical to
  the published digests, for our figures and for the engines' figures.
- A slice of 17 table files (34,000 rows: every country and engine, every household set) was rebuilt and compared with
  `reproduce_check.py`: identical to the published tables (same columns, rows and values).

## Check a calculator against it

1. Take the households: `in_json` in `sample/` or in the regenerated tables, or the inputs in `disagreements/`. This is the household
   as every side received it; the fields are in DATASET.md ("Households", "Inputs").
2. Map it into your calculator and compute a heading. The meaning of each heading is in SCHEMA.md.
3. Compare your figure with `ours_H` (the Lexifina model) and `eng_H` (the open-source engine). The benchmark's rule is that two figures
   agree when they differ by at most max(1, 0.5 % of the larger), in the country's currency.
4. `disagreements/` lists the cases where the Lexifina model and an engine disagree, grouped by heading, by the first intermediate step
   that differs and by sign. These are the cases where a third calculator is most informative.

```python
import json, pyarrow.parquet as pq
rows = pq.read_table("sample/country=US/engine=tc/state=NY/us_cps-00000.parquet").to_pylist()
for row in rows[:5]:
    household = json.loads(row["in_json"])
    mine = my_federal_income_tax(household)          # your calculator
    tol = max(1, 0.005 * max(abs(mine), abs(row["ours_fed_income_tax"])))
    print(row["case_id"], mine, row["ours_fed_income_tax"], row["eng_fed_income_tax"], abs(mine - row["ours_fed_income_tax"]) <= tol)
```

## Read the extracts

```python
import pyarrow.parquet as pq
s = pq.read_table("summary/summary.parquet").to_pandas()
print(s.groupby(["country", "engine", "heading"])[["cases", "agree"]].sum())
g = pq.read_table("disagreements/groups.parquet").to_pandas()
print(g.sort_values("money_at_stake", ascending=False).head(10)[["country", "engine", "heading", "cause", "cases", "money_at_stake"]])
```
