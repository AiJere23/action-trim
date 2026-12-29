"""Unit & integration tests for Claude rules (AT013–AT016), claude_fmt, and claude_setup."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import List

from action_trim.claude_rules import (
    CLAUDE_MODEL_FABLE,
    CLAUDE_MODEL_HAIKU,
    CLAUDE_MODEL_OPUS,
    CLAUDE_MODEL_SONNET,
    CLAUDE_RULES,
    ClaudeMissingConcurrencyRule,
    ClaudeMissingMaxTurnsRule,
    ClaudeModelRoutingRule,
    ClaudeUnscopedTriggerRule,
    workflow_has_claude_action,
)
from action_trim.claude_setup import (
    CLAUDE_HOOK_COMMAND,
    install_claude_integration,
)
from action_trim.engine import compute_score_and_grade
from action_trim.fixer import apply_patches_to_text
from action_trim.formatters.claude_fmt import (
    compute_claude_brief_stats,
    estimate_tokens,
    format_claude,
)
from action_trim.models import AuditReport, Finding
from action_trim.parser import parse_workflow
from action_trim.rules import ALL_RULES

REPO_ROOT = Path(__file__).resolve().parent.parent


def _check_claude_rules(yaml_text: str, filename: str = "claude-review.yml") -> List[Finding]:
    doc = parse_workflow(Path(filename), raw_text=yaml_text)
    findings: List[Finding] = []
    for rule in CLAUDE_RULES:
        findings.extend(rule.check(doc))
    return findings


def _apply_claude_fixes(yaml_text: str, filename: str = "claude-review.yml") -> str:
    findings = _check_claude_rules(yaml_text, filename=filename)
    patches = [f.fix for f in findings if f.fix is not None]
    return apply_patches_to_text(yaml_text, patches)


class ClaudeRulesAT013Tests(unittest.TestCase):
    def test_v1_without_claude_args_autofixes_and_is_idempotent(self) -> None:
        wf = """\
# Keep workflow comment
name: Claude
on:
  issue_comment:
    types: [created]
concurrency:
  group: claude-${{ github.event.issue.number }}
  cancel-in-progress: true
jobs:
  claude:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}
"""
        findings = ClaudeMissingMaxTurnsRule().check(parse_workflow(Path("c.yml"), raw_text=wf))
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule_id, "AT013")
        self.assertIsNotNone(findings[0].fix)

        fixed = apply_patches_to_text(wf, [findings[0].fix])  # type: ignore[list-item]
        self.assertIn("# Keep workflow comment", fixed)
        self.assertIn('claude_args: "--max-turns 10"', fixed)
        self.assertEqual(
            ClaudeMissingMaxTurnsRule().check(parse_workflow(Path("c.yml"), raw_text=fixed)),
            [],
        )

    def test_v1_block_scalar_claude_args_autofixes_and_is_idempotent(self) -> None:
        wf = """\
name: Claude
on:
  issue_comment:
    types: [created]
jobs:
  claude:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}
          claude_args: |
            --model claude-sonnet-5-6
            --allowedTools "Read,Grep"
"""
        findings = ClaudeMissingMaxTurnsRule().check(parse_workflow(Path("c.yml"), raw_text=wf))
        self.assertEqual(len(findings), 1)
        fixed = apply_patches_to_text(wf, [findings[0].fix])  # type: ignore[list-item]
        self.assertIn("            --max-turns 10\n", fixed)
        self.assertEqual(
            ClaudeMissingMaxTurnsRule().check(parse_workflow(Path("c.yml"), raw_text=fixed)),
            [],
        )

    def test_v1_inline_claude_args_preserves_inline_comment(self) -> None:
        wf = """\
name: Claude
on:
  issue_comment:
    types: [created]
jobs:
  claude:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          claude_args: "--model claude-sonnet-5-6"  # keep this note
"""
        findings = ClaudeMissingMaxTurnsRule().check(parse_workflow(Path("c.yml"), raw_text=wf))
        self.assertEqual(len(findings), 1)
        fixed = apply_patches_to_text(wf, [findings[0].fix])  # type: ignore[list-item]
        self.assertIn('claude_args: "--model claude-sonnet-5-6 --max-turns 10"  # keep this note', fixed)
        self.assertEqual(
            ClaudeMissingMaxTurnsRule().check(parse_workflow(Path("c.yml"), raw_text=fixed)),
            [],
        )

    def test_legacy_beta_inserts_max_turns_and_no_with_block_supported(self) -> None:
        wf = """\
