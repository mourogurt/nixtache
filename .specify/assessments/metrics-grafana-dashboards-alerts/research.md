# Research: Metrics, Grafana dashboards and alerts

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `R10. Metrics, Grafana dashboards and alerts` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Next: operate safely** — establish security/contribution processes, safe rollout policy, flexible credentials and operational visibility. This is migration context, not a release commitment.
- **Research state:** Open. Metric names, privacy boundaries and actionable alert thresholds need validation.

## Technical constraints to preserve

- Add an optional NixOS observability module containing Prometheus exporters, curated Grafana dashboards and alert rules as code.
- Cover build/deploy outcome and duration, active runner jobs, policy denials, current/pending OTA version, boot assessment and rollback count, cache bytes, hit/miss and upstream latency, disk pressure, and signing-credential expiry.
- Export only key identifiers and expiry, never secret values or credentialed URLs. Bound label cardinality and document target-label privacy.
- Alert on repeated rollback, stale updates, persistent policy starvation, low space, cache unavailability and approaching signing-key expiry.
- Test scrape configuration, dashboard JSON and representative alert expressions.
- Completion means a consumer can import one module and obtain working scrape configuration, dashboards and actionable alerts without manually discovering unit names or metric labels.

## Open research questions

1. Which existing CI and target events can supply the metrics without introducing another operational source of truth?
2. What label schema bounds cardinality and protects target privacy while remaining operationally useful?
3. Which thresholds and expressions make rollback, starvation, staleness, capacity and key-expiry alerts actionable rather than noisy?

## Evidence to collect

Exercise module import through working scrape configuration, dashboard JSON and representative alert tests. Include explicit negative checks for secret values, credentialed URLs and unbounded/private labels. Record how R9 can consume these events and metrics instead of deriving a parallel status model.
