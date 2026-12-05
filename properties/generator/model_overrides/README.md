# Model overrides

Apply on top of lean-tax-models commit a04fcea4dfc4bb75a3163717d39324ed394e7a55.

Each folder (`DO`, `KH`, `LV`) holds files at their paths in that repository. Copy them over a checkout of the commit, for
example `cp -r DO/global KH/global LV/global <checkout>/`, then build each country project with `lake build`. `OVERRIDES.md`
lists every file with its SHA-256.
