# Assessment intake: R10. Metrics, Grafana dashboards and alerts

- **Source provenance:** `ROADMAP.md` section `R10. Metrics, Grafana dashboards and alerts` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

## R10. Metrics, Grafana dashboards and alerts

Add an optional NixOS observability module with Prometheus exporters, curated
Grafana dashboards and alert rules as code.

Cover build/deploy outcome and duration, active runner jobs, policy denials,
current/pending OTA version, boot assessment and rollback count, cache bytes,
hit/miss and upstream latency, disk pressure, and signing-credential expiry.
Export key identifiers/expiry only, never secret values or credentialed URLs.
Bound label cardinality and document target-label privacy.

Alert on repeated rollback, stale updates, persistent policy starvation, low
space, cache unavailability and approaching signing-key expiry. Test scrape
configuration, dashboard JSON and representative alert expressions.

**Done when:** a consumer can import one module and obtain working scrape
configuration, dashboards and actionable alerts without manually discovering
unit names or metric labels.
