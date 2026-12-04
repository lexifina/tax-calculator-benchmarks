#!/bin/bash
# run_all.sh -- regenerate every case of the comparison dataset end to end.
# Settings (environment):
#   BENCH_WORK     working folder (default ./work)          BENCH_OUT  dataset folder to write (default ./data)
#   BENCH_THREADS  worker processes (default: all CPUs)
#   BENCH_MODEL_US, BENCH_MODEL_UK, BENCH_MODEL_FR   model executables (see run_models.py; version in DATASET.md)
#   PY        python with requirements.txt core (pyarrow); the CPS set runs with PY_TC (it reads the file bundled with taxcalc)
#   PY_PEUS, PY_TC, PY_PEUK, PY_OFFR   python of each engine's environment (requirements-<engine>.txt)
set -eu
G=$(cd "$(dirname "$0")" && pwd)
export BENCH_WORK=${BENCH_WORK:-work} BENCH_OUT=${BENCH_OUT:-data} BENCH_THREADS=${BENCH_THREADS:-$(nproc)}
PY=${PY:-python3}; PY_PEUS=${PY_PEUS:-$PY}; PY_TC=${PY_TC:-$PY}; PY_PEUK=${PY_PEUK:-$PY}; PY_OFFR=${PY_OFFR:-$PY}
# 1. households (sets, sizes and seeds of the stored dataset)
$PY "$G/households.py" --set us_rand --size 1020000 --seed 501
$PY_TC "$G/households.py" --set us_cps  --size 500000  --seed 0
$PY_TC "$G/households.py" --set us_cps  --size 500000  --seed 17 --name us_cps17
$PY "$G/households.py" --set us_grid
$PY "$G/households.py" --set uk_rand --size 600000  --seed 503
$PY "$G/households.py" --set uk_grid
$PY "$G/households.py" --set fr_rand --size 600000  --seed 505
$PY "$G/households.py" --set fr_rand --size 600000  --seed 506 --name fr_rand506
$PY "$G/households.py" --set fr_grid
# 2. the Lexifina models
for c in US UK FR; do $PY "$G/run_models.py" --country $c; done
# 3. the engines
$PY_PEUS "$G/engines/peus.py"; $PY_TC "$G/engines/tc.py"; $PY_PEUK "$G/engines/peuk.py"; $PY_OFFR "$G/engines/offr.py"
# 4. the comparison tables
for c in US UK FR; do $PY "$G/compare.py" --country $c; done
