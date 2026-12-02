# Assessment intake: R6. Delta and adaptive update research

- **Source provenance:** `ROADMAP.md` section `R6. Delta and adaptive update research` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

## R6. Delta and adaptive update research

Start with a benchmark/ADR spike, not a backend migration. The current
`systemd-sysupdate` model transfers whole partitions, files or trees; direct
Nix closure transfer already avoids unchanged store paths but still transfers
changed NARs as whole units.

Measure download bytes, server storage, target CPU/IO, installation time,
interrupted-download recovery and signature-verification cost for representative
small and large upgrades. Compare:

1. **Stay on sysupdate:** prototype chunk-seeded acquisition only if it can
   preserve sysupdate's atomic installation and verification contract.
2. **RAUC streaming + adaptive `block-hash-index`:** reuse blocks from either
   slot without requiring a specific source version; also compare
   casync/desync. Account for CMS/PKI, image format, hooks, bootloader and
   operational migration costs.
3. **OSTree object replication/static deltas:** use as an architectural
   comparison, not as a drop-in NixOS backend. A switch would change deployment
   and state semantics substantially.

A backend switch is justified only by measured benefits and equivalent or
stronger rollback, power-loss, key-rollover and recovery tests. Arbitrary-source
upgrades are preferred over maintaining every pairwise delta.

**Done when:** an ADR contains reproducible benchmarks and a go/no-go decision.
Implementation is a separate change; the spike alone must not destabilise the
existing sysupdate route.

References: [systemd-sysupdate](https://www.freedesktop.org/software/systemd/man/latest/systemd-sysupdate.html),
[RAUC adaptive updates](https://rauc.readthedocs.io/en/stable/advanced.html#adaptive-updates),
[RAUC casync comparison](https://rauc.readthedocs.io/en/stable/advanced.html#casync-vs-rauc-built-in-streaming-adaptive-updates),
[OSTree atomic upgrades](https://ostreedev.github.io/ostree/atomic-upgrades/),
[OSTree static deltas](https://ostreedev.github.io/ostree/copying-deltas/).
