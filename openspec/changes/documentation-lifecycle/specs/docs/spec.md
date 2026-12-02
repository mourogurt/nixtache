# Spec Delta

## ADDED Requirements

### Requirement: Discovery is distinct from committed product intent

The lifecycle SHALL maintain raw ideas, research, problem shaping and solution assessment separately from committed ProductSpec intent. A raw idea SHALL NOT require completed acceptance criteria or success metrics before discovery concludes.

#### Scenario: Idea is captured

- **WHEN** a contributor captures an idea without a chosen solution
- **THEN** an assessment is created with a stable topic slug and no OpenSpec delivery commitment

#### Scenario: Idea is rejected during discovery

- **WHEN** an assessment concludes with `kill`
- **THEN** the verdict and rationale remain in the discovery record and no committed ProductSpec or OpenSpec change is created

### Requirement: Discovery verdict controls the ProductSpec handoff

Only a `go` verdict SHALL permit committed ProductSpec authoring. After the handoff, the assessment SHALL remain a frozen discovery record; subsequent intent changes SHALL occur in ProductSpec and its Decision Trace.

#### Scenario: Assessment needs clarification

- **WHEN** an assessment concludes with `needs-clarification`
- **THEN** it remains editable and no committed ProductSpec handoff is accepted

#### Scenario: Intent changes after a successful handoff

- **WHEN** evidence changes intent after a `go` handoff
- **THEN** ProductSpec or its Decision Trace changes while the original assessment remains unchanged

### Requirement: External research supplies evidence with committed synthesis

The lifecycle MAY use OpenResearch for scholarly literature, reproductions and experiments. A canonical assessment or OpenSpec artifact SHALL contain the reviewed synthesis and portable source provenance needed to interpret that evidence. OpenResearch projects, databases, chats, run state and local artifact paths SHALL NOT be required for lifecycle routing, validation, delivery verification or recovery.

#### Scenario: Literature informs discovery

- **WHEN** OpenResearch literature or experiment results inform an assessment
- **THEN** the assessment records reviewed conclusions, contrary evidence where relevant and source identifiers or durable supporting files instead of relying on an OpenResearch workspace

#### Scenario: External research workspace is unavailable

- **WHEN** an OpenResearch workspace is deleted or unavailable after its evidence has been committed
- **THEN** discovery, engineering, export and archive continue from the canonical artifacts

#### Scenario: New evidence arrives after discovery handoff

- **WHEN** new OpenResearch evidence changes product intent after the assessment is frozen
- **THEN** ProductSpec and its Decision Trace record the intent change and affected OpenSpec and execution links require review

### Requirement: ProductSpec identity and revisions are traceable to OpenSpec

The assessment slug and ProductSpec filename stem SHALL identify the same topic. Every mapped OpenSpec proposal SHALL pin a ProductSpec path and revision, and several OpenSpec changes MAY deliver one ProductSpec sequentially.

#### Scenario: Second change delivers part of one intent

- **WHEN** two OpenSpec changes reference the same ProductSpec
- **THEN** both retain independent change identities and explicit delivery effects for that topic

#### Scenario: ProductSpec advances beyond a proposal

- **WHEN** a ProductSpec revision changes after an OpenSpec proposal pins it
- **THEN** reconciliation reports the stale pin and requires explicit scope review before completion

### Requirement: Direct OpenSpec changes remain supported

A proposal SHALL be allowed to declare `product_spec: none` for small, internal or unplanned work. This declaration SHALL NOT suppress an independently classified user-facing changelog entry. A direct change MAY use either the manual OpenSpec task lane or the Beads execution lane.

#### Scenario: Unplanned user-facing fix

- **WHEN** a direct OpenSpec fix has no ProductSpec but has a user-facing changelog classification
- **THEN** it remains eligible for delivery verification and the changelog without creating a discovery assessment

### Requirement: AI bug intake transfers accepted work to canonical artifacts

Beads MAY own unconfirmed AI-discovered defect reports, reproduction, deduplication and triage. Once a report is accepted as discovery or engineering work, the destination assessment or OpenSpec change SHALL retain its `beads:<id>` origin and sufficient reproduction context, and the source bead SHALL close with a `moved` reason identifying that destination. Beads features, epics and source bugs SHALL NOT become a parallel product or accepted-work backlog.

#### Scenario: Defect becomes a direct change

- **WHEN** triage accepts a defect against existing intent as a direct OpenSpec fix
- **THEN** the proposal retains the source bead and reproduction links and the source bead closes with `moved to openspec:<change>`

#### Scenario: Report exposes a product question

- **WHEN** triage finds that expected behavior is unclear or requires a product trade-off
- **THEN** an assessment owns the question and the source bead closes with `moved to discovery:<topic>`

#### Scenario: Destination is abandoned

- **WHEN** an assessment or change receiving a source bead is abandoned without resolving the report
- **THEN** the source bead may be reopened for triage and optional link diagnostics report the unresolved handoff

### Requirement: OpenSpec owns canonical execution task definitions

