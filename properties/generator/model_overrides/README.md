# Model overrides

Apply on top of lean-tax-models commit ae90408bb3facc647a5b2c2bbdad1886c95a8af7.

Each folder (`DO`, `KH`, `LV`) holds files at their paths in that repository. Copy them over a checkout of the commit, for
example `cp -r DO/global KH/global LV/global <checkout>/`, then build each country project with `lake build`. `OVERRIDES.md`
lists every file with its SHA-256.
