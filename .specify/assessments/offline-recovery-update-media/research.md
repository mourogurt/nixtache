# Research: Offline recovery and update media

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `A4. Offline recovery and update media` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Explore / later** — make UI and backend investments from measured requirements; verify mature state machines. This is migration context, not a release commitment.
- **Research state:** Open. Offline installation must preserve the online trust contract.

## Technical constraints to preserve

- Support an audited export path for a signed update plus its manifest, public trust and SBOM to removable/local media, followed by installation without internet access.
- Document recovery from full cache/storage, unavailable Vault and a failed slot.
- Power-loss and wrong-media tests are mandatory.
- Offline mode must never become a signature-verification bypass.
- As a safety-critical update path, every new option and behavior needs pure-eval coverage, with failure-injection VM coverage for recovery and installation behavior.

## Open research questions

1. Which audited media bundle and inventory binds the signed update, manifest, public trust and SBOM together?
2. How should installation detect wrong media and retain recovery through power loss or a failed slot?
3. Which recovery procedures address full cache/storage and unavailable Vault without weakening verification?

## Evidence to collect

Exercise the full export-to-offline-install path with explicit trust verification. Include wrong-media, power-loss, full-storage/cache, Vault-outage and failed-slot scenarios. The audit record must identify the exported artifact and trust inputs without requiring network recovery.
