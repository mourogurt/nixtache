# Tasks

## 1. Upstream contracts and lifecycle fixtures

- [x] 1.1 Add a pinned `llm-agents.nix` input supplying OpenResearch, Beads, Spec Kit with `assess` and OpenSpec; add a project-owned `@productspec/parser` package, ProductSpec format `0.1` and the required Node.js runtime; verify native installation and version checks succeed in a disposable OpenSpec fixture without personal machine packages.
- [x] 1.2 Add fixture repositories covering discovery verdicts, research evidence, ProductSpec revisions, multiple changes per intent, direct changes, source-bug transfers, execution task dependencies, task/revision drift, synchronized receipts and unsupported upstream versions; verify the unit-test runner discovers every fixture.
- [x] 1.3 Add contract tests for the pinned OpenSpec JSON surfaces, ProductSpec read/validation commands, assessment layouts, OpenResearch literature envelopes and Beads issue/dependency/claim envelopes; verify malformed or unsupported inputs produce actionable diagnostics and perform no writes without network access or a Dolt server.
- [x] 1.4 Document dependency ownership, supported versions, `nix develop`, `product-pipeline init`, integration synchronization, embedded Beads mode, the equivalently pinned non-Nix path and upgrade conformance checks in `doc/technical_details/product-pipeline.md` with a link to `openspec/specs/docs/spec.md`; verify every setup command against a fresh fixture.

## 2. Discovery, intent and bug-intake orchestration

- [x] 2.1 Implement assessment/ProductSpec/OpenSpec inventory plus `status [--json]` and `route`; verify fixtures derive open assessments, undelivered intents, active changes and the correct next upstream operation without a roadmap, topic database or live Beads query.
- [x] 2.2 Implement research-evidence references and validation for reviewed synthesis, portable source provenance and optional supporting files; verify literature-backed, experiment-backed, missing-workspace and post-handoff intent-change scenarios leave canonical ownership with the assessment, ProductSpec or OpenSpec as applicable.
- [x] 2.3 Implement discovery-to-intent handoff validation with human confirmation, stable topic identity, initial related-artifact links and assessment freezing; verify `go`, clarification, rejection and post-handoff intent-change fixtures follow their respective contracts.
- [x] 2.4 Implement OpenSpec lifecycle metadata for ProductSpec path/revision, `advances`/`completes`, independent changelog classification, optional `Source bead` and the direct lane; verify stale revisions, multiple changes per intent and unmapped user-facing fixes are detected correctly.
- [x] 2.5 Implement Beads bug-intake handoffs with durable reproduction links and `moved to discovery`/`moved to openspec` closure reasons plus read-only `check-bead-links`; verify direct fixes, product questions, duplicates, abandoned destinations, reopened reports and ambiguous handoffs never create parallel accepted-work backlogs or automatic semantic writes.
- [x] 2.6 Package the deterministic CLI as `product-pipeline`, expose it through the devShell and register its unit suite in `flake.nix` under `checks.<system>`; verify `nix build .#checks.x86_64-linux.product-pipeline` and direct human invocation of every pinned CLI from `nix develop` succeed without global npm packages.
- [x] 2.7 Document canonical ownership, research provenance, identity/revision rules, bug transfer and human discovery/handoff commands in `doc/technical_details/product-pipeline.md`; verify each documented transition against fixtures.

## 3. Delivery verification and Git-derived projections

- [x] 3.1 Implement `verify-delivery` for `advances` and `completes`, including canonical task completion, current execution-receipt hashes, in-scope acceptance evidence, stale intent and Decision Trace handling; verify partial delivery, stale execution, completed delivery and intent divergence fail or advance safely.
- [x] 3.2 Implement host-neutral evidence acceptance for optional Agent Runs, synchronized Beads receipts and equivalent human-reviewed artifacts; verify a fully manual archive succeeds without an agent, a synchronized archive succeeds without a live tracker query and pending success metrics do not block either path.
- [x] 3.3 Generate dated `Unreleased` changelog entries from confirmed `Delivered outcome` records; verify actual-versus-proposed divergence, internal changes, direct user-facing fixes and duplicate archive reconciliation.
- [x] 3.4 Implement `validate` and idempotent Git `reconcile [--check]` with preflight rendering, atomic managed-file replacement and no semantic rewriting; verify direct-native-command, interrupted-run, conflicting-edit and repeated-run fixtures converge or report precise gaps without requiring OpenResearch or Beads.
- [x] 3.5 Document delivery evidence, archive verification, changelog ownership and Git recovery procedures in `doc/technical_details/product-pipeline.md`; verify documented execution-lane and manual archive flows against fixtures.

## 4. Fine-grained Beads execution

