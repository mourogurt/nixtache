# Assessment intake: R1. Vault Agent provider and signing-key rotation

- **Source provenance:** `ROADMAP.md` section `R1. Vault Agent provider and signing-key rotation` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

## R1. Vault Agent provider and signing-key rotation

Introduce a secrets provider abstraction with a concrete `vault-agent`
implementation, then add a safe rollover protocol for OTA manifest signing
keys.

- Use Vault Agent for auto-auth, token/lease renewal and atomic template
  rendering. Materialise secrets with runtime-only permissions and wire
  template changes to explicit reload/restart behavior. Never place secret
  values in the Nix store, command lines, logs or generated documentation.
- Populate `services.nixtache.secrets.vars` without forcing existing modules to
  abandon their backend-agnostic secret-path options. Define least-privilege
  Vault policies per consumer and key purpose.
- Treat key rotation as a trust-protocol change, not merely a file refresh:
  distribute the new public key first, trust old and new keys during an
  overlap, switch signing, verify the fleet, and only then remove the old
  trust. Include emergency revocation and a tested rollback procedure.
- Do not assume Vault Transit output can directly replace the existing
  OpenPGP detached signatures consumed by `systemd-sysupdate`. The design must
  choose and prove either an OpenPGP-compatible signing adapter/key-delivery
  flow or a deliberate signature-format migration. Vault Agent manages local
  authentication and secret delivery; Vault/operator policy owns rotation.
- Test normal rotation, devices still running old slots, interrupted
  publication, expired/revoked keys, Vault outage and stale templates. A Vault
  outage must not invalidate already installed systems or weaken signature
  verification.

**Done when:** an old device can roll forward through two consecutive key
generations without a trust gap, emergency revocation has a documented and
tested path, and no private key appears in persistent world-readable state.

References: [Vault Agent](https://developer.hashicorp.com/vault/docs/agent-and-proxy/agent),
[Vault Transit](https://developer.hashicorp.com/vault/docs/secrets/transit),
[RAUC PKI and rollover patterns](https://rauc.readthedocs.io/en/stable/advanced.html#security).
