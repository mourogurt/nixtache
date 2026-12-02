# Assessment intake: R5. SBOM generation from content-addressed derivations

- **Source provenance:** `ROADMAP.md` section `R5. SBOM generation from content-addressed derivations` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

## R5. SBOM generation from content-addressed derivations

Add SBOM generation for realised CA derivations, NixOS toplevels and OTA
artifacts. Reuse or package [sbomnix](https://github.com/tiiuae/sbomnix) where
possible; nixtache-specific work should focus on CA/OTA integration and missing
metadata rather than another dependency-graph crawler.

- Produce deterministic CycloneDX and SPDX artifacts with runtime/build-time
  dependency modes, derivation/output identity, hashes, source/flake revision,
  package version, license and PURL/CPE metadata when available.
- Exercise CA input/output rewriting, multi-output and fixed-output
  derivations, source-only inputs and absent package metadata. Validate output
  against the selected SBOM schemas and test that repeated generation is
  stable.
- Record uncertainty explicitly. A CA/Nix graph does not by itself recover all
  vendored, language-level or upstream dependencies, nor invent missing
  license/CPE data.
- Attach SBOMs to release and OTA manifests, hash/sign them with the same
  publication transaction, and expose them to vulnerability-scanning tooling.

**Done when:** CI publishes schema-valid SBOMs for representative CA closures
and A/B images, their dependency scope and metadata gaps are documented, and
an SBOM can be tied cryptographically to the exact released artifact.
