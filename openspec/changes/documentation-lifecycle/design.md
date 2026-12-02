# Design

## Context

The repository has canonical OpenSpec specs and changes, a manually maintained `ROADMAP.md`, portable agent workflows and build-cheap Nix checks. OpenSpec deliberately owns engineering delivery, not durable pre-proposal discovery. Spec Kit's `assess` extension supplies discovery artifacts but normally hands accepted ideas to Spec Kit SDD. ProductSpec supplies a versioned product-intent contract, OpenResearch supplies scholarly and experimental evidence, and Beads supplies bug intake plus dependency-aware agent execution. None of these tools should become a hidden database or a second semantic plan for another stage.

## Goals / Non-Goals

**Goals:**

- Support any OpenSpec repository through upstream CLIs, documented artifacts and portable skills.
- Keep discovery, committed intent, engineering definitions, live execution and delivered outcomes in distinct owners with stable links.
- Make all canonical transitions available to humans and agents without a mandatory daemon or agent-specific lifecycle implementation.
- Let agents claim individual OpenSpec tasks through Beads without maintaining a second engineering plan.
- Reuse upstream parsers, validators and viewers; keep project-owned code limited to orchestration, synchronization and projections.
- Provide one reproducible devShell with pinned CLIs, runtimes and skill sources.
- Rebuild product views and execution projections after manual work, an interrupted run or loss of auxiliary external state.
- Preserve synchronized execution completion and evidence in Git before archive.

**Non-Goals:**

- No Spec Kit SDD delivery track, nanopm/BMAD adoption, full PM methodology suite, OKR/GTM workflow or custom ProductSpec parser.
- No canonical `ROADMAP.md`, separate topic database, Beads-owned product intent or general plugin framework.
- No direct ProductSpec-to-Beads implementation-task generation that bypasses OpenSpec engineering decomposition.
- No Beads `feature`/`epic` product hierarchy or independent editing of engineering task meaning inside execution beads.
- No OpenResearch-owned discovery verdicts, ProductSpec revisions or OpenSpec plans.
- No embedded memory, mandatory viewer, OpenViking writes into canonical artifacts or OpenHands-owned orchestration.
- No agent runtime, OpenResearch service, Beads Dolt server or OpenViking service in the default devShell, and no npm/npx installation or repository edits triggered by entering it after dependency realization.
- No requirement for every small or internal OpenSpec change to pass through discovery or use Beads execution.
- No adoption changes in `../nixos-configuration` beyond providing reusable tooling for a later consumer change.

## Decisions

### 1. Canonical stages plus execution and direct-delivery lanes

The product and execution track is:

```text
OpenResearch - - evidence - > Spec Kit assess --> ProductSpec --> OpenSpec
                                  discovery       committed intent  engineering
                                                                    |
                                                                    v
                                                         Beads task execution
                                                                    |
                                                                    v
                                                       synchronized Git delivery
```

`topic_id` is the assessment slug and the ProductSpec filename stem. OpenSpec changes keep their own IDs and reference that topic through the ProductSpec path. One ProductSpec may have several sequential OpenSpec changes; competing product solutions are resolved before engineering, not represented as competing delivery changes.

ProductSpec does not directly create implementation beads. An OpenSpec change first defines the engineering approach, requirement deltas and tasks. Beads then coordinates execution of those canonical tasks.

Small, internal or unplanned work may enter OpenSpec directly with `product_spec: none`. Such changes retain independent changelog eligibility and do not create an assessment. They may use either the manual task lane or the Beads execution lane.

Alternatives considered: full Spec Kit SDD would duplicate OpenSpec; direct ProductSpec-to-Beads tasks would omit engineering decomposition; using Beads as the product-intent owner would replace reviewable Git revisions with tracker conventions and Dolt history.

### 2. Spec Kit `assess` is used only for discovery

The upstream assessment owns `intake.md`, optional `research.md`, `problem.md`, `concept.md` and `decision.md`. Its verdict controls the next stage:

- `needs-clarification` keeps the assessment open for refinement;
- `kill` closes it without creating ProductSpec or OpenSpec artifacts;
- `go` permits ProductSpec authoring.

