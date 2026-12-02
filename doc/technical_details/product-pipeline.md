# Product lifecycle pipeline

The repository lifecycle separates discovery, committed product intent,
engineering, live execution and delivered outcomes. Canonical requirements:
[`openspec/specs/docs/spec.md`](../../openspec/specs/docs/spec.md).
`product-pipeline` validates links and rebuilds projections; it does not invent
product wording, engineering plans or implementation evidence.

## Ownership and artifact layout

| Information | Canonical owner |
|---|---|
| Raw idea, research question, problem, concept and verdict | Spec Kit `assess` assessment under `.specify/assessments/<topic>/` |
| Reviewed scholarly or experimental synthesis | Assessment `research.md`, or an OpenSpec artifact when evidence belongs to engineering |
| Current committed product intent and acceptance criteria | `<topic>.product-spec.md` (ProductSpec format `0.1`) |
| Consequential intent changes | ProductSpec Decision Trace |
| Engineering approach, requirement deltas, task wording and correctness dependencies | OpenSpec change |
| Unconfirmed AI defect reports and triage | Beads `bug` records |
| Live readiness, scheduling-only edges, claims, assignees and work logs | Beads execution projection |
| Synchronized completion and durable execution evidence | OpenSpec `tasks.md` and managed `execution.md` |
| Actual delivered outcome and archive evidence | Archived OpenSpec proposal |
| Derived status, changelog and retrieval memory | Rebuildable outputs, never canonical inputs |

The assessment slug and ProductSpec filename stem are the same `topic`.
OpenSpec changes have independent IDs and pin the ProductSpec path and revision.
Several changes may advance one ProductSpec. A direct change declares
`Product spec: none` and can use either the manual or Beads lane.

## Reproducible toolchain

`llm-agents.nix` is locked in `flake.lock` and supplies OpenResearch (`orx`),
Beads (`bd`), Spec Kit (`specify`, including the `assess` extension) and
OpenSpec. The project packages `@productspec/parser` 0.27.0 separately because
it owns that npm package pin. Node.js 22.20 or newer (required by OpenSpec),
Python 3.11 or newer and the ProductSpec parser are declared shell dependencies.
ProductSpec format `0.1` is the only accepted intent format.

```bash
nix develop
orx --version
bd --version
specify --version
openspec --version
product-pipeline --version
productspec --help
```

The shell has no setup `shellHook`: entering it does not access the network,
install npm packages, edit the checkout or initialize a tracker. The binaries
come from `PATH`; do not substitute `npx`, global npm packages, `orx
install-skills` or `bd setup opencode`.

For a fresh disposable repository:

```bash
mkdir /tmp/product-pipeline-demo
cd /tmp/product-pipeline-demo
git init
openspec init . --tools none --no-animation --no-copilot-cloud
product-pipeline init
product-pipeline status --json
```

`init` requires an existing `openspec/config.yaml`. It performs the same
explicit integration synchronization as `product-pipeline sync-integrations`,
writes versioned manifests under `.product-pipeline/`, and materializes scoped
skills only under `.opencode/skills/` and `.pi/skills/`. Repeating it is a
no-op when inputs are unchanged. `sync-integrations --check` reports file or
toolchain drift without writing. Store-backed upstream skill sources are copied
without changing their semantic workflows. Generic Beads task-management
profiles and global agent configuration are outside the synchronization scope.

Beads uses embedded mode. Initialize its local storage explicitly with `bd init
--skip-agents` only in a repository opting into intake or execution; no Dolt
server is needed. Remote Dolt synchronization is a separate operator decision.

The equivalent non-Nix installation uses the same pins. With Node.js >=22.20,
Python >=3.11 and `uv` already present, install into explicit user/tool prefixes
rather than resolving unpinned packages:

```bash
npm install --prefix "$HOME/.local/share/nixtache-toolchain" \
  @beads/bd@1.3.4 @fission-ai/openspec@2.2.0 @productspec/parser@0.27.0
uv tool install specify-cli==1.4.5
curl --proto '=https' --tlsv1.2 -LsSf \
  https://github.com/alphaXiv/OpenResearch/releases/download/v0.2.27/openresearch-cli-installer.sh | sh
```

