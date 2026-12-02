# Research: Project website and published documentation

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `R8. Project website and published documentation` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Then: scale the ecosystem** — add supply-chain artifacts, more CI targets, public documentation and fleet rollout mechanisms. This is migration context, not a release commitment.
- **Research state:** Open. Site generation and publication must not create a second documentation corpus.

## Technical and documentation constraints to preserve

- Publish a static site from the existing user guide, canonical specs, generated option reference, and contribution/security documents. README remains the repository map; do not create website-only copies of documentation facts.
- Provide navigation, search, stable URLs, link checking, accessible markup and CI preview builds.
- Publish `main` first. Add versioned documentation only after the release/compatibility policy in A5 exists.
- The publishing workflow must not require secrets for untrusted documentation content and must not expose private consumer URLs.
- Completion requires a reviewable site artifact for each documentation change, link/accessibility checks on the published site, and option documentation generated from modules rather than maintained by hand.

## Open research questions

1. Which static-site tooling can consume the existing canonical documents and generated option reference without copying facts?
2. How will stable URLs, search, previews and accessibility/link checks work for `main` before versioning is introduced?
3. How will publication isolate untrusted content from secrets and prevent private consumer URL leakage?

## Evidence to collect

Prototype a reviewable `main` site artifact whose option reference comes from module generation. Verify navigation, stable links and accessibility, and inspect previews and published output for credential requirements and private URL exposure. Versioning remains explicitly downstream of A5.