After a `go` handoff, the assessment is a frozen discovery record. Later product changes update ProductSpec and its Decision Trace, not the historical assessment. The `/speckit-specify` handoff and the rest of Spec Kit SDD are never invoked.

Alternatives considered: continuously synchronizing assessment and ProductSpec would create two current sources of intent; forking assessment skills to change their output would add an avoidable maintenance burden.

### 3. OpenResearch supplies evidence, not lifecycle state

The preferred lightweight integration uses the one-shot `orx discover` and `orx paper` CLIs during an open assessment. A human or agent reviews the selected sources and writes the synthesis, contrary evidence, confidence and source provenance into `research.md`. Large reports or measurements may be committed as supporting assessment files when they are necessary to understand the conclusion; local OpenResearch database paths are not portable evidence.

For feasibility questions requiring reproduction or benchmarks, a full OpenResearch project may provide experiment evidence. Its Git branches, SQLite state, chats, run status and artifact directory remain auxiliary. Reviewed reports and measurements may also support an OpenSpec design or delivery evidence during engineering, but OpenResearch never owns the engineering plan or task status.

New evidence after a discovery handoff does not reopen the frozen assessment. If it changes product intent, the contributor revises ProductSpec and its Decision Trace and reviews affected execution tasks. Core lifecycle operations do not require an OpenResearch account, service, network connection or agent runtime.

Alternatives considered: treating an OpenResearch literature review as a second canonical `research.md` would duplicate discovery synthesis; making the full experiment harness mandatory would violate the lightweight and host-neutral path.

### 4. ProductSpec owns current committed product intent

A normal handoff creates one `<topic>.product-spec.md` with `artifact_type: prd` and `spec_revision: 1`. It owns the problem, hypothesis, product summary, scope, product-level acceptance criteria and success metrics, plus optional solution alternatives, customer truth and related artifacts. Its initial related-artifacts record points to the assessment decision.

The project uses the upstream `@productspec/parser` CLI for validation, generated handoffs, repository gardening, optional Agent Run reconciliation and the read-only dashboard. `spec_format_version: 0.1` and the parser package version are pinned. ProductSpec's structural validation is a gate on shape, not proof that the product decision is good; a human confirms the handoff.

Decision Trace records consequential intent changes and drift. Agent Run is optional execution evidence, not a required source of lifecycle truth. The normal path does not use `artifact_type: openspec_proposal`; that type remains available for possible later imports.

Alternatives considered: maintaining a compatible parser would duplicate upstream work; treating ProductSpec as an export would weaken its role as the durable product contract; replacing it with Beads issues would require recreating revisions, intent drift and acceptance-evidence contracts in tracker metadata.

### 5. OpenSpec proposals pin intent and own task definitions

Each proposal carries a small lifecycle section with:

- `Product spec`: a repository-relative path or `none`;
- `Product spec revision`: required for a mapped proposal;
- `Delivery effect`: `advances` or `completes`, required for a mapped proposal;
- `Changelog`: `added`, `changed`, `fixed`, `removed`, `security` or `none`, independent of mapping;
- `Proposed outcome`: required only for an unmapped user-facing proposal;
- `Source bead`: an optional `beads:<id>` origin for an accepted defect handoff.

The ProductSpec path and pinned revision are the canonical ProductSpec-to-OpenSpec link. Reverse links are optional evidence, not a second required mapping. Reconciliation reports a proposal pinned to a stale revision; re-pinning requires an explicit scope review.

The change's `tasks.md` owns task wording, dotted task IDs and correctness dependencies. Identity within a change is `<change-id>/<task-id>`. An optional human-readable suffix `depends on: 1.1, 1.2` declares explicit dependencies; task order alone does not imply a dependency. Agents and Beads must not fork this engineering wording.

The proposal is archived with the change, so intent and source-bead links remain readable after archive. Archive adds a confirmed `Delivered outcome` and evidence references for user-facing delivery; this actual result is distinct from the original ProductSpec intent.

