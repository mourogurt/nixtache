# Assessment intake: A2. Fleet channels, canaries and rollout waves

- **Source provenance:** `ROADMAP.md` section `A2. Fleet channels, canaries and rollout waves` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

### A2. Fleet channels, canaries and rollout waves

Add target tags/channels and bounded rollout waves: canary → early adopters →
stable fleet, with pause criteria based on R10 health and rollback signals.
Colmena's tag selection is a useful NixOS deployment analogue. Keep fleet
orchestration separate from the target-side safety policy so offline targets
cannot block safe local recovery indefinitely.

Reference: [Colmena](https://github.com/nix-community/colmena).
