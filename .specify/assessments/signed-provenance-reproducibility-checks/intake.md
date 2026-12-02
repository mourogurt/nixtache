# Assessment intake: A3. Signed provenance and reproducibility checks

- **Source provenance:** `ROADMAP.md` section `A3. Signed provenance and reproducibility checks` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

### A3. Signed provenance and reproducibility checks

Publish build provenance alongside signatures and SBOMs: source lock revision,
builder/workflow identity, build inputs and artifact hashes. Add an optional
rebuild-and-compare lane for reproducible artifacts and report differences
without silently treating non-reproducibility as proof of compromise. Evaluate
SLSA-compatible provenance generation already present in the sbomnix ecosystem
before implementing a new format.