Alternatives considered: copying ProductSpec summaries into every proposal would drift; treating Beads task titles as canonical would allow execution coordination to change engineering scope without an OpenSpec review.

### 6. Beads bug intake transfers accepted work to Git

Beads `bug` records may hold unconfirmed AI observations, reproduction evidence, deduplication and triage. An immediate fix inside the current change with no independent follow-up does not need a bead. Duplicate, non-reproducible and non-actionable reports close without an assessment or OpenSpec change.

When triage accepts work:

- unclear expected behavior or a product trade-off routes to an assessment;
- a defect against existing intent routes to a direct or ProductSpec-mapped OpenSpec change according to its scope;
- a large fix uses OpenSpec engineering decomposition rather than a Beads epic.

The destination Git artifact records `beads:<id>` and enough reproduction context to remain useful without the tracker. The source bead closes with `moved to discovery:<topic>` or `moved to openspec:<change>`, leaving one active discovery/delivery lifecycle. If that destination is abandoned without resolving the report, the bead may be reopened for triage.

Beads `feature` and `epic` records are not product backlog owners. A source bug bead is distinct from the execution task beads later materialized from the accepted OpenSpec change.

Alternatives considered: keeping a source bug open until archive would require synchronizing two open lifecycles; accepting Beads features and epics as product intent would duplicate assessments and ProductSpecs.

### 7. Beads is a recoverable fine-grained execution projection

`product-pipeline sync-execution <change>` materializes each canonical OpenSpec task as a Beads `task`. The bead uses `spec_id` for the repository-relative change path and namespaced metadata for the change ID, task ID, canonical task hash, ProductSpec path and pinned revision. Declared correctness dependencies become `blocks` edges. A bead title is an execution snapshot; semantic edits occur in OpenSpec, not Beads.

Beads owns live scheduling and coordination after materialization:

- readiness and additional scheduling-only dependencies;
- atomic claims, assignees and in-progress state;
- agent work logs and execution comments;
- closure with commit, test, review or other durable evidence references.

Agents use `bd ready` and `bd update <id> --claim`, then read the linked OpenSpec task and requirements. They do not manually edit OpenSpec checkboxes in the execution lane. Additional Beads scheduling dependencies may coordinate agents but never become requirement or acceptance evidence.

Synchronization uses the last synchronized receipt, canonical task hashes and live bead state as a three-way comparison:

- unchanged canonical tasks create missing execution beads;
- an unclaimed open bead may be refreshed after an explicit canonical task edit;
- edited, removed or re-pinned tasks with claimed or closed beads report a scope conflict instead of automatic mutation;
- bead completion updates the corresponding OpenSpec checkbox and a managed `execution.md` receipt with stable task identity, bead ID, task hash and evidence references;
- simultaneous incompatible Git and Beads changes report drift and write nothing.

`sync-execution --check` only reports drift. Mutating synchronization preflights the whole change and atomically updates the managed Git files. ProductSpec revision changes invalidate unstarted beads and block automatic synchronization of claimed work until scope review.

`sync-execution --rebuild` recreates the projection from `tasks.md` and `execution.md` after loss of the Beads database. Checked tasks become closed execution records; unchecked tasks become open. Unsynchronized claims, work logs and scheduling-only dependencies are disposable and may be lost. Canonical task definitions, synchronized completion and evidence remain recoverable from Git.

A fully manual lane edits `tasks.md` directly without creating `execution.md`. Enabling Beads later materializes both checked and unchecked tasks. A repository using the execution lane can still inspect and archive its last synchronized Git state when Beads is unavailable, although live claims and unsynchronized work cannot be inspected.

Alternatives considered: making Beads the sole owner of task completion would make a fresh Git clone insufficient for delivery verification; mirroring every live claim into Git would create needless churn; one bead per whole change would simplify synchronization but prevent fine-grained parallel agent execution.

### 8. The orchestration CLI validates and routes instead of generating meaning

A deterministic `product-pipeline` CLI provides:

