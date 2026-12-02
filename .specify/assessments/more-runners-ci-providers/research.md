# Research: More runners and CI providers

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `R7. More runners and CI providers` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Then: scale the ecosystem** — add supply-chain artifacts, more CI targets, public documentation and fleet rollout mechanisms. This is migration context, not a release commitment.
- **Research state:** Open. No additional provider is selected without consumer demand.

## Technical constraints to preserve

- Separate provider-neutral build/deploy contracts from thin CI adapters. Prioritise one additional provider end to end before claiming broad support; likely candidates are GitHub Actions, GitLab CI and Woodpecker, selected by actual consumer demand.
- Define a support matrix for runner labels, sandbox capability, KVM, architecture, private-input credentials, artifact storage, and reusable workflow/action versioning.
- Reuse core validation/deploy logic rather than copying workflow graphs. Provider adapters must preserve equivalent failure diagnostics and secret-redaction guarantees.
- Add conformance tests against real workflow syntax plus live public and private consumer rehearsals. Include self-update and docs paths, not only happy-path builds.
- Completion requires at least one non-Forgejo provider to run check → private fetch → artifact/docs → deploy with the same consumer contract. Unsupported runner capabilities must fail early with actionable messages.

## Open research questions

1. Which provider has sufficient demonstrated consumer demand for the first end-to-end adapter?
2. Which contracts are genuinely provider-neutral, and which capabilities require explicit support-matrix entries?
3. Can real-syntax, public/private and self-update/docs rehearsals demonstrate diagnostic and redaction parity?

## Evidence to collect

Start with the capability matrix and one provider rehearsal rather than several partial adapters. Capture the exact consumer contract at each stage, early failures for unsupported capabilities, and evidence that private inputs and secrets receive equivalent protection across providers.
