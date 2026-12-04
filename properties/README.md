# Tax-calculator property dataset

Property checks of the rules-as-code tax models of 191 jurisdictions, tax years 2025 and 2026: 121,545,749 evaluated cases (households and company lines built from each jurisdiction's own thresholds, regions, household shapes and input probes), each checked for take-home pay that falls when income rises, couples taxed differently when the spouses are listed the other way round, net income above gross income plus benefits, large changes from 2025 to 2026 and failures to answer.

Licence: CC0 1.0 (public domain dedication) for the data and the generator code.

## What is here

- `violations/`: every case that breaks a property, with its input, the model's answer and the case it was compared with (560,073 rows; for year changes, the 1,000 cases with the most money at stake in each group), and `groups.parquet`: one row per group of violations (country, region, property, cause) with its full case count, the money at stake and a minimal household (962 groups).
- `summary/counts.parquet`: cases evaluated and violating, per country, region and property.
- `digests/`: a canonical digest of every task and every partition (country and region) of the full results: it covers every figure of the answers and every property verdict.
- `sample/`: 15 files of full results (18.4 MB), laid out like a full run.
- `generator/`: rebuilds every case, runs it through a model, checks the properties and writes the full results; `verify.py` proves a rerun gives exactly these results.
- `DATASET.md` (how the cases were built, the properties, counts), `SCHEMA.md` (every column), `MODEL_SOURCE.md`.

The full results (121,545,749 rows) are not stored here: the generator regenerates them exactly, and `verify.py` checks the regenerated rows against the digests.

## Regenerate and verify

```sh
python3 -m venv venv && venv/bin/pip install -r generator/requirements.txt
venv/bin/python generator/verify.py --list                     # published partitions, rows, digests
venv/bin/python generator/verify.py --model-map models_local.tsv --partition DE/none
venv/bin/python generator/run.py --model-map models_local.tsv --out data --models DE   # full rows as Parquet
```

Build the models with `generator/build_models.py --repo <checkout> --out models_local.tsv` (the public model source and commit are in `MODEL_SOURCE.md`; needs the Lean toolchain), or use prebuilt executables. `models_local.tsv` maps each model code to its executable (`DE<TAB>/path/to/deglobal`), or give `--model DE=/path`. `--check-sha` stops when the sha256 of an executable differs from the frozen build in `generator/models.tsv` (191 builds, frozen 2026-12-04T20:42:06Z; see `MODEL_SOURCE.md`). Paths, threads (`--jobs`), the working folder (`PROPS_WORKDIR`), the memory limit per model process (`PROPS_MEM_LIMIT_GB`) and the grid folder (`PROPS_GRID_DIR`) come from arguments or the environment. Nothing is random: `generator/grid.json` (thresholds, regions, reference wages, input probes), `registry.json` (the record keys each model reads) and `fx.json` fix every case bit for bit. `run.py` writes rows only for the tasks you select; the published results are the tasks in `digests/tasks.parquet`.

The digests check figures and verdicts: totals, benefits, gross and net income, tax by bearer, tax by OECD heading, the amounts of every tax line and of the income tax detail, and the property verdicts.

Reproduction check: a fresh rerun of the frozen builds on three partitions, from the case grid to the digests, reproduced all three partition digests exactly: KW/none (14 tasks, 200,248 rows), NE/none (16 tasks, 293,992 rows) and US/WV (6 tasks, 132,952 rows).

## Check another calculator against the same properties

Any program can stand in for a model. It is started as `<program> --global`, reads one JSON case per line on stdin (the case with an `"id"`), and writes one JSON line per case with the same `"id"` and at least `total`, `benefits`, `gross`, `net`, `byOecd` (tax by OECD heading) and `currency`, or `{"error": "...", "id": ...}`. Run `run.py` with `--model <CC>=<program>`: it writes the same rows with the verdict of every property for that calculator, to compare with the published violations, summary and digests by `case_id`.
