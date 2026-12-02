# Assessment intake: R12. Deployment admission and rollout policy

- **Source provenance:** `ROADMAP.md` section `R12. Deployment admission and rollout policy` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

## R12. Deployment admission and rollout policy

Unify CI deploy and timer-driven update decisions in a composable, target-side
policy. Separate acquisition/staging from activation/reboot so a closed
maintenance window does not necessarily prevent safe downloads.

Built-in predicates should include time windows with explicit timezone/DST
semantics, runner idleness, required systemd unit health/inactivity, load and
disk thresholds. Add bounded Prometheus-query and custom-executable predicates
for site-specific conditions. Provide a conservative preset: healthy target,
runner drained, and activation inside a maintenance window.

- Mandatory predicate errors, stale metrics and hook timeouts fail closed;
  optional predicates are explicit. Record decision reasons and support a
  dry-run/explain mode.
- Custom hooks use fixed argv, an unprivileged sandbox, output limits and a
  timeout. Secrets are supplied through credentials, never command arguments.
- An idle check alone is racy: pair it with a target-side admission lock and a
  runner drain/lease so no new job can start between the check and activation.
  The same lock must arbitrate CI and timer-driven updates.
- Make emergency override explicit, authenticated and auditable; it must not
  disable signature verification or post-activation health checks.
- Test cross-midnight/DST boundaries, active-job arrival races, stale Grafana or
  Prometheus data, hook timeout, lock loss and policy behavior during rollback.

**Done when:** conflicting CI/timer deploys cannot activate concurrently, a new
runner job cannot slip through the idle-check race, and every denial or
override has an actionable journal/audit record.
