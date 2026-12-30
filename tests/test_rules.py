"""Unit tests for all built-in action-trim lint rules (AT001–AT008)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from action_trim.parser import parse_workflow
from action_trim.rules import ALL_RULES


def _run_rules(yaml_text: str, filename: str = "ci.yml", repo_root: Path | None = None) -> set[str]:
    doc = parse_workflow(Path(filename), raw_text=yaml_text, repo_root=repo_root)
    ids: set[str] = set()
    for rule in ALL_RULES:
        for finding in rule.check(doc):
            ids.add(finding.rule_id)
    return ids


class RulesTests(unittest.TestCase):
    def test_lean_workflow_has_zero_findings(self) -> None:
        wf = """\
name: CI
on:
  push:
    branches: [main]
    paths-ignore: ["**.md"]
  pull_request:
    paths-ignore: ["**.md"]

permissions:
  contents: read

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: "pip"
      - run: python3 -m unittest
"""
        self.assertEqual(_run_rules(wf), set())

    def test_bloated_workflow_triggers_expected_rules(self) -> None:
        wf = """\
name: CI
on: [push, pull_request]
jobs:
  build:
    runs-on: ${{ matrix.os }}
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, macos-latest]
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/setup-node@v4
        with:
          node-version: 20
      - run: npm test
"""
        triggered = _run_rules(wf)
        self.assertEqual(
            triggered,
            {"AT001", "AT002", "AT003", "AT004", "AT005", "AT006", "AT007", "AT008", "AT025"},
        )

    def test_deploy_workflow_skips_concurrency_auto_cancel(self) -> None:
        wf = """\
name: Production Deploy
on:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  deploy:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - run: echo deploy
"""
        triggered = _run_rules(wf, filename="deploy.yml")
        self.assertNotIn("AT001", triggered)

    def test_full_history_allowed_when_git_log_used(self) -> None:
        wf = """\
name: Changelog Check
on:
  pull_request:
    paths-ignore: ["**.md"]
permissions:
  contents: read
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
jobs:
  changelog:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - run: git log --oneline -n 10
"""
        triggered = _run_rules(wf)
        self.assertNotIn("AT007", triggered)

    def test_at003_detects_lockfile_for_autofix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
            wf = """\
name: Node CI
on:
  pull_request:
    paths-ignore: ["**.md"]
permissions:
  contents: read
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/setup-node@v4
        with:
          node-version: 20
"""
            doc = parse_workflow(root / ".github" / "workflows" / "ci.yml", raw_text=wf, repo_root=root)
            from action_trim.rules.at003_setup_cache import MissingSetupCacheRule

            findings = MissingSetupCacheRule().check(doc)
            self.assertEqual(len(findings), 1)
            self.assertIsNotNone(findings[0].fix)
            assert findings[0].fix is not None
            self.assertIn("cache: 'pnpm'", findings[0].fix.new_lines[0])

    def test_rules_at009_to_at012(self) -> None:
        wf = """\
name: Full Stack CI
on:
  pull_request:
    paths-ignore: ["**.md"]
permissions:
  contents: read
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
jobs:
  web:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v3
        with:
          persist-credentials: false
      - uses: actions/setup-node@v4
        with:
          node-version: 20
          cache: 'npm'
      - run: npm install
      - uses: actions/upload-artifact@v4
        with:
          name: dist
          path: dist/
      - uses: docker/build-push-action@v6
        with:
          context: .
"""
        triggered = _run_rules(wf)
        self.assertEqual(triggered, {"AT009", "AT010", "AT011", "AT012"})

    def test_thirteen_rules_marked_fixable_in_registry(self) -> None:
        self.assertEqual(len(ALL_RULES), 25)
        fixable_ids = sorted(rule.meta.rule_id for rule in ALL_RULES if rule.meta.fixable)
        self.assertEqual(
            fixable_ids,
            [
                "AT001",
                "AT002",
                "AT003",
                "AT006",
                "AT007",
                "AT009",
                "AT010",
                "AT011",
                "AT012",
                "AT013",
                "AT014",
                "AT016",
                "AT019",
            ],
        )

    def test_at009_skips_autofix_for_positional_package_install(self) -> None:
        wf = """\
