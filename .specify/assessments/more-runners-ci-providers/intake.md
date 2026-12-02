# Assessment intake: R7. More runners and CI providers

- **Source provenance:** `ROADMAP.md` section `R7. More runners and CI providers` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

## R7. More runners and CI providers

Separate provider-neutral build/deploy contracts from thin CI adapters.
Prioritise one additional provider end to end before promising broad support;
likely candidates are GitHub Actions, GitLab CI and Woodpecker, selected by
actual consumer demand.

- Define a support matrix for runner labels, sandbox capability, KVM,
  architecture, private-input credentials, artifact storage and reusable
  workflow/action versioning.
- Reuse core validation/deploy logic instead of copying workflow graphs.
  Provider adapters must expose the same failure diagnostics and secret
  redaction guarantees.
- Add conformance tests against real workflow syntax plus a live public and
  private consumer rehearsal. Include self-update and docs paths, not only the
  happy-path build.

**Done when:** at least one non-Forgejo provider runs check → private fetch →
artifact/docs → deploy with the same consumer contract, and unsupported runner
capabilities fail early with actionable messages.
