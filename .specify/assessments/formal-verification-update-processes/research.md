# Research: Formal verification of update processes

## Provenance and delivery context

- **Source provenance:** `ROADMAP.md` section `R11. Formal verification of update processes` at pre-migration commit `8d1e248`.
- **Historical delivery-stage hint:** **Explore / later** — make UI and backend investments from measured requirements; verify mature state machines. This is migration context, not a release commitment.
- **Research state:** Open. Modelling starts only after R2 and R12 stabilise.

## Technical constraints to preserve

- Model focused state machines for direct activation and confirmation/rollback; A/B acquire/stage/cutover/boot-assessment/recovery; and deployment admission with windows, locks and retries.
- Choose TLA+/PlusCal or an equivalent model checker during design.
- Check safety properties including: never delete the running slot; never install an unverified manifest; always retain a recovery generation; never reboot when a mandatory predicate denies admission; and never allow two activation owners.
- Define liveness assumptions explicitly. Do not claim fairness that systemd or networks do not provide.
- Connect model traces to executable VM/fault-injection scenarios so implementation drift is visible.
- Scope claims to nixtache protocols; this does not verify all of NixOS, systemd or consumer configuration.
- Completion requires CI-checked models, at least one non-trivial fault covered by both model trace and VM test, and assumptions plus implementation counterparts named for every proved property.
- Every new option and behavior needs pure-eval coverage; safety-critical update paths also need failure-injection VM coverage.

## Open research questions

1. Which checker best expresses the activation, admission and recovery models plus their explicit liveness assumptions?
2. What stable state abstractions and trace mappings will expose model/implementation drift?
3. Which non-trivial fault scenario gives meaningful cross-validation between model trace and VM execution?

## Evidence to collect

After the prerequisite protocols stabilise, define each property with its assumptions and implementation counterpart. Run the models in CI and pair at least one modelled fault with an executable VM/fault-injection scenario. Avoid claims beyond the scoped nixtache protocols.
