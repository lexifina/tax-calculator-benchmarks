#!/bin/bash
# build_models.sh [CHECKOUT]  -- build the Lexifina models of the US, the UK and France from the public source at the commit of
# MODEL_SOURCE.md (needs git and elan; each project's lean-toolchain selects the Lean version). CHECKOUT defaults to ./lean-tax-models.
set -eu
REPO=https://github.com/lexifina/lean-tax-models
COMMIT=ae90408bb3facc647a5b2c2bbdad1886c95a8af7
D=${1:-lean-tax-models}
[ -d "$D/.git" ] || git clone "$REPO" "$D"
git -C "$D" fetch -q origin "$COMMIT" 2>/dev/null || true
git -C "$D" checkout -q "$COMMIT"
for p in US:americas/us UK:europe/uk FR:europe/fr; do
  cc=${p%%:*}; dir=$D/global/${p#*:}/lean; exe=$dir/.lake/build/bin/$(echo "$cc" | tr 'A-Z' 'a-z')global
  (cd "$dir" && lake build)
  echo "export BENCH_MODEL_$cc=$(cd "$(dirname "$exe")" && pwd)/$(basename "$exe")    # sha256 $(sha256sum "$exe" | cut -c1-64)"
done