- `init`: inspect an existing OpenSpec repository and perform explicit initial setup using only devShell-provided tools and sources;
- `sync-integrations`: idempotently materialize or update pinned skill bundles through scoped native integration commands, symlinks or copies, with versioned manifests and drift checks;
- `status [--json] [--execution]`: derive the combined product backlog and Git delivery state, optionally adding live Beads readiness and claims;
- `route <topic-or-change>`: print the next upstream skill or CLI operation without invoking a model;
- `handoff`: validate a completed discovery-to-intent or intent-to-engineering handoff and its confirmed structural links;
- `sync-execution <change> [--check|--rebuild]`: materialize, synchronize, check or rebuild the Beads task projection;
- `check-bead-links`: optionally inspect source-bead transfers without mutating either system;
- `verify-delivery <change>`: check synchronized task completion, archive evidence and delivery metadata;
- `validate` and `reconcile [--check]`: inspect all canonical links and rebuild Git-derived projections, or only report drift;
- `export`: emit deterministic JSONL with provenance.

The CLI does not conduct interviews, invent product wording, select solutions, generate engineering plans or make semantic task edits in Beads. Humans or agent skills author semantic content through upstream workflows. The orchestrator uses OpenSpec JSON, ProductSpec read/validation commands and documented OpenResearch/Beads CLI surfaces with contract fixtures. Core Git reconciliation never requires a live external service.

Structured results remain `ok`, `needs_confirmation`, `blocked` and `error`. No general plugin framework is introduced: upstream CLIs and out-of-process stage adapters are sufficient extension seams.

### 9. Canonical ownership ends at artifacts; product views are rebuildable

| Information | Canonical owner |
| --- | --- |
| Raw idea, research question and discovery verdict | Spec Kit assessment |
| Reviewed scholarly or experimental synthesis | Spec Kit assessment or OpenSpec change |
| Current committed product intent | ProductSpec |
| Intent drift and consequential revisions | ProductSpec Decision Trace |
| Engineering approach, requirement deltas, task definitions and correctness dependencies | OpenSpec change and canonical specs |
| Unconfirmed AI defect reports and triage | Beads until transfer |
| Live task scheduling, claims, assignees and unsynchronized work logs | Beads execution projection |
| Synchronized task completion and durable execution receipts | OpenSpec `tasks.md` and managed `execution.md` |
| Actual delivered outcome and delivery evidence | Archived OpenSpec proposal |
| Optional agent execution receipt | ProductSpec Agent Run |

`ROADMAP.md` and a separate topic database are not introduced. Product backlog/status, `CHANGELOG.md` and JSONL are deterministic Git-derived projections. The product backlog includes open assessments, undelivered ProductSpecs and active OpenSpec changes; Beads readiness and claims appear only in the optional execution view.

`CHANGELOG.md` is generated under `Unreleased` from confirmed archived delivery records and archive dates. It contains no invented historical entries. Human-edited canonical artifacts are never rebuilt wholesale.

### 10. Delivery verification separates execution completion from product outcomes

For `advances`, archive records delivered evidence and leaves the ProductSpec eligible for further OpenSpec changes. For `completes`, every in-scope ProductSpec acceptance criterion needs linked evidence. Evidence may come from an Agent Run, synchronized execution receipts, human-reviewed tests, pull requests or other durable artifacts; an agent runtime is never required.

The execution lane archives only after every canonical task is checked, its execution receipt matches the current task hash and no unresolved task/revision conflict remains. The manual lane archives from checked tasks and equivalent human evidence. Neither path requires a live Beads query once Git is synchronized.

If implementation changed intent, the contributor must either update implementation or revise ProductSpec with a Decision Trace and review affected OpenSpec and Beads links before completion. Post-launch success metrics remain outcome measurements and never block implementation archive.

Direct `openspec archive` remains possible. Reconciliation reports an archived user-facing change with no confirmed delivered outcome instead of inventing a release note or silently marking its ProductSpec complete.

### 11. Reconciliation repairs projections, not product decisions

Core reconciliation scans assessments, ProductSpecs, optional traces/runs, active and archived OpenSpec changes, synchronized execution receipts and delivery metadata. It:

