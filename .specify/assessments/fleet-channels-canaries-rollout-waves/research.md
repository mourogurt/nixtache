# Research: Fleet channels, canaries and rollout waves

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `A2. Fleet channels, canaries and rollout waves` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Then: scale the ecosystem** — add supply-chain artifacts, more CI targets, public documentation and fleet rollout mechanisms. This is migration context, not a release commitment.
- **Research state:** Open. Fleet orchestration must not become the owner of local target safety.

## Technical constraints to preserve

- Add target tags/channels and bounded rollout waves: canary → early adopters → stable fleet.
- Base pause criteria on R10 health and rollback signals.
- Treat Colmena's tag selection as a useful NixOS deployment analogue.
- Keep fleet orchestration separate from target-side safety policy so offline targets cannot indefinitely block safe local recovery.
- Consume the release/compatibility policy from A5 when assigning channels and rollout compatibility.

## Open research questions

1. Which tag/channel model supports bounded canary, early-adopter and stable waves without coupling orchestration to local admission?
2. Which R10 health and rollback signals pause a wave, and how are pause decisions bounded?
3. How do offline targets retain safe local recovery without blocking fleet progress indefinitely?

## External reference

- [Colmena](https://github.com/nix-community/colmena)
