# Method

## 1. Scope

The check covers federal law, the 50 states, the District of Columbia and the five inhabited territories. It also covers county taxes, city and municipal taxes, school district taxes, transit and payroll districts, and the rules between states. Every kind of tax a household or a business can owe is in scope: income, payroll and unemployment insurance, sales and use, excise, property, franchise and corporate, pass-through entity, estate, inheritance and gift, transfer, and vehicle taxes. Tax years 2025 and 2026 were checked, and 2026 is the year of record.

## 2. Reading the law

The law of each jurisdiction was read from official sources: statutes, regulations, and the rate tables and instructions published by the tax authority. It was then listed detail by detail. Each detail that changes an amount became one provision with its citation, for example:
- a rate, bracket, threshold or cap;
- a deduction, credit or exemption;
- a sourcing or residence rule.

Taxes a jurisdiction does not levy were listed too, so that their absence is on record.

## 3. Comparing with the model

Each provision was compared with what the model computes and given a status:
- `complete`: the model already computes it as the law says;
- `missing`: the model does not compute it;
- `incomplete`: the model computes it in part, or with an outdated or wrong figure;
- `unclear`: coverage could not be decided at the check and was examined again later.

## 4. Closing the gaps

Each missing or incomplete provision was written into the model from the statute, together with at least one worked test case: a household or company whose facts bring the provision into play, and the figure worked by hand from the statute. A change was kept only when all three of these held:
1. the model still compiled;
2. a full rebuild kept every earlier result for a fixed set of reference households, so that nothing that worked before was lost;
3. the test case gave the worked figure, within $1 or 0.5 %.

A provision whose figure the model already gave is recorded as `already right`. A tax the jurisdiction does not levy is recorded as `not levied`.

## 5. Provisions left open

A provision stays `open` when it could not be closed for the year of record, and its category says why:
- the official law text could not be reached;
- the 2026 figure is not yet published;
- the provision needs a fact the model does not take as input;
- it falls outside the 2026 scope;
- some other reason.

## 6. Freezing and re-checking

On 4 December 2026 the model was frozen, and every case was run again on the frozen build (`0010ec63df871af2`). The figures in `cases.parquet` come from that run.

A case can differ from its worked figure for two reasons. A later correction of the same tax may have made the case out of date, or a later change may have displaced the rule. The provisions concerned are marked in `cases_on_frozen_model`, so that they can be checked again.

## 7. Limits

- The cases cover 2,003 of the 2,652 added provisions. The checks of the other 649 were recorded as text, with figures, and are not part of this release as machine-readable cases.
- The 439 already-right and 180 not-levied provisions were confirmed against the law, but most have no case in this release.
- `status_at_check` records the state of the model when each provision was checked, not its state today.
- A matching case shows that the model gives the statutory figure for that household or company. It does not show that every other combination of facts is right.
