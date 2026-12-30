"""Regression tests for Dot's independent review findings:
1. Inline YAML flow mappings (`on: { ... }`, `concurrency: { ... }`, `push: { branches: [main] }`)
2. AT006 safety guard: never auto-insert `contents: read` when write intent is detected.
"""

from __future__ import annotations

import unittest
from pathlib import Path

from action_trim.engine import audit_workflow_text
from action_trim.parser import parse_workflow
from action_trim.rules.at006_permissions import BroadPermissionsRule


class DotReviewFixesTests(unittest.TestCase):
    def test_inline_flow_on_and_concurrency_produce_zero_false_positives(self) -> None:
        wf = """\
name: Flow Syntax CI
on: { push: { branches: [main], paths-ignore: ["**.md"] }, pull_request: { paths-ignore: ["**.md"] } }
permissions: { contents: read }
concurrency: { group: ci-${{ github.ref }}, cancel-in-progress: true }
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
"""
        doc, findings = audit_workflow_text(wf, filename="flow.yml")
        assert doc.trigger is not None
        self.assertEqual(set(doc.trigger.events.keys()), {"push", "pull_request"})
        self.assertTrue(doc.trigger.event_has_branches.get("push"))
        self.assertTrue(doc.trigger.event_has_paths_ignore.get("push"))
        self.assertTrue(doc.concurrency_cancel_in_progress)
        self.assertEqual(findings, [])

    def test_multiline_on_with_inline_event_flow_mapping(self) -> None:
        wf = """\
name: Mixed Flow CI
on:
  push: { branches: [main], paths-ignore: ["**.md"] }
  pull_request: { paths-ignore: ["**.md"] }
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
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
"""
        _, findings = audit_workflow_text(wf, filename="mixed.yml")
        self.assertEqual(findings, [])

    def test_at006_skips_autofix_on_write_intent_workflows(self) -> None:
        for step_block in (
            "- run: gh release create v1.0.0",
            "- run: git push origin main",
            "- uses: anthropics/claude-code-action@v1",
            "- uses: actions/deploy-pages@v4",
        ):
            wf = f"""\
name: Write Workflow
on:
  push:
    branches: [main]
jobs:
  publish:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      {step_block}
"""
            doc = parse_workflow(Path("write.yml"), raw_text=wf)
            findings = BroadPermissionsRule().check(doc)
            self.assertEqual(len(findings), 1, f"Expected AT006 warning for {step_block}")
            self.assertIsNone(findings[0].fix, f"AT006 must NOT auto-fix write workflow: {step_block}")
            self.assertIn("auto-fix skipped", findings[0].message)

    def test_at006_still_autofixes_readonly_ci_workflow(self) -> None:
        wf = """\
name: Read Only Test
on:
  pull_request:
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - run: python3 -m unittest
"""
        doc = parse_workflow(Path("test.yml"), raw_text=wf)
        findings = BroadPermissionsRule().check(doc)
        self.assertEqual(len(findings), 1)
        self.assertIsNotNone(findings[0].fix)


if __name__ == "__main__":
    unittest.main()