name: CI
on:
  pull_request:
    paths-ignore: ["**.md"]
permissions:
  contents: read
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - run: npm install lodash
"""
        doc = parse_workflow(Path("ci.yml"), raw_text=wf)
        from action_trim.rules.at009_npm_ci import NpmInstallInCiRule

        findings = NpmInstallInCiRule().check(doc)
        self.assertEqual(len(findings), 1)
        self.assertIsNone(findings[0].fix)

    def test_at011_skips_sha_pinned_actions(self) -> None:
        wf = """\
name: CI
on:
  pull_request:
    paths-ignore: ["**.md"]
permissions:
  contents: read
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@a5ac7e51b41094c92402da3b24376905380afc29
        with:
          persist-credentials: false
"""
        self.assertEqual(_run_rules(wf), set())




class UvCacheRuleTests(unittest.TestCase):
    def test_preserves_explicit_settings(self):
        prefix = "on: pull_request\njobs:\n  test:\n    steps:\n      - uses: astral-sh/setup-uv@v6\n"
        for with_text in (
            "        with:\n          enable-cache: true\n",
            "        with:\n          enable-cache: false\n",
            "        with:\n          enable-cache: ${{ inputs.use-cache }}\n",
            "        with: {enable-cache: true}\n",
        ):
            self.assertNotIn("AT019", _run_rules(prefix + with_text))
        self.assertNotIn("AT019", _run_rules(prefix.replace("astral-sh/setup-uv", "actions/setup-python")))

    def test_missing_setting_fix_preserves_comments_and_is_idempotent(self):
        from action_trim.engine import audit_workflow_text
        from action_trim.fixer import apply_patches_to_text
        prefix = "on: pull_request\njobs:\n  test:\n    steps:\n      - uses: astral-sh/setup-uv@v6 # tool\n"
        for with_text in ("", "        with: # settings\n          version: 0.8 # pin\n"):
            with self.subTest(with_text=with_text):
                text = prefix + with_text + "      - run: uv sync\n"
                findings = [f for f in audit_workflow_text(text)[1] if f.rule_id == "AT019"]
                self.assertEqual(len(findings), 1)
                self.assertIsNotNone(findings[0].fix)
                updated = apply_patches_to_text(text, [findings[0].fix])
                self.assertIn("          enable-cache: true", updated)
                for line in text.splitlines():
                    self.assertIn(line, updated.splitlines())
                self.assertNotIn("AT019", _run_rules(updated))

    def test_inline_mapping_not_rewritten(self):
        from action_trim.engine import audit_workflow_text
        text = "on: pull_request\njobs:\n  test:\n    steps:\n      - uses: astral-sh/setup-uv@v6\n        with: {version: 0.8}\n"
        findings = [f for f in audit_workflow_text(text)[1] if f.rule_id == "AT019"]
        self.assertEqual(len(findings), 1)
        self.assertIsNone(findings[0].fix)
class RustCacheRuleTests(unittest.TestCase):
    def test_rust_commands_and_cache_guards(self):
        def workflow(steps):
            return "on: pull_request\njobs:\n  rust:\n    runs-on: ubuntu-latest\n    steps:\n" + steps
        for command in ("cargo build", "cargo test --all", "cargo +nightly clippy", "echo ready && cargo build"):
            with self.subTest(command=command):
                text = workflow("      - run: " + command + "\n")
                self.assertIn("AT017", _run_rules(text))
                for cache in ("Swatinem/rust-cache@v2", "actions/cache@v4", "actions/cache/restore@v4"):
                    self.assertNotIn("AT017", _run_rules(text + "      - uses: " + cache + "\n"))
        for command in ('echo "cargo build"', "cargo fmt", "echo ok # cargo test"):
            self.assertNotIn("AT017", _run_rules(workflow("      - run: " + command + "\n")))

    def test_cache_in_other_job_does_not_suppress_rust_job(self):
        text = """\
