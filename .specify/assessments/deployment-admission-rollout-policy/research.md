# Research: Deployment admission and rollout policy

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `R12. Deployment admission and rollout policy` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Next: operate safely** — establish security/contribution processes, safe rollout policy, flexible credentials and operational visibility. This is migration context, not a release commitment.
- **Research state:** Open. The policy composition, lock protocol and failure semantics require a coherent design before implementation.

## Technical constraints to preserve

- Unify CI deploy and timer-driven update decisions in a composable target-side policy. Separate acquisition/staging from activation/reboot so a closed maintenance window need not block safe downloads.
- Built-in predicates must include time windows with explicit timezone/DST semantics, runner idleness, required systemd unit health/inactivity, and load/disk thresholds. Add bounded Prometheus-query and custom-executable predicates for site-specific conditions.
- Provide a conservative preset: healthy target, drained runner and activation inside a maintenance window.
- Mandatory predicate errors, stale metrics and hook timeouts fail closed; optional predicates must be explicit. Record decision reasons and support dry-run/explain mode.
- Custom hooks need fixed argv, an unprivileged sandbox, output limits and a timeout. Supply secrets through credentials, never command arguments.
- An idle check alone is racy. Pair it with a target-side admission lock and runner drain/lease so no new job starts between check and activation. The same lock must arbitrate CI and timer-driven updates.
- Emergency override must be explicit, authenticated and auditable, and must not disable signature verification or post-activation health checks.
- Test cross-midnight/DST boundaries, active-job arrival races, stale Grafana or Prometheus data, hook timeout, lock loss and policy behavior during rollback.
- Completion requires mutually exclusive CI/timer activation, closure of the idle-check race, and an actionable journal/audit record for every denial or override.
- Every new option and behavior needs pure-eval coverage; safety-critical update paths also need failure-injection VM coverage.

## Open research questions

1. Which predicate interface preserves mandatory/optional semantics, bounded evaluation and explainable decisions?
2. Which lock and runner lease protocol closes job-arrival races across both CI and timer-driven updates?
3. How should acquisition continue while activation is denied, including during rollback, stale-data and lock-loss scenarios?

## Evidence to collect

Model the shared admission lock before implementing predicates. Exercise the listed boundary and race cases, including override audits and failure-closed behavior. Keep target-side safety policy independent from fleet orchestration in A2 while exposing decision reasons to R10.
