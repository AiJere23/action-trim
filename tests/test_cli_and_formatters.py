"""End-to-end tests for CLI arguments, formatters, HTML Studio, and local Studio server."""

from __future__ import annotations

import io
import json
import re
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, Tuple

from action_trim.cli import _build_studio_parser, main
from action_trim.studio import create_studio_server


def _http_json(
    url: str,
    *,
    method: str = "GET",
    payload: Any = None,
) -> Tuple[int, Dict[str, Any]]:
    data = None
    headers: Dict[str, str] = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        return exc.code, json.loads(body)


class CliAndFormattersTests(unittest.TestCase):
    def _make_sample_repo(self, tmp: str) -> Path:
        root = Path(tmp)
        wf_dir = root / ".github" / "workflows"
        wf_dir.mkdir(parents=True)
        (wf_dir / "ci.yml").write_text(
            """\
# Keep this header comment intact
name: Sample
on: [push, pull_request]
jobs:
  test:
    # Keep job comment intact
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: echo ok
""",
            encoding="utf-8",
        )
        return root

    def test_json_output_and_fail_on_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_sample_repo(tmp)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main([str(root), "--format", "json", "--fail-on", "error"])
            self.assertEqual(rc, 1)  # AT004 is an ERROR
            data = json.loads(buf.getvalue())
            self.assertEqual(data["workflows_scanned"], 1)
            self.assertGreaterEqual(data["counts"]["error"], 1)

    def test_sarif_v2_1_0_schema_structure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_sample_repo(tmp)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main([str(root), "--format", "sarif", "--fail-on", "none"])
            self.assertEqual(rc, 0)
            sarif = json.loads(buf.getvalue())
            self.assertEqual(sarif["version"], "2.1.0")
            self.assertEqual(sarif["runs"][0]["tool"]["driver"]["name"], "action-trim")
            self.assertGreater(len(sarif["runs"][0]["results"]), 0)

    def test_markdown_and_ignore_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_sample_repo(tmp)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(
                    [
                        str(root),
                        "--format",
                        "markdown",
                        "--ignore",
                        "AT004",
                        "--fail-on",
                        "error",
                    ]
                )
            self.assertEqual(rc, 0)  # Ignoring AT004 leaves no errors
            out = buf.getvalue()
            self.assertIn("CI Efficiency Report", out)
            self.assertNotIn("AT004", out)

    def test_diff_preview_does_not_mutate_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_sample_repo(tmp)
            wf = root / ".github" / "workflows" / "ci.yml"
            before = wf.read_text(encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main([str(root), "--diff"])
            self.assertEqual(rc, 0)
            self.assertIn("timeout-minutes: 15", buf.getvalue())
            self.assertEqual(wf.read_text(encoding="utf-8"), before)

    def test_list_rules(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--list-rules"])
        self.assertEqual(rc, 0)
        self.assertIn("AT001", buf.getvalue())
        self.assertIn("AT012", buf.getvalue())

    def test_html_studio_dashboard_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_sample_repo(tmp)
            out_file = root / "studio.html"
            rc = main([str(root), "--format", "html", "--output", str(out_file), "--fail-on", "none"])
            self.assertEqual(rc, 0)
            html_text = out_file.read_text(encoding="utf-8")
            self.assertIn("action-trim Studio", html_text)
            self.assertIn("Interactive Monthly CI Savings Estimator", html_text)
            self.assertIn("Simulate <code>--fix</code>", html_text)
            self.assertIn("Live Before vs. After YAML Workbench", html_text)
            self.assertIn("Copy Fixed YAML", html_text)
            self.assertIn("Download Fixed YAML", html_text)
            self.assertIn("Download Score Card (SVG)", html_text)
            self.assertIn("Copy README Badge", html_text)
            self.assertIn("Visual CI Pipeline Timeout", html_text)
            self.assertIn("CO₂ Saved:", html_text)
            self.assertIn("Paste Any Workflow YAML", html_text)
            self.assertIn("CI Job &amp; Runner Cost Breakdown", html_text)
            self.assertIn("Supercharge Claude", html_text)
            self.assertIn("Multi-Agent Swarm Model Router", html_text)
            self.assertIn("action-trim swarm-init", html_text)
            self.assertIn("claude-opus-5-6", html_text)
            self.assertIn("claude-sonnet-5-6", html_text)
            self.assertIn("claude-haiku-5-5", html_text)
            self.assertIn('data-theme="light"', html_text)
            self.assertIn("themeToggleBtn", html_text)
            # Ensure exactly one <script> block and valid embedded JSON state
            self.assertEqual(html_text.count("<script>"), 1)
            self.assertEqual(html_text.count("</script>"), 1)
            match = re.search(r"const WORKSPACE_STATE = (\{.*?\});\n", html_text)
            self.assertIsNotNone(match)
            assert match is not None
            embedded = json.loads(match.group(1))
            self.assertFalse(embedded["studio_mode"])
            self.assertEqual(len(embedded["workflows"]), 1)
            self.assertIn("# Keep this header comment intact", embedded["workflows"][0]["raw_text"])
            self.assertGreaterEqual(len(embedded["jobs"]), 1)
            self.assertGreaterEqual(len(embedded["samples"]), 2)
            self.assertIn("claude_brief", embedded)
            self.assertIn("claude_brief_stats", embedded)

    def test_claude_format_and_claude_setup_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_sample_repo(tmp)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main([str(root), "--format", "claude", "--fail-on", "none"])
            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertIn("# action-trim|", out)

            setup_buf = io.StringIO()
            with redirect_stdout(setup_buf):
                rc2 = main(["claude-setup", str(root)])
            self.assertEqual(rc2, 0)
            self.assertTrue((root / ".claude" / "skills" / "optimize-ci" / "SKILL.md").is_file())
            self.assertTrue((root / ".claude" / "settings.json").is_file())

            swarm_buf = io.StringIO()
            with redirect_stdout(swarm_buf):
                rc3 = main(["swarm-init", str(root)])
            self.assertEqual(rc3, 0)
            self.assertIn("Multi-Agent Swarm Kit", swarm_buf.getvalue())
            self.assertTrue((root / ".claude" / "swarm-models.json").is_file())
            self.assertTrue((root / ".claude" / "skills" / "swarm-ci" / "SKILL.md").is_file())
            self.assertTrue((root / ".claude" / "agents" / "ci-verifier.md").is_file())
            self.assertTrue((root / ".claude" / "agents" / "ci-triage.md").is_file())

    def test_badge_cli_writes_valid_badge_and_scorecard_svg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_sample_repo(tmp)
            badge_out = root / "out" / "ci-badge.svg"
            card_out = root / "out" / "ci-scorecard.svg"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["badge", str(root), "--out", str(badge_out), "--card", str(card_out)])
            self.assertEqual(rc, 0)
            self.assertTrue(badge_out.is_file())
            self.assertTrue(card_out.is_file())
            self.assertIn("README.md snippet:", buf.getvalue())
            badge_xml = ET.fromstring(badge_out.read_text(encoding="utf-8"))
            card_xml = ET.fromstring(card_out.read_text(encoding="utf-8"))
            self.assertTrue(badge_xml.tag.endswith("svg"))
            self.assertTrue(card_xml.tag.endswith("svg"))

    def test_studio_cli_parser_and_missing_path(self) -> None:
        parser = _build_studio_parser()
        args = parser.parse_args(["demo/sample-repo", "--port", "9001", "--no-open"])
        self.assertEqual(args.path, "demo/sample-repo")
        self.assertEqual(args.port, 9001)
        self.assertTrue(args.no_open)

        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc = main(["studio", "/nonexistent/path/action-trim-test", "--no-open"])
        self.assertEqual(rc, 2)
        self.assertIn("path not found", err_buf.getvalue())


class StudioServerTests(unittest.TestCase):
    def _make_repo(self, tmp: str) -> Path:
        root = Path(tmp)
        wf_dir = root / ".github" / "workflows"
        wf_dir.mkdir(parents=True)
        (root / "package-lock.json").write_text("{}\n", encoding="utf-8")
        (wf_dir / "ci.yml").write_text(
            """\
# Top workflow comment must stay
name: Studio Test CI
on: [push, pull_request]

jobs:
  build:
    # Job comment must stay
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
        with:
          fetch-depth: 0
      - uses: actions/setup-node@v3
        with:
          node-version: 20
      - run: |
          npm install
          npm test
""",
            encoding="utf-8",
        )
        return root

    def test_studio_http_endpoints_and_security(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_repo(tmp)
            wf = root / ".github" / "workflows" / "ci.yml"
            server = create_studio_server(root, host="127.0.0.1", port=0, quiet=True)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{port}"

            try:
                # 1. GET / serves live studio HTML with studio_mode=true
                with urllib.request.urlopen(f"{base}/", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("text/html", resp.headers.get("Content-Type", ""))
                    body = resp.read().decode("utf-8")
                    self.assertIn("action-trim Studio", body)
                    self.assertIn('"studio_mode": true', body)

                # 2. GET /api/state returns current audit report & workflows
                status, state = _http_json(f"{base}/api/state")
                self.assertEqual(status, 200)
                self.assertTrue(state["studio_mode"])
                self.assertEqual(state["workflows_scanned"], 1)
                self.assertGreater(len(state["findings"]), 0)
                self.assertEqual(len(state["workflows"]), 1)
                self.assertIn("raw_text", state["workflows"][0])
                self.assertIn("fixed_text", state["workflows"][0])
                initial_score = state["score"]

                # 3. POST /api/audit runs real rules in memory on arbitrary pasted YAML
                custom_yaml = (
                    "# Pasted custom comment\n"
                    "name: Custom\n"
                    "on: [push, pull_request]\n"
                    "jobs:\n"
                    "  lint:\n"
                    "    runs-on: ubuntu-latest\n"
                    "    steps:\n"
                    "      - uses: actions/checkout@v4\n"
                    "      - run: echo hi\n"
                )
                status, audited = _http_json(
                    f"{base}/api/audit",
                    method="POST",
                    payload={"yaml": custom_yaml, "filename": "custom.yml"},
                )
                self.assertEqual(status, 200)
                self.assertEqual(audited["repo_name"], "custom.yml")
                rule_ids = {f["rule_id"] for f in audited["findings"]}
                self.assertIn("AT001", rule_ids)
                self.assertIn("AT002", rule_ids)
                self.assertIn("AT006", rule_ids)
                self.assertIn("# Pasted custom comment", audited["fixed_yaml"])
                self.assertIn("timeout-minutes: 15", audited["fixed_yaml"])

                # Bad /api/audit payload -> 400
                status, err_data = _http_json(
                    f"{base}/api/audit",
                    method="POST",
                    payload={"filename": "missing-yaml.yml"},
                )
                self.assertEqual(status, 400)
                self.assertIn("error", err_data)

                # 4. POST /api/apply rejects path traversal attempts!
                for bad_file in ("../escape.yml", "/etc/passwd", ".github/workflows/../../etc/hosts", "other.yml"):
                    status, err_data = _http_json(
                        f"{base}/api/apply",
                        method="POST",
                        payload={"rule_ids": ["AT002"], "file": bad_file},
                    )
                    self.assertEqual(status, 403, f"Expected 403 for {bad_file}")
                    self.assertIn("error", err_data)

                # 5. POST /api/apply safely applies selected rule_ids to disk
                status, applied = _http_json(
                    f"{base}/api/apply",
                    method="POST",
                    payload={"rule_ids": ["AT001", "AT002", "AT006"], "file": ".github/workflows/ci.yml"},
                )
                self.assertEqual(status, 200)
                self.assertTrue(applied["ok"])
                self.assertGreaterEqual(applied["applied"], 3)
                updated_disk = wf.read_text(encoding="utf-8")
                self.assertIn("# Top workflow comment must stay", updated_disk)
                self.assertIn("# Job comment must stay", updated_disk)
                self.assertIn("timeout-minutes: 15", updated_disk)
                self.assertIn("permissions:", updated_disk)
                self.assertIn("concurrency:", updated_disk)
                self.assertGreaterEqual(applied["score"], initial_score)

                # 6. Applying remaining fixable patches via patch_indices succeeds & is idempotent
                rem_indices = [f["id"] for f in applied["findings"] if f["fixable"]]
                if rem_indices:
                    status, applied2 = _http_json(
                        f"{base}/api/apply",
                        method="POST",
                        payload={"patch_indices": rem_indices, "file": ".github/workflows/ci.yml"},
                    )
                    self.assertEqual(status, 200)
                    self.assertEqual(
                        sum(1 for f in applied2["findings"] if f["fixable"]),
                        0,
                    )
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
