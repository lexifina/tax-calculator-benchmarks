# SCHEMA

Every table is Parquet, zstd level 19, with dictionary encoding. This file describes:

- the case tables, which the generator writes and `sample/` holds a few of;
- the shipped extracts: `summary/`, `disagreements/` and `digests/`.

## Case tables

One row per case: one household run through the Lexifina tax model of its country ("ours") and through one open-source calculator
("engine").

Files: `data/country=CC/engine=E/<partition>/<name>-NNNNN.parquet`, written by `generator/compare.py`, at most 2,000 rows each. Within a
file, rows are sorted:

1. by the inputs: in_married, in_n_adults, in_n_children, in_children_ages;
2. by the first and then the second adult's age, wages, self-employment and pension;
3. by case_id.

- `CC`: `US`, `UK` or `FR`.
- `E`: `peus` (PolicyEngine-US), `tc` (Tax-Calculator), `peuk` (PolicyEngine-UK) or `offr` (OpenFisca-France).
- `<partition>`: `state=XX` (US, the two-letter state code, DC included), `region=england` or `region=scotland` (UK), `all` (France).
- `<name>`: the household set (DATASET.md).

Money is annual and in the country's currency: USD for the US, GBP for the UK, EUR for France. The tax year is in `tax_year`:

- US: calendar year 2026.
- UK: 2026-27 (6 April 2026 to 5 April 2027).
- France: income of 2026.

Taxes are positive amounts due. A negative US federal income tax is a net refund from refundable credits; a negative US state income tax is
a net refund from refundable state credits.

### Identity and inputs

| Column | Type | Meaning |
|---|---|---|
| case_id | string | `<set>-<seed>-<index>`, unique in the dataset; the same household has the same case_id in every engine's table |
| set | string | household generator: us_rand, us_cps, us_grid, uk_rand, uk_grid, fr_rand, fr_grid (DATASET.md) |
| seed | int64 | generator seed (US CPS: the state offset; grids: 0) |
| country | string | US, UK, FR |
| engine | string | peus, tc, peuk, offr |
| part | string | the partition, as in the path |
| tax_year | int64 | 2026 (UK: tax year 2026-27) |
| in_state | string | US: where the household lives (two-letter code, DC included) |
| in_region | string | UK: `england` (rest-of-UK rules) or `scotland` (Scottish taxpayer) |
| in_married | bool | a married couple (US: joint return; UK: married couple; France: one joint tax household) |
| in_n_adults | int64 | 1 or 2 |
| in_n_children | int64 | dependent children |
| in_children_ages | string | ages of the children, comma separated |
| in_adult1_age, in_adult2_age | int64 | ages; null when there is no second adult |
| in_adult1_wages, in_adult2_wages | int64, money | gross employment income (France: gross salary, salaire brut) |
| in_adult1_self_employment, in_adult2_self_employment | int64, money | net self-employment profit (US, UK; 0 in France) |
| in_adult1_pension, in_adult2_pension | int64, money | taxable private pension (France: retraite imposable) |
| in_interest | int64, money | US: taxable interest. UK: savings interest of the household, split equally between spouses |
| in_dividends | int64, money | US: qualified dividends. UK: dividends of the household, split equally between spouses |
| in_capitalGains | int64, money | US: net long-term capital gain |
| in_shortTermGains | int64, money | US: net short-term capital gain |
| in_rentalIncome | int64, money | US: net rental income |
| in_unemployment | int64, money | US: unemployment compensation |
| in_charitable | int64, money | US: cash gifts to charity |
| in_mortgageInterest | int64, money | US: home mortgage interest |
| in_medicalExpenses | int64, money | US: medical expenses |
| in_childCareExpenses | int64, money | US: child and dependent care expenses |
| in_json | string | the whole input household as JSON, the record every side was given (DATASET.md, "Inputs") |

### Results

| Column | Type | Meaning |
|---|---|---|
| ours_output | string | the Lexifina model's output line for the household, verbatim (JSON; every output field, including the fields no typed column holds: every tax line with its statute, notes, coverage). Every ours_* figure is taken from it. A US household's line is stored once, in its PolicyEngine-US row (`engine=peus`); in the Tax-Calculator row it is null: join on case_id. In `sample/`, ours_output keeps only numbers, booleans, codes (country, currency, OECD codes, levels, filing status), tax names and rule labels: the free-text fields (notes, statute references, explanations, sources, unsupported-input notes) are removed. The digests cover figures only |
| eng_json | string | every figure taken from the engine (JSON; variable name to value, rounded to the cent or penny) |
| ours_error, eng_error | string | error text, or null |
| has_engine_result | bool | true when the engine returned a result for the household |
| ours_H, eng_H | double or int64, money | heading H (table below) from our model and from the engine |
| diff_H | double, money | ours_H - eng_H |
| agree_H | bool | true when abs(diff_H) <= max(1, 0.5 % of the larger of the two); null when one side does not compute H for the case |
| ours_step_S, eng_step_S | double or int64 | intermediate step S (table below), to locate where the two sides part |

