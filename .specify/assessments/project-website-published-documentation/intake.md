# Assessment intake: R8. Project website and published documentation

- **Source provenance:** `ROADMAP.md` section `R8. Project website and published documentation` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

## R8. Project website and published documentation

Publish a static site from the existing user guide, canonical specs, generated
option reference and contribution/security documents. Keep README as the map
and avoid creating website-only copies of documentation facts.

Provide navigation, search, stable URLs, link checking, accessible markup and
CI preview builds. Publish `main` first; add versioned documentation after the
release/compatibility policy in A5. The publishing workflow must not require
secrets for untrusted documentation content or expose private consumer URLs.

**Done when:** a documentation change produces a reviewable site artifact, the
published site passes link/accessibility checks, and option documentation is
generated from modules rather than maintained by hand.