on: pull_request
jobs:
  first:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/cache@v4
  second:
    runs-on: ubuntu-latest
    steps:
      - run: |
          cargo build
          cargo test
"""
        from action_trim.engine import audit_workflow_text
        matches = [f for f in audit_workflow_text(text)[1] if f.rule_id == "AT017"]
        self.assertEqual(len(matches), 1)
        self.assertIn("second", matches[0].message)
class CacheRestoreKeysRuleTests(unittest.TestCase):
    def test_cache_restore_keys(self):
        def workflow(steps):
            return "on: pull_request\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n" + steps
        action = "      - uses: actions/cache@v4\n"
        self.assertIn("AT018", _run_rules(workflow(action + "        with:\n          key: exact\n")))
        self.assertNotIn("AT018", _run_rules(workflow(action + "        with:\n          restore-keys: |\n            prefix-\n")))
        self.assertNotIn("AT018", _run_rules(workflow(action + "        with: {restore-keys: prefix-}\n")))
        self.assertNotIn("AT018", _run_rules(workflow(action + "        with:\n          restore-keys: ''\n")))
        self.assertNotIn("AT018", _run_rules(workflow(action + "        with:\n          lookup-only: true\n")))
        self.assertNotIn("AT018", _run_rules(workflow(action + "        with: *CACHE\n")))
        self.assertIn("AT018", _run_rules(workflow(action.replace("cache@v4", "cache@v4.2.3"))))
        self.assertNotIn("AT018", _run_rules(workflow(action.replace("cache@v4", "cache/save@v4"))))
        self.assertNotIn("AT018", _run_rules(workflow(action.replace("cache@v4", "cache@v3"))))

    def test_finding_points_at_action_and_is_not_fixable(self):
        from action_trim.engine import audit_workflow_text
        text = "on: pull_request\njobs:\n  build:\n    steps:\n      - uses: actions/cache@v4\n"
        matches = [f for f in audit_workflow_text(text)[1] if f.rule_id == "AT018"]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].line, 5)
        self.assertIsNone(matches[0].fix)
class OversizedMatrixRuleTests(unittest.TestCase):
    def test_static_matrix_boundary_and_trigger(self):
        prefix = "on: pull_request\njobs:\n  test:\n    strategy:\n      matrix:\n"
        twelve = "        os: [ubuntu, macos, windows]\n        version: [1, 2, 3, 4]\n"
        fifteen = twelve.replace("1, 2, 3, 4", "1, 2, 3, 4, 5")
        self.assertNotIn("AT020", _run_rules(prefix + twelve))
        self.assertIn("AT020", _run_rules(prefix + fifteen))
        self.assertNotIn("AT020", _run_rules(prefix.replace("pull_request", "push") + fifteen))

    def test_block_axes_and_unknown_matrix(self):
        prefix = "on: [push, pull_request]\njobs:\n  test:\n    strategy:\n      matrix:\n"
        axes = "        os:\n          - ubuntu\n          - macos\n          - windows\n        version: [1, 2, 3, 4, 5]\n"
        from action_trim.engine import audit_workflow_text
        findings = [f for f in audit_workflow_text(prefix + axes)[1] if f.rule_id == "AT020"]
        self.assertEqual(len(findings), 1)
        self.assertIn("15 combinations", findings[0].message)
        self.assertNotIn("AT020", _run_rules(prefix + axes + "        exclude:\n          - os: ubuntu\n"))
        self.assertNotIn("AT020", _run_rules(prefix + "        os: ${{ fromJSON(inputs.os) }}\n"))


class CheckoutPersistCredentialsRuleTests(unittest.TestCase):
    def test_checkout_persist_credentials(self):
        def workflow(steps):
            return "on: pull_request\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n" + steps

        checkout = "      - uses: actions/checkout@v4\n"
        self.assertIn("AT025", _run_rules(workflow(checkout + "      - run: make test\n")))
        self.assertIn(
            "AT025",
            _run_rules(workflow(checkout + "        with:\n          persist-credentials: true\n")),
        )
        self.assertNotIn(
            "AT025",
            _run_rules(workflow(checkout + "        with:\n          persist-credentials: false\n")),
        )
        # Write-back jobs legitimately need the persisted credential.
        self.assertNotIn(
            "AT025",
            _run_rules(workflow(checkout + "      - run: git push origin HEAD:main\n")),
        )
        self.assertNotIn(
            "AT025",
            _run_rules(workflow(checkout + "      - uses: softprops/action-gh-release@v2\n")),
        )
        self.assertNotIn("AT025", _run_rules(workflow("      - uses: actions/setup-python@v5\n")))


if __name__ == "__main__":
    unittest.main()


class MutableRefRuleTests(unittest.TestCase):
    def test_mutable_third_party_action_refs(self):
        for ref in ("vendor/action@main", "vendor/action/subdir@master"):
            with self.subTest(ref=ref):
                self.assertIn("AT022", _run_rules("jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: " + ref + "\n"))

    def test_other_action_refs_not_flagged(self):
        for ref in ("./local", "docker://image:main", "vendor/action@v1", "vendor/action@" + "a" * 40, "actions/checkout@main"):
            with self.subTest(ref=ref):
                self.assertNotIn("AT022", _run_rules("jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: " + ref + "\n"))
class JvmCacheTests(unittest.TestCase):
    def test_missing_cache(self):
        for command in ("./gradlew build","mvn test","./mvnw verify"):
            self.assertIn("AT023", _run_rules("jobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - run: " + command + "\n"))
    def test_cache_or_non_build(self):
        prefix="jobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n"
        for cache in ("      - uses: gradle/actions/setup-gradle@v4\n","      - uses: actions/setup-java@v4\n        with:\n          cache: maven\n","      - uses: actions/cache@v4\n"):
            self.assertNotIn("AT023", _run_rules(prefix + cache + "      - run: mvn test\n"))
        for command in ("echo mvn test","mvn --version","python test.py"):
            self.assertNotIn("AT023", _run_rules(prefix + "      - run: " + command + "\n"))
class DeprecatedRunnerTests(unittest.TestCase):
    def test_deprecated_labels(self):
        for label in ("ubuntu-20.04","macos-12","macos-13","windows-2019"):
            with self.subTest(label=label):
                self.assertIn("AT024", _run_rules("jobs:\n  test:\n    runs-on: " + label + "\n"))
    def test_other_labels(self):
        for label in ("ubuntu-latest","windows-latest","macos-15","[self-hosted, ubuntu-20.04]","custom-macos-12"):
            with self.subTest(label=label):
                self.assertNotIn("AT024", _run_rules("jobs:\n  test:\n    runs-on: " + label + "\n"))
class ModernJsCacheTests(unittest.TestCase):
    def test_missing_cache(self):
        prefix="jobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n"
        for action in ("oven-sh/setup-bun@v2","pnpm/action-setup@v4"):
            self.assertIn("AT021", _run_rules(prefix + "      - uses: " + action + "\n"))
            self.assertNotIn("AT021", _run_rules(prefix + "      - uses: " + action + "\n      - uses: actions/cache@v4\n"))
    def test_pnpm_cache(self):
        prefix="jobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: pnpm/action-setup@v4\n"
        self.assertNotIn("AT021", _run_rules(prefix + "      - uses: actions/setup-node@v4\n        with:\n          cache: pnpm\n"))
        self.assertIn("AT021", _run_rules(prefix + "      - uses: actions/setup-node@v4\n        with:\n          cache: npm\n"))
