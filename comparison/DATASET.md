# Comparison dataset: household taxes computed by the Lexifina tax models and by four open-source tax calculators (tax year 2026)

Each case is one household:

- its inputs;
- the result of the Lexifina tax model of its country;
- the result of one open-source tax calculator ("engine") for the same household;
- the difference for every heading compared.

The dataset has 5,154,784 cases (rows) from 3,512,672 households; a US household appears once per US engine.

The full case tables are regenerated with `generator/`, not shipped. They are 1.36 GB of zstd Parquet in 2,645 files and keep the model's
full output line verbatim, once per household. `generator/verify.py` checks a regeneration against the published digests
(`digests/DIGESTS.tsv`, one per country, engine and state). This folder ships:

- the generator and the digests;
- every disagreement and the disagreement groups (`disagreements/`);
- the agreement counts (`summary/`);
- a sample of the case tables (`sample/`).

Licence: the dataset and the generator code are dedicated to the public domain under CC0 1.0 Universal
(https://creativecommons.org/publicdomain/zero/1.0/). Each engine keeps its own licence (below); the dataset holds the engines'
results, not their code.

## Model version

The Lexifina tax models are the version frozen on 2026-12-04 at 20:42:06 UTC. MODEL_SOURCE.md gives the source commit
(github.com/lexifina/lean-tax-models) and the sha256 of each executable.

## Engines

| Engine | Version | Licence | Source | Compared |
|---|---|---|---|---|
| PolicyEngine-US | 2.166.0 | GNU Affero General Public License v3 | https://github.com/PolicyEngine/policyengine-us | US federal income tax, payroll taxes and state income tax (50 states and DC), 2026 |
| Tax-Calculator | 6.8.5 | CC0 1.0 Universal public domain dedication (public domain in the United States) | https://github.com/PSLmodels/Tax-Calculator | US federal income tax and payroll taxes, 2026, current law |
| PolicyEngine-UK | 2.181.0 | AGPL-3.0 | https://github.com/PolicyEngine/policyengine-uk | UK income tax (rest of the UK and Scotland), child benefit charge, winter fuel payment charge, National Insurance, 2026-27 |
| OpenFisca-France | 177.1.6 | GNU Affero General Public License v3 | https://github.com/openfisca/openfisca-france | French income tax on 2026 income, CEHR and CDHR, employee contributions, CSG and CRDS on wages |

Engine licences are as stated in each package's metadata.

OpenFisca-France applies the income-tax scale of income 2025 to income 2026, as the law stood when the models were frozen. Its last
dated scale parameters are of 2025-01-01.

## CPS records

The US set `us_cps` uses `cps.csv.gz`, the file of tax-unit records bundled with Tax-Calculator 6.8.5:

- sha256 `492ead49db94fc4bb4109c33a6c9679aa32c41042e715333cc84df1fe49e578d`;
- 2014 records, built from the U.S. Census Bureau's Current Population Survey;
- distributed with Tax-Calculator under its CC0 1.0 Universal dedication.

Amounts are used as they are in the file, not aged to 2026.

## Households

Every household regenerates bit for bit from `generator/households.py` with the set, size and seed below. Python's own random-number
generator is used, seeded as shown.

| Set | Households | Seed | What |
|---|---|---|---|
| us_rand | 1,020,000 (20,000 per state and DC) | 501, combined with the state code | random households: single or married, ages 19-85, 0-3 children aged 0-17; wages, self-employment, pensions, interest, qualified dividends, long- and short-term gains, rent, unemployment pay, charity, mortgage interest, medical and child-care expenses (log-normal amounts in income bands) |
| us_cps | 273,856 | 0 (state offset) | the CPS records: single, joint and head-of-household units; states assigned in turn |
| us_cps17 | 273,856 | 17 (state offset) | the same CPS households, each in the state 17 places further on |
| us_grid | 74,400 | none | single and married (one earner, 60/40, 50/50, 80/20) households with 0-3 children at fixed ages; income in 2 % steps from 1,000 to 3 million; wages, self-employment, pension mixes; Texas |
| uk_rand | 600,000 | 503 | random households: single or married, 0-3 children; wages, self-employment, pensions, savings interest, dividends; 30 % Scottish |
| uk_grid | 50,715 | none | as us_grid; England |
| fr_rand | 600,000 | 505 | random households: single, married or single parent, 0-4 children aged 0-17; wages and pensions; ages 19-90 |
| fr_rand506 | 600,000 | 506 | as fr_rand |
| fr_grid | 19,845 | none | as us_grid, with wages and pensions |

From the CPS records:

- Separate returns and surviving spouses are left out, and so are heads of household with no child under 18.
- Children are placed at ages 3, 9, 15 and 17 from the record's age-band counts.
- Capital and rental losses are floored at 0.
- Non-qualified dividends are added to interest.
- Social Security benefits, state and local taxes paid and IRA items are left out (the Lexifina US model does not read them).

## Inputs

Every side is given the same household (`in_json`).

- **Lexifina models.** The household is passed as one JSON line. The interface is documented in `generator/run_models.py`.
- **Engines.** The mapping is documented at the top of each runner in `generator/engines/`.
- **Choices made in the mapping:**
  - **US filing status:** married households file jointly, single parents as head of household, everyone else as single.
  - **US federal and state returns:** the federal state-and-local-tax input is set to 0, so the federal return does not depend on the state.
  - **Alaska:** the adults' Permanent Fund Dividend, which PolicyEngine-US adds to every resident, is set to 0.
  - **UK household income:** household interest and dividends are split equally between spouses.
  - **UK marriage allowance:** couples claim it where it lowers tax.
  - **UK child benefit:** it is claimed.
  - **France:** wages are gross salaries of a private-sector, non-executive, full-time employee.

## Comparison

A heading agrees when |ours - engine| <= max(1, 0.5 % of the larger figure), in the currency of the country. SCHEMA.md lists:

- the headings and intermediate steps;
- every column, with its unit, currency and tax year.

## Counts and sizes

The regenerated case tables:

| Country | Engine | Rows | Parquet bytes |
|---|---|---|---|
| US | peus (PolicyEngine-US) | 1,642,112 | 525,488,027 |
| US | tc (Tax-Calculator) | 1,642,112 | 217,703,622 |
| UK | peuk (PolicyEngine-UK) | 650,715 | 148,604,081 |
| France | offr (OpenFisca-France) | 1,219,845 | 468,981,183 |
| Total | | 5,154,784 | 1,360,776,913 |

## Files

| Path | What |
|---|---|
| `generator/` | makes every household, runs every side, builds the case tables (`compare.py`), checks them (`verify.py`) and builds the extracts (`extracts.py`) |
| `digests/DIGESTS.tsv` | canonical digests of our figures and the engine's figures (no text), per country, engine and state |
| `disagreements/` | every heading comparison that disagrees, and `groups.parquet` |
| `summary/summary.parquet` | agreement counts per country, engine, state and heading |
| `sample/` | a few case tables, in the layout the generator writes; in their `ours_output`, only numbers, booleans, codes, tax names and rule labels are kept (free-text notes removed) |
| `MODEL_SOURCE.md` | model source commit and executable sha256 |
| `MANIFEST.sha256` | sha256 of every file in this folder |

## Known limitations

- **US:**
  - The Lexifina US model does not read Social Security benefits, state and local taxes paid, IRA items or blindness. These are not in the inputs.
  - It does not compute Rhode Island or Vermont income tax; there the state heading is null.
  - Some of its state rules compute only households whose inputs are all within their scope; elsewhere the state heading is null.
- **US state income tax:** PolicyEngine-US `state_income_tax` is net of refundable state credits. Where the Lexifina model keeps such a credit outside its state income tax, the two differ at low incomes.
- **UK:** no Class 2 voluntary contributions. The Lexifina UK model does not compute the winter fuel payment charge (its wfp_charge is 0).
- **France:** no self-employment or capital income.
