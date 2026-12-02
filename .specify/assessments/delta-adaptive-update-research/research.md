# Research: Delta and adaptive update research

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `R6. Delta and adaptive update research` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Explore / later** — make UI and backend investments from measured requirements; verify mature state machines. This is migration context, not a release commitment.
- **Research state:** Open. This is a benchmark/ADR spike, not a backend migration.

## Technical constraints to preserve

- The current `systemd-sysupdate` model transfers whole partitions, files or trees. Direct Nix closure transfer already avoids unchanged store paths, but changed NARs still transfer as whole units.
- Measure download bytes, server storage, target CPU/IO, installation time, interrupted-download recovery and signature-verification cost for representative small and large upgrades.
- Compare staying on sysupdate, RAUC streaming with adaptive `block-hash-index`, and OSTree object replication/static deltas.
- A sysupdate chunk-seeded acquisition prototype is warranted only if it preserves atomic installation and verification.
- RAUC evaluation must include reuse of blocks from either slot without requiring a specific source version, comparison with casync/desync, and CMS/PKI, image format, hooks, bootloader and operational migration costs.
- OSTree is an architectural comparison, not a drop-in NixOS backend; switching would substantially change deployment and state semantics.
- A backend switch requires measured benefits and equivalent or stronger rollback, power-loss, key-rollover and recovery tests. Prefer arbitrary-source upgrades over maintaining every pairwise delta.
- Do not switch OTA backends solely for a bandwidth feature. Keep research separate from any later backend-migration implementation, and do not let the spike destabilise the existing sysupdate route.
- Completion is an ADR with reproducible benchmarks and a go/no-go decision; implementation belongs to a separate change.

## Open research questions

1. Which representative small and large upgrades make the byte, storage, CPU/IO and latency comparison reproducible?
2. Can chunk-seeded acquisition preserve sysupdate's atomicity and verification contract?
3. Do measured RAUC or OSTree benefits justify their state, migration and operational costs?

## External references

- [systemd-sysupdate](https://www.freedesktop.org/software/systemd/man/latest/systemd-sysupdate.html)
- [RAUC adaptive updates](https://rauc.readthedocs.io/en/stable/advanced.html#adaptive-updates)
- [RAUC casync comparison](https://rauc.readthedocs.io/en/stable/advanced.html#casync-vs-rauc-built-in-streaming-adaptive-updates)
- [OSTree atomic upgrades](https://ostreedev.github.io/ostree/atomic-upgrades/)
- [OSTree static deltas](https://ostreedev.github.io/ostree/copying-deltas/)
