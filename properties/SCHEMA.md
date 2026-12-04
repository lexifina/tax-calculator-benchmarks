# Schema

Amounts are in the row's `currency` for the tax year in `year` (Bulgaria: BGN in 2025, EUR in 2026), annual unless noted. `country` is a jurisdiction code (ISO 3166-1 alpha-2; CN-HK Hong Kong, CN-MO Macao, UK United Kingdom, XK Kosovo); `region` is `none` when the model takes no region. All files are zstd-compressed Parquet.

## Full rows (`sample/`, and what `run.py` writes)

`data/country=<CC>/region=<REGION>/<TIER>-<TASK>.parquet`; country and region come from the folder names.

| column | type | unit | meaning |
|---|---|---|---|
| case_id | string | - | unique case id: task, group and position |
| tier | string | - | how the case was built (DATASET.md) |
| year | int16 | tax year | 2025 or 2026 |
| group | string | - | case group: `thr:<configuration>:<amount>`, `thrx:...`, `scan:<template>`, `shape:<age>/<children>/<marital>/<mix>/<level>`, `probe:<input>`, `fuzz`, `base` |
| seq | int32 | - | position in the group (scans ascend in the scanned income) |
| region_is_real | bool | - | false for the few region values that are not regions (DATASET.md) |
| meta | string (JSON) | currency | `x` scanned amount, `shape`, `what` probe input, `amt` probe amount, `fam` fuzz family, `swapped`, `base`, `valid` |
| input | string (JSON) | currency / year; ages in years | the case as given to the model, without its `id` (= case_id): `household` {`adults` [{`age`, `wages`, `selfEmployment`, `pension`}], `married`, `children` [{`age`}], region field, other amounts}, list records (`incomes`, `disposals`, `purchases`, `assets`, `transfers`) or `company` {`profit`, `turnover`} |
| status | string | - | ok (the model answered; an answer that is an error carries the `error-line` violation), crash, timeout, non-json, no-output |
| violations | string | - | comma-separated properties the case fails |
| verdicts | string (JSON) | currency | `fail` list, `net_excess` (net - gross - benefits - refundable credits), `drop_from_prev`, `swap_diff`, `year_delta` (on the 2026 row) |
| currency | string | ISO 4217 | currency of the amounts |
| total | float64 | currency / year | every tax and contribution on the case, all bearers |
| benefits | float64 | currency / year | cash benefits paid to the household |
| gross | float64 | currency / year | gross income |
| net | float64 | currency / year | take-home income: gross minus the taxes the household bears plus benefits |
| borne_entity / _employer / _withheld / _consumer | float64 | currency / year | tax by bearer |
| tax_year | int32 | year | tax year the model applied |
| event_date | string | date | date the model evaluated the law on |
| by_oecd | string (JSON) | currency / year | tax by OECD revenue heading (1100 personal income tax, 1200 corporate, 2100 / 2200 / 2300 employee / employer / self-employed contributions, 4100-4400 property, 5111-5200 goods and services, 6000 other); a refundable credit can be negative |
| taxes_values | string (JSON) | currency / year | list of taxes: the numeric and flag fields of each (`due`, `base`, `gross`, `credit`, `relieved` ...) |
| taxes_labels | string (JSON) | - | the same list: the name and codes of each tax line (`tax`, `oecd`, `bearer`, `level`, `event`) |
| pit_values | string (JSON) | currency / year | personal income tax detail: numeric and flag fields |
| covered / not_modelled | string (JSON) | - | OECD headings the model computes / does not compute |
| not_levied | string (JSON) | - | OECD headings not levied in the jurisdiction |
| rules_of | string (JSON) | - | the law dates applied |
| output_other | string (JSON) | - | any other numeric or flag field of the answer (null when none) |

The model's answer is stored as figures, codes, tax names and headings: the typed columns and the JSON columns above. Its free-text fields (legal-basis notes, reasons, model notes, messages) are not stored.

## `violations/<CC>.parquet` (or `<CC>-01.parquet`, `<CC>-02.parquet` ... when a country needs more than one file)

One row per violating case and property: `case_id`, `country`, `region`, `region_is_real`, `tier`, `year`, `case_group`, `seq`, `property`, `cause`, `group_id` (`<country>/<region>/<property>/<cause>`), `money_usd` (the fall in net income, the swap difference, the 2025-2026 change or the excess, in US dollars), `input`, `meta`, every answer column of the full rows (`status` to `output_other`), `verdicts`, and the case it was compared with: `partner_case_id`, `partner_input`, `partner_total`, `partner_benefits`, `partner_net`, `partner_by_oecd` (the previous step of a scan, the couple in the other order, or the same case in 2025).

## `violations/groups.parquet`

One row per group: `group_id`, `country`, `region`, `region_is_real`, `property`, `cause`, `cases` (all cases of the group), `cases_in_violations` (rows in violations/), `money_usd_max`, and a minimal household: `minimal_case_id`, `minimal_year`, `minimal_input`, `minimal_money_usd` (the simplest case with at least half the group's largest money at stake: fewest children, then adults, then the shortest input).

## `summary/counts.parquet`

`country`, `region`, `region_is_real`, `property`, `cases` (rows of the partition), `evaluated` (cases the property was checked on: every row for answer failures; rows with `net_excess` for net>gross+benefits; scan steps for take-home-drop; couples for spouse-swap; T3 and T5 2026 rows with a 2025 twin for year-change; answered probe and fuzz rows for negative-tax and absurd-magnitude), `violating`.

## `digests/`

`tasks.parquet`: `task`, `country`, `region`, `tier`, `rows`, `sha256`; `partitions.parquet`: `country`, `region`, `region_is_real`, `tasks`, `rows`, `sha256`. A task digest is the sha256 of its rows sorted by `case_id`, one line per row with the fields case_id, year, status, currency, total, benefits, gross, net, borne_entity, borne_employer, borne_withheld, borne_consumer, tax_year, by_oecd, taxes_values, pit_values, violations, verdicts (JSON with sorted keys), tab-separated (numbers with six decimals, integers in decimal, booleans 1 / 0, a missing value empty), each line ended by a newline: figures and verdicts only, no free text. A partition digest is the sha256 of its task digests in ascending task id, each followed by a newline. `generator/taxprops/digest.py` is the reference.
