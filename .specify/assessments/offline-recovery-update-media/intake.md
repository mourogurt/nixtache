# Assessment intake: A4. Offline recovery and update media

- **Source provenance:** `ROADMAP.md` section `A4. Offline recovery and update media` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

### A4. Offline recovery and update media

Support an audited path for exporting a signed update plus its manifest, public
trust and SBOM to removable/local media, then installing without internet.
Document recovery from full cache/storage, unavailable Vault and a failed
slot. Power-loss and wrong-media tests are mandatory; offline mode must not
become a signature-verification bypass.
