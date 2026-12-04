# Tax calculator benchmarks

Test cases and results for checking tax calculators, made with Lexifina's formal (Lean) tax models for tax year 2026.
All three datasets come from one frozen version of the models (4 December 2026, 20:42 UTC); each dataset lists the
build hash of every model it used.

| Folder | What it holds | Size |
|---|---|---|
| [`comparison/`](comparison/) | 5.15 million household cases in the US (federal and every state), the UK and France, each run through our models and through PolicyEngine-US, Tax-Calculator, PolicyEngine-UK and OpenFisca-France, with every heading compared | 5.15 million cases |
| [`properties/`](properties/) | 121.5 million generated households across 191 tax systems, at every threshold, region and household shape the models take, each checked against rules every tax system should keep (take-home pay should not fall as pay rises; two identical spouses swapping places should not change the tax; and others) | 121.5 million evaluations |
| [`us-coverage/`](us-coverage/) | 3,384 US tax provisions across the 50 states, DC, five territories, and federal, county, city and district taxes, with the worked test cases behind each one | 3,384 provisions |

Each folder has its own README, a schema, a dataset description, a small sample, and the generator that makes every case.
Generators are deterministic: the same arguments give the same cases, bit for bit.

## What is stored and what is regenerated

The repository holds, per folder: the generator, every case that breaks a rule or disagrees with another calculator
(with its inputs and both sides' outputs), summary counts, and a sample. The full case sets are not stored: the
generator rebuilds every case bit for bit from fixed grids and seeds, runs it through the models (from the pinned
source commit in `MODEL_SOURCE.md`) and the open-source calculators (at pinned versions), and `verify.py` checks
each output partition against the digests in `digests/`, so a rerun proves it reproduced exactly these results.

## Licence

The data and code in this repository are dedicated to the public domain under [CC0 1.0](LICENSE). Outputs of the
third-party calculators in `comparison/` are included as computed; each folder's `DATASET.md` names those calculators
and their licences.

## Using it to check a calculator

Run the cases of a folder through your calculator and compare against the stored outputs, or run the property checks
on your own outputs. Each folder's README shows how.
