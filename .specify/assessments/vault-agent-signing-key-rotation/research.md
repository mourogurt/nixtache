# Research: Vault Agent provider and signing-key rotation

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `R1. Vault Agent provider and signing-key rotation` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Next: operate safely** — establish security/contribution processes, safe rollout policy, flexible credentials and operational visibility. This is migration context, not a release commitment.
- **Research state:** Open. Provider integration and trust rollover require separate discovery and delivery decomposition.

## Technical constraints to preserve

- Introduce a backend-neutral secrets provider abstraction with a concrete `vault-agent` implementation. Vault Agent must handle auto-auth, token/lease renewal and atomic template rendering. Secret files need runtime-only permissions, and template changes must trigger explicit reload or restart behavior.
- Private key material and other secret values must never enter the Nix store, command lines, logs, generated documentation or persistent world-readable state.
- Populate `services.nixtache.secrets.vars` without forcing existing modules to abandon backend-agnostic secret-path options. Vault policies must be least-privilege and separated by consumer and key purpose.
- Signing-key rotation is a trust protocol: publish the new public key, trust old and new keys during overlap, switch signing, verify the fleet, and only then remove old trust. Emergency revocation and tested rollback are required.
- Vault Transit output cannot be assumed to replace the OpenPGP detached signatures consumed by `systemd-sysupdate`. Discovery must choose and prove either an OpenPGP-compatible signing adapter/key-delivery flow or a deliberate signature-format migration. Vault Agent owns local authentication and secret delivery; Vault/operator policy owns rotation.
- Tests must cover normal rotation, devices on old slots, interrupted publication, expired/revoked keys, Vault outage and stale templates. A Vault outage must neither invalidate installed systems nor weaken signature verification.
- Evidence for completion is an old device rolling through two consecutive key generations without a trust gap, a documented and tested emergency-revocation path, and no private key in persistent world-readable state.
- Do not implement provider integration and trust rollover as one monolithic change. Every new option and behavior needs pure-eval coverage; safety-critical update paths also need failure-injection VM coverage. Reuse maintained protocols and tools where their trust and state models fit.

## Legacy stabilization gate

The stale R2 status table is intentionally not migrated; active task status remains in OpenSpec. Its unique gate remains relevant to this topic. `ROADMAP.md` section `R2. Complete the active OpenSpec changes` at pre-migration commit `8d1e248` stated:

> **Exit gate:** all tasks are complete, strict OpenSpec validation and
> `nix flake check --show-trace --all-systems` pass, required live workflows and
> the full KVM matrix pass, and each change is archived with its deltas synced.
> New OTA work depends especially on the A/B recovery and signing-credential
> parts of `server-ab-migration-prep`.

This is a dependency constraint, not a migrated task list or a new assessment.

## Open research questions

1. Which provider interface supports Vault Agent without leaking backend-specific paths into existing modules?
2. Which OpenPGP-compatible adapter or signature migration can be proved against `systemd-sysupdate` without weakening verification?
3. How are overlap, revocation, rollback and fleet verification represented as separately deliverable protocol steps?

## External references

- [Vault Agent](https://developer.hashicorp.com/vault/docs/agent-and-proxy/agent)
- [Vault Transit](https://developer.hashicorp.com/vault/docs/secrets/transit)
- [RAUC PKI and rollover patterns](https://rauc.readthedocs.io/en/stable/advanced.html#security)
