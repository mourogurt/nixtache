# Research: Contribution guide

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `R4. Contribution guide` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Next: operate safely** — establish security/contribution processes, safe rollout policy, flexible credentials and operational visibility. This is migration context, not a release commitment.
- **Research state:** Open. The desired canonical document boundaries are clearer than the final contributor workflow.

## Documentation constraints to preserve

- Create `CONTRIBUTING.md` as the canonical human contributor workflow for development setup, Nix/YAML style, option descriptions and required tests, cheap checks versus KVM suites, OpenSpec lifecycle, documentation rules, commit/PR expectations and review checklist.
- Reduce `AGENTS.md` to agent-specific instructions plus links to shared rules.
- Keep `doc/technical_details/` as canonical internals documentation and link to it when contributors need rationale. Do not move or duplicate every technical document into the contribution guide.
- Every contributor rule must have exactly one canonical location.
- Completion means a new contributor can go from checkout to a reviewable change using `CONTRIBUTING.md`.

## Open research questions

1. Which existing shared rules belong in the human guide, and which should remain linked canonical internals?
2. Which instructions are genuinely agent-specific and should remain in `AGENTS.md`?
3. Can a new contributor complete the documented setup, checks, OpenSpec and review flow without oral context?

## Evidence to collect

Inventory each contributor rule and its single canonical location before rewriting documents. Then rehearse the checkout-to-reviewable-change path with a fresh checkout, including the cheap-check/KVM boundary and documentation expectations. The rehearsal should reveal missing links or duplicated rules, not merely confirm that the files exist.