name: Claude Beta
on:
  issue_comment:
    types: [created]
jobs:
  claude:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@beta
        with:
          anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}
          model: claude-sonnet-5-6
      - uses: anthropics/claude-code-action@beta
"""
        findings = ClaudeMissingMaxTurnsRule().check(parse_workflow(Path("c.yml"), raw_text=wf))
        self.assertEqual(len(findings), 2)
        fixed = apply_patches_to_text(wf, [f.fix for f in findings if f.fix is not None])
        self.assertEqual(fixed.count('max_turns: "10"'), 2)
        self.assertEqual(
            ClaudeMissingMaxTurnsRule().check(parse_workflow(Path("c.yml"), raw_text=fixed)),
            [],
        )

    def test_negative_guards_for_at013(self) -> None:
        wf = """\
name: Safe Claude
on:
  issue_comment:
    types: [created]
jobs:
  claude:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: anthropics/claude-code-action@v1
        with:
          claude_args: "--model claude-sonnet-5-6 --max-turns 8"
      - uses: anthropics/claude-code-action@beta
        with:
          max_turns: "6"
"""
        self.assertEqual(
            ClaudeMissingMaxTurnsRule().check(parse_workflow(Path("c.yml"), raw_text=wf)),
            [],
        )


class ClaudeRulesAT014Tests(unittest.TestCase):
    def test_missing_concurrency_on_claude_workflow_autofixes_and_idempotent(self) -> None:
        wf = """\
# Keep comment
name: Claude Review
on:
  issue_comment:
    types: [created]
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          claude_args: "--max-turns 10"
"""
        findings = ClaudeMissingConcurrencyRule().check(parse_workflow(Path("c.yml"), raw_text=wf))
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule_id, "AT014")
        fixed = apply_patches_to_text(wf, [findings[0].fix])  # type: ignore[list-item]
        self.assertIn("# Keep comment", fixed)
        self.assertIn("concurrency:", fixed)
        self.assertIn("cancel-in-progress: true", fixed)
        self.assertEqual(
            ClaudeMissingConcurrencyRule().check(parse_workflow(Path("c.yml"), raw_text=fixed)),
            [],
        )

    def test_concurrency_cancel_false_autofixes_preserving_comment(self) -> None:
        wf = """\
name: Claude Review
on:
  pull_request:
    paths-ignore: ["**.md"]
concurrency:
  group: claude-${{ github.ref }}
  cancel-in-progress: false  # keep comment
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          claude_args: "--max-turns 10"
"""
        findings = ClaudeMissingConcurrencyRule().check(parse_workflow(Path("c.yml"), raw_text=wf))
        self.assertEqual(len(findings), 1)
        fixed = apply_patches_to_text(wf, [findings[0].fix])  # type: ignore[list-item]
        self.assertIn("cancel-in-progress: true  # keep comment", fixed)
        self.assertEqual(
            ClaudeMissingConcurrencyRule().check(parse_workflow(Path("c.yml"), raw_text=fixed)),
            [],
        )

    def test_concurrency_without_cancel_key_inserts_cancel_in_progress(self) -> None:
        wf = """\
name: Claude Review
on:
  issue_comment:
    types: [created]
concurrency:
  group: claude-${{ github.event.issue.number }}
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          claude_args: "--max-turns 10"
"""
        findings = ClaudeMissingConcurrencyRule().check(parse_workflow(Path("c.yml"), raw_text=wf))
        self.assertEqual(len(findings), 1)
        fixed = apply_patches_to_text(wf, [findings[0].fix])  # type: ignore[list-item]
        self.assertIn("  cancel-in-progress: true", fixed)
        self.assertEqual(
            ClaudeMissingConcurrencyRule().check(parse_workflow(Path("c.yml"), raw_text=fixed)),
            [],
        )

    def test_negative_guards_for_at014(self) -> None:
        wf_non_claude = """\
name: Normal CI
on: [push]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
"""
        self.assertFalse(workflow_has_claude_action(parse_workflow(Path("ci.yml"), raw_text=wf_non_claude)))
        self.assertEqual(
            ClaudeMissingConcurrencyRule().check(parse_workflow(Path("ci.yml"), raw_text=wf_non_claude)),
            [],
        )

        wf_job_level = """\
