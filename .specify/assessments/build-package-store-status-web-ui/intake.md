# Assessment intake: R9. Build and package-store status Web UI

- **Source provenance:** `ROADMAP.md` section `R9. Build and package-store status Web UI` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

## R9. Build and package-store status Web UI

Build a read-only MVP only after R10 and the required CI event/inventory API
exist. Show build/deploy results and durations, target generation or OTA slot,
pending updates and rollbacks, cache capacity/availability, and links to signed
release/SBOM artifacts.

- Use authenticated APIs with pagination and a documented schema; do not scrape
  private logs or expose raw credentials and sensitive flake URLs.
- Add RBAC and audit-friendly redaction from the first version. Keep trigger,
  retry, rollback and garbage-collection actions out of the MVP; write actions
  require a separate authorisation and CSRF/replay-threat design.
- Prefer consuming metrics/events already emitted by CI and target modules over
  creating a second, inconsistent source of operational truth.

**Done when:** an operator can answer "what is deployed, what failed, and what
is consuming cache storage" without reading raw CI logs, while unauthorised
users cannot enumerate private targets or artifacts.
