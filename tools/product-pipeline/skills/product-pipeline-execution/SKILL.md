---
name: product-pipeline-execution
description: Claim and synchronize Beads projections of canonical OpenSpec tasks.
---
# Canonical task execution

Enter the execution lane explicitly with `product-pipeline sync-execution <change>`. Find work using `bd ready` and claim it with `bd update <id> --claim`. Read the linked OpenSpec task and requirements as the authoritative contract; never edit task meaning in a bead or create another engineering plan. Add only explicit `depends on:` correctness dependencies in `tasks.md`; Beads may hold scheduling-only edges. Close with durable commit, test or review evidence, then run `sync-execution` instead of editing checkboxes yourself. Use `--check` for drift and `--rebuild` after projection loss.
