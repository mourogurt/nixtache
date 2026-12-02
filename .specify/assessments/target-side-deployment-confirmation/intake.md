# Assessment intake: A1. Target-side deployment confirmation

- **Source provenance:** `ROADMAP.md` section `A1. Target-side deployment confirmation` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

### A1. Target-side deployment confirmation

Borrow the useful part of deploy-rs "magic rollback": after direct activation,
the target rolls back unless the deployer confirms connectivity and required
health within a bounded interval. This covers the case where activation
succeeds locally but networking or SSH is lost before CI can observe it.
Integrate it with R12 locking and existing `criticalUnits` checks rather than
creating a second rollback mechanism.

Reference: [deploy-rs](https://github.com/serokell/deploy-rs).