- derives stages and detects duplicate or ambiguous identities;
- checks frozen assessments, handoff links and pinned revisions;
- reports stale intent, task-hash drift, missing evidence and conflicting human edits;
- rebuilds Git-derived backlog, changelog and JSONL deterministically;
- performs no semantic rewriting of assessments, ProductSpecs, OpenSpec proposals or task definitions.

Repeated core runs over unchanged Git inputs are byte-identical no-ops. Live execution synchronization is an explicit separate operation because Beads Dolt history is not fetched by a normal Git clone and `.beads/issues.jsonl` is not its canonical store.

Optional `check-bead-links` reports open accepted bugs without a Git handoff, missing or ambiguous `moved` destinations, abandoned destinations whose source bead needs reopening, duplicate handoffs and reopened bugs linked to delivered fixes. It never auto-creates artifacts, closes issues or rewrites intent.

### 12. OpenViking and viewers are downstream consumers

The JSONL export contains stable `id`, `kind`, `source_path`, `source_revision`, `content_sha256`, `topic`, `change`, `status`, `audience`, `text` and typed `links`. It covers discovery, committed research evidence, ProductSpec, traces, OpenSpec, synchronized execution receipts and delivery artifacts using the same validated inventory as the human projections.

Live OpenResearch projects, Beads claims and unsynchronized work logs are not exported as canonical records. Source bug IDs and execution bead IDs are provenance references inside committed artifacts.

OpenViking may index this export and return evidence with provenance. It cannot directly mutate canonical files; a suggested change must re-enter through the appropriate human or agent workflow. Indexes and provider cursors can be deleted and rebuilt from content hashes.

`productspec serve` is available for its read-only ProductSpec view, while `product-pipeline status` covers the Git lifecycle and `status --execution` adds live coordination. Neither a graphical viewer nor a running OpenViking service is required for local lifecycle operations.

### 13. Agent hosts execute stages but never own transitions

Portable Spec Kit, ProductSpec and OpenSpec skills provide semantic workflows. OpenResearch skills guide evidence production, while thin project-owned Beads skills restrict execution beads to canonical OpenSpec tasks and source bugs to intake. Agents call `sync-execution` rather than editing both task systems independently.

The same human commands work without an agent, and CI does not invoke an LLM. Generic Beads onboarding that replaces Markdown task tracking is not installed: `bd setup opencode` and equivalent managed agent profiles conflict with canonical OpenSpec tasks. `orx install-skills` is not used as an implicit global installer.

Pi and OpenCode need no custom lifecycle extension beyond their normal skill/CLI support; the selected agent is launched from the devShell and uses its pinned tools. OpenHands may later act as an optional executor or viewer. Its conversations, Automation state and memory remain auxiliary evidence, never lifecycle truth. OpenHands integration is not part of the initial implementation.

### 14. Dependency compatibility and devShell distribution are explicit contracts

A pinned `llm-agents.nix` input supplies `openresearch`, `beads`, `spec-kit` and `openspec` for each supported system. `devShells.<system>.default` combines those packages with `product-pipeline`, a project-owned `@productspec/parser` package, Node.js, Python and pinned upstream skill sources under store-backed share directories. The ProductSpec format, parser and all upstream CLI contracts are pinned and tested independently of package attribute names.

After Nix has realized the declared dependencies, entering the shell performs no `npx` installation, additional network-dependent setup or repository mutation. `product-pipeline init` calls `sync-integrations` explicitly. Native installers are used only when their scope matches project-local integration; symlinks or copies cover sources whose installer normally writes global agent configuration. Store-specific symlinks remain local, while repositories that track generated integrations use synchronized copies.

Beads storage initialization and remote Dolt synchronization are explicit opt-in operations. Embedded mode is the supported initial execution path; no Dolt server or cloud service is required. Synchronization never runs automatically on shell entry and never installs generic Beads agent instructions.

Agents launched from the devShell invoke `orx`, `bd`, `productspec`, `specify` and `openspec` from `PATH`, not package-downloading commands. A documented non-Nix installation path uses the same pinned versions.

