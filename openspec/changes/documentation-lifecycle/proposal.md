# Proposal

## Why

OpenSpec owns engineering delivery but has no durable pre-solution discovery stage, while a manually maintained `ROADMAP.md` duplicates work that can be derived from repository artifacts. Scientific and experimental research produces external evidence, and AI agents need defect intake plus dependency-aware task claiming and execution coordination; neither may fork task definitions or delivered-state truth. The lifecycle needs a committed product-intent contract between discovery and OpenSpec, with agent-independent operation and memory kept outside the canonical workflow.

## What Changes

- Add a narrow discovery track using Spec Kit's `assess` extension as-is: `intake`, optional `research`, `problem`, `concept` and `decision`, ending in `go`, `needs-clarification` or `kill`. Spec Kit's SDD delivery track is not used.
- Use OpenResearch as an optional producer of scholarly literature and reproducible experiment evidence. Humans or agents synthesize reviewed results and portable provenance into canonical assessment or OpenSpec artifacts; OpenResearch projects, databases, chats and run state remain auxiliary.
- Make ProductSpec the canonical committed product-intent format. Use the upstream `@productspec/parser` CLI and skills for validation, revisions, Decision Traces, generated handoffs, optional Agent Runs and read-only repository views instead of maintaining a compatible implementation.
- Add a Beads inbox for unconfirmed AI-discovered defects, reproduction, deduplication and triage. Accepted work transfers to an assessment or OpenSpec change with durable origin and reproduction links, and the source bead closes with a `moved` reason.
- Project canonical OpenSpec task definitions into Beads execution tasks with stable change/task identities and content hashes. Beads owns dependencies, readiness, claims, assignees, live execution state and agent work logs; agents execute tasks through `bd ready`/`bd update --claim`, and explicit synchronization returns completion and evidence references to OpenSpec before archive. ProductSpec intent never bypasses OpenSpec engineering decomposition.
- Add a thin, repository-neutral `product-pipeline` CLI that inventories existing artifacts, routes to the next upstream operation, validates handoffs and revision links, materializes and synchronizes the Beads execution projection, reconciles derived state and exports canonical JSONL. Optional read-only bead-link diagnostics remain separate from core reconciliation. The CLI will not reimplement Spec Kit, ProductSpec, OpenResearch, Beads or OpenSpec formats.
- Distribute OpenResearch, Beads, Spec Kit and OpenSpec from a pinned `llm-agents.nix` input, with a separate project-owned Nix package for `@productspec/parser` and the required runtimes. An explicit idempotent `init`/`sync-integrations` operation will materialize agent integrations without runtime `npx` installation, global skill installers, generic Beads agent profiles or repository mutations from `shellHook`.
- Link assessment slugs, ProductSpec files and OpenSpec changes with stable identities and pinned intent revisions. Preserve optional Beads origin IDs and enough reproduction context in Git for accepted work to remain understandable without the tracker. Execution beads reference canonical OpenSpec task IDs and hashes rather than maintaining independent engineering wording. A ProductSpec may be delivered through multiple OpenSpec changes; direct OpenSpec changes without discovery remain supported for small, internal or unplanned work.
- Verify delivered outcomes and acceptance evidence at archive, including equivalent human evidence when no Agent Run exists. Archive requires synchronized execution state or a fully manual task lane and rejects unresolved task/revision drift. Generate `CHANGELOG.md` from confirmed delivery records without treating post-launch success metrics as implementation gates.
- Remove `ROADMAP.md` as a canonical document. Product backlog and status become derived views over assessments, ProductSpecs and OpenSpec changes; useful existing roadmap topics migrate into discovery instead of creating a second planning document. Beads readiness and claims stay in the execution view instead of becoming a second product backlog.
- Export discovery, intent, engineering and delivery artifacts with provenance and typed links for OpenViking. OpenViking is a derived memory and retrieval consumer, never a lifecycle database or a writer of canonical artifacts. Exports contain committed research synthesis, origin references and synchronized execution receipts, not live OpenResearch or Beads state.
- Use upstream human CLIs and portable agent skills for every transition. Core inventory, Git reconciliation, export and archive work from synchronized artifacts without OpenResearch, Beads, a daemon or network access; live execution synchronization explicitly uses Beads embedded mode. Pi, OpenCode and other harnesses require no custom lifecycle runtime; OpenHands or another execution host may later consume the same stage contract without owning lifecycle state.
- Pin and contract-test upstream versions, including ProductSpec format `0.1` and the small OpenResearch/Beads CLI surfaces used for evidence, bug intake and execution synchronization. The generic tooling and nixtache dogfood migration are in scope; adoption by `../nixos-configuration` is a separate consumer change.

## Product documentation

- Product spec: `none`
- Changelog: `added`
- User outcome: Contributors can move an idea through evidence-based discovery, committed product intent and OpenSpec delivery using reviewable repository artifacts, while agents claim dependency-aware execution tasks through Beads without creating a second engineering plan or depending on a particular agent runtime.
- Proposed outcome: Contributors can move an idea through evidence-based discovery, committed product intent and OpenSpec delivery using reviewable repository artifacts, while agents claim dependency-aware execution tasks through Beads without creating a second engineering plan or depending on a particular agent runtime.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `docs`: extend the documentation contract with discovery and committed-intent ownership, OpenSpec handoff and revision traceability, Beads execution projection and recovery, derived backlog/changelog projections, human/agent parity, reconciliation and provenance-bearing exports.

## Impact

- Tooling: a project-owned orchestration CLI and fixtures under `tests/`, packaged through `flake.nix` with build-cheap checks and a default devShell containing the complete development toolchain; live external services are exercised only by optional smoke paths.
- Dependencies: a pinned `llm-agents.nix` input supplying OpenResearch, Beads, Spec Kit and OpenSpec; a project-owned `@productspec/parser` package, ProductSpec format `0.1` and Node.js for its tooling; pinned upstream skill sources. OpenViking is an external consumer, not an embedded service.
- Repository artifacts: Spec Kit assessments with reviewed research synthesis and portable evidence references, ProductSpec files and optional Decision Traces/Agent Runs, OpenSpec proposal metadata and canonical task definitions with synchronized execution state and optional Beads origin links, derived backlog/status output and `CHANGELOG.md`. OpenResearch workspaces and Beads Dolt history remain outside canonical Git artifacts; execution projections can be rebuilt from the last synchronized Git state.
- Migration: remove `ROADMAP.md`, preserve useful topics as discovery records, and backfill only unambiguous links for active changes.
- Documentation: `README.md`, `doc/GLOSSARY.md`, `AGENTS.md`, `openspec/config.yaml` and the relevant user-guide and technical documents.
- Agent integration: upstream portable skills plus thin project-local routing guidance; no mandatory Pi extension, Spec Kit SDD workflow, OpenHands deployment, global OpenResearch skill installation or generic Beads task-management profile.
