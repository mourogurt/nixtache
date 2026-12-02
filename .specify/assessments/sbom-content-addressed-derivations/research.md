# Research: SBOM generation from content-addressed derivations

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `R5. SBOM generation from content-addressed derivations` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Then: scale the ecosystem** — add supply-chain artifacts, more CI targets, public documentation and fleet rollout mechanisms. This is migration context, not a release commitment.
- **Research state:** Open. Existing sbomnix capabilities and CA/OTA integration gaps need evaluation.

## Technical constraints to preserve

- Generate SBOMs for realised content-addressed derivations, NixOS toplevels and OTA artifacts. Reuse or package sbomnix where possible; nixtache-specific work should address CA/OTA integration and missing metadata rather than create another dependency-graph crawler.
- Produce deterministic CycloneDX and SPDX artifacts with runtime/build-time dependency modes, derivation/output identity, hashes, source/flake revision, package version, license and PURL/CPE metadata when available.
- Exercise CA input/output rewriting, multi-output and fixed-output derivations, source-only inputs and absent package metadata. Validate against the selected SBOM schemas and verify repeated generation is stable.
- Record uncertainty explicitly. A CA/Nix graph cannot by itself recover every vendored, language-level or upstream dependency, and must not invent missing license or CPE data.
- Attach SBOMs to release and OTA manifests; hash and sign them in the same publication transaction; expose them to vulnerability-scanning tooling.
- Completion requires CI-published, schema-valid SBOMs for representative CA closures and A/B images, documented dependency scope and metadata gaps, and a cryptographic link from each SBOM to the exact released artifact.

## Open research questions

1. Which sbomnix outputs and extension points already satisfy the required schemas and dependency modes?
2. How should CA rewriting and derivation/output identity be represented deterministically across multi-output and fixed-output cases?
3. What publication-transaction interface binds SBOM hashes and signatures to release and OTA artifacts?

## External reference

- [sbomnix](https://github.com/tiiuae/sbomnix)