#### Headings

| Country | Heading H | Meaning |
|---|---|---|
| US | fed_income_tax | federal income tax after all credits, including the net investment income tax (PolicyEngine-US `income_tax`, Tax-Calculator `iitax`) |
| US | payroll_employee | employee social security and Medicare tax, Additional Medicare tax, self-employment tax |
| US | payroll_employer | employer social security and Medicare tax (federal unemployment tax left out) |
| US | state_income_tax | state income tax of the household's state (PolicyEngine-US only); null where our model does not compute it |
| UK | income_tax | income tax liability (ITA 2007 s. 23), without the child benefit charge and the winter fuel payment charge |
| UK | hicbc | High Income Child Benefit Charge |
| UK | wfp_charge | winter fuel payment charge (our model does not compute it: 0) |
| UK | ni_employee | Class 1 primary, Class 2 and Class 4 National Insurance contributions |
| UK | ni_employer | Class 1 secondary National Insurance contributions |
| FR | impot_revenu | impôt sur le revenu after the décote and the EUR 61 collection threshold |
| FR | cehr_cdhr | contribution exceptionnelle and contribution différentielle sur les hauts revenus |
| FR | contrib_employee | employee social contributions, CSG and CRDS on wages |

#### Intermediate steps

| Country | Steps S |
|---|---|
| US | agi, se_tax, standard_deduction, itemized, taxable_income, tax_before_credits, eitc, ctc_odc (child tax credit and credit for other dependants, refundable and not), cdcc (child and dependent care credit) |
| UK | child_benefit, class1, class4 |
| FR | employee_contributions, csg_crds_wages, taxable_salaries, parts (quotient familial), rni (revenu net imposable), decote |

## summary/summary.parquet

One row per country, engine, partition and heading.

| Column | Type | Meaning |
|---|---|---|
| country, engine, partition, heading | string | as in the case tables (partition: state=XX, region=..., all) |
| cases | int64 | cases where both sides compute the heading |
| agree, disagree | int64 | cases that agree or disagree by the rule above |
| money_at_stake | double, money | sum of abs(diff) over the disagreeing cases, in the country's currency |

## disagreements/

`<CC>-<engine>.parquet` holds every heading comparison that disagrees, for one country and engine, one row per disagreeing case and
heading. A file that would exceed 45 MB is split by heading: `<CC>-<engine>-<heading>[-N].parquet`.

| Column | Type | Meaning |
|---|---|---|
| group_id | string | the disagreement group (groups.parquet) |
| case_id, set, seed, country, engine, partition | | as in the case tables |
| heading | string | the heading that disagrees |
| ours, engine_value, diff | double, money | ours_H, eng_H and ours_H - eng_H |
| cause | string | see below |
| sign | string | `ours higher` or `ours lower` |
| cause_ours, cause_engine | double | the two sides' values of the cause step |
| in_* | | the inputs, as in the case tables (columns that do not apply to the country are left out) |
| in_json | string | the whole input household |

`cause` is the first intermediate step, in pipeline order, where the two sides differ by more than 1, or `no intermediate step differs`
when none does.

- US federal income tax: an EITC or tax-before-credits cause within 25 (the size of a $50 table band; taxable income under 100,000) is
  marked as such.
- US state income tax: the cause starts with the state code.

`groups.parquet` has one row per group of disagreements. A group shares country, engine, heading, cause and sign.

| Column | Type | Meaning |
|---|---|---|
| group_id, country, engine, heading, cause, sign | string | the group |
| cases | int64 | disagreeing cases in the group |
| money_at_stake | double, money | sum of abs(diff) over the group |
| max_abs_diff | double, money | largest abs(diff) |
| partitions | string | the partitions with most cases, with their counts |
| simplest_case_id | string | the simplest household of the group (below) |
| simplest_ours, simplest_engine_value, simplest_diff | double, money | its figures |
| simplest_in_json | string | its input household |
| simplest_model_input | string | its input line for the Lexifina model (generator/run_models.py) |

The simplest household has the fewest adults, then the fewest children, then the fewest kinds of income, then the lowest income.

## digests/DIGESTS.tsv

One line per partition, with the columns country, engine, partition, cases, ours_sha256 and engine_sha256. They hash the figures only
(headings, steps, engine variables), never text. The canonical serialisation is defined at the top of `generator/verify.py`.