Contract fixtures cover upstream artifact layouts, JSON envelopes, task metadata and synchronization envelopes. Network retrieval and real Dolt remotes are optional smoke paths, not build-cheap checks. Unsupported versions fail with an actionable diagnostic before any mutation.

## Risks / Trade-offs

- **Multiple upstream toolchains increase setup and version risk** → Pin one `llm-agents.nix` revision plus the separate ProductSpec package, provide one development shell and test their contracts; keep direct/manual OpenSpec lanes lightweight.
- **ProductSpec `0.1` permits breaking changes before `1.0`** → Pin the parser and format, run conformance fixtures on upgrades and reject unsupported versions.
- **Assessment and ProductSpec can appear duplicative** → Freeze assessment after `go`; only ProductSpec changes afterward.
- **OpenResearch is not a general customer or market-research corpus** → Use it for scholarly and experimental evidence while the assessment owns broader research questions and synthesis.
- **External research artifacts may not be portable** → Commit reviewed synthesis, source identifiers and selected supporting evidence rather than local database paths.
- **Intent changes while engineering or execution is in flight** → Detect stale revision pins and task hashes, invalidate unstarted beads and require explicit scope review for claimed work.
- **OpenSpec and Beads task state can drift** → Use stable identities, content hashes, three-way synchronization, whole-change preflight and atomic Git writes; never silently resolve incompatible edits.
- **All tasks may become ready simultaneously** → Declare correctness dependencies explicitly with `depends on:`; do not infer them from checklist order.
- **Beads Dolt history is outside normal Git review and clone** → Synchronize completion and evidence into Git, use embedded mode initially and support projection rebuild from the last synchronized state.
- **Loss of Beads loses unsynchronized claims and work logs** → Treat them as disposable live coordination, synchronize completed work promptly and never use them as sole delivery evidence.
- **Structural validation can certify a weak product decision** → Require human confirmation for committed intent and delivery; never treat parser success as product-quality evidence.
- **Agent Run could become an accidental requirement** → Accept equivalent human and synchronized execution evidence and test a fully manual archive path.
- **Generic Beads onboarding can replace OpenSpec task conventions** → Install only scoped project-owned routing skills and forbid generic task-management profiles.
- **Direct upstream commands bypass orchestration** → Reconcile durable artifacts, check execution drift explicitly and report unresolved semantic gaps without guessing.
- **Derived memory becomes stale or overconfident** → Rebuild from deterministic exports and return source revisions as evidence only.
- **Node.js is now a real dependency** → Declare it in the reproducible development environment instead of hiding it behind global npm state.
- **Upstream skills may assume global installation or invocation** → Package their sources, route agents to local binaries and verify that shell entry and integration sync perform no runtime package installation or global mutation.

## Migration Plan

1. Pin `llm-agents.nix` and ProductSpec, build the devShell and store-backed skill bundles, and establish assessment/ProductSpec/OpenSpec/OpenResearch/Beads contract fixtures.
2. Implement inventory, routing, handoff validation, research provenance and revision checks without changing existing roadmap content.
3. Implement bug-intake transfer and fine-grained execution materialization with stable task identities, dependency mapping, hash checks and fake-CLI contract tests.
4. Add three-way execution synchronization, managed receipts, projection rebuild and interrupted/conflicting-edit recovery.
5. Add delivery verification, deterministic changelog/backlog projections and JSONL export for synchronized Git state.
6. Convert useful `ROADMAP.md` topics into assessment intake records with original wording and source links; move unique technical constraints to the relevant assessment research or OpenSpec artifact, then remove the roadmap.
7. Backfill ProductSpec links for active changes only when intent and revision are unambiguous; leave other legacy changes on the direct lane. Enable Beads execution per change rather than importing legacy tasks into a second backlog wholesale.
8. Install portable routing skills, update contributor and consumer documentation, and verify equivalent human, agent-execution and recovery flows.

Rollback is a Git revert plus deletion and optional rebuild of the Beads execution projection. Canonical task definitions, synchronized completion and delivery evidence remain reviewable files; no lifecycle database is required to read the last synchronized state.
