# Research: Target-side deployment confirmation

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `A1. Target-side deployment confirmation` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Next: operate safely** — establish security/contribution processes, safe rollout policy, flexible credentials and operational visibility. This is migration context, not a release commitment.
- **Research state:** Open. Confirmation must extend existing rollback behavior rather than create a parallel mechanism.

## Technical constraints to preserve

- Borrow the useful part of deploy-rs “magic rollback”: after direct activation, roll back unless the deployer confirms connectivity and required health within a bounded interval.
- Cover the case where activation succeeds locally but networking or SSH is lost before CI can observe it.
- Integrate with R12 locking and existing `criticalUnits` checks rather than creating a second rollback mechanism.
- As a safety-critical update path, confirmation and rollback require pure-eval option/behavior coverage plus failure-injection VM coverage.

## Open research questions

1. Which bounded confirmation protocol distinguishes lost connectivity from a healthy activation that CI simply has not observed yet?
2. How should R12 admission ownership remain held or released across activation, confirmation and rollback?
3. How can existing `criticalUnits` health checks participate without duplicating rollback policy?

## External reference

- [deploy-rs](https://github.com/serokell/deploy-rs)
