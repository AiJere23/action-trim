"""Tests for surgical comment-preserving auto-fix, scoring, and idempotency."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from action_trim.engine import (
    audit_path,
    audit_workflow_text,
    compute_score_and_grade,
)
from action_trim.fixer import (
    apply_patches_to_text,
    apply_selected_fixes_to_text,
    preview_fixed_files,
    unified_diff_text,
)
from action_trim.models import Finding, FixPatch, Category, Severity

REPO_ROOT = Path(__file__).resolve().parent.parent


class FixerTests(unittest.TestCase):
    def test_autofix_preserves_comments_and_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package-lock.json").write_text("{}\n", encoding="utf-8")
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            wf_file = wf_dir / "ci.yml"
            wf_file.write_text(
                """\
# Important team comment that must survive --fix
name: CI
on:
  push:
    branches: [main]
    paths-ignore: ["**.md"]
  pull_request:
    paths-ignore: ["**.md"]

jobs:
  test:
    # Keep this job comment too
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-node@v4
        with:
          node-version: 20
      - run: npm test
""",
                encoding="utf-8",
            )

            before = audit_path(root, apply_fixes=False)
            self.assertGreaterEqual(before.fixable_count, 4)

            after = audit_path(root, apply_fixes=True)
            self.assertEqual(after.fixes_applied, 4)
            self.assertEqual(after.fixable_count, 0)
            self.assertEqual(len(after.findings), 0)
            self.assertEqual(after.score, 100)
            self.assertEqual(after.grade, "A+")

            updated_text = wf_file.read_text(encoding="utf-8")
            self.assertIn("# Important team comment that must survive --fix", updated_text)
            self.assertIn("# Keep this job comment too", updated_text)
            self.assertIn("cancel-in-progress: true", updated_text)
            self.assertIn("timeout-minutes: 15", updated_text)
            self.assertIn("permissions:\n  contents: read", updated_text)
            self.assertIn("cache: 'npm'", updated_text)

            # Second pass must be completely idempotent
            second = audit_path(root, apply_fixes=True)
            self.assertEqual(second.fixes_applied, 0)
            self.assertEqual(wf_file.read_text(encoding="utf-8"), updated_text)

    def test_new_autofixes_at007_at009_at011_at012_preserve_comments_and_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package-lock.json").write_text("{}\n", encoding="utf-8")
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            wf_file = wf_dir / "ci.yml"
            wf_file.write_text(
                """\
# Top-level header comment
name: Full Fix Test
on:
  pull_request:
    paths-ignore: ["**.md"]

permissions:
  contents: read

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  build:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v3  # keep checkout comment
        with:
          fetch-depth: 0
      - uses: actions/checkout@v3
        with:
          submodules: true
          fetch-depth: 0
      - uses: actions/setup-node@v3 # keep node comment
        with:
          node-version: 20
          cache: 'npm'
      - name: Install multi-line
        run: |
          # keep shell comment about npm install
          npm install --prefer-offline  # inline shell comment
          npm test
      - run: npm i  # inline single-line comment
      - uses: actions/upload-artifact@v3 # artifact comment
        with:
          name: dist
          path: dist/
          retention-days: 7
      - uses: docker/build-push-action@v6
        with:
          context: .
          push: false
      - uses: docker/build-push-action@v6
