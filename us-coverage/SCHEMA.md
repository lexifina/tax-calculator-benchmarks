# Schema

Both tables are Apache Parquet files with zstd compression. Text is UTF-8. Money is in US dollars, rates are in per cent, and years are calendar tax years.

## provisions.parquet

One row per checked provision (3,399 rows).

| Column | Type | Meaning |
|---|---|---|
| `provision_id` | string | Stable id, `USC-<jurisdiction>-<8 hex digits>`; the digits come from the citation and description as first recorded |
| `jurisdiction_code` | string | Two-letter postal code for a state, the District of Columbia (`DC`) or a territory (`PR`, `GU`, `VI`, `MP`, `AS`); `US` for federal law; `US-CNTY` county taxes, `US-CITY` city and municipal taxes, `US-SD` school district taxes, `US-TR` transit and payroll districts, `US-ST` rules between states (these five group provisions from several states) |
| `jurisdiction_name` | string | Name of the jurisdiction or group |
| `level` | string | `federal`, `state`, `territory`, `county`, `city` or `district`. The District of Columbia and the rules between states are `state`; school and transit districts are `district` |
| `kind` | string | `income`, `payroll and unemployment insurance`, `sales and use`, `excise`, `property`, `franchise and corporate`, `pass-through entity`, `estate and inheritance`, `gift`, `transfer`, `vehicle`, `other local`, `other` |
| `citation` | string | The provision's legal citation (statute, regulation or official publication) |
| `description` | string | The provision in brief, as read from the law (amounts in USD, rates in %) |
| `tax_years` | string | Tax years the description or citation names, `;`-separated (for example `2025;2026`); `2026` when none is named |
| `status_at_check` | string | How the model stood when the provision was checked: `complete` (already computed as the law says, or a tax not levied), `missing`, `incomplete` (partly computed, or with an outdated or wrong figure), `unclear` (coverage could not be decided at the check) |
| `status_at_freeze` | string | `added` (put into the model and checked against a worked case), `already right` (the model already gave the statutory figure), `not levied` (the jurisdiction levies no such tax), `open` |
| `open_category` | string | For `open` rows only, otherwise empty: `law text not reachable`, `2026 figure not published`, `needs an input not modelled`, `out of 2026 scope`, `other` |
| `cases_on_frozen_model` | string | How the provision's cases in `cases.parquet` fare on the frozen model: `all match`, `some differ`, `all differ`, `no case` |

## cases.parquet

One row per worked test case and checked figure (3,162 rows). A case with two checked figures (for example employee and employer contributions) appears once for each figure.

| Column | Type | Meaning |
|---|---|---|
| `case_id` | string | `C00001`, `C00002`, ... |
| `provision_ids` | string | The provisions the case checks, `;`-separated. One case can check several provisions; for example, a state's eight income tax cases check every parameter of that state's income tax |
| `citation` | string | The citations of those provisions, `; `-joined (up to 600 characters) |
| `year` | int64 | Tax year of the case |
| `input_json` | string | The exact JSON input given to the model: a household (`"entity": "household"`) or a company (`"entity": "company"`) with its facts. Amounts are USD per year unless the key names another period (for example `quarterlyPayroll`) |
| `output_heading` | string | The result the case checks, in words |
| `output_check` | string | A JSON rule selecting the result lines whose `due` amounts are summed: `levels` (list of `federal`, `state`, `local`), `oecd` (list of OECD revenue classification codes: `1100` taxes on individual income, `2100` employee social contributions, `2200` employer social contributions, `3000` taxes on payroll, `5121` excise taxes), `name_contains` (case-insensitive part of the line heading), `exclude_contains` (lines whose heading contains it are left out), `statute_contains` (part of the line's legal reference). Keys left out do not filter |
| `expected` | double | The figure worked from the statute, in USD |
| `model` | double | The frozen model's figure under `output_check`, in USD |
| `match` | bool | `true` when the model's figure is within $1 or 0.5 % of `expected`, whichever is larger |
| `model_build` | string | The model build the figures come from: the first 16 hex digits of the executable's SHA-256 (`0010ec63df871af2`) |
