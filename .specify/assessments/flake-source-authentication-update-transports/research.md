# Research: Flake source authentication and update transports

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `R1.2. Flake source authentication and update transports` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Next: operate safely** — establish security/contribution processes, safe rollout policy, flexible credentials and operational visibility. This is migration context, not a release commitment.
- **Research state:** Open. No transport has been selected as a replacement for another.

## Technical constraints to preserve

- Replace the implicit assumption that private flakes require SSH keys with one per-source authentication contract shared by CI, documentation generation and host auto-update.
- Support and test anonymous HTTPS, private HTTPS with short-lived tokens, existing SSH keys, and SSH certificates issued by a trusted CA. Local/offline mirrors must be an explicit transport, not an accidental caching side effect.
- Keep three privileges separate: reading flake inputs, writing lock-file commits and signing those commits. Provider-specific app/installation tokens may adapt the common contract but must not become global credentials.
- Deliver runtime credentials through protected files or systemd credentials. Redact credentials from URLs, process arguments, logs, artifacts and error reports. TLS verification and SSH host-key/CA verification remain mandatory.
- Define token renewal, expiry, revocation and offline behavior for both one-shot CI jobs and long-lived host services. Cover nested private inputs, cached and uncached revisions, and non-fast-forward update pushes.
- Discovery should start with a transport/decision matrix and an HTTPS-token prototype, then prototype SSH certificates. SSH remains supported; this topic does not force migration away from it.
- The same public/private source matrix must pass for `nix-check`, docs, lock updates and host auto-update on at least HTTPS-token and SSH backends, with no credential leakage in failure logs.

## Open research questions

1. What common source contract can represent anonymous, token, key and certificate authentication without merging their privileges?
2. How do short-lived token renewal and revocation differ between one-shot CI and persistent host services?
3. Which nested-input, cache, offline-mirror and non-fast-forward scenarios expose transport-specific behavior?

## Evidence to collect

Build a transport/decision matrix covering authentication, verification, credential delivery, renewal, offline behavior and privilege separation. Prototype HTTPS tokens before SSH certificates, while retaining existing SSH as a control backend. Failure-log inspection is part of the evidence, not an optional hardening pass.