""",
                encoding="utf-8",
            )

            before = audit_path(root, apply_fixes=False)
            fixable_rule_ids = {f.rule_id for f in before.findings if f.fix is not None}
            self.assertEqual(fixable_rule_ids, {"AT007", "AT009", "AT011", "AT012"})

            after = audit_path(root, apply_fixes=True)
            self.assertEqual(after.fixable_count, 0)
            self.assertEqual(len(after.findings), 0)
            self.assertEqual(after.score, 100)
            self.assertEqual(after.grade, "A+")

            text = wf_file.read_text(encoding="utf-8")
            self.assertIn("# Top-level header comment", text)
            self.assertIn("- uses: actions/checkout@v4  # keep checkout comment", text)
            self.assertNotIn("fetch-depth: 0", text)
            self.assertIn("submodules: true", text)
            self.assertIn("- uses: actions/setup-node@v4 # keep node comment", text)
            self.assertIn("# keep shell comment about npm install", text)
            self.assertIn("npm ci --prefer-offline  # inline shell comment", text)
            self.assertIn("- run: npm ci  # inline single-line comment", text)
            self.assertIn("- uses: actions/upload-artifact@v4 # artifact comment", text)
            self.assertEqual(text.count("cache-from: type=gha"), 2)
            self.assertEqual(text.count("cache-to: type=gha,mode=max"), 2)

            # Second pass must be 100% idempotent
            second = audit_path(root, apply_fixes=True)
            self.assertEqual(second.fixes_applied, 0)
            self.assertEqual(wf_file.read_text(encoding="utf-8"), text)

    def test_sample_repo_temp_copy_score_jump_and_idempotency(self) -> None:
        sample_src = REPO_ROOT / "demo" / "sample-repo"
        with tempfile.TemporaryDirectory() as tmp:
            sample_copy = Path(tmp) / "sample-repo"
            shutil.copytree(sample_src, sample_copy)

            before = audit_path(sample_copy, apply_fixes=False)
            self.assertEqual(len(before.workflows), 2)
            self.assertEqual(before.grade, "F")
            self.assertGreaterEqual(before.score, 15)
            self.assertLessEqual(before.score, 25)
            self.assertEqual(before.fixable_count, 16)

            after = audit_path(sample_copy, apply_fixes=True)
            self.assertEqual(after.fixes_applied, 16)
            self.assertEqual(after.fixable_count, 0)
            self.assertGreaterEqual(after.score, 80)
            self.assertLessEqual(after.score, 95)
            self.assertIn(after.grade, {"B", "B+", "A"})

            fixed_ci = (sample_copy / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
            self.assertIn("# Sample bloated SaaS CI workflow for demonstrating action-trim", fixed_ci)
            self.assertIn("# Runs full suite across Linux and expensive macOS runners", fixed_ci)

            fixed_claude = (sample_copy / ".github" / "workflows" / "claude-review.yml").read_text(
                encoding="utf-8"
            )
            self.assertIn(
                "# Sample bloated Claude Code PR review workflow for demonstrating action-trim",
                fixed_claude,
            )
            self.assertIn("# Runs automated Claude review on every PR update", fixed_claude)
            self.assertIn("--max-turns 10", fixed_claude)
            self.assertIn("claude-sonnet-5-6", fixed_claude)
            self.assertIn("cancel-in-progress: true", fixed_claude)
            self.assertEqual(fixed_claude.count("concurrency:"), 1)

            # Idempotent second pass
            second = audit_path(sample_copy, apply_fixes=True)
            self.assertEqual(second.fixes_applied, 0)
            self.assertEqual(second.score, after.score)

    def test_simultaneous_insert_replace_delete_and_in_memory_helpers(self) -> None:
        raw = "line1\nline2\nline3\nline4\nline5\n"
        patches = [
            FixPatch(Path("ci.yml"), 2, 1, ["inserted_before_2"], "insert"),
            FixPatch(Path("ci.yml"), 2, 2, ["line2_replaced"], "replace"),
            FixPatch(Path("ci.yml"), 3, 4, [], "delete 3-4"),
            FixPatch(Path("ci.yml"), 6, 5, ["appended_after_5"], "append"),
        ]
        updated = apply_patches_to_text(raw, patches)
        self.assertEqual(
            updated,
            "line1\ninserted_before_2\nline2_replaced\nline5\nappended_after_5\n",
        )
        self.assertEqual(apply_selected_fixes_to_text(raw, patches), updated)
        diff = unified_diff_text(raw, updated, filename="ci.yml")
        self.assertIn("+inserted_before_2", diff)
        self.assertIn("-line3", diff)
        self.assertEqual(unified_diff_text(raw, raw, filename="ci.yml"), "")

    def test_preview_fixed_files_and_audit_workflow_text_in_memory(self) -> None:
        yaml_text = """\
name: In-Memory Test
on:
  pull_request:
    paths-ignore: ["**.md"]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
        with:
          fetch-depth: 0
      - run: npm install
"""
        doc, findings = audit_workflow_text(yaml_text, filename="ci.yml")
        fixable = [f for f in findings if f.fix is not None]
        self.assertGreaterEqual(len(fixable), 4)

        # Preview with all fixes
        previews = preview_fixed_files(fixable, raw_texts={doc.file_path: yaml_text})
        orig, updated, diff = previews[doc.file_path]
        self.assertEqual(orig, yaml_text)
        self.assertIn("actions/checkout@v4", updated)
        self.assertNotIn("fetch-depth: 0", updated)
        self.assertIn("npm ci", updated)
        self.assertIn("timeout-minutes: 15", updated)
        self.assertTrue(len(diff) > 0)

        # Preview with empty selection still returns unchanged original
        empty_previews = preview_fixed_files([], raw_texts={doc.file_path: yaml_text})
        e_orig, e_upd, e_diff = empty_previews[doc.file_path]
        self.assertEqual(e_orig, yaml_text)
        self.assertEqual(e_upd, yaml_text)
        self.assertEqual(e_diff, "")

    def test_scoring_monotonicity_and_zero_findings_perfect(self) -> None:
        self.assertEqual(compute_score_and_grade([]), (100, "A+"))

        def _mk(sev: Severity) -> Finding:
            return Finding("AT001", "s", sev, Category.COST, Path("ci.yml"), 1, "m", "t")

        s_info, _ = compute_score_and_grade([_mk(Severity.INFO)])
        s_warn, _ = compute_score_and_grade([_mk(Severity.WARNING)])
        s_err, _ = compute_score_and_grade([_mk(Severity.ERROR)])
        s_heavy, g_heavy = compute_score_and_grade([_mk(Severity.WARNING)] * 15)
        self.assertLess(s_info, 100)
        self.assertGreater(s_info, s_warn)
        self.assertGreater(s_warn, s_err)
        self.assertGreater(s_err, s_heavy)
        self.assertEqual(g_heavy, "F")


if __name__ == "__main__":
    unittest.main()