Add the npm prefix's `node_modules/.bin` directory and OpenResearch's
`${CARGO_HOME:-$HOME/.cargo}/bin` to `PATH`, then run the same version commands
and `python3 -m unittest discover -s tests/product-pipeline -v` from this source
checkout. The upstream OpenResearch installer is version-specific; do not replace
it with an unversioned download. On an upgrade, run all contract fixtures before
changing the pins; malformed and unsupported envelopes must fail before
mutation.

## Discovery and research evidence

Use upstream Spec Kit `assess` for `intake.md`, optional `research.md`,
`problem.md`, `concept.md` and `decision.md`. The decision records `Verdict:
go`, `needs-clarification` or `kill`. A raw idea does not need acceptance
criteria or success metrics. Only `go` can hand off. `kill` remains a rejected
discovery record and creates no ProductSpec or OpenSpec change.

OpenResearch is optional. Use one-shot commands such as:

```bash
orx discover openalex "adaptive update block hash index"
orx paper 10.1234/example
```

A human or agent reviews results and writes `## Reviewed synthesis` and `##
Source provenance` in `research.md`. Record conclusions, relevant contrary
evidence, confidence and portable DOI, arXiv, OpenAlex, PMID or HTTPS source
identifiers. A large report may be committed and referenced as `Supporting
file: <repository-relative-path>`. Local OpenResearch projects, SQLite files,
chats, run state, temporary paths and database locations are not valid
provenance. Deleting the research workspace therefore does not affect routing,
validation, export or archive.

Create the same-topic `<topic>.product-spec.md` with `productspec init` and edit
its semantic content through the upstream ProductSpec workflow. Add an initial
`## Related Artifacts` entry of type `other` whose repository-relative `url` is
`.specify/assessments/<topic>/decision.md`. Validate it with `productspec
validate <path> --json`. After human review, run:

```bash
product-pipeline handoff discovery <topic> --confirm
```

The command preflights the verdict and upstream structure, then atomically adds
the ProductSpec link, confirmation and semantic assessment hash. Repeating it
is a no-op. Editing a frozen assessment is rejected. New evidence that changes
intent instead updates ProductSpec and its Decision Trace; it never rewrites
the historical assessment.

`productspec serve <repository> --port 4317` is a read-only intent viewer. It
can be stopped without affecting canonical lifecycle operations.

## Engineering handoff and direct changes

Use upstream OpenSpec to author the proposal, requirement deltas and tasks.
Mapped proposals carry this metadata in `proposal.md`:

```markdown
- Product spec: specs/example.product-spec.md
- Product spec revision: 1
- Delivery effect: advances
- Changelog: added
```

`Delivery effect` is `advances` or `completes`. Valid independent changelog
classes are `added`, `changed`, `fixed`, `removed`, `security` and `none`.
Optional `Source bead: beads:<id>` and `Reproduction: ...` retain a defect's
origin. Validate the reviewed handoff with:

```bash
product-pipeline handoff engineering <change> --confirm
product-pipeline validate --upstream
```

A stale ProductSpec pin blocks delivery until a human reviews scope and
explicitly re-pins the proposal. A linked Decision Trace records why intent
changed; it does not silently repair stale pins. Multiple changes may pin one
topic and revision with independent delivery effects.

For small, internal or unplanned work, use:

```markdown
- Product spec: none
- Changelog: fixed
- Proposed outcome: Users can retry an interrupted update safely.
```

An unmapped user-facing proposal needs `Proposed outcome`; archive separately
requires its confirmed `Delivered outcome`. An internal change can use
`Changelog: none` without entering discovery.

Use `product-pipeline route <topic-or-change>` to print the next native
operation. `product-pipeline status [--json]` derives open assessments,
undelivered intent, active changes and blockers from Git artifacts. Neither
command needs a roadmap, topic database, network, research service or live
Beads query.

