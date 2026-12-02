---
name: product-pipeline-bug-transfer
description: Transfer accepted Beads source bugs into canonical discovery or OpenSpec work.
---
# Source-bug transfer

Keep unconfirmed AI defect intake, reproduction and deduplication in Beads bugs. For accepted work, first add `Source bead: beads:<id>` and durable `Reproduction` context to exactly one assessment or proposal. Then run `product-pipeline handoff bead <id> discovery:<topic>|openspec:<change> --confirm`. This closes the source with a `moved` reason. Do not create Beads features or epics as a parallel accepted-work backlog. Use `check-bead-links` for read-only diagnostics; reopen an abandoned destination's source for triage.
