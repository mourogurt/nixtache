# Research: Build and package-store status Web UI

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `R9. Build and package-store status Web UI` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Explore / later** — make UI and backend investments from measured requirements; verify mature state machines. This is migration context, not a release commitment.
- **Research state:** Open. The read-only UI depends on R10 and a required CI event/inventory API.

## Technical and security constraints to preserve

- Build only a read-only MVP, and only after R10 plus the required CI event/inventory API exist. Show build/deploy results and durations, target generation or OTA slot, pending updates and rollbacks, cache capacity/availability, and links to signed release/SBOM artifacts.
- Consume authenticated APIs with pagination and a documented schema. Do not scrape private logs or expose raw credentials or sensitive flake URLs.
- Include RBAC and audit-friendly redaction from the first version.
- Keep trigger, retry, rollback and garbage-collection actions out of the MVP. Any write action needs a separate authorisation and CSRF/replay-threat design.
- Prefer metrics/events already emitted by CI and target modules over a second, inconsistent operational source of truth.
- Do not combine the status API and Web UI into one monolithic change.
- Completion means an operator can answer “what is deployed, what failed, and what is consuming cache storage” without raw CI logs, while unauthorised users cannot enumerate private targets or artifacts.

## Open research questions

1. Which CI event and inventory schemas provide the required views without scraping logs or duplicating operational truth?
2. What authentication, RBAC, pagination and redaction contract prevents private target/artifact enumeration?
3. Which read-only views satisfy operator questions before any write-action threat model is attempted?

## Evidence to collect

Define the API and event dependencies before UI design. Test unauthorised enumeration, sensitive URL/credential redaction and pagination alongside the operator scenarios. Treat trigger, retry, rollback and garbage collection as separate future authorization problems, not hidden MVP controls.