## Source-bug intake and transfer

Beads bugs may hold unconfirmed AI observations, reproduction and
deduplication. Immediate fixes within the current change need no source bead.
Duplicate, non-reproducible and non-actionable reports close without a
destination. Accepted work first records exactly one durable destination:

- a product question goes to an assessment with `Source bead: beads:<id>` and
  `Reproduction` context;
- a defect against existing intent goes to an OpenSpec proposal with the same
  origin and reproduction fields.

After reviewing that destination, close the source through:

```bash
product-pipeline handoff bead <id> discovery:<topic> --confirm
product-pipeline handoff bead <id> openspec:<change> --confirm
```

The closure reason is `moved to discovery:<topic>` or `moved to
openspec:<change>`. Beads features and epics are not accepted-work backlogs.
Execution tasks materialized later are distinct from the source bug.
`product-pipeline check-bead-links` is read-only: it reports accepted bugs left
open, missing or ambiguous moved destinations, and reopened reports linked to
delivery. If a destination is abandoned without resolving the report, reopen
the source for triage; diagnostics never create artifacts or rewrite intent.

## Canonical tasks and Beads execution

OpenSpec `tasks.md` owns task meaning. Stable identity is
`<change-id>/<task-id>`. Declare correctness dependencies only with a suffix:

```markdown
- [ ] 1.1 Implement the parser.
- [ ] 1.2 Verify the parser. depends on: 1.1
```

Checklist order alone creates no dependency. Scheduling-only edges may be added
in Beads and are not exported into Git.

Materialize a change explicitly:

```bash
product-pipeline sync-execution <change>
product-pipeline status --execution --json
bd ready
bd update <bead-id> --claim
```

Each task maps to one Beads `task`. Its `spec_id` points to the
repository-relative canonical task; namespaced metadata contains the stable
identity, task hash, ProductSpec path and pinned revision. Canonical `blocks`
edges come only from `depends on:`. The bead title is a refreshable snapshot,
not a second engineering definition.

Agents read OpenSpec, execute one claimed task and close its bead with durable
commit, test or review references. They do not independently edit OpenSpec
checkboxes in this lane. Live claims, assignees, work logs and extra scheduling
edges stay in Beads.

`sync-execution` performs a three-way comparison of canonical hashes, live bead
state and managed `execution.md` receipts. After whole-change preflight, closed
bead completion and evidence update `tasks.md` and `execution.md` together.
Changed, removed or re-pinned tasks with claimed or closed beads report a scope
conflict and cause no Git mutation. Unclaimed open snapshots refresh only when
synchronization is invoked explicitly. A closed bead without durable evidence
is also a conflict, not implicit delivery.

```bash
product-pipeline sync-execution <change> --check
product-pipeline sync-execution <change> --rebuild
```

`--check` performs no writes. `--rebuild` recreates missing projection records
from canonical tasks and receipts: checked tasks are closed and unchecked tasks
are open. Unsynchronized claims, work logs and scheduling-only dependencies may
be lost. A manually checked change can enter Beads later without a previous
projection. If Beads is unavailable, Git status, export and delivery
verification still use the last synchronized receipts; only the optional live
execution view reports the tracker as unavailable.

If synchronization is interrupted, rerun it. Managed files are rendered before
replacement and restored if a multi-file write fails. Incompatible semantic
edits require human reconciliation rather than automatic conflict resolution.

## Delivery verification and archive

Before archive, every canonical task must be checked. In the execution lane,
each task needs a current receipt with matching task hash, pinned intent
revision, bead identity and evidence. The manual lane needs equivalent
human-reviewed `Delivery evidence` in the proposal. An Agent Run is optional;
`productspec validate-run` and `validate-trace` validate those upstream receipt
formats when present. Neither an agent runtime nor a live Beads query is
required after synchronization.

```bash
product-pipeline verify-delivery <change>
openspec archive <change>
product-pipeline reconcile
```

