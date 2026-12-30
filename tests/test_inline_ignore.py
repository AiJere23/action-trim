"""Regression tests for line-scoped action-trim directives."""

import tempfile
import unittest
from pathlib import Path

from action_trim.engine import audit_workflow, audit_workflow_text


class InlineIgnoreTests(unittest.TestCase):
    def ids(self, text):
        return {f.rule_id for f in audit_workflow_text(text)[1]}

    def test_inline_ignores_only_selected_rule(self):
        self.assertIn("AT005", self.ids("name: CI\non: [push, pull_request]\n"))
        self.assertNotIn("AT005", self.ids(
            "name: CI\non: [push, pull_request] # action-trim: ignore AT005\n"
        ))
        self.assertIn("AT004", self.ids(
            "name: CI\non: [push, pull_request] # action-trim: ignore AT005\n"
        ))

    def test_preceding_comment_and_scope(self):
        text = ("on: push\njobs:\n  # action-trim: ignore AT002\n"
                "  first:\n    runs-on: ubuntu-latest\n"
                "  second:\n    runs-on: ubuntu-latest\n")
        findings = audit_workflow_text(text)[1]
        timeouts = [f for f in findings if f.rule_id == "AT002"]
        self.assertEqual([f.line for f in timeouts], [6])
        self.assertIsNotNone(timeouts[0].fix)

    def test_quoted_and_malformed_comments_are_not_directives(self):
        for line in (
            'name: "# action-trim: ignore AT005"\non: push',
            'name: CI\non: push # action-trim: ignore AT0050',
            'name: CI\n# action-trim: ignore AT005\n\non: push',
            'name: CI\non: push # note: action-trim: ignore AT005',
        ):
            with self.subTest(line=line):
                self.assertIn("AT005", self.ids(line))

    def test_directive_inside_quoted_job_key_is_not_a_comment(self):
        text = 'on: push\njobs:\n  "test # action-trim: ignore AT002":\n    runs-on: ubuntu-latest\n'
        self.assertIn("AT002", self.ids(text))

    def test_file_and_in_memory_match_and_suppress_fix(self):
        text = "on: push\njobs:\n  test: # action-trim: ignore AT002\n    runs-on: ubuntu-latest\n"
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "ci.yml"
            file.write_text(text, encoding="utf-8")
            self.assertEqual(
                [(f.rule_id, f.line) for f in audit_workflow(file)[1]],
                [(f.rule_id, f.line) for f in audit_workflow_text(text)[1]]
            )
            self.assertNotIn("AT002", {f.rule_id for f in audit_workflow(file)[1]})
