---
name: product-pipeline-discovery
description: Route Spec Kit assessment discovery into a confirmed ProductSpec handoff.
---
# Discovery handoff

Use the upstream Spec Kit `assess` workflow only for intake, research, problem, concept and decision. Do not enter Spec Kit SDD. A `go` verdict may proceed; `needs-clarification` remains open and `kill` creates no committed intent. Create the same-topic ProductSpec through the pinned `productspec` CLI, preserve initial assessment links and freeze markers, then run `product-pipeline handoff discovery <topic> --confirm` only after human review. Later intent changes belong to ProductSpec and its Decision Trace.
