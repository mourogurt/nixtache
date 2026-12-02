# Research: Signed provenance and reproducibility checks

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `A3. Signed provenance and reproducibility checks` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Then: scale the ecosystem** — add supply-chain artifacts, more CI targets, public documentation and fleet rollout mechanisms. This is migration context, not a release commitment.
- **Research state:** Open. Existing SLSA-compatible provenance support must be evaluated before choosing a format.

## Technical constraints to preserve

- Publish build provenance alongside signatures and SBOMs, including source lock revision, builder/workflow identity, build inputs and artifact hashes.
- Add an optional rebuild-and-compare lane for reproducible artifacts.
- Report rebuild differences without silently treating non-reproducibility as proof of compromise.
- Evaluate SLSA-compatible provenance generation already present in the sbomnix ecosystem before implementing a new format.
- Keep provenance cryptographically associated with the same artifact identity used by release/OTA signatures and SBOM publication.

## Open research questions

1. Which existing sbomnix-ecosystem provenance generation satisfies the required SLSA-compatible fields?
2. How should builder/workflow identity and source lock revisions be bound to artifact hashes?
3. Which artifacts are suitable for optional rebuild-and-compare, and how should differences be classified without overstating compromise evidence?

## Related external reference

- [sbomnix](https://github.com/tiiuae/sbomnix) — the ecosystem named by the source topic for evaluating existing provenance generation.
