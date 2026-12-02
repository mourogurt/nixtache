# Assessment intake: R11. Formal verification of update processes

- **Source provenance:** `ROADMAP.md` section `R11. Formal verification of update processes` at pre-migration commit `8d1e248`.
- **Discovery state:** Open. This migrated idea is not committed product intent or an OpenSpec delivery proposal.

## Original roadmap wording

## R11. Formal verification of update processes

Model focused state machines after R2 and R12 stabilise: direct activation and
confirmation/rollback; A/B acquire/stage/cutover/boot-assessment/recovery; and
deployment admission with windows, locks and retries.

Choose TLA+/PlusCal or an equivalent model checker in the design. Check safety
properties such as never deleting the running slot, never installing an
unverified manifest, always retaining a recovery generation, never rebooting
when a mandatory predicate denies admission, and never allowing two activation
owners. Define liveness assumptions explicitly rather than claiming fairness
that systemd/networks do not provide.

Connect model traces to executable VM/fault-injection scenarios so model drift
is visible. This is verification of nixtache protocols, not a claim to verify
all of NixOS, systemd or consumer configuration.

**Done when:** CI checks the models, at least one non-trivial fault scenario is
covered both by model trace and VM test, and each proved property names its
assumptions and implementation counterpart.
