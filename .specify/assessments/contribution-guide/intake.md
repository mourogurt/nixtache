# Assessment intake: R4. Contribution guide

- **Source provenance:** `ROADMAP.md` section `R4. Contribution guide` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

## R4. Contribution guide

Create `CONTRIBUTING.md` as the canonical human contributor workflow:
development setup, Nix/YAML style, option descriptions and required tests,
cheap checks versus KVM suites, OpenSpec lifecycle, documentation rules,
commit/PR expectations and review checklist.

Reduce `AGENTS.md` to agent-specific instructions plus links to shared rules.
Keep `doc/technical_details/` as the canonical internals documentation and
link to it where contributors need rationale; do not move or duplicate every
technical document into the contribution guide.

**Done when:** a new contributor can go from checkout to a reviewable change
using `CONTRIBUTING.md`, and each contributor rule has exactly one canonical
location.