name: Claude Job Concurrency
on:
  issue_comment:
    types: [created]
jobs:
  review:
    runs-on: ubuntu-latest
    concurrency:
      group: claude-${{ github.event.issue.number }}
      cancel-in-progress: true
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          claude_args: "--max-turns 10"
"""
        self.assertEqual(
            ClaudeMissingConcurrencyRule().check(parse_workflow(Path("c.yml"), raw_text=wf_job_level)),
            [],
        )


class ClaudeRulesAT015Tests(unittest.TestCase):
    def test_unscoped_pr_and_push_triggers_fire_at015(self) -> None:
        wf = """\
name: Claude PR
on: [push, pull_request]
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          claude_args: "--max-turns 10"
"""
        findings = ClaudeUnscopedTriggerRule().check(parse_workflow(Path("c.yml"), raw_text=wf))
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule_id, "AT015")
        self.assertIsNone(findings[0].fix)

    def test_negative_guards_for_at015(self) -> None:
        # 1. Comment-only trigger
        wf_comment = """\
name: Claude Comment
on:
  issue_comment:
    types: [created]
  pull_request_review_comment:
    types: [created]
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
"""
        self.assertEqual(
            ClaudeUnscopedTriggerRule().check(parse_workflow(Path("c.yml"), raw_text=wf_comment)),
            [],
        )

        # 2. Scoped with paths-ignore
        wf_paths = """\
name: Claude Scoped
on:
  pull_request:
    paths-ignore: ["**.md", "docs/**"]
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
"""
        self.assertEqual(
            ClaudeUnscopedTriggerRule().check(parse_workflow(Path("c.yml"), raw_text=wf_paths)),
            [],
        )

        # 3. Label-gated pull_request
        wf_labeled = """\
name: Claude Labeled
on:
  pull_request:
    types: [labeled]
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
"""
        self.assertEqual(
            ClaudeUnscopedTriggerRule().check(parse_workflow(Path("c.yml"), raw_text=wf_labeled)),
            [],
        )


class ClaudeRulesAT016Tests(unittest.TestCase):
    def test_deprecated_models_upgrade_to_verified_current_tiers_and_idempotent(self) -> None:
        wf = """\
name: Claude Model Routing
on:
  issue_comment:
    types: [created]
env:
  ANTHROPIC_MODEL: claude-3-7-sonnet-20250219  # env comment
  TRIAGE_MODEL: claude-3-5-haiku-20241022
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          claude_args: |
            --model claude-3-5-sonnet-20241022
            --max-turns 10
      - uses: anthropics/claude-code-action@beta
        with:
          model: "claude-3-opus-20240229"  # flagship review
          max_turns: "10"
"""
        findings = ClaudeModelRoutingRule().check(parse_workflow(Path("c.yml"), raw_text=wf))
        self.assertEqual(len(findings), 4)
        self.assertTrue(all(f.rule_id == "AT016" and f.fix is not None for f in findings))

        fixed = apply_patches_to_text(wf, [f.fix for f in findings if f.fix is not None])
        self.assertIn(f"ANTHROPIC_MODEL: {CLAUDE_MODEL_SONNET}  # env comment", fixed)
        self.assertIn(f"TRIAGE_MODEL: {CLAUDE_MODEL_HAIKU}", fixed)
        self.assertIn(f"--model {CLAUDE_MODEL_SONNET}", fixed)
        self.assertIn(f'model: "{CLAUDE_MODEL_OPUS}"  # flagship review', fixed)

        # Re-audit must be completely clean (idempotent)
        self.assertEqual(
            ClaudeModelRoutingRule().check(parse_workflow(Path("c.yml"), raw_text=fixed)),
            [],
        )

    def test_verified_current_models_and_comments_and_prompts_do_not_trigger(self) -> None:
        wf = f"""\
# Previously used claude-3-5-sonnet-20241022
name: Modern Claude
on:
  issue_comment:
    types: [created]
env:
  SONNET: {CLAUDE_MODEL_SONNET}
  OPUS: {CLAUDE_MODEL_OPUS}
  HAIKU: {CLAUDE_MODEL_HAIKU}
  FABLE: {CLAUDE_MODEL_FABLE}
  BEDROCK_OPUS: global.anthropic.{CLAUDE_MODEL_OPUS}
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          prompt: "Flag any hardcoded claude-3-5-sonnet-20241022 strings in app code."
          claude_args: |
            --model {CLAUDE_MODEL_SONNET}
            --max-turns 10
