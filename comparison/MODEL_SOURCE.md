# Model source

The Lexifina tax models used for this dataset are the version frozen on 2026-12-04 at 20:42:06 UTC.

Source: https://github.com/lexifina/lean-tax-models, commit `c3dff14243b8394e3f524b1dadbb16e6dc6772f4` (snapshot of 2026-12-04 20:52
UTC). The sources of the US, UK and French models at this commit match the frozen sources file for file.

| Country | Lake project in the repository | Executable | sha256 of the frozen build |
|---|---|---|---|
| US | `global/americas/us/lean` | `usglobal` | `0010ec63df871af2e1291da5e1188d93a3ec26cc8875acecdd90eecd63b56630` |
| UK | `global/europe/uk/lean` | `ukglobal` | `8138fb10d028f0b353e4351726c6e1572e79c1ccfcbbb7cf0a0ea9449a56299d` |
| France | `global/europe/fr/lean` | `frglobal` | `43b615e5684bd6255e114ef98adf986aab546f7fcdc0d588ec739405e68e1e5b` |
| Canada (frozen with the others, not used here) | `global/americas/ca/lean` | `caglobal` | `680fb1d29c951ca2083b0a48ff10a973716b7b9006b13e9e62f8fc2389ab0eda` |

The generator takes each model in either of two ways:

- **Build from the commit.** `generator/build_models.sh` clones the repository at this commit and runs `lake build` in each country's
  project. It needs elan; each project's `lean-toolchain` selects the Lean version. It prints the executables' paths and sha256, and the
  `BENCH_MODEL_*` settings to use.
- **Prebuilt executable.** Pass `--model` to `run_models.py`, or set `BENCH_MODEL_US`, `BENCH_MODEL_UK` and `BENCH_MODEL_FR`.

A rebuilt executable need not be byte-identical to the frozen build. What `generator/verify.py` checks is that its results are identical
to the published ones.
