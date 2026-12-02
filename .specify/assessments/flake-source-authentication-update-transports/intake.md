# Assessment intake: R1.2. Flake source authentication and update transports

- **Source provenance:** `ROADMAP.md` section `R1.2. Flake source authentication and update transports` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

## R1.2. Flake source authentication and update transports

Replace the implicit "private flakes require SSH keys" assumption with a
per-source authentication contract shared by CI, docs generation and host
auto-update.

- Support and test anonymous HTTPS, private HTTPS with short-lived tokens,
  existing SSH keys, and SSH certificates issued by a trusted CA. Evaluate
  local/offline mirrors as an explicit transport rather than an accidental
  side effect of caching.
- Keep three privileges separate: reading flake inputs, writing lock-file
  commits, and signing those commits. Provider-specific app/installation
  tokens can be adapters over the common contract, not global credentials.
- Deliver runtime credentials through protected files or systemd credentials;
  redact them from URLs, process arguments, logs, artifacts and error reports.
  TLS verification and SSH host-key/CA verification remain mandatory.
- Define token renewal, expiry, revocation and offline behavior for both
  one-shot CI jobs and long-lived host services. Cover nested private inputs,
  cached versus uncached revisions and non-fast-forward update pushes.
- Start with a transport/decision matrix and an HTTPS-token prototype, then
  prototype SSH certificates. Preserve SSH as a supported backend rather than
  forcing a migration.

**Done when:** the same public/private source matrix passes for `nix-check`,
docs, lock updates and host auto-update on at least HTTPS-token and SSH
backends, with no credential leakage in failure logs.