"""
        self.assertEqual(
            ClaudeModelRoutingRule().check(parse_workflow(Path("c.yml"), raw_text=wf)),
            [],
        )

    def test_bedrock_deprecated_model_warns_without_unsafe_autofix(self) -> None:
        wf = """\
name: Bedrock Claude
on:
  issue_comment:
    types: [created]
env:
  ANTHROPIC_MODEL: anthropic.claude-3-5-sonnet-20241022-v2:0
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          use_bedrock: true
          claude_args: "--max-turns 10"
"""
        findings = ClaudeModelRoutingRule().check(parse_workflow(Path("c.yml"), raw_text=wf))
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule_id, "AT016")
        self.assertIsNone(findings[0].fix)


class SampleClaudeWorkflowTests(unittest.TestCase):
    def test_demo_sample_claude_review_workflow_triggers_and_autofixes_cleanly(self) -> None:
        wf_path = REPO_ROOT / "demo" / "sample-repo" / ".github" / "workflows" / "claude-review.yml"
        self.assertTrue(wf_path.is_file(), f"Missing sample workflow: {wf_path}")
        raw = wf_path.read_text(encoding="utf-8")

        # Run CLAUDE_RULES + non-overlapping core rules (AT002, AT006) directly on raw text
        doc = parse_workflow(wf_path, raw_text=raw)
        claude_findings = _check_claude_rules(raw, filename=str(wf_path))
        claude_ids = {f.rule_id for f in claude_findings}
        self.assertEqual(claude_ids, {"AT013", "AT014", "AT015", "AT016"})

        # Apply AT013, AT014, AT016 fixes together in a single pass
        fixed = _apply_claude_fixes(raw, filename=str(wf_path))
        self.assertIn("# Sample bloated Claude Code PR review workflow for demonstrating action-trim", fixed)
        self.assertIn("# Runs automated Claude review on every PR update", fixed)
        self.assertIn("--max-turns 10", fixed)
        self.assertIn("cancel-in-progress: true", fixed)
        self.assertIn(CLAUDE_MODEL_SONNET, fixed)
        self.assertNotIn("claude-3-5-sonnet-20241022", fixed)

        # Re-audit: only manual AT015 remains, 0 fixable Claude findings
        after = _check_claude_rules(fixed, filename=str(wf_path))
        self.assertEqual({f.rule_id for f in after}, {"AT015"})
        self.assertEqual(sum(1 for f in after if f.fix is not None), 0)

        # Second fix pass is 100% idempotent
        second = _apply_claude_fixes(fixed, filename=str(wf_path))
        self.assertEqual(second, fixed)

        # Also check core AT002 + AT006 detect missing timeout & permissions
        core_ids = set()
        for rule in ALL_RULES:
            for f in rule.check(doc):
                core_ids.add(f.rule_id)
        self.assertIn("AT002", core_ids)
        self.assertIn("AT006", core_ids)


class ClaudeFormatterTests(unittest.TestCase):
    def test_format_claude_compact_and_token_reduced(self) -> None:
        sample_root = REPO_ROOT / "demo" / "sample-repo"
        wf_files = sorted((sample_root / ".github" / "workflows").glob("*.yml"))
        docs = [parse_workflow(p, repo_root=sample_root) for p in wf_files]
        all_rules = list(ALL_RULES)
        existing_ids = {r.meta.rule_id for r in all_rules}
        for r in CLAUDE_RULES:
            if r.meta.rule_id not in existing_ids:
                all_rules.append(r)

        findings: List[Finding] = []
        for doc in docs:
            for rule in all_rules:
                findings.extend(rule.check(doc))
        score, grade = compute_score_and_grade(findings)
        report = AuditReport(
            root_path=sample_root,
            workflows=docs,
            findings=findings,
            score=score,
            grade=grade,
            estimated_monthly_minutes_at_risk=sum(f.estimated_minutes_saved for f in findings),
        )

        brief = format_claude(report)
        self.assertIn("# action-trim|score=", brief)
        self.assertIn("COLS: LINE|SEV|RULE|MODE|ACTION", brief)
        self.assertIn("FIX: action-trim --fix", brief)
        self.assertIn("AT013", brief)
        self.assertIn("AT016", brief)
        self.assertIn("# tokens:~", brief)

        stats = compute_claude_brief_stats(report, brief_text=brief)
        self.assertGreater(stats["raw_tokens"], stats["brief_tokens"])
        self.assertGreaterEqual(stats["reduction_pct"], 70)
        self.assertEqual(estimate_tokens(""), 0)

    def test_format_claude_clean_report(self) -> None:
        wf = "name: Clean\non: [workflow_dispatch]\n"
        doc = parse_workflow(Path("/tmp/clean.yml"), raw_text=wf)
        report = AuditReport(
            root_path=Path("/tmp"),
            workflows=[doc],
            findings=[],
            score=100,
            grade="A+",
        )
        brief = format_claude(report)
        self.assertIn("score=100/100(A+)", brief)
        self.assertIn("STATUS:CLEAN", brief)
        self.assertNotIn("FIX:", brief)


class ClaudeSetupTests(unittest.TestCase):
    def test_install_fresh_and_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = install_claude_integration(root)
            self.assertEqual(len(paths), 7)
            skill_path, settings_path = paths[0], paths[1]
            for p in paths:
                self.assertTrue(p.is_file(), f"Missing installed file: {p}")

            skill_text = skill_path.read_text(encoding="utf-8")
            self.assertIn("name: optimize-ci", skill_text)
            self.assertIn("--format claude", skill_text)
            self.assertIn(CLAUDE_MODEL_SONNET, skill_text)
            self.assertIn(CLAUDE_MODEL_OPUS, skill_text)

            data = json.loads(settings_path.read_text(encoding="utf-8"))
            post_hooks = data["hooks"]["PostToolUse"]
            self.assertEqual(len(post_hooks), 1)
            self.assertEqual(post_hooks[0]["matcher"], "Edit|Write")

            # Re-running must be idempotent (no duplicate hook)
            install_claude_integration(root)
            data2 = json.loads(settings_path.read_text(encoding="utf-8"))
            self.assertEqual(len(data2["hooks"]["PostToolUse"]), 1)

    def test_install_merges_without_clobbering_existing_settings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            settings_path = root / ".claude" / "settings.json"
            settings_path.parent.mkdir(parents=True)
            existing = {
                "model": CLAUDE_MODEL_OPUS,
                "permissions": {
                    "allow": ["Bash(pytest*)"],
                    "deny": ["Bash(rm -rf *)"],
                },
                "customKey": {"keep": True},
                "hooks": {
                    "PreToolUse": [
                        {
                            "matcher": "Bash",
                            "hooks": [{"type": "command", "command": "echo pre"}],
                        }
                    ],
                    "PostToolUse": [
                        {
                            "matcher": "Edit|Write",
                            "hooks": [{"type": "command", "command": "pytest -q"}],
                        }
                    ],
                },
            }
            settings_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")

            install_claude_integration(root)
            merged = json.loads(settings_path.read_text(encoding="utf-8"))

            self.assertEqual(merged["model"], CLAUDE_MODEL_OPUS)
            self.assertEqual(merged["permissions"], existing["permissions"])
            self.assertEqual(merged["customKey"], {"keep": True})
            self.assertEqual(merged["hooks"]["PreToolUse"], existing["hooks"]["PreToolUse"])
            self.assertEqual(len(merged["hooks"]["PostToolUse"]), 2)
            self.assertEqual(merged["hooks"]["PostToolUse"][0], existing["hooks"]["PostToolUse"][0])

            # Second run still keeps exactly 2 PostToolUse entries
            install_claude_integration(root)
            merged2 = json.loads(settings_path.read_text(encoding="utf-8"))
            self.assertEqual(len(merged2["hooks"]["PostToolUse"]), 2)

    def test_invalid_existing_settings_json_raises_value_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            settings_path = root / ".claude" / "settings.json"
            settings_path.parent.mkdir(parents=True)
            settings_path.write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(ValueError):
                install_claude_integration(root)

    def test_hook_command_skips_non_workflow_files_cleanly(self) -> None:
        payload = json.dumps({"tool_name": "Edit", "tool_input": {"file_path": "/tmp/app.py"}})
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO_ROOT / "src")
        proc = subprocess.run(
            CLAUDE_HOOK_COMMAND,
            input=payload,
            shell=True,
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertEqual(proc.stdout, "")
        self.assertEqual(proc.stderr, "")


if __name__ == "__main__":
    unittest.main()