OpenSpec `tasks.md` SHALL own execution task wording and correctness dependencies. Each task SHALL have stable `<change-id>/<task-id>` identity. An optional `depends on: <task-id>, ...` suffix SHALL declare dependencies; checklist order alone SHALL NOT do so. Execution beads SHALL reference the canonical change, task identity, task hash and pinned intent revision, and SHALL NOT receive independent semantic edits.

#### Scenario: Tasks are materialized for agents

- **WHEN** a change enters the Beads execution lane
- **THEN** each canonical OpenSpec task produces one Beads task with its stable identity, current hash and declared blocking dependencies

#### Scenario: Checklist order has no explicit dependency

- **WHEN** two adjacent tasks have no `depends on:` declaration
- **THEN** checklist order alone does not prevent either task from becoming ready

#### Scenario: Claimed task definition changes

- **WHEN** a canonical task hash or pinned intent revision changes after its bead is claimed
- **THEN** synchronization reports a scope conflict and performs no automatic task mutation

### Requirement: Beads owns live execution coordination

For a materialized change, Beads SHALL own readiness, additional scheduling-only dependencies, atomic claims, assignees, in-progress state and unsynchronized agent work logs. Agents SHALL claim execution beads through the Beads CLI and read the linked OpenSpec task and requirements as the authoritative engineering contract. Agents in this lane SHALL NOT independently edit OpenSpec task checkboxes or create a second engineering plan in bead fields.

#### Scenario: Agent requests ready work

- **WHEN** an agent requests execution work
- **THEN** Beads exposes only unblocked and unclaimed materialized tasks with links to their canonical OpenSpec definitions

#### Scenario: Agent claims a task

- **WHEN** an agent atomically claims a bead
- **THEN** Beads records the assignee and in-progress state while the canonical task definition remains unchanged in Git

#### Scenario: Scheduling dependency is added

- **WHEN** an agent adds an execution-only blocking dependency between beads
- **THEN** it coordinates scheduling without becoming a ProductSpec requirement or OpenSpec correctness dependency

### Requirement: Execution completion synchronizes safely into Git

Execution synchronization SHALL compare canonical task hashes, live bead state and the last synchronized receipt. Completion SHALL atomically update the OpenSpec checkbox and managed `execution.md` receipt with task identity, bead ID, task hash and durable evidence. Conflicts SHALL produce no partial writes. Live claims and scheduling-only dependencies SHALL NOT enter canonical Git artifacts.

#### Scenario: Agent completes an execution bead

- **WHEN** an agent closes a bead with commit, test or review evidence and synchronization runs
- **THEN** the OpenSpec task becomes checked and its managed receipt records the bead identity, matching task hash and evidence references

#### Scenario: Git and Beads change incompatibly

- **WHEN** both the canonical task and its execution bead change incompatibly since the last synchronization
- **THEN** synchronization reports the exact conflict and leaves both Git-managed execution files unchanged

#### Scenario: Synchronization is interrupted

- **WHEN** execution synchronization is interrupted after preflight
- **THEN** a repeated run converges from complete managed files or reports drift without exposing partially updated task state

### Requirement: Execution projection is rebuildable and optional

The lifecycle SHALL support rebuilding Beads execution tasks from OpenSpec `tasks.md` and synchronized `execution.md` receipts. Checked tasks SHALL rebuild as closed execution records and unchecked tasks as open records. Unsynchronized claims, work logs and scheduling-only dependencies MAY be lost. A fully manual lane SHALL remain available without Beads, and Git inventory, export and delivery verification SHALL work from the last synchronized state when Beads is unavailable.

#### Scenario: Beads database is lost

- **WHEN** an execution projection is deleted and rebuilt from unchanged Git artifacts
- **THEN** canonical task definitions, checked completion and durable execution evidence are preserved

#### Scenario: Manual change later enables execution

- **WHEN** a change with manually checked and unchecked tasks enters the Beads lane
- **THEN** materialization preserves those completion states without requiring prior beads

#### Scenario: Beads is unavailable after synchronization

- **WHEN** all required execution completion and evidence are present in Git but live Beads cannot be queried
- **THEN** Git status, export and archive verification remain available and live execution details are reported only as unavailable auxiliary state

### Requirement: Backlog and status are derived projections

The lifecycle SHALL derive combined product backlog and Git delivery status from assessments, ProductSpecs, OpenSpec changes and synchronized execution receipts. It SHALL NOT require a canonical `ROADMAP.md`, separate topic database or live Beads state. Beads readiness, claims and assignees MAY appear in a separate optional execution view but SHALL NOT become a second product backlog.

#### Scenario: Reader inspects current work

- **WHEN** a contributor requests backlog or status
- **THEN** the view includes open assessments, undelivered ProductSpecs and active OpenSpec changes with their current blockers

#### Scenario: Reader inspects live execution

- **WHEN** a contributor requests the optional execution view
- **THEN** live Beads readiness, claims and assignees augment rather than replace the Git-derived product and delivery status

#### Scenario: Derived view is rebuilt

