# Assessment intake: A5. Release, compatibility and state-migration policy

- **Source provenance:** `ROADMAP.md` section `A5. Release, compatibility and state-migration policy` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

### A5. Release, compatibility and state-migration policy

Define supported nixpkgs/Nix/systemd combinations, release tagging and notes,
option deprecation/migration rules, and rollback compatibility for persistent
state. A/B rollback must not silently depend on newer data schemas, filesystem
feature flags or one-way migrations. Versioned documentation in R8 and fleet
channels in A2 consume this policy.
