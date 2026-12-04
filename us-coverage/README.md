# US tax coverage check

A provision-by-provision check of United States tax law against a household and company tax model, frozen on 4 December 2026. It covers federal, state, territory and local law, and it includes the worked test cases behind each provision that was added or confirmed.

## Files

| File | What it holds |
|---|---|
| `provisions.parquet` | 3,399 checked provisions, one row each |
| `cases.parquet` | 3,162 worked test cases, each with the figure worked from the statute and the frozen model's figure |
| `generator/run_cases.py` | Runs `cases.parquet` through any model executable that reads the same input and compares the figures |
| `SCHEMA.md` | Every column, with units and years |
| `METHOD.md` | How the law was read, how gaps were closed and how the cases were checked |
| `MANIFEST.sha256` | SHA-256 of every file |

## Coverage

The check covers 61 jurisdiction groups: federal law, the 50 states, the District of Columbia, Puerto Rico, Guam, the U.S. Virgin Islands, the Northern Mariana Islands and American Samoa. It also covers county taxes, city and municipal taxes, school district taxes, transit and payroll districts, and the rules between states (residence, sourcing, reciprocity and credits for tax paid to another state).

| Status at the freeze | Provisions |
|---|---:|
| added (the model now computes it) | 2,652 |
| already right (the model already computed it) | 439 |
| not levied (the jurisdiction levies no such tax) | 180 |
| open | 128 |

Of the 128 open provisions, 103 stay open because the official law text could not be reached. Another 9 wait for a 2026 figure that is not yet published, 3 fall outside the 2026 scope, 1 needs an input the model does not take, and 12 are open for other reasons.

## Test cases

On the frozen model, 3,026 of the 3,162 cases give the worked figure, within $1 or 0.5 %. Each case names the provisions it checks. `provisions.cases_on_frozen_model` sums up the result for each provision:

| Cases on the frozen model | Provisions |
|---|---:|
| all match | 1,917 |
| some differ | 29 |
| all differ | 59 |
| no case in this release | 1,394 |

The 1,394 provisions without a case are made up of three groups:
- the already-right, not-levied and open provisions (745 in all);
- 649 added provisions whose checks were recorded as text rather than as machine-readable cases.

A case can differ for two reasons. A later correction of the same tax may have made the case out of date, or a later change may have displaced the rule. The 88 provisions concerned are marked so that they can be re-checked.

## Model version

The figures in `cases.parquet` come from model build `0010ec63df871af2`, the first 16 hex digits of the SHA-256 of the model executable. The executable itself is not part of this folder.

## Use

```python
import pyarrow.parquet as pq
provisions = pq.read_table("provisions.parquet").to_pandas()
cases = pq.read_table("cases.parquet").to_pandas()
```

```sh
python generator/run_cases.py --cases cases.parquet --exe /path/to/model --out results.csv
```

The model executable reads one JSON input per line on standard input (`--global`) and writes one JSON result per line. `run_cases.py` sums the result lines that each case's `output_check` selects, then compares the sum with `expected`.

## Tax years

The check covers tax years 2025 and 2026, and 2026 is the year of record. Of the cases, 2,987 are for 2026 and 175 are for 2025.

## Licence

CC0 1.0 Universal (public domain dedication): https://creativecommons.org/publicdomain/zero/1.0/
