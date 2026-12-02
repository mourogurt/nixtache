---
name: product-pipeline-intent
description: Validate and revise committed ProductSpec intent.
---
# Product intent

Use the upstream `productspec` CLI for structural validation, acceptance criteria, Decision Traces, optional Agent Runs, handoffs and the read-only viewer. Keep the assessment slug, filename stem and topic identity aligned. Record consequential intent changes in a Decision Trace and review every OpenSpec and execution pin. `product-pipeline validate --upstream` and `verify-delivery` supplement rather than replace upstream validation. Pending success metrics do not block implementation archive.