- **WHEN** derived views are deleted and regenerated from unchanged canonical artifacts
- **THEN** the regenerated content is byte-identical and no canonical artifact changes

### Requirement: Archive applies the declared delivery effect

Archive SHALL verify evidence against pinned intent and require every canonical task complete. Execution receipts SHALL match current task hashes with no unresolved drift; the manual lane SHALL provide equivalent evidence. `advances` SHALL leave ProductSpec open; `completes` SHALL require evidence for every in-scope acceptance criterion before closing delivery.

#### Scenario: Change advances an intent

- **WHEN** a mapped change with `advances` is archived with evidence for its delivered scope
- **THEN** the ProductSpec remains eligible for subsequent OpenSpec changes

#### Scenario: Execution receipt is stale

- **WHEN** a canonical task changed after its bead closed and its receipt still records the previous task hash
- **THEN** archive verification reports execution drift and does not treat that task as delivered

#### Scenario: Completion lacks acceptance evidence

- **WHEN** a change declares `completes` but an in-scope acceptance criterion has no evidence
- **THEN** archive verification reports the gap and does not claim the ProductSpec complete

### Requirement: Delivery evidence is host-neutral

Acceptance evidence MAY come from an Agent Run, synchronized Beads execution receipts or equivalent human-reviewed durable artifacts. An agent runtime SHALL NOT be required, a live tracker query SHALL NOT be required after synchronization, and post-launch success metrics SHALL NOT block implementation archive.

#### Scenario: Contributor archives without an agent

- **WHEN** a human supplies equivalent test or review evidence without an Agent Run
- **THEN** delivery verification evaluates that evidence on the same acceptance criteria

#### Scenario: Success metrics are not yet measurable

- **WHEN** all required build evidence exists but post-launch metrics are still pending
- **THEN** the change may archive while those metrics remain open outcome measurements

### Requirement: Changelog records confirmed delivered outcomes

`CHANGELOG.md` SHALL be derived from confirmed delivered outcomes in archived OpenSpec changes under `Unreleased`, with archive dates and independent classifications. Repeated reconciliation SHALL NOT duplicate entries.

#### Scenario: Delivered result differs from the proposal

- **WHEN** the confirmed delivered outcome materially differs from the original intent
- **THEN** the changelog uses the confirmed result and preserves the corresponding intent revision or drift decision

#### Scenario: Archived change is reconciled twice

- **WHEN** reconciliation processes the same archived change repeatedly
- **THEN** one changelog entry remains and subsequent runs are no-ops

### Requirement: Humans and agents share lifecycle operations and recovery

Every canonical lifecycle transition SHALL be available through human CLIs and portable agent workflows without a mandatory agent runtime. Agents MAY claim individual OpenSpec tasks through Beads while an equivalent manual task lane remains available. Reconciliation and explicit execution synchronization SHALL recover equivalent Git state after manual edits, native upstream commands, another harness or an interrupted run.

#### Scenario: Native tools bypass the orchestrator

- **WHEN** a contributor edits an assessment or runs native ProductSpec, OpenSpec or Beads commands directly
- **THEN** Git reconciliation or explicit execution synchronization reconstructs the same derived state or reports the precise unresolved semantic gap

#### Scenario: Reconciliation runs repeatedly

- **WHEN** unchanged artifacts are reconciled more than once
- **THEN** later runs produce no additional mutations or duplicate projections

### Requirement: Lifecycle mutations fail safely on ambiguity

Missing handoff confirmation, unresolved identity, stale revisions, task-hash drift, incompatible execution edits, missing metadata, unverified delivery and unsupported upstream formats SHALL produce actionable diagnostics without partial lifecycle mutation.

#### Scenario: Handoff lacks confirmation

- **WHEN** a structurally valid ProductSpec exists without the required human handoff confirmation
- **THEN** no engineering handoff is accepted as committed

#### Scenario: Upstream format is unsupported

- **WHEN** an artifact declares an unsupported ProductSpec or workflow format version
- **THEN** the operation names the unsupported version and performs no writes

### Requirement: Canonical artifacts expose provenance for derived memory

The lifecycle SHALL export discovery, committed research evidence, intent, engineering, synchronized execution and delivery artifacts as deterministic JSONL with stable identity, source provenance, content revisions and typed links. Live OpenResearch state, Beads claims and unsynchronized work logs SHALL NOT become canonical export records. OpenViking and other memory projections SHALL be rebuildable and SHALL NOT mutate canonical artifacts directly.

#### Scenario: Export is repeated

- **WHEN** unchanged artifacts are exported repeatedly
- **THEN** each run produces byte-identical records with stable source paths, revisions and content hashes

#### Scenario: Live claim changes without synchronization

- **WHEN** an agent claims a bead or adds an unsynchronized work log without changing canonical Git artifacts
- **THEN** the canonical export remains unchanged and the live detail is available only through the optional execution view

#### Scenario: Retrieval suggests an intent change

- **WHEN** an agent uses OpenViking retrieval as evidence for a product change
- **THEN** the evidence retains source provenance and canonical intent changes only through the confirmed ProductSpec workflow
