"""Unit tests for the pure-Python GitHub Actions YAML parser."""

from __future__ import annotations

import unittest
from pathlib import Path

from action_trim.parser import parse_workflow


class ParserTests(unittest.TestCase):
    def test_parses_standard_workflow_with_block_scalar(self) -> None:
        wf = """\
name: CI
"on":
  push:
    branches: [main]
    paths-ignore:
      - "**.md"
  pull_request:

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
      - name: Run script with yaml-like lines inside block scalar
        run: |
          echo "timeout-minutes: 999"
          echo "jobs:"
          python3 -m unittest
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: "pip"
"""
        doc = parse_workflow(Path("ci.yml"), raw_text=wf)
        self.assertEqual(doc.name, "CI")
        self.assertIsNotNone(doc.trigger)
        assert doc.trigger is not None
        self.assertIn("push", doc.trigger.events)
        self.assertIn("pull_request", doc.trigger.events)
        self.assertTrue(doc.trigger.event_has_branches["push"])
        self.assertTrue(doc.trigger.event_has_paths_ignore["push"])
        self.assertIsNotNone(doc.permissions_line)
        self.assertTrue(doc.concurrency_cancel_in_progress)
        self.assertEqual(len(doc.jobs), 1)
        job = doc.jobs[0]
        self.assertEqual(job.job_id, "test")
        self.assertEqual(job.runs_on, "ubuntu-latest")
        self.assertEqual(job.timeout_minutes, "15")
        self.assertEqual(len(job.steps), 3)
        self.assertEqual(job.steps[2].uses, "actions/setup-python@v5")
        self.assertEqual(job.steps[2].with_params.get("cache"), "pip")

    def test_parses_inline_trigger_list_and_matrix(self) -> None:
        wf = """\
name: Matrix Build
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
"""
        doc = parse_workflow(Path("matrix.yml"), raw_text=wf)
        assert doc.trigger is not None
        self.assertEqual(set(doc.trigger.events.keys()), {"push", "pull_request"})
        self.assertEqual(len(doc.jobs), 1)
        job = doc.jobs[0]
        self.assertTrue(job.has_matrix)
        self.assertEqual(job.fail_fast, "false")
        self.assertEqual(job.steps[0].with_params.get("fetch-depth"), "0")
        self.assertEqual(job.steps[0].with_param_lines.get("fetch-depth"), 13)

    def test_tracks_run_and_with_param_line_numbers(self) -> None:
        wf = """\
name: Line Tracking
on: pull_request
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
        with:
          fetch-depth: 0
      - name: Install
        run: |
          npm install
          npm test
      - run: npm i
"""
        doc = parse_workflow(Path("ci.yml"), raw_text=wf)
        steps = doc.jobs[0].steps
        self.assertEqual(steps[0].uses_line, 7)
        self.assertEqual(steps[0].with_line, 8)
        self.assertEqual(steps[0].with_param_lines.get("fetch-depth"), 9)
        self.assertEqual(steps[1].run_line, 11)
        self.assertEqual(steps[1].run_end_line, 13)
        self.assertEqual(steps[2].run_line, 14)
        self.assertEqual(steps[2].run_end_line, 14)


if __name__ == "__main__":
    unittest.main()