For `advances`, evidence covers the delivered scope and ProductSpec remains
open for later changes. For `completes`, evidence text must name every in-scope
acceptance criterion ID, for example `AC-1: tests/update-recovery.log`.
Post-launch success metrics remain outcome measurements and do not block
archive. If actual implementation diverged, change the implementation or revise
ProductSpec with a Decision Trace and review all pins; never copy the proposed
outcome over the confirmed result automatically.

A user-facing archive records:

```markdown
- Delivered outcome: Users can retry an interrupted update safely.
- Archive date: 2026-12-01

## Delivery evidence

- AC-1: tests/update-recovery.log
- review: https://example.invalid/review/123
```

Direct `openspec archive` remains possible. Reconciliation reports missing
outcomes, dates, evidence or stale receipts instead of inventing them.

## Git-derived projections and recovery

`product-pipeline validate` performs no writes. `product-pipeline reconcile`
preflights all canonical links and atomically rebuilds:

- `.product-pipeline/backlog.md` — combined product and engineering status;
- `CHANGELOG.md` — dated `Unreleased` entries from confirmed archived
  `Delivered outcome` records, independently classified and deduplicated by
  change identity;
- `.product-pipeline/export.jsonl` — deterministic provenance-bearing records.

`reconcile --check` reports drift without writing. Existing non-managed human
content is never overwritten. Repeated reconciliation over unchanged artifacts
is byte-identical. Native upstream commands and manual edits are supported:
reconcile the durable files afterward and resolve reported semantic gaps
explicitly. The orchestrator never rewrites assessment, ProductSpec, proposal or
task meaning.

## JSONL export and OpenViking

`product-pipeline export` writes JSONL to stdout; `--output
<repository-relative-path>` selects a file. Records have stable IDs, kind,
source path and revision, SHA-256 content hash, topic/change status, audience,
text and typed links. They cover discovery, committed research, ProductSpec,
Decision Traces, OpenSpec, synchronized receipts and delivery artifacts. Live
claims, unsynchronized work logs and OpenResearch runtime state are excluded.
Export never mutates canonical artifacts.

With a pinned OpenViking 0.5.7 service configured, run:

```bash
export OPENVIKING_URL=http://127.0.0.1:1933
# Set OPENVIKING_API_KEY when the local service requires authentication.
product-pipeline openviking-sync
product-pipeline openviking-sync --rebuild
```

The client renders one Markdown resource below the dedicated
`viking://resources/product-pipeline` directory with the stable child URI
`viking://resources/product-pipeline/product-pipeline.md`. Every record retains
its stable ID, `source_path`, `source_revision`, `content_sha256` and typed links
alongside the canonical text. It reads the embedded export revision through
`/api/v1/content/read` and skips an unchanged ingestion. Changed content uses
`/api/v1/resources/temp_upload` followed by `/api/v1/resources` with the exact
target, strict parsing and synchronous completion; a returned asynchronous task
is polled to `completed`. `--rebuild` first deletes that dedicated resource
through `/api/v1/resources` and then reimports it. Repeating synchronization
refreshes the same target rather than creating duplicates.

For a real-service smoke test, start OpenViking 0.5.7 locally, export before and
after synchronization, use `ov find` plus `ov read` to verify source references,
and run `openviking-sync --rebuild`. Compare both canonical exports byte-for-byte.
The service's retrieval URI is auxiliary; provenance inside the ingested record
is the link back to Git. OpenViking cannot write canonical artifacts; suggested
intent changes re-enter through ProductSpec. Stop OpenViking and repeat `status`,
`validate`, `verify-delivery` and `export` to verify the trust boundary.

## Portable agent smoke flows

The six scoped `product-pipeline-*` skills route research, discovery, intent,
OpenSpec, source-bug transfer and execution. They leave upstream semantic skills
unmodified. From `nix develop`, launch OpenCode or Pi normally in the repository
and ask it to use the relevant scoped skill. A successful route invokes only
pinned CLIs; a blocked route returns diagnostics without a lifecycle write; an
interrupted execution route is recovered by `sync-execution` and `reconcile`.
No LLM is invoked by CI or required for the equivalent human commands.