- [x] 4.1 Implement `sync-execution <change>` materialization with stable `<change-id>/<task-id>` identities, repository-relative `spec_id`, namespaced task/revision hashes and `blocks` edges from explicit `depends on:` suffixes; verify every canonical task maps to one execution bead and checklist order alone creates no dependency.
- [x] 4.2 Implement live execution inventory for `status --execution` and routing to native `bd ready`/`bd update --claim`; verify fake workers see only unblocked unclaimed tasks, read canonical OpenSpec definitions and keep scheduling-only dependencies and claims out of Git.
- [x] 4.3 Implement three-way execution synchronization from canonical task hashes, live bead state and managed `execution.md` receipts; verify bead completion atomically updates `tasks.md` and receipts while incompatible Git/Beads edits and interrupted runs produce no partial state.
- [x] 4.4 Implement execution scope-drift handling for edited, removed, added and re-pinned tasks; verify unclaimed snapshots refresh only through explicit synchronization, claimed or closed conflicts block automatic mutation and stale ProductSpec revisions invalidate unstarted work.
- [x] 4.5 Implement `sync-execution --check` and `--rebuild` plus manual-lane interoperability; verify deleted projections rebuild checked tasks as closed and unchecked tasks as open, manual changes can enter Beads later and Git status/export/archive work from the last synchronized state without Beads.
- [x] 4.6 Document task identity, `depends on:`, ready/claim workflows, synchronization conflicts, evidence receipts, rebuild limitations and manual-lane behavior in `doc/technical_details/product-pipeline.md`; verify every command and recovery example against execution fixtures.

## 5. Export, OpenViking and portable agent integrations

- [x] 5.1 Implement deterministic JSONL export with stable IDs, source provenance, content hashes, topic/change status and typed links across canonical and synchronized execution artifact kinds; verify repeated exports are byte-identical, live claims and work logs do not alter them and export never mutates canonical files.
- [x] 5.2 Implement an idempotent OpenViking ingestion consumer with revision-aware rebuilds and provenance-preserving retrieval references; verify against a fake server that deleting and rebuilding the projection preserves content and links without canonical writes, and document the real-service smoke path.
- [x] 5.3 Implement `product-pipeline init` and `sync-integrations` with versioned manifests and scoped local skill materialization; verify synchronization is idempotent, reports toolchain drift, never runs during shell entry and never invokes global `orx install-skills`, `bd setup opencode` or generic Beads task-management profiles.
- [x] 5.4 Add thin routing/handoff skills for OpenResearch evidence, Spec Kit, ProductSpec, OpenSpec, source-bug transfer and Beads execution while leaving upstream semantic workflows unmodified; verify fake CLI tests cover successful, blocked and interrupted routes without an LLM, and document equivalent Pi and OpenCode smoke flows launched from `nix develop`.
- [x] 5.5 Document read-only `productspec serve`, Git `product-pipeline status`, optional `status --execution` and the OpenViking trust boundary in `doc/technical_details/product-pipeline.md`; verify all canonical operations work with viewers, OpenViking and external research services stopped.

## 6. Nixtache dogfood migration

- [x] 6.1 Convert every useful `ROADMAP.md` topic into an assessment intake with original wording and source provenance, preserve unique technical constraints in the appropriate assessment research or OpenSpec artifact, and remove the roadmap; verify every former topic and constraint is accounted for without a replacement planning document.
- [x] 6.2 Backfill active proposals with ProductSpec links only when intent and revision are unambiguous, classify other legacy changes for the direct lane, enable Beads execution only through explicit per-change materialization and initialize the derived changelog without historical invention; verify lifecycle validation accepts all selected proposals and no wholesale second backlog is created.
- [x] 6.3 Update `README.md`, `doc/GLOSSARY.md` and the relevant `doc/user_guide/` pages for discovery/intent/engineering/execution boundaries and derived views, with links to `openspec/specs/docs/spec.md`; verify repository-map entries and documentation links resolve.
- [x] 6.4 Update `openspec/config.yaml`, `AGENTS.md` and `doc/technical_details/testing.md` with lifecycle metadata, human/agent routing, scoped Beads execution and the new check; verify `openspec instructions proposal`, `apply` and `archive` expose the intended guidance and suite inventories match `flake.nix`.

## 7. Integration verification

- [x] 7.1 Run `openspec validate documentation-lifecycle --strict`, all lifecycle contract/unit suites and `nix flake check --show-trace --all-systems`; verify every report succeeds and the new check prints every scenario.
- [x] 7.2 Exercise equivalent end-to-end flows from assessment through ProductSpec, OpenSpec task materialization, Beads claims, synchronized archive and ProductSpec completion, plus a direct fix and a fully manual archive; verify equivalent Git delivery state, revision validation and byte-identical repeated reconciliation.
- [x] 7.3 Exercise two fake workers with blocked and independent tasks, competing claims, canonical edits to claimed work, interrupted synchronization and deletion/rebuild of the Beads projection; verify no duplicate semantic task ownership, partial Git mutation or loss of synchronized evidence.
- [x] 7.4 Run the documented OpenResearch literature smoke path and embedded Beads bug-intake/execution smoke path without global installers or a Dolt server; verify unavailable external services never block Git-only lifecycle operations and optional diagnostics remain read-only.
- [x] 7.5 Run the documented OpenViking smoke flow, delete and rebuild its projection, and compare it with a fresh JSONL export; verify provenance is retained, live execution chatter is excluded and no canonical artifact changes.

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
- Verify the archived result, including its derived changelog entry and canonical export.
