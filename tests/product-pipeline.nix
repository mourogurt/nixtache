{ nixpkgs, system, productPipeline, productspec, openresearch, beads, specKit, openspec }:

let
  pkgs = nixpkgs.legacyPackages.${system};
in
pkgs.runCommand "product-pipeline-tests"
  {
    nativeBuildInputs = [ pkgs.python3 pkgs.git pkgs.jq productPipeline productspec openresearch beads specKit openspec ];
    PYTHONPATH = "${../tools/product-pipeline}";
    PRODUCT_PIPELINE_TEST_PACKAGE_ROOT = "${../tools/product-pipeline}";
  }
  ''
    set -euo pipefail
    export HOME="$TMPDIR/home"
    exec > >(tee "$out") 2>&1

    echo "=== product-pipeline unit and contract fixtures ==="
    cp -r ${./product-pipeline} "$TMPDIR/unit-tests"
    chmod -R u+w "$TMPDIR/unit-tests"
    patchShebangs "$TMPDIR/unit-tests/fixtures/bin"
    python3 -m unittest discover -s "$TMPDIR/unit-tests" -p 'test_*.py' -v

    echo "=== pinned native CLI installation in a disposable OpenSpec fixture ==="
    fixture="$TMPDIR/native-fixture"
    mkdir -p "$HOME" "$fixture"
    cd "$fixture"
    git init -q
    openspec init . --tools none --no-animation --no-copilot-cloud
    test -f openspec/config.yaml
    product-pipeline --root "$fixture" init
    product-pipeline --root "$fixture" status --json
    productspec init example.product-spec.md
    productspec validate example.product-spec.md --json | grep -q '"valid": true'
    orx --version | grep -q '0.2.27'
    bd --version | grep -q '1.3.4'
    specify --version | grep -q '1.4.5'
    openspec --version | grep -q '2.2.0'
    product-pipeline --version | grep -q '0.1.0'
    test -f .product-pipeline/integrations.json
    test -f .opencode/skills/product-pipeline-execution/SKILL.md
    echo "ok native fixture and pinned versions"

    echo "=== real embedded Beads execution and bug-transfer smoke ==="
    export BD_JSON_ENVELOPE=1
    mkdir -p openspec/changes/smoke
    cat > openspec/changes/smoke/proposal.md <<'EOF'
  # Proposal
  - Product spec: none
  - Changelog: none
  EOF
    cat > openspec/changes/smoke/tasks.md <<'EOF'
  # Tasks
  - [ ] 1.1 First native task.
  - [ ] 1.2 Second native task. depends on: 1.1
  EOF
    bd init --skip-agents --skip-hooks --non-interactive --prefix smoke
    product-pipeline --root "$fixture" sync-execution smoke
    bd ready --json > ready.json
    test "$(jq '.data | length' ready.json)" = "1"
    first="$(jq -r '.data[0].id' ready.json)"
    bd update "$first" --claim
    bd close "$first" --reason commit:abcdef1
    product-pipeline --root "$fixture" sync-execution smoke
    bd ready --json > ready.json
    second="$(jq -r '.data[0].id' ready.json)"
    bd update "$second" --claim
    bd close "$second" --reason commit:abcdef2
    product-pipeline --root "$fixture" sync-execution smoke
    product-pipeline --root "$fixture" verify-delivery smoke

    source_bug="$(bd create 'Native smoke source bug' --type bug --silent)"
    mkdir -p openspec/changes/native-bug-fix
    cat > openspec/changes/native-bug-fix/proposal.md <<EOF
  # Proposal
  - Product spec: none
  - Changelog: fixed
  - Proposed outcome: Native smoke defect remains fixed.
  - Source bead: beads:$source_bug
  - Reproduction: Run the native embedded smoke fixture.
  EOF
    cat > openspec/changes/native-bug-fix/tasks.md <<'EOF'
  # Tasks
  - [x] 1.1 Preserve the transferred defect reproduction.
  EOF
    product-pipeline --root "$fixture" handoff bead "$source_bug" openspec:native-bug-fix --confirm
    product-pipeline --root "$fixture" check-bead-links

    rm -rf .beads
    bd init --skip-agents --skip-hooks --non-interactive --prefix smoke
    product-pipeline --root "$fixture" sync-execution smoke --rebuild
    bd list --all --json > rebuilt.json
    test "$(jq '[.data[] | select(.metadata["product_pipeline.change"] == "smoke" and .status == "closed")] | length' rebuilt.json)" = "2"
    echo "ok real embedded execution, bug transfer and rebuild"

    echo "=== all product-pipeline scenarios passed ==="
  ''
