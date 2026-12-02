# Research: Release, compatibility and state-migration policy

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `A5. Release, compatibility and state-migration policy` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Then: scale the ecosystem** — add supply-chain artifacts, more CI targets, public documentation and fleet rollout mechanisms. This is migration context, not a release commitment.
- **Research state:** Open. Compatibility guarantees and migration limits need definition before dependent versioning and fleet channels.

## Technical and policy constraints to preserve

- Define supported nixpkgs/Nix/systemd combinations, release tagging and notes, option deprecation/migration rules, and rollback compatibility for persistent state.
- A/B rollback must not silently depend on newer data schemas, filesystem feature flags or one-way migrations.
- Versioned documentation in R8 consumes this policy; fleet channels in A2 also consume it.
- State-migration and rollback claims need tests covering compatibility in both directions where rollback is promised.

## Open research questions

1. Which nixpkgs/Nix/systemd combinations can the project test and support credibly?
2. What release tags, notes and option deprecation/migration periods provide an actionable compatibility contract?
3. How will persistent-state schema and filesystem-feature changes be gated so A/B rollback never encounters an unsupported one-way migration?
4. Which parts of this policy must be available before R8 versioning and A2 channel rollout?

## Evidence to collect

Create a compatibility matrix tied to actual test coverage, then define release and deprecation rules around it. Review persistent-state and filesystem changes for rollback safety, including explicit rejection or migration procedures where backward compatibility cannot be guaranteed.
