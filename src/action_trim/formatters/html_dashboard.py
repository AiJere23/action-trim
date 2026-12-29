"""Self-contained interactive HTML5 Studio Dashboard formatter (zero external deps).

Clean, bright warm-editorial light theme by default (inspired by Claude.ai / Linear / Stripe)
with a built-in Dark Mode toggle and high-contrast dark slate `#18181B` code/YAML blocks.
Used both by standalone `action-trim --format html` (100% offline via `file://`)
and by the live local web server `action-trim studio` (`studio_mode=True`).
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from action_trim import __version__
from action_trim.engine import (
    SCORE_DECAY_EXPONENT,
    SCORE_DECAY_SCALE,
    SEVERITY_PENALTY,
    audit_workflow_text,
    compute_score_and_grade,
)
from action_trim.fixer import apply_selected_fixes_to_text, unified_diff_text
from action_trim.formatters.claude_fmt import compute_claude_brief_stats, format_claude
from action_trim.models import AuditReport, Finding, FixPatch, JobNode, Severity, WorkflowDoc
from action_trim.swarm_kit import SWARM_MODEL_ROLES, estimate_swarm_savings

_MACOS_RE = re.compile(r"\bmacos(?:-[A-Za-z0-9_.]+)?\b", re.IGNORECASE)
_WINDOWS_RE = re.compile(r"\bwindows(?:-[A-Za-z0-9_.]+)?\b", re.IGNORECASE)
_LINUX_RE = re.compile(r"\b(?:ubuntu(?:-[A-Za-z0-9_.]+)?|linux)\b", re.IGNORECASE)
_CLAUDE_RULE_IDS = {"AT013", "AT014", "AT015", "AT016"}

# Realistic built-in sample workflows for the "Paste / Try YAML" drawer.
_SAMPLE_WORKFLOWS: List[Dict[str, str]] = [
    {
        "id": "saas-ci",
        "label": "Bloated SaaS CI (Node + macOS + Docker)",
        "filename": "ci.yml",
        "yaml": (
            "# Sample bloated SaaS CI workflow\n"
            "name: Web App CI\n"
            "on: [push, pull_request]\n"
            "\n"
            "jobs:\n"
            "  build-and-test:\n"
            "    # Runs across Linux and 10x macOS runners\n"
            "    runs-on: ${{ matrix.os }}\n"
            "    strategy:\n"
            "      fail-fast: false\n"
            "      matrix:\n"
            "        os: [ubuntu-latest, macos-latest]\n"
            "    steps:\n"
            "      - uses: actions/checkout@v3\n"
            "        with:\n"
            "          fetch-depth: 0\n"
            "      - uses: actions/setup-node@v3\n"
            "        with:\n"
            "          node-version: 20\n"
            "      - name: Install and test\n"
            "        run: |\n"
            "          npm install\n"
            "          npm test\n"
            "      - name: Upload coverage\n"
            "        uses: actions/upload-artifact@v3\n"
            "        with:\n"
            "          name: coverage\n"
            "          path: coverage/\n"
            "\n"
            "  docker-preview:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - uses: actions/checkout@v4\n"
            "      - uses: docker/build-push-action@v6\n"
            "        with:\n"
            "          context: .\n"
            "          push: false\n"
        ),
    },
    {
        "id": "python-docker",
        "label": "Python + Docker Pipeline",
        "filename": "python-ci.yml",
        "yaml": (
            "# Python service CI workflow\n"
            "name: Python Service\n"
            "on: [push, pull_request]\n"
            "\n"
            "jobs:\n"
            "  pytest:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - uses: actions/checkout@v3\n"
            "        with:\n"
            "          fetch-depth: 0\n"
            "      - uses: actions/setup-python@v4\n"
            "        with:\n"
            "          python-version: '3.11'\n"
            "      - name: Run tests\n"
            "        run: pytest -q\n"
            "      - uses: actions/upload-artifact@v3\n"
            "        with:\n"
            "          name: test-results\n"
            "          path: reports/\n"
            "\n"
            "  container:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - uses: actions/checkout@v4\n"
            "      - uses: docker/build-push-action@v5\n"
            "        with:\n"
            "          context: .\n"
            "          push: false\n"
        ),
    },
    {
        "id": "claude-review",
        "label": "Bloated Claude Code PR Reviewer",
        "filename": "claude-review.yml",
        "yaml": (
            "# AI PR review workflow using Claude Code Action\n"
            "name: Claude Code PR Review\n"
            "on: [push, pull_request]\n"
            "\n"
            "jobs:\n"
            "  claude-review:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - uses: actions/checkout@v4\n"
            "      - name: Run Claude Code Review\n"
            "        uses: anthropics/claude-code-action@v1\n"
            "        with:\n"
            "          anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}\n"
            "          claude_args: --model claude-3-5-sonnet-20241022\n"
            "          prompt: Review this pull request for bugs and security issues.\n"
        ),
    },
    {
        "id": "clean-ref",
        "label": "Lean 100/100 Reference",
        "filename": "lean-ci.yml",
        "yaml": (
            "# Lean, fast, least-privilege CI workflow\n"
            "name: Lean CI\n"
            "on:\n"
            "  push:\n"
            "    branches: [main]\n"
            "    paths-ignore:\n"
            "      - '**.md'\n"
            "      - 'docs/**'\n"
            "  pull_request:\n"
            "    paths-ignore:\n"
            "      - '**.md'\n"
            "      - 'docs/**'\n"
            "\n"
            "permissions:\n"
            "  contents: read\n"
            "\n"
            "concurrency:\n"
            "  group: ${{ github.workflow }}-${{ github.ref }}\n"
            "  cancel-in-progress: true\n"
            "\n"
            "jobs:\n"
            "  test:\n"
            "    runs-on: ubuntu-latest\n"
            "    timeout-minutes: 15\n"
            "    steps:\n"
            "      - uses: actions/checkout@v4\n"
            "      - uses: actions/setup-go@v5\n"
            "        with:\n"
            "          go-version: '1.22'\n"
            "          cache: true\n"
            "      - run: go test ./...\n"
        ),
    },
]


def _rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _detect_job_runner(doc: WorkflowDoc, job: JobNode) -> Tuple[str, int, str]:
    """Return (badge_label, multiplier, tier) for a parsed job."""
    job_slice = "\n".join(doc.lines[max(0, job.line - 1) : min(len(doc.lines), job.end_line)])
    runs_on_text = f"{job.runs_on or ''}\n{job_slice}"

    has_mac = bool(_MACOS_RE.search(runs_on_text))
    has_win = bool(_WINDOWS_RE.search(runs_on_text))
    has_linux = bool(_LINUX_RE.search(runs_on_text))

    if has_mac:
        parts = ["10x macOS"]
        if has_win:
            parts.append("2x Win")
        if has_linux:
            parts.append("1x Linux")
        return (" + ".join(parts), 10, "high")
    if has_win:
        label = "2x Windows + 1x Linux" if has_linux else "2x Windows"
        return (label, 2, "medium")
    if job.uses:
        return ("Reusable WF", 1, "normal")
    return ("1x Linux", 1, "normal")


def _job_uses_claude_action(job: JobNode) -> bool:
    for step in job.steps:
        if step.uses and "claude" in step.uses.lower():
            return True
    return False


def _extract_jobs_payload(
    doc: WorkflowDoc,
    rel_file: str,
    indexed_findings: List[Tuple[int, Finding]],
) -> List[Dict[str, Any]]:
    jobs_out: List[Dict[str, Any]] = []
    for job in doc.jobs:
        runner_badge, runner_mult, runner_tier = _detect_job_runner(doc, job)
        job_finding_ids: List[int] = []
        timeout_fix_id: Optional[int] = None
        for idx, finding in indexed_findings:
            if finding.line >= job.line and finding.line <= job.end_line:
                job_finding_ids.append(idx)
                if finding.rule_id == "AT002" and finding.fix is not None and timeout_fix_id is None:
                    timeout_fix_id = idx

        jobs_out.append(
            {
                "job_id": job.job_id,
                "file": rel_file,
                "line": job.line,
                "end_line": job.end_line,
                "runs_on": job.runs_on or (job.uses or "ubuntu-latest"),
                "runner_badge": runner_badge,
                "runner_multiplier": runner_mult,
                "runner_tier": runner_tier,
                "uses_claude": _job_uses_claude_action(job),
                "timeout_minutes": job.timeout_minutes,
                "timeout_fix_id": timeout_fix_id,
                "steps_count": len(job.steps),
                "has_matrix": job.has_matrix,
                "fail_fast": job.fail_fast,
                "finding_ids": job_finding_ids,
            }
        )
    return jobs_out


def _render_claude_brief_and_stats(report: AuditReport) -> Tuple[str, Dict[str, int]]:
    """Return `(claude_brief_text, stats_dict)` using `format_claude`."""
    brief = format_claude(report)
    stats = compute_claude_brief_stats(report, brief_text=brief)
    return brief, stats


def build_studio_state(
    report: AuditReport,
    *,
    studio_mode: bool = False,
    include_samples: bool = False,
) -> Dict[str, Any]:
    """Serialize an AuditReport into the complete interactive Studio state payload."""
    wf_count = max(1, len(report.workflows))
    remaining_after_fix = [f for f in report.findings if f.fix is None]
    sim_score, sim_grade = compute_score_and_grade(remaining_after_fix, workflow_count=wf_count)
    sim_minutes = sum(f.estimated_minutes_saved for f in remaining_after_fix)

    findings_by_rel: Dict[str, List[Tuple[int, Finding]]] = {}
    patches_by_rel: Dict[str, List[FixPatch]] = {}
    findings_payload: List[Dict[str, Any]] = []

    for idx, f in enumerate(report.findings):
        rel_file = _rel(f.file_path, report.root_path)
        findings_by_rel.setdefault(rel_file, []).append((idx, f))
        patch_dict: Optional[Dict[str, Any]] = None
        if f.fix is not None:
            patches_by_rel.setdefault(rel_file, []).append(f.fix)
            patch_dict = {
                "start_line": f.fix.start_line,
                "end_line": f.fix.end_line,
                "new_lines": list(f.fix.new_lines),
                "description": f.fix.description,
            }

        is_claude_rule = (
            f.rule_id in _CLAUDE_RULE_IDS
            or "claude" in f.slug.lower()
            or "claude" in f.message.lower()
        )
        findings_payload.append(
            {
                "id": idx,
                "rule_id": f.rule_id,
                "slug": f.slug,
                "severity": f.severity.value,
                "category": f.category.value,
                "is_claude": is_claude_rule,
                "file": rel_file,
                "line": f.line,
                "message": f.message,
                "suggestion": f.suggestion,
                "fixable": f.fix is not None,
                "fix_description": f.fix.description if f.fix is not None else "",
                "minutes": f.estimated_minutes_saved,
                "patch": patch_dict,
            }
        )

    workflows_payload: List[Dict[str, Any]] = []
    diffs_payload: List[Dict[str, str]] = []
    all_jobs: List[Dict[str, Any]] = []

    for doc in report.workflows:
        rel_file = _rel(doc.file_path, report.root_path)
        wf_patches = patches_by_rel.get(rel_file, [])
        fixed_text = (
            apply_selected_fixes_to_text(doc.raw_text, wf_patches) if wf_patches else doc.raw_text
        )
        jobs_for_doc = _extract_jobs_payload(doc, rel_file, findings_by_rel.get(rel_file, []))
        all_jobs.extend(jobs_for_doc)

        workflows_payload.append(
            {
                "file": rel_file,
                "filename": doc.file_path.name,
                "name": doc.name or doc.file_path.name,
                "raw_text": doc.raw_text,
                "fixed_text": fixed_text,
                "jobs": jobs_for_doc,
            }
        )

        diff_str = unified_diff_text(doc.raw_text, fixed_text, filename=doc.file_path.name)
        if diff_str:
            diffs_payload.append({"file": rel_file, "diff": diff_str})

    claude_brief, claude_brief_stats = _render_claude_brief_and_stats(report)
    claude_findings_count = sum(1 for item in findings_payload if item["is_claude"])
    swarm_savings = estimate_swarm_savings()
    swarm_tiers = [
        {
            "roles": "Coordinator / Architect / Verifier",
            "model": SWARM_MODEL_ROLES["coordinator"]["model"],
            "display_name": SWARM_MODEL_ROLES["coordinator"]["display_name"],
            "pricing": "$4 / $20 per 1M",
            "badge": SWARM_MODEL_ROLES["coordinator"]["cost_vs_opus"],
        },
        {
            "roles": "Parallel Coding Workers",
            "model": SWARM_MODEL_ROLES["worker"]["model"],
            "display_name": SWARM_MODEL_ROLES["worker"]["display_name"],
            "pricing": "$2 / $10 per 1M",
            "badge": SWARM_MODEL_ROLES["worker"]["cost_vs_opus"],
        },
        {
            "roles": "Monitor / Triage / Log-Filter",
            "model": SWARM_MODEL_ROLES["monitor"]["model"],
            "display_name": SWARM_MODEL_ROLES["monitor"]["display_name"],
            "pricing": "$0.10 / $0.50 per 1M",
            "badge": SWARM_MODEL_ROLES["monitor"]["cost_vs_opus"],
        },
        {
            "roles": "Deep Autonomous Migrations",
            "model": SWARM_MODEL_ROLES["migration"]["model"],
            "display_name": SWARM_MODEL_ROLES["migration"]["display_name"],
            "pricing": "$8 / $40 per 1M",
            "badge": SWARM_MODEL_ROLES["migration"]["cost_vs_opus"],
        },
    ]

    state: Dict[str, Any] = {
        "version": __version__,
        "studio_mode": studio_mode,
        "repo_name": report.root_path.name or "repository",
        "workflows_scanned": len(report.workflows),
        "score": report.score,
        "grade": report.grade,
        "sim_score": sim_score,
        "sim_grade": sim_grade,
        "minutes": report.estimated_monthly_minutes_at_risk,
        "sim_minutes": sim_minutes,
        "fixable_count": report.fixable_count,
        "claude_findings_count": claude_findings_count,
        "claude_brief": claude_brief,
        "claude_brief_stats": claude_brief_stats,
        "swarm_kit": {
            "tiers": swarm_tiers,
            "savings": swarm_savings,
        },
        "scoring": {
            "error": SEVERITY_PENALTY[Severity.ERROR],
            "warning": SEVERITY_PENALTY[Severity.WARNING],
            "info": SEVERITY_PENALTY[Severity.INFO],
            "scale": SCORE_DECAY_SCALE,
            "exponent": SCORE_DECAY_EXPONENT,
        },
        "workflows": workflows_payload,
        "jobs": all_jobs,
        "findings": findings_payload,
        "diffs": diffs_payload,
    }

    if include_samples:
        state["samples"] = _build_preaudited_samples()

    return state


def _build_preaudited_samples() -> List[Dict[str, Any]]:
    """Pre-audit built-in sample workflows in memory so offline HTML can switch live."""
    out: List[Dict[str, Any]] = []
    for sample in _SAMPLE_WORKFLOWS:
        doc, findings = audit_workflow_text(
            sample["yaml"],
            filename=sample["filename"],
            ignore_ids=None,
            repo_root=None,
        )
        score, grade = compute_score_and_grade(findings)
        est_minutes = sum(f.estimated_minutes_saved for f in findings)
        sample_report = AuditReport(
            root_path=Path("."),
            workflows=[doc],
            findings=findings,
            score=score,
            grade=grade,
            estimated_monthly_minutes_at_risk=est_minutes,
        )
        sample_state = build_studio_state(sample_report, studio_mode=False, include_samples=False)
        sample_state["repo_name"] = sample["label"]
        out.append(
            {
                "id": sample["id"],
                "label": sample["label"],
                "filename": sample["filename"],
                "yaml": sample["yaml"],
                "state": sample_state,
            }
        )
    return out


_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>action-trim Studio — __STUDIO_TITLE__</title>
<style>
  :root,
  [data-theme="light"] {
    --bg: #FAF9F5;
    --surface: #FFFFFF;
    --surface-subtle: #F4F2EC;
    --border: #E5E3DC;
    --border-strong: #D1CEC4;
    --shadow: 0 1px 3px rgba(20, 20, 19, 0.05), 0 1px 2px rgba(20, 20, 19, 0.03);
    --text: #141413;
    --muted: #5C5A52;
    --dim: #7B786F;
    --accent: #D97757;
    --accent-hover: #C26142;
    --accent-soft: #FDF1EC;
    --accent-border: #F2C9B8;
    --green: #059669;
    --green-soft: #ECFDF5;
    --green-border: #A7F3D0;
    --green-text: #047857;
    --amber: #D97706;
    --amber-soft: #FFFBEB;
    --amber-border: #FDE68A;
    --amber-text: #B45309;
    --red: #DC2626;
    --red-soft: #FEF2F2;
    --red-border: #FECACA;
    --red-text: #B91C1C;
    --blue: #0284C7;
    --blue-soft: #F0F9FF;
    --blue-border: #BAE6FD;
    --blue-text: #0369A1;
    --ring-track: #EAE7DF;
    --code-bg: #18181B;
    --code-head: #222227;
    --code-border: #2E2E36;
    --code-text: #E4E4E7;
    --code-dim: #71717A;
    --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  }

  [data-theme="dark"] {
    --bg: #111216;
    --surface: #181A20;
    --surface-subtle: #1F222A;
    --border: #2A2E38;
    --border-strong: #3B404E;
    --shadow: 0 2px 6px rgba(0, 0, 0, 0.28);
    --text: #F4F4F5;
    --muted: #A1A1AA;
    --dim: #71717A;
    --accent: #E08263;
    --accent-hover: #EA9376;
    --accent-soft: rgba(217, 119, 87, 0.16);
    --accent-border: rgba(217, 119, 87, 0.36);
    --green: #10B981;
    --green-soft: rgba(16, 185, 129, 0.14);
    --green-border: rgba(16, 185, 129, 0.36);
    --green-text: #34D399;
    --amber: #F59E0B;
    --amber-soft: rgba(245, 158, 11, 0.14);
    --amber-border: rgba(245, 158, 11, 0.34);
    --amber-text: #FCD34D;
    --red: #EF4444;
    --red-soft: rgba(239, 68, 68, 0.15);
    --red-border: rgba(239, 68, 68, 0.34);
    --red-text: #FCA5A5;
    --blue: #38BDF8;
    --blue-soft: rgba(56, 189, 248, 0.14);
    --blue-border: rgba(56, 189, 248, 0.34);
    --blue-text: #7DD3FC;
    --ring-track: #272B35;
    --code-bg: #121215;
    --code-head: #1B1B20;
    --code-border: #2B2B33;
    --code-text: #E4E4E7;
    --code-dim: #71717A;
  }

  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", "Helvetica Neue", sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }
  .wrap {
    max-width: 1340px;
    margin: 0 auto;
    padding: 20px 24px 52px;
  }

  /* Header */
  header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding-bottom: 18px;
    margin-bottom: 18px;
    border-bottom: 1px solid var(--border);
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .logo {
    width: 40px;
    height: 40px;
    border-radius: 10px;
    background: var(--accent);
    display: grid;
    place-items: center;
    color: #FFFFFF;
    flex-shrink: 0;
  }
  .brand-title {
    display: flex;
    align-items: center;
    gap: 9px;
    flex-wrap: wrap;
  }
  .brand h1 {
    margin: 0;
    font-size: 20px;
    font-weight: 700;
    letter-spacing: -0.02em;
  }
  .live-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    padding: 2px 9px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface-subtle);
    color: var(--muted);
  }
  .live-badge.live {
    background: var(--green-soft);
    border-color: var(--green-border);
    color: var(--green-text);
  }
  .live-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: currentColor;
  }
  .brand .sub {
    font-size: 13px;
    color: var(--muted);
    margin-top: 1px;
  }
  .header-actions {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }

  /* Buttons */
  .btn {
    appearance: none;
    border: 1px solid var(--border-strong);
    background: var(--surface);
    color: var(--text);
    padding: 7px 13px;
    border-radius: 9px;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
    transition: background 0.14s ease, border-color 0.14s ease, transform 0.12s ease;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    white-space: nowrap;
  }
  .btn:hover:not(:disabled) {
    background: var(--surface-subtle);
    border-color: var(--dim);
  }
  .btn:disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }
  .btn-primary {
    background: var(--accent);
    color: #FFFFFF;
    border-color: var(--accent);
  }
  .btn-primary:hover:not(:disabled) {
    background: var(--accent-hover);
    border-color: var(--accent-hover);
  }
  .btn-primary.active {
    background: #141413;
    color: #FFFFFF;
    border-color: #141413;
  }
  [data-theme="dark"] .btn-primary.active {
    background: #F4F4F5;
    color: #111216;
    border-color: #F4F4F5;
  }
  .btn-apply {
    background: var(--green);
    color: #FFFFFF;
    border-color: var(--green);
  }
  .btn-apply:hover:not(:disabled) {
    background: #047857;
    border-color: #047857;
  }
  .btn-sm {
    padding: 5px 10px;
    font-size: 12px;
    border-radius: 7px;
  }
  code {
    font-family: var(--mono);
    font-size: 0.92em;
  }

  /* Custom YAML active banner */
  .banner {
    display: none;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 14px;
    border-radius: 10px;
    margin-bottom: 16px;
    background: var(--blue-soft);
    border: 1px solid var(--blue-border);
    color: var(--blue-text);
    font-size: 13px;
    font-weight: 500;
  }
  .banner.show { display: flex; }

  /* Cards & Grid */
  .card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 18px;
    box-shadow: var(--shadow);
  }
  .hero-grid {
    display: grid;
    grid-template-columns: 264px 1fr;
    gap: 16px;
    margin-bottom: 16px;
  }
  @media (max-width: 920px) {
    .hero-grid { grid-template-columns: 1fr; }
  }

  /* Gauge */
  .gauge-card {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
  }
  .gauge-wrap {
    position: relative;
    width: 170px;
    height: 170px;
  }
  .gauge-svg {
    width: 170px;
    height: 170px;
    transform: rotate(-90deg);
  }
  .gauge-bg {
    fill: none;
    stroke: var(--ring-track);
    stroke-width: 12;
  }
  .gauge-fg {
    fill: none;
    stroke-width: 12;
    stroke-linecap: round;
    transition: stroke-dashoffset 0.55s cubic-bezier(.22,1,.36,1), stroke 0.3s ease;
  }
  .gauge-center {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
  }
  .grade {
    font-size: 46px;
    font-weight: 800;
    line-height: 1;
    letter-spacing: -0.04em;
  }
  .score-sub {
    font-size: 13.5px;
    color: var(--muted);
    margin-top: 4px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .mode-pill {
    margin-top: 10px;
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 600;
    background: var(--surface-subtle);
    border: 1px solid var(--border);
    color: var(--muted);
  }
  .mode-pill.sim {
    background: var(--green-soft);
    border-color: var(--green-border);
    color: var(--green-text);
  }
  .gauge-meta {
    margin-top: 6px;
    font-size: 11.5px;
    color: var(--dim);
  }

  /* KPIs & Savings Calculator */
  .metrics-col {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 10px;
  }
  @media (max-width: 780px) {
    .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  }
  .kpi {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 12px 14px;
    box-shadow: var(--shadow);
  }
  .kpi-label {
    font-size: 10.5px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
    font-weight: 700;
  }
  .kpi-val {
    font-size: 25px;
    font-weight: 800;
    margin-top: 3px;
    letter-spacing: -0.02em;
    font-variant-numeric: tabular-nums;
  }
  .kpi-note {
    font-size: 11.5px;
    color: var(--muted);
  }
  .calc-box {
    background: var(--surface-subtle);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 14px 16px;
  }
  .calc-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 10px;
    flex-wrap: wrap;
    gap: 8px;
  }
  .calc-head h3 {
    margin: 0;
    font-size: 13.5px;
    font-weight: 700;
  }
  .calc-scope {
    font-size: 11.5px;
    color: var(--accent);
    font-weight: 600;
    margin-left: 8px;
  }
  .calc-results {
    display: flex;
    gap: 16px;
    flex-wrap: wrap;
    font-size: 12.5px;
    color: var(--muted);
  }
  .calc-results strong {
    color: var(--green-text);
    font-size: 14.5px;
    font-variant-numeric: tabular-nums;
  }
  .sliders {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 14px;
  }
  @media (max-width: 720px) {
    .sliders { grid-template-columns: 1fr; }
  }
  .slider-item label {
    display: flex;
    justify-content: space-between;
    font-size: 11.5px;
    color: var(--muted);
    margin-bottom: 4px;
  }
  .slider-item label span {
    color: var(--text);
    font-weight: 700;
    font-variant-numeric: tabular-nums;
  }
  input[type="range"] {
    width: 100%;
    accent-color: var(--accent);
    cursor: pointer;
  }

  /* Supercharge Claude Code Panel */
  .claude-card {
    margin-bottom: 18px;
    border-left: 4px solid var(--accent);
  }
  .claude-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 12px;
  }
  .claude-head h2 {
    margin: 0;
    font-size: 15.5px;
    font-weight: 700;
    letter-spacing: -0.01em;
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .claude-pill {
    font-size: 11px;
    font-weight: 700;
    padding: 2px 9px;
    border-radius: 999px;
    background: var(--accent-soft);
    border: 1px solid var(--accent-border);
    color: var(--accent);
  }
  .claude-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
  }
  @media (max-width: 900px) {
    .claude-grid { grid-template-columns: 1fr; }
  }
  .claude-tile {
    background: var(--surface-subtle);
    border: 1px solid var(--border);
    border-radius: 11px;
    padding: 13px 14px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 10px;
  }
  .claude-tile h4 {
    margin: 0 0 4px 0;
    font-size: 13px;
    font-weight: 700;
  }
  .claude-tile p {
    margin: 0;
    font-size: 12px;
    color: var(--muted);
    line-height: 1.45;
  }
  .claude-cmd {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    background: var(--code-bg);
    color: #F4F4F5;
    border-radius: 8px;
    padding: 7px 10px;
    font-family: var(--mono);
    font-size: 11.5px;
  }
  .claude-brief-box {
    margin-top: 12px;
    display: none;
  }
  .claude-brief-box.open {
    display: block;
  }
  .claude-brief-pre {
    margin: 0;
    background: var(--code-bg);
    color: var(--code-text);
    border: 1px solid var(--code-border);
    border-radius: 10px;
    padding: 12px 14px;
    font-family: var(--mono);
    font-size: 12px;
    line-height: 1.5;
    overflow-x: auto;
    max-height: 220px;
    overflow-y: auto;
  }
  .swarm-box {
    margin-top: 12px;
    padding-top: 12px;
    border-top: 1px solid var(--border);
  }
  .swarm-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 10px;
  }
  .swarm-top h3 {
    margin: 0;
    font-size: 13.5px;
    font-weight: 700;
  }
  .swarm-metrics {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    font-size: 12px;
    color: var(--muted);
  }
  .swarm-metrics strong {
    color: var(--green-text);
  }
  .swarm-tiers {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 8px;
  }
  @media (max-width: 960px) {
    .swarm-tiers { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  }
  @media (max-width: 560px) {
    .swarm-tiers { grid-template-columns: 1fr; }
  }
  .swarm-tier {
    background: var(--surface-subtle);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 10px 12px;
  }
  .swarm-role {
    font-size: 11px;
    font-weight: 700;
    color: var(--muted);
    margin-bottom: 3px;
  }
  .swarm-model {
    font-family: var(--mono);
    font-size: 12px;
    font-weight: 700;
    color: var(--text);
  }
  .swarm-price {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
    margin-top: 5px;
    font-size: 11px;
    color: var(--dim);
  }

  /* Jobs Strip */
  .section-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 10px;
    flex-wrap: wrap;
  }
  .section-head h2 {
    margin: 0;
    font-size: 15px;
    font-weight: 700;
    letter-spacing: -0.01em;
  }
  .jobs-strip {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
    gap: 10px;
    margin-bottom: 18px;
  }
  .job-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 12px 14px;
    box-shadow: var(--shadow);
    display: flex;
    flex-direction: column;
    gap: 7px;
  }
  .job-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .job-name {
    font-family: var(--mono);
    font-size: 13px;
    font-weight: 700;
  }
  .job-file {
    font-family: var(--mono);
    font-size: 11px;
    color: var(--dim);
  }
  .job-badges {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .jbadge {
    font-family: var(--mono);
    font-size: 11px;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 6px;
    border: 1px solid transparent;
  }
  .jb-high { background: var(--red-soft); color: var(--red-text); border-color: var(--red-border); }
  .jb-med { background: var(--amber-soft); color: var(--amber-text); border-color: var(--amber-border); }
  .jb-norm { background: var(--blue-soft); color: var(--blue-text); border-color: var(--blue-border); }
  .jb-ok { background: var(--green-soft); color: var(--green-text); border-color: var(--green-border); }
  .jb-claude { background: var(--accent-soft); color: var(--accent); border-color: var(--accent-border); }
  .jb-muted { background: var(--surface-subtle); color: var(--muted); border-color: var(--border); }

  /* Visual CI Pipeline Timeline */
  .timeline-card {
    margin-bottom: 18px;
  }
  .timeline-list {
    display: flex;
    flex-direction: column;
    gap: 11px;
    margin-top: 10px;
  }
  .tl-row {
    display: grid;
    grid-template-columns: 220px 1fr 156px;
    gap: 12px;
    align-items: center;
  }
  @media (max-width: 820px) {
    .tl-row { grid-template-columns: 1fr; gap: 6px; }
  }
  .tl-meta {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .tl-job {
    font-family: var(--mono);
    font-size: 12.5px;
    font-weight: 700;
    color: var(--text);
  }
  .tl-track {
    position: relative;
    height: 24px;
    background: var(--surface-subtle);
    border: 1px solid var(--border);
    border-radius: 7px;
    overflow: hidden;
  }
  .tl-bar {
    height: 100%;
    border-radius: 6px;
    display: flex;
    align-items: center;
    padding: 0 9px;
    font-family: var(--mono);
    font-size: 11px;
    font-weight: 700;
    white-space: nowrap;
    transition: width 0.45s cubic-bezier(.22,1,.36,1), background 0.3s ease;
  }
  .tl-bar.risk {
    background: linear-gradient(90deg, #DC2626, #EF4444);
    color: #FFFFFF;
  }
  .tl-bar.safe {
    background: linear-gradient(90deg, #059669, #10B981);
    color: #FFFFFF;
  }
  .tl-cap {
    text-align: right;
    font-family: var(--mono);
    font-size: 11.5px;
    font-weight: 700;
    white-space: nowrap;
  }
  .tl-cap.risk { color: var(--red-text); }
  .tl-cap.safe { color: var(--green-text); }

  /* Toolbar & Findings */
  .toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 10px;
  }
  .pills {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .pill {
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--muted);
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }
  .pill.active {
    background: var(--text);
    border-color: var(--text);
    color: var(--bg);
  }
  .toolbar-right {
    display: flex;
    align-items: center;
    gap: 7px;
    flex-wrap: wrap;
  }
  .search {
    background: var(--surface);
    border: 1px solid var(--border-strong);
    border-radius: 8px;
    color: var(--text);
    padding: 6px 10px;
    font-size: 12.5px;
    min-width: 205px;
  }
  .findings-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-bottom: 20px;
  }
  .finding {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 12px 14px;
    box-shadow: var(--shadow);
    display: grid;
    grid-template-columns: 24px auto 1fr auto;
    gap: 11px;
    align-items: start;
    transition: border-color 0.16s ease, background 0.16s ease;
  }
  .finding.resolved {
    border-color: var(--green-border);
    background: var(--green-soft);
  }
  .fix-check-wrap {
    display: flex;
    align-items: center;
    justify-content: center;
    padding-top: 2px;
  }
  .fix-check {
    width: 17px;
    height: 17px;
    accent-color: var(--green);
    cursor: pointer;
  }
  .manual-dot {
    width: 13px;
    height: 13px;
    border-radius: 4px;
    border: 1px dashed var(--dim);
    display: inline-block;
    opacity: 0.7;
  }
  .badge {
    padding: 2px 8px;
    border-radius: 6px;
    font-size: 10.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    font-family: var(--mono);
    white-space: nowrap;
    border: 1px solid transparent;
  }
  .sev-error { background: var(--red-soft); color: var(--red-text); border-color: var(--red-border); }
  .sev-warning { background: var(--amber-soft); color: var(--amber-text); border-color: var(--amber-border); }
  .sev-info { background: var(--blue-soft); color: var(--blue-text); border-color: var(--blue-border); }
  .sev-fixed { background: var(--green-soft); color: var(--green-text); border-color: var(--green-border); }
  .badge-claude { background: var(--accent-soft); color: var(--accent); border-color: var(--accent-border); }
  .rule-head {
    display: flex;
    align-items: center;
    gap: 7px;
    flex-wrap: wrap;
    margin-bottom: 3px;
  }
  .rule-id {
    font-family: var(--mono);
    font-weight: 700;
    font-size: 13px;
  }
  .file-loc {
    font-family: var(--mono);
    font-size: 12px;
    color: var(--blue-text);
  }
  .msg { font-size: 13.5px; color: var(--text); }
  .tip { font-size: 12px; color: var(--muted); margin-top: 3px; }
  .tag-cat {
    font-size: 10.5px;
    color: var(--muted);
    background: var(--surface-subtle);
    border: 1px solid var(--border);
    border-radius: 5px;
    padding: 1px 6px;
    text-transform: uppercase;
    font-weight: 600;
  }
  .finding-meta {
    text-align: right;
    font-size: 12px;
    color: var(--muted);
    white-space: nowrap;
  }
  .finding-meta .m-save {
    font-weight: 700;
    color: var(--amber-text);
  }
  .finding.resolved .finding-meta .m-save {
    color: var(--green-text);
  }

  /* Live Before/After Workbench (Dark slate #18181B ONLY for code blocks) */
  .wb-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
    margin-bottom: 12px;
  }
  .wb-title h3 {
    margin: 0;
    font-size: 16px;
    font-weight: 700;
  }
  .wb-sub {
    font-size: 12px;
    color: var(--muted);
    margin-top: 2px;
  }
  .wb-controls {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .tab-bar {
    display: inline-flex;
    background: var(--surface-subtle);
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 3px;
    gap: 3px;
  }
  .tab-btn {
    border: none;
    background: transparent;
    color: var(--muted);
    padding: 5px 11px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }
  .tab-btn.active {
    background: var(--surface);
    color: var(--text);
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.08);
  }
  .file-tabs {
    display: flex;
    gap: 6px;
    margin-bottom: 10px;
    flex-wrap: wrap;
  }
  .sbs-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }
  @media (max-width: 960px) {
    .sbs-grid { grid-template-columns: 1fr; }
  }
  .code-pane {
    background: var(--code-bg);
    border: 1px solid var(--code-border);
    border-radius: 12px;
    overflow: hidden;
    color: var(--code-text);
  }
  .code-pane-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 12px;
    background: var(--code-head);
    border-bottom: 1px solid var(--code-border);
    font-size: 12px;
    font-weight: 600;
  }
  .code-pane-head .tag-before { color: #FCA5A5; }
  .code-pane-head .tag-after { color: #34D399; }
  .code-scroll {
    overflow-x: auto;
    max-height: 540px;
    overflow-y: auto;
    font-family: var(--mono);
    font-size: 12px;
    line-height: 1.55;
  }
  .code-row {
    display: grid;
    grid-template-columns: 38px 1fr;
    min-height: 19px;
  }
  .ln {
    text-align: right;
    padding: 0 8px 0 4px;
    color: var(--code-dim);
    user-select: none;
    border-right: 1px solid rgba(255, 255, 255, 0.08);
  }
  .lc {
    padding: 0 10px;
    white-space: pre;
  }
  .row-add { background: rgba(16, 185, 129, 0.19); color: #A7F3D0; }
  .row-add .ln { color: #34D399; }
  .row-del { background: rgba(239, 68, 68, 0.20); color: #FECACA; }
  .row-del .ln { color: #F87171; }
  .row-empty { background: rgba(255, 255, 255, 0.03); color: transparent; }
  .row-ctx { color: #E4E4E7; }
  .yml-comment { color: #7DD3FC; }
  .comment-badge {
    font-size: 10px;
    padding: 1px 6px;
    border-radius: 4px;
    background: rgba(56, 189, 248, 0.18);
    color: #BAE6FD;
    margin-left: 8px;
  }
  pre.diff {
    margin: 0;
    background: var(--code-bg);
    border: 1px solid var(--code-border);
    border-radius: 12px;
    padding: 12px 14px;
    overflow-x: auto;
    max-height: 540px;
    overflow-y: auto;
    font-family: var(--mono);
    font-size: 12px;
    line-height: 1.55;
    color: var(--code-text);
  }
  .d-add { display: block; background: rgba(16, 185, 129, 0.19); color: #A7F3D0; padding: 0 6px; }
  .d-del { display: block; background: rgba(239, 68, 68, 0.20); color: #FECACA; padding: 0 6px; }
  .d-hdr { display: block; color: #7DD3FC; font-weight: 700; padding: 0 6px; }
  .d-ctx { display: block; color: #A1A1AA; padding: 0 6px; }

  /* Paste Any YAML Drawer */
  .drawer {
    display: none;
    margin-bottom: 16px;
    border-color: var(--accent-border);
  }
  .drawer.open { display: block; }
  .drawer-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 10px;
  }
  .drawer-head h3 { margin: 0; font-size: 15px; }
  .sample-chips {
    display: flex;
    gap: 7px;
    flex-wrap: wrap;
    margin-bottom: 10px;
  }
  .yaml-input-row {
    display: flex;
    gap: 10px;
    align-items: center;
    margin-bottom: 8px;
    flex-wrap: wrap;
  }
  .yaml-input-row input {
    background: var(--surface-subtle);
    border: 1px solid var(--border-strong);
    border-radius: 8px;
    color: var(--text);
    padding: 6px 10px;
    font-family: var(--mono);
    font-size: 12.5px;
    width: 220px;
  }
  .yaml-textarea {
    width: 100%;
    min-height: 200px;
    background: var(--code-bg);
    border: 1px solid var(--code-border);
    border-radius: 10px;
    color: var(--code-text);
    padding: 12px;
    font-family: var(--mono);
    font-size: 12.5px;
    line-height: 1.5;
    resize: vertical;
  }
  .drawer-footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-top: 10px;
    flex-wrap: wrap;
  }
  .offline-hint {
    font-size: 12px;
    color: var(--muted);
  }
  .offline-hint code {
    color: var(--accent);
    background: var(--accent-soft);
    padding: 2px 6px;
    border-radius: 5px;
  }

  .toast {
    position: fixed;
    right: 22px;
    bottom: 22px;
    background: #141413;
    color: #FAF9F5;
    border: 1px solid #3B3A36;
    padding: 10px 16px;
    border-radius: 10px;
    font-size: 13px;
    font-weight: 600;
    box-shadow: 0 12px 28px rgba(0, 0, 0, 0.24);
    opacity: 0;
    transform: translateY(8px);
    pointer-events: none;
    transition: opacity 0.18s ease, transform 0.18s ease;
    z-index: 50;
  }
  .toast.show {
    opacity: 1;
    transform: translateY(0);
  }
  footer {
    margin-top: 26px;
    text-align: center;
    color: var(--muted);
    font-size: 12px;
  }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="brand">
      <div class="logo" aria-hidden="true">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="6" cy="6" r="3"></circle>
          <circle cx="6" cy="18" r="3"></circle>
          <line x1="20" y1="4" x2="8.12" y2="15.88"></line>
          <line x1="14.47" y1="14.48" x2="20" y2="20"></line>
          <line x1="8.12" y1="8.12" x2="12" y2="12"></line>
        </svg>
      </div>
      <div>
        <div class="brand-title">
          <h1>action-trim Studio</h1>
          <span class="live-badge" id="modeBadge"><span class="live-dot"></span><span id="modeBadgeText">Offline HTML</span></span>
        </div>
        <div class="sub" id="subtitle"></div>
      </div>
    </div>
    <div class="header-actions">
      <button class="btn btn-primary" id="simBtn" type="button">Simulate <code>--fix</code></button>
      <button class="btn" id="pasteDrawerBtn" type="button">Paste YAML</button>
      <button class="btn" id="copyYamlBtn" type="button">Copy Fixed YAML</button>
      <button class="btn" id="downloadYamlBtn" type="button">Download Fixed YAML</button>
      <button class="btn" id="downloadScoreCardBtn" type="button">Download Score Card (SVG)</button>
      <button class="btn" id="copyReadmeBadgeBtn" type="button">Copy README Badge</button>
      <button class="btn btn-apply" id="applyDiskBtn" type="button">Apply to Disk</button>
      <button class="btn" id="themeToggleBtn" type="button" title="Toggle Light / Dark theme">Dark Mode</button>
    </div>
  </header>

  <div class="banner" id="customBanner">
    <span id="customBannerText">Viewing custom workflow YAML</span>
    <button class="btn btn-sm" id="backWorkspaceBtn" type="button">Back to Workspace</button>
  </div>

  <section class="card drawer" id="pasteDrawer">
    <div class="drawer-head">
      <div>
        <h3>Paste Any Workflow YAML</h3>
        <div class="wb-sub" id="drawerSub">Audit any GitHub Actions workflow live against every built-in rule.</div>
      </div>
      <button class="btn btn-sm" id="closeDrawerBtn" type="button">Close</button>
    </div>
    <div class="sample-chips" id="sampleChips"></div>
    <div class="yaml-input-row">
      <label for="pasteFilename" style="font-size:12px; color:var(--muted);">Filename:</label>
      <input id="pasteFilename" type="text" value="ci.yml" />
    </div>
    <textarea class="yaml-textarea" id="pasteYamlArea" spellcheck="false" placeholder="Paste any .github/workflows/*.yml here..."></textarea>
    <div class="drawer-footer">
      <div class="offline-hint" id="drawerHint"></div>
      <div style="display:flex; gap:8px;">
        <button class="btn btn-primary" id="runLiveAuditBtn" type="button">Audit Live</button>
      </div>
    </div>
  </section>

  <section class="hero-grid">
    <div class="card gauge-card">
      <div class="gauge-wrap">
        <svg class="gauge-svg" viewBox="0 0 180 180">
          <circle class="gauge-bg" cx="90" cy="90" r="74" />
          <circle class="gauge-fg" id="gaugeRing" cx="90" cy="90" r="74" stroke-dasharray="464.96" stroke-dashoffset="464.96" />
        </svg>
        <div class="gauge-center">
          <div class="grade" id="gradeVal">—</div>
          <div class="score-sub" id="scoreVal">0 / 100</div>
        </div>
      </div>
      <div class="mode-pill" id="modePill">Current Audit State</div>
      <div class="gauge-meta" id="gaugeMeta">0 of 0 auto-fixes selected</div>
    </div>

    <div class="metrics-col">
      <div class="kpi-grid">
        <div class="kpi">
          <div class="kpi-label">Active Findings</div>
          <div class="kpi-val" id="kpiFindings">0</div>
          <div class="kpi-note" id="kpiBreakdown">0 err • 0 warn</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Selected Fixes</div>
          <div class="kpi-val" style="color: var(--green)" id="kpiFixable">0 / 0</div>
          <div class="kpi-note">Comment-preserving</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Est. Waste Saved</div>
          <div class="kpi-val" style="color: var(--amber)" id="kpiMinutes">0m</div>
          <div class="kpi-note" id="kpiMinNote">Heuristic min/mo</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Claude Quota Guard</div>
          <div class="kpi-val" style="color: var(--accent)" id="kpiClaude">Ready</div>
          <div class="kpi-note" id="kpiClaudeNote">AI runs protected</div>
        </div>
      </div>

      <div class="calc-box">
        <div class="calc-head">
          <div>
            <h3 style="display:inline;">Interactive Monthly CI Savings Estimator</h3>
            <span class="calc-scope" id="calcScope"></span>
          </div>
          <div class="calc-results">
            <span>Saved: <strong id="calcMin">0 min/mo</strong></span>
            <span>Time: <strong id="calcHrs">0 hrs/yr</strong></span>
            <span>Est. Cost: <strong id="calcUsd">$0/yr</strong></span>
            <span>CO₂ Saved: <strong id="calcCo2">0 g/mo (0.0 kg/yr)</strong></span>
          </div>
        </div>
        <div class="sliders">
          <div class="slider-item">
            <label>PRs / Week <span id="valPrs">25</span></label>
            <input id="slPrs" type="range" min="5" max="200" value="25" />
          </div>
          <div class="slider-item">
            <label>Avg Job Duration <span id="valDur">8 min</span></label>
            <input id="slDur" type="range" min="2" max="30" value="8" />
          </div>
          <div class="slider-item">
            <label>macOS/Win Runner Share <span id="valMac">20%</span></label>
            <input id="slMac" type="range" min="0" max="100" value="20" />
          </div>
        </div>
      </div>
    </div>
  </section>

  <section class="card claude-card">
    <div class="claude-head">
      <h2>
        Supercharge Claude Code &amp; Multi-Agent Swarms
        <span class="claude-pill" id="claudeQuotaBadge">Claude 5.x Quota &amp; Token Saver</span>
      </h2>
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <button class="btn btn-sm" id="toggleBriefBtn" type="button">Preview Claude Brief</button>
        <button class="btn btn-sm btn-primary" id="copyClaudeBriefBtn" type="button">Copy 90%-Compressed Claude Brief</button>
      </div>
    </div>
    <div class="claude-grid">
      <div class="claude-tile">
        <div>
          <h4>1. Automatic &lt;20ms Claude Code Hook</h4>
          <p>Installs a <code>PostToolUse</code> hook &amp; <code>/optimize-ci</code> skill so Claude Code catches slow or expensive workflows before pushing.</p>
        </div>
        <div class="claude-cmd">
          <span>action-trim claude-setup</span>
          <button class="btn btn-sm" id="copyClaudeSetupBtn" type="button">Copy</button>
        </div>
      </div>
      <div class="claude-tile">
        <div>
          <h4 id="claudeTokenTitle">2. ~90% Fewer Tokens for Opus 5.6 / Sonnet 5.6</h4>
          <p id="claudeTokenDesc">Paste the structured <code>--format claude</code> brief instead of raw logs so Claude resolves remaining manual items in 1 turn instead of 4–5.</p>
        </div>
        <div class="claude-cmd">
          <span>action-trim . --format claude</span>
          <button class="btn btn-sm" id="copyClaudeFmtCmdBtn" type="button">Copy</button>
        </div>
      </div>
      <div class="claude-tile">
        <div>
          <h4>3. Claude API &amp; Ultra Quota Guardrails</h4>
          <p id="claudeGuardSummary">Checks <code>--max-turns</code>, parallel PR cancellation, scoped triggers, and routing to latest <code>claude-sonnet-5-6</code> / <code>claude-opus-5-6</code> / <code>claude-haiku-5-5</code>.</p>
        </div>
        <div style="font-size:12px; font-weight:700; color:var(--accent);" id="claudeGuardStat"></div>
      </div>
    </div>
    <div class="claude-brief-box" id="claudeBriefBox">
      <pre class="claude-brief-pre" id="claudeBriefPre"></pre>
    </div>
    <div class="swarm-box" id="swarmBox">
      <div class="swarm-top">
        <div>
          <h3>Multi-Agent Swarm Model Router &amp; CI Stampede Guard</h3>
          <div class="swarm-metrics" id="swarmMetrics"></div>
        </div>
        <div class="claude-cmd" style="padding:5px 10px;">
          <span>action-trim swarm-init</span>
          <button class="btn btn-sm" id="copySwarmInitBtn" type="button">Copy</button>
        </div>
      </div>
      <div class="swarm-tiers" id="swarmTiers"></div>
    </div>
  </section>

  <section class="card timeline-card" id="timelineSection">
    <div class="section-head" style="margin-bottom:4px;">
      <h2>Visual CI Pipeline Timeout &amp; Runner Heat Timeline</h2>
      <span style="font-size:12px; color:var(--muted);">Toggle <code>AT002</code> fixes below to watch 360m uncapped zombie bars shrink to 15m safe caps live</span>
    </div>
    <div class="timeline-list" id="timelineList"></div>
  </section>

  <section id="jobsSection">
    <div class="section-head">
      <h2>CI Job &amp; Runner Cost Breakdown</h2>
      <span style="font-size:12px; color:var(--muted);">GitHub-hosted multipliers: Linux 1x • Windows 2x • macOS 10x</span>
    </div>
    <div class="jobs-strip" id="jobsStrip"></div>
  </section>

  <section>
    <div class="toolbar">
      <div class="pills" id="filterPills">
        <button class="pill active" data-filter="all">All</button>
        <button class="pill" data-filter="fixable">Fixable Only</button>
        <button class="pill" data-filter="claude">Claude / AI</button>
        <button class="pill" data-filter="cost">Cost</button>
        <button class="pill" data-filter="speed">Speed</button>
        <button class="pill" data-filter="reliability">Reliability</button>
        <button class="pill" data-filter="security">Security</button>
      </div>
      <div class="toolbar-right">
        <button class="btn btn-sm" id="selectAllFixesBtn" type="button">Select All Fixes</button>
        <button class="btn btn-sm" id="clearAllFixesBtn" type="button">Clear Fixes</button>
        <input class="search" id="searchBox" type="search" placeholder="Filter by rule, file, message…" />
      </div>
    </div>
    <div class="findings-list" id="findingsList"></div>
  </section>

  <section class="card" id="workbenchSection">
    <div class="wb-header">
      <div class="wb-title">
        <h3>Live Before vs. After YAML Workbench</h3>
        <div class="wb-sub" id="wbStats">Toggle any checkbox above to preview surgical, comment-preserving patches live.</div>
      </div>
      <div class="wb-controls">
        <div class="tab-bar" id="viewTabs">
          <button class="tab-btn active" data-view="sbs" type="button">Side-by-Side</button>
          <button class="tab-btn" data-view="diff" type="button">Unified Diff</button>
          <button class="tab-btn" data-view="fixed" type="button">Fixed YAML</button>
        </div>
        <button class="btn btn-sm" id="wbCopyBtn" type="button">Copy Fixed</button>
        <button class="btn btn-sm" id="wbDownloadBtn" type="button">Download</button>
      </div>
    </div>
    <div class="file-tabs" id="fileTabs"></div>
    <div id="workbenchBody"></div>
  </section>

  <footer>
    Generated locally by <strong>action-trim v__STUDIO_VERSION__</strong> — 0 runtime dependencies • MIT Open Source
  </footer>
</div>
<div class="toast" id="toast"></div>

<script>
const WORKSPACE_STATE = __STUDIO_STATE_JSON__;
let STATE = WORKSPACE_STATE;
let isCustomView = false;
let selectedIds = new Set();
let activeFilter = "all";
let searchQuery = "";
let activeView = "sbs";
let activeFileIdx = 0;
let toastTimer = null;

const CIRC = 2 * Math.PI * 74;

// Pre-select all fixes if URL has ?simulate=1
if (new URLSearchParams(window.location.search).get("simulate") === "1") {
  for (const f of STATE.findings) {
    if (f.fixable) selectedIds.add(f.id);
  }
}

function setTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  const btn = document.getElementById("themeToggleBtn");
  btn.textContent = theme === "dark" ? "Light Mode" : "Dark Mode";
  try {
    window.localStorage.setItem("action_trim_theme", theme);
  } catch (_) {}
}

(function initTheme() {
  let saved = "light";
  try {
    const val = window.localStorage.getItem("action_trim_theme");
    if (val === "dark" || val === "light") saved = val;
  } catch (_) {}
  setTheme(saved);
})();

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
}

function copyText(text, successMsg) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(
      () => showToast(successMsg),
      () => fallbackCopy(text, successMsg)
    );
  } else {
    fallbackCopy(text, successMsg);
  }
}

function fallbackCopy(text, successMsg) {
  const ta = document.createElement("textarea");
  ta.value = text;
  document.body.appendChild(ta);
  ta.select();
  try {
    document.execCommand("copy");
    showToast(successMsg);
  } catch (_) {
    showToast("Copy unavailable in this browser context");
  }
  ta.remove();
}

function scoreColor(score) {
  if (score >= 85) return "#059669";
  if (score >= 65) return "#D97706";
  return "#DC2626";
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function computeScoreAndGrade(findings, workflowCount) {
  // Exact mirror of action_trim.engine.compute_score_and_grade
  const cfg = STATE.scoring || WORKSPACE_STATE.scoring || {
    error: 16,
    warning: 10,
    info: 4,
    scale: 118.0,
    exponent: 1.6,
  };
  let penalty = 0;
  for (const f of findings) {
    if (f.severity === "error") penalty += Number(cfg.error);
    else if (f.severity === "warning") penalty += Number(cfg.warning);
    else penalty += Number(cfg.info);
  }
  const wfCount = Math.max(1, Number(workflowCount || STATE.workflows_scanned || 1));
  let score = 100;
  if (penalty > 0) {
    const effPenalty = penalty / Math.sqrt(wfCount);
    const raw = 100 * Math.exp(-Math.pow(effPenalty / Number(cfg.scale), Number(cfg.exponent)));
    score = Math.max(0, Math.min(99, Math.round(raw)));
  }
  let grade = "F";
  if (score >= 95) grade = "A+";
  else if (score >= 90) grade = "A";
  else if (score >= 85) grade = "B+";
  else if (score >= 78) grade = "B";
  else if (score >= 70) grade = "C";
  else if (score >= 55) grade = "D";
  return { score, grade };
}

function applyPatchesToText(rawText, patches) {
  // Exact mirror of action_trim.fixer._apply_patches_internal
  if (!patches || !patches.length) return rawText;
  const hadTrailing = rawText.endsWith("\n");
  const lines = rawText.length ? rawText.replace(/\r\n/g, "\n").split("\n") : [];
  if (hadTrailing && lines.length && lines[lines.length - 1] === "") {
    lines.pop();
  }

  const indexed = patches.map((p, origIdx) => ({ p, origIdx }));
  indexed.sort((a, b) => {
    if (b.p.start_line !== a.p.start_line) return b.p.start_line - a.p.start_line;
    if (b.p.end_line !== a.p.end_line) return b.p.end_line - a.p.end_line;
    return b.origIdx - a.origIdx;
  });

  let lastTouchedStart = lines.length + 10;
  for (const { p } of indexed) {
    const isInsertion = p.end_line < p.start_line;
    if (!isInsertion && p.end_line >= lastTouchedStart) {
      continue;
    }
    const startIdx = Math.max(0, Math.min(lines.length, p.start_line - 1));
    const newLines = Array.isArray(p.new_lines) ? p.new_lines : [];
    if (isInsertion) {
      lines.splice(startIdx, 0, ...newLines);
    } else {
      const endIdx = Math.max(startIdx, Math.min(lines.length, p.end_line));
      lines.splice(startIdx, endIdx - startIdx, ...newLines);
    }
    lastTouchedStart = Math.min(lastTouchedStart, p.start_line);
  }

  let out = lines.join("\n");
  if (hadTrailing || out.length) out += "\n";
  return out;
}

function splitLinesClean(text) {
  if (!text) return [];
  const norm = text.replace(/\r\n/g, "\n");
  const arr = norm.split("\n");
  if (arr.length && arr[arr.length - 1] === "") arr.pop();
  return arr;
}

function computeLineOps(beforeLines, afterLines) {
  const n = beforeLines.length;
  const m = afterLines.length;
  if (n * m > 250000) {
    const ops = [];
    const maxLen = Math.max(n, m);
    for (let i = 0; i < maxLen; i++) {
      const b = i < n ? beforeLines[i] : null;
      const a = i < m ? afterLines[i] : null;
      if (b === a) ops.push({ type: "eq", b, a, bNo: i + 1, aNo: i + 1 });
      else {
        if (b !== null) ops.push({ type: "del", b, a: null, bNo: i + 1, aNo: null });
        if (a !== null) ops.push({ type: "add", b: null, a, bNo: null, aNo: i + 1 });
      }
    }
    return ops;
  }

  const dp = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) {
    const row = dp[i];
    const next = dp[i + 1];
    for (let j = m - 1; j >= 0; j--) {
      if (beforeLines[i] === afterLines[j]) {
        row[j] = next[j + 1] + 1;
      } else {
        row[j] = next[j] >= row[j + 1] ? next[j] : row[j + 1];
      }
    }
  }

  const ops = [];
  let i = 0, j = 0;
  while (i < n && j < m) {
    if (beforeLines[i] === afterLines[j]) {
      ops.push({ type: "eq", b: beforeLines[i], a: afterLines[j], bNo: i + 1, aNo: j + 1 });
      i++; j++;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      ops.push({ type: "del", b: beforeLines[i], a: null, bNo: i + 1, aNo: null });
      i++;
    } else {
      ops.push({ type: "add", b: null, a: afterLines[j], bNo: null, aNo: j + 1 });
      j++;
    }
  }
  while (i < n) {
    ops.push({ type: "del", b: beforeLines[i], a: null, bNo: i + 1, aNo: null });
    i++;
  }
  while (j < m) {
    ops.push({ type: "add", b: null, a: afterLines[j], bNo: null, aNo: j + 1 });
    j++;
  }
  return ops;
}

function buildSideBySideRows(ops) {
  const rows = [];
  let idx = 0;
  while (idx < ops.length) {
    if (ops[idx].type === "eq") {
      rows.push({
        left: { no: ops[idx].bNo, text: ops[idx].b, cls: "row-ctx" },
        right: { no: ops[idx].aNo, text: ops[idx].a, cls: "row-ctx" },
      });
      idx++;
      continue;
    }
    const dels = [];
    const adds = [];
    while (idx < ops.length && ops[idx].type !== "eq") {
      if (ops[idx].type === "del") dels.push(ops[idx]);
      else adds.push(ops[idx]);
      idx++;
    }
    const count = Math.max(dels.length, adds.length);
    for (let k = 0; k < count; k++) {
      const d = dels[k];
      const a = adds[k];
      rows.push({
        left: d ? { no: d.bNo, text: d.b, cls: "row-del" } : { no: "", text: "", cls: "row-empty" },
        right: a ? { no: a.aNo, text: a.a, cls: "row-add" } : { no: "", text: "", cls: "row-empty" },
      });
    }
  }
  return rows;
}

function formatYamlLineHtml(text, showPreservedTag) {
  if (!text) return "";
  const trimmed = text.trim();
  if (trimmed.startsWith("#")) {
    return `<span class="yml-comment">${escapeHtml(text)}</span>${showPreservedTag ? '<span class="comment-badge">preserved</span>' : ""}`;
  }
  const hashIdx = text.indexOf(" #");
  if (hashIdx > 0) {
    return `${escapeHtml(text.slice(0, hashIdx))}<span class="yml-comment">${escapeHtml(text.slice(hashIdx))}</span>`;
  }
  return escapeHtml(text);
}

function buildUnifiedDiffText(filename, ops) {
  const hasChanges = ops.some((o) => o.type !== "eq");
  if (!hasChanges) return "";
  const out = [`--- a/${filename}`, `+++ b/${filename}`];
  const ctx = 3;
  const changed = [];
  for (let i = 0; i < ops.length; i++) {
    if (ops[i].type !== "eq") changed.push(i);
  }
  const hunks = [];
  let start = Math.max(0, changed[0] - ctx);
  let end = Math.min(ops.length - 1, changed[0] + ctx);
  for (let k = 1; k < changed.length; k++) {
    const s = Math.max(0, changed[k] - ctx);
    const e = Math.min(ops.length - 1, changed[k] + ctx);
    if (s <= end + 1) {
      end = Math.max(end, e);
    } else {
      hunks.push([start, end]);
      start = s;
      end = e;
    }
  }
  hunks.push([start, end]);

  for (const [hs, he] of hunks) {
    let bStart = 1, aStart = 1, bCount = 0, aCount = 0;
    for (let i = hs; i <= he; i++) {
      if (ops[i].bNo !== null) { bStart = ops[i].bNo; break; }
    }
    for (let i = hs; i <= he; i++) {
      if (ops[i].aNo !== null) { aStart = ops[i].aNo; break; }
    }
    const body = [];
    for (let i = hs; i <= he; i++) {
      const o = ops[i];
      if (o.type === "eq") { bCount++; aCount++; body.push(" " + o.b); }
      else if (o.type === "del") { bCount++; body.push("-" + o.b); }
      else { aCount++; body.push("+" + o.a); }
    }
    out.push(`@@ -${bStart},${bCount} +${aStart},${aCount} @@`);
    out.push(...body);
  }
  return out.join("\n");
}

function getSelectedPatchesForFile(relFile) {
  const patches = [];
  for (const f of STATE.findings) {
    if (f.fixable && f.patch && f.file === relFile && selectedIds.has(f.id)) {
      patches.push(f.patch);
    }
  }
  return patches;
}

function getActiveWorkflow() {
  const wfs = STATE.workflows || [];
  if (!wfs.length) return null;
  if (activeFileIdx >= wfs.length) activeFileIdx = 0;
  return wfs[activeFileIdx];
}

function getActiveFixedYaml() {
  const wf = getActiveWorkflow();
  if (!wf) return "";
  const patches = getSelectedPatchesForFile(wf.file);
  return applyPatchesToText(wf.raw_text, patches);
}

function updateCalculator() {
  const prs = Number(document.getElementById("slPrs").value);
  const dur = Number(document.getElementById("slDur").value);
  const macPct = Number(document.getElementById("slMac").value);
  document.getElementById("valPrs").textContent = String(prs);
  document.getElementById("valDur").textContent = dur + " min";
  document.getElementById("valMac").textContent = macPct + "%";

  const selectedFixFindings = STATE.findings.filter((f) => f.fixable && selectedIds.has(f.id));
  const useSelected = selectedFixFindings.length > 0;
  const basisFindings = useSelected ? selectedFixFindings : STATE.findings;

  const basisMinutes = basisFindings.reduce((acc, f) => acc + (f.minutes || 0), 0);
  const wasteFactor = Math.min(0.68, 0.055 * basisFindings.length + basisMinutes * 0.0005);
  const monthlyRuns = prs * 4.3 * 2.2;
  const savedMin = basisFindings.length ? Math.round(monthlyRuns * dur * wasteFactor) : 0;
  const annualHrs = Math.round((savedMin * 12) / 60);
  const blendedRate = (1 - macPct / 100) * 0.008 + (macPct / 100) * 0.08;
  const annualUsd = Math.round(savedMin * 12 * blendedRate);
  const co2GramsMo = Math.round(savedMin * 1.8);
  const co2KgYr = ((co2GramsMo * 12) / 1000).toFixed(1);

  document.getElementById("calcScope").textContent = useSelected
    ? `• Based on ${selectedFixFindings.length} selected fix(es)`
    : `• Potential across ${STATE.findings.length} finding(s)`;
  document.getElementById("calcMin").textContent = savedMin.toLocaleString() + " min/mo";
  document.getElementById("calcHrs").textContent = annualHrs.toLocaleString() + " hrs/yr";
  document.getElementById("calcUsd").textContent = "$" + annualUsd.toLocaleString() + "/yr";
  document.getElementById("calcCo2").textContent = `${co2GramsMo.toLocaleString()} g/mo (${co2KgYr} kg/yr)`;
}

function renderTimeline() {
  const jobs = STATE.jobs || [];
  const sec = document.getElementById("timelineSection");
  const list = document.getElementById("timelineList");
  if (!jobs.length) {
    sec.style.display = "none";
    return;
  }
  sec.style.display = "block";
  list.innerHTML = jobs.map((job) => {
    const runnerCls = job.runner_tier === "high" ? "jb-high" : (job.runner_tier === "medium" ? "jb-med" : "jb-norm");
    const timeoutFixed = job.timeout_fix_id !== null && selectedIds.has(job.timeout_fix_id);
    const parsedMin = job.timeout_minutes ? Number(job.timeout_minutes) : null;
    const isSafe = (parsedMin !== null && !Number.isNaN(parsedMin) && parsedMin <= 60) || timeoutFixed;
    const effectiveMin = parsedMin !== null && !Number.isNaN(parsedMin) ? parsedMin : (timeoutFixed ? 15 : 360);
    const widthPct = Math.max(14, Math.min(100, Math.round((effectiveMin / 360) * 100)));
    const barLabel = isSafe
      ? (timeoutFixed ? "15m capped" : `${effectiveMin}m cap`)
      : "360m uncapped default (zombie risk)";
    const capText = isSafe
      ? (timeoutFixed ? "360m → 15m (-96%)" : `${effectiveMin}m safe cap`)
      : "360m default";
    const claudeTag = job.uses_claude ? '<span class="jbadge jb-claude">Claude AI</span>' : "";

    return `
      <div class="tl-row">
        <div class="tl-meta">
          <span class="tl-job">${escapeHtml(job.job_id)}</span>
          <div style="display:flex; gap:5px; flex-wrap:wrap;">
            <span class="jbadge ${runnerCls}">${escapeHtml(job.runner_badge)}</span>
            ${claudeTag}
          </div>
        </div>
        <div class="tl-track">
          <div class="tl-bar ${isSafe ? "safe" : "risk"}" style="width:${widthPct}%;">${escapeHtml(barLabel)}</div>
        </div>
        <div class="tl-cap ${isSafe ? "safe" : "risk"}">${escapeHtml(capText)}</div>
      </div>
    `;
  }).join("");
}

function renderJobsStrip() {
  const jobs = STATE.jobs || [];
  const sec = document.getElementById("jobsSection");
  const strip = document.getElementById("jobsStrip");
  if (!jobs.length) {
    sec.style.display = "none";
    return;
  }
  sec.style.display = "block";
  strip.innerHTML = jobs.map((job) => {
    const runnerCls = job.runner_tier === "high" ? "jb-high" : (job.runner_tier === "medium" ? "jb-med" : "jb-norm");
    const timeoutFixed = job.timeout_fix_id !== null && selectedIds.has(job.timeout_fix_id);
    let timeoutBadge = "";
    if (job.timeout_minutes) {
      timeoutBadge = `<span class="jbadge jb-ok">timeout: ${escapeHtml(job.timeout_minutes)}m</span>`;
    } else if (timeoutFixed) {
      timeoutBadge = `<span class="jbadge jb-ok">timeout: 360m → 15m</span>`;
    } else {
      timeoutBadge = `<span class="jbadge jb-high">timeout: 360m default</span>`;
    }

    const activeJobFindings = (job.finding_ids || []).filter((id) => !selectedIds.has(id)).length;
    const issuesBadge = activeJobFindings === 0
      ? `<span class="jbadge jb-ok">0 active issues</span>`
      : `<span class="jbadge jb-med">${activeJobFindings} active issue${activeJobFindings === 1 ? "" : "s"}</span>`;

    const claudeBadge = job.uses_claude
      ? `<span class="jbadge jb-claude">Claude Code Action</span>`
      : "";

    const matrixBadge = job.has_matrix
      ? `<span class="jbadge jb-muted">matrix${job.fail_fast === "false" ? " • fail-fast:false" : ""}</span>`
      : "";

    return `
      <div class="job-card">
        <div class="job-top">
          <span class="job-name">${escapeHtml(job.job_id)}</span>
          <span class="job-file">${escapeHtml(job.file)}:${job.line}</span>
        </div>
        <div class="job-badges">
          <span class="jbadge ${runnerCls}">${escapeHtml(job.runner_badge)}</span>
          ${claudeBadge}
          ${timeoutBadge}
          ${matrixBadge}
          <span class="jbadge jb-muted">${job.steps_count} step${job.steps_count === 1 ? "" : "s"}</span>
          ${issuesBadge}
        </div>
      </div>
    `;
  }).join("");
}

function renderWorkbench() {
  const wf = getActiveWorkflow();
  const sec = document.getElementById("workbenchSection");
  const body = document.getElementById("workbenchBody");
  const fileTabs = document.getElementById("fileTabs");
  if (!wf) {
    sec.style.display = "none";
    return;
  }
  sec.style.display = "block";

  if (STATE.workflows.length > 1) {
    fileTabs.innerHTML = STATE.workflows.map((w, i) => `
      <button class="pill ${i === activeFileIdx ? "active" : ""}" data-wf-idx="${i}" type="button">${escapeHtml(w.file)}</button>
    `).join("");
  } else {
    fileTabs.innerHTML = "";
  }

  const patches = getSelectedPatchesForFile(wf.file);
  const afterText = applyPatchesToText(wf.raw_text, patches);
  const beforeLines = splitLinesClean(wf.raw_text);
  const afterLines = splitLinesClean(afterText);
  const ops = computeLineOps(beforeLines, afterLines);
  const addedCount = ops.filter((o) => o.type === "add").length;
  const delCount = ops.filter((o) => o.type === "del").length;
  const commentCount = afterLines.filter((l) => l.trim().startsWith("#")).length;

  document.getElementById("wbStats").textContent = patches.length
    ? `${wf.file} • ${patches.length} patch(es) active (+${addedCount} / -${delCount} lines) • ${commentCount} comment line(s) preserved`
    : `${wf.file} • No fixes selected yet — check any auto-fix above or click Simulate --fix`;

  const dlLabel = `Download ${wf.filename}`;
  document.getElementById("downloadYamlBtn").textContent = dlLabel;
  document.getElementById("wbDownloadBtn").textContent = dlLabel;

  if (activeView === "sbs") {
    const rows = buildSideBySideRows(ops);
    const leftHtml = rows.map((r) => `
      <div class="code-row ${r.left.cls}">
        <span class="ln">${r.left.no}</span>
        <span class="lc">${formatYamlLineHtml(r.left.text, false)}</span>
      </div>
    `).join("");
    const rightHtml = rows.map((r) => `
      <div class="code-row ${r.right.cls}">
        <span class="ln">${r.right.no}</span>
        <span class="lc">${formatYamlLineHtml(r.right.text, patches.length > 0 && r.right.cls === "row-ctx")}</span>
      </div>
    `).join("");
    body.innerHTML = `
      <div class="sbs-grid">
        <div class="code-pane">
          <div class="code-pane-head">
            <span class="tag-before">BEFORE — ${escapeHtml(wf.file)}</span>
            <span style="color:#A1A1AA;">${beforeLines.length} lines</span>
          </div>
          <div class="code-scroll">${leftHtml}</div>
        </div>
        <div class="code-pane">
          <div class="code-pane-head">
            <span class="tag-after">AFTER — ${patches.length} fix(es) applied</span>
            <span style="color:#34D399;">+${addedCount} / -${delCount} • ${afterLines.length} lines</span>
          </div>
          <div class="code-scroll">${rightHtml}</div>
        </div>
      </div>
    `;
  } else if (activeView === "diff") {
    const diffText = buildUnifiedDiffText(wf.filename, ops);
    if (!diffText) {
      body.innerHTML = `<pre class="diff"><span class="d-ctx"># No changes selected for ${escapeHtml(wf.file)}. Toggle any fix checkbox above to preview the unified diff.</span></pre>`;
    } else {
      const htmlLines = diffText.split("\n").map((line) => {
        const esc = escapeHtml(line);
        if (line.startsWith("+++") || line.startsWith("---") || line.startsWith("@@")) return `<span class="d-hdr">${esc}</span>`;
        if (line.startsWith("+")) return `<span class="d-add">${esc}</span>`;
        if (line.startsWith("-")) return `<span class="d-del">${esc}</span>`;
        return `<span class="d-ctx">${esc}</span>`;
      }).join("");
      body.innerHTML = `<pre class="diff">${htmlLines}</pre>`;
    }
  } else {
    const linesHtml = afterLines.map((line, i) => `
      <div class="code-row row-ctx">
        <span class="ln">${i + 1}</span>
        <span class="lc">${formatYamlLineHtml(line, false)}</span>
      </div>
    `).join("");
    body.innerHTML = `
      <div class="code-pane">
        <div class="code-pane-head">
          <span class="tag-after">${escapeHtml(wf.file)} (Ready to Copy / Download)</span>
          <span style="color:#A1A1AA;">${afterLines.length} lines</span>
        </div>
        <div class="code-scroll">${linesHtml}</div>
      </div>
    `;
  }
}

function render() {
  const modeBadge = document.getElementById("modeBadge");
  const modeBadgeText = document.getElementById("modeBadgeText");
  if (WORKSPACE_STATE.studio_mode) {
    modeBadge.className = "live-badge live";
    modeBadgeText.textContent = "Live Server";
  } else {
    modeBadge.className = "live-badge";
    modeBadgeText.textContent = "Offline HTML";
  }

  document.getElementById("subtitle").textContent =
    `Repository: ${STATE.repo_name} • ${STATE.workflows_scanned} workflow file(s) audited`;

  const banner = document.getElementById("customBanner");
  if (isCustomView) {
    banner.classList.add("show");
    document.getElementById("customBannerText").textContent =
      `Viewing custom workflow: ${STATE.repo_name} (in-memory audit — workspace files untouched)`;
  } else {
    banner.classList.remove("show");
  }

  const fixableFindings = STATE.findings.filter((f) => f.fixable);
  const allFixableSelected = fixableFindings.length > 0 && fixableFindings.every((f) => selectedIds.has(f.id));
  const selectedCount = fixableFindings.filter((f) => selectedIds.has(f.id)).length;
  const remainingFindings = STATE.findings.filter((f) => !(f.fixable && selectedIds.has(f.id)));
  const { score, grade } = computeScoreAndGrade(remainingFindings, STATE.workflows_scanned);
  const savedMinutes = STATE.findings
    .filter((f) => f.fixable && selectedIds.has(f.id))
    .reduce((acc, f) => acc + (f.minutes || 0), 0);
  const remainingMinutes = remainingFindings.reduce((acc, f) => acc + (f.minutes || 0), 0);

  const ring = document.getElementById("gaugeRing");
  ring.style.stroke = scoreColor(score);
  ring.style.strokeDashoffset = String(CIRC * (1 - score / 100));

  const gradeEl = document.getElementById("gradeVal");
  gradeEl.textContent = grade;
  gradeEl.style.color = scoreColor(score);
  document.getElementById("scoreVal").textContent = `${score} / 100`;

  const pill = document.getElementById("modePill");
  const delta = score - STATE.score;
  if (selectedCount > 0) {
    pill.textContent = delta > 0
      ? `After ${selectedCount} Fix${selectedCount === 1 ? "" : "es"} (+${delta} pts)`
      : `${selectedCount} Fix${selectedCount === 1 ? "" : "es"} Selected`;
    pill.className = "mode-pill sim";
  } else {
    pill.textContent = "Current Audit State";
    pill.className = "mode-pill";
  }
  document.getElementById("gaugeMeta").textContent =
    `${selectedCount} of ${fixableFindings.length} auto-fixes selected`;

  const simBtn = document.getElementById("simBtn");
  if (allFixableSelected) {
    simBtn.className = "btn btn-primary active";
    simBtn.innerHTML = "Reset Selection";
  } else {
    simBtn.className = "btn btn-primary";
    simBtn.innerHTML = "Simulate <code>--fix</code>";
  }

  const applyBtn = document.getElementById("applyDiskBtn");
  if (WORKSPACE_STATE.studio_mode) {
    applyBtn.disabled = selectedCount === 0 || isCustomView;
    applyBtn.textContent = selectedCount > 0
      ? `Apply ${selectedCount} Fix${selectedCount === 1 ? "" : "es"} to Disk`
      : "Apply to Disk";
  } else {
    applyBtn.disabled = false;
    applyBtn.textContent = "Apply via Studio";
  }

  const errCnt = remainingFindings.filter((f) => f.severity === "error").length;
  const warnCnt = remainingFindings.filter((f) => f.severity === "warning").length;
  const infoCnt = remainingFindings.filter((f) => f.severity === "info").length;
  document.getElementById("kpiFindings").textContent = String(remainingFindings.length);
  document.getElementById("kpiBreakdown").textContent = `${errCnt} err • ${warnCnt} warn • ${infoCnt} info`;
  document.getElementById("kpiFixable").textContent = `${selectedCount} / ${fixableFindings.length}`;
  if (selectedCount > 0) {
    document.getElementById("kpiMinutes").textContent = `${savedMinutes}m`;
    document.getElementById("kpiMinutes").style.color = "var(--green)";
    document.getElementById("kpiMinNote").textContent = `Saved/mo (${remainingMinutes}m left)`;
  } else {
    document.getElementById("kpiMinutes").textContent = `${STATE.minutes}m`;
    document.getElementById("kpiMinutes").style.color = "var(--amber)";
    document.getElementById("kpiMinNote").textContent = "Heuristic min/mo at risk";
  }

  // Claude Quota Guard KPI & Panel
  const claudeFindings = STATE.findings.filter((f) => f.is_claude);
  const claudeFixed = claudeFindings.filter((f) => f.fixable && selectedIds.has(f.id)).length;
  const kpiClaude = document.getElementById("kpiClaude");
  const kpiClaudeNote = document.getElementById("kpiClaudeNote");
  const claudeStat = document.getElementById("claudeGuardStat");
  if (claudeFindings.length > 0) {
    if (claudeFixed > 0) {
      kpiClaude.textContent = `${claudeFixed} Guarded`;
      kpiClaude.style.color = "var(--green)";
      kpiClaudeNote.textContent = `of ${claudeFindings.length} Claude quota risks`;
      claudeStat.textContent = `${claudeFixed}/${claudeFindings.length} Claude quota guardrails active (max_turns, concurrency, latest model tier).`;
    } else {
      kpiClaude.textContent = `${claudeFindings.length} Risks`;
      kpiClaude.style.color = "var(--accent)";
      kpiClaudeNote.textContent = "Claude API/Ultra quota";
      claudeStat.textContent = `${claudeFindings.length} Claude workflow risk(s) detected — select fixes to protect your API & Ultra quota.`;
    }
  } else {
    kpiClaude.textContent = "90% Less";
    kpiClaude.style.color = "var(--accent)";
    kpiClaudeNote.textContent = "Tokens via --format claude";
    claudeStat.textContent = "Zero unguarded Claude workflows found. Use `action-trim claude-setup` to keep it that way.";
  }

  const bStats = STATE.claude_brief_stats || null;
  const tokTitle = document.getElementById("claudeTokenTitle");
  const tokDesc = document.getElementById("claudeTokenDesc");
  const copyBriefBtn = document.getElementById("copyClaudeBriefBtn");
  if (bStats && bStats.reduction_pct > 0) {
    tokTitle.textContent = `2. ${bStats.reduction_pct}% Fewer Tokens for Opus 5.6 / Sonnet 5.6`;
    tokDesc.innerHTML = `Brief uses only <strong>~${bStats.brief_tokens} tokens</strong> vs ~${bStats.raw_tokens.toLocaleString()} raw YAML+JSON tokens — keeps prompt caches hot so Claude finishes in 1 turn.`;
    copyBriefBtn.textContent = `Copy ${bStats.reduction_pct}%-Compressed Claude Brief`;
  } else {
    tokTitle.textContent = "2. ~90% Fewer Tokens for Opus 5.6 / Sonnet 5.6";
    copyBriefBtn.textContent = "Copy Compressed Claude Brief";
  }

  document.getElementById("claudeBriefPre").textContent = STATE.claude_brief || "";

  const swarmKit = STATE.swarm_kit || WORKSPACE_STATE.swarm_kit || null;
  if (swarmKit && swarmKit.tiers && swarmKit.savings) {
    const mr = swarmKit.savings.model_routing;
    const cs = swarmKit.savings.ci_stampede;
    document.getElementById("swarmMetrics").innerHTML =
      `<span>Tiered routing: <strong>-${mr.api_cost_saved_pct}% API spend</strong> ($${mr.monthly_api_usd_saved.toFixed(0)}/mo saved vs all-Opus 5.6)</span>` +
      `<span>•</span>` +
      `<span>CI stampede guard: <strong>-${cs.ci_minutes_saved_pct}% CI minutes</strong> (${cs.monthly_ci_minutes_saved.toLocaleString()} min/mo saved)</span>`;
    document.getElementById("swarmTiers").innerHTML = swarmKit.tiers.map((t) => `
      <div class="swarm-tier">
        <div class="swarm-role">${escapeHtml(t.roles)}</div>
        <div class="swarm-model">${escapeHtml(t.model)}</div>
        <div class="swarm-price">
          <span>${escapeHtml(t.pricing)}</span>
          <span class="badge badge-claude">${escapeHtml(t.badge)}</span>
        </div>
      </div>
    `).join("");
  }

  renderTimeline();
  renderJobsStrip();

  const listEl = document.getElementById("findingsList");
  const filtered = STATE.findings.filter((f) => {
    if (activeFilter === "fixable" && !f.fixable) return false;
    if (activeFilter === "claude" && !f.is_claude) return false;
    if (["cost", "speed", "reliability", "security"].includes(activeFilter) && f.category !== activeFilter) {
      return false;
    }
    if (searchQuery) {
      const hay = `${f.rule_id} ${f.slug} ${f.file} ${f.message}`.toLowerCase();
      if (!hay.includes(searchQuery)) return false;
    }
    return true;
  });

  if (!filtered.length) {
    listEl.innerHTML = `<div class="card" style="text-align:center; color:var(--green-text); font-weight:600;">No matching findings — workflows look lean.</div>`;
  } else {
    listEl.innerHTML = filtered.map((f) => {
      const isChecked = f.fixable && selectedIds.has(f.id);
      const sevClass = isChecked ? "sev-fixed" : `sev-${f.severity}`;
      const sevLabel = isChecked ? "FIXED" : f.severity;
      const checkboxHtml = f.fixable
        ? `<input class="fix-check" type="checkbox" data-finding-id="${f.id}" ${isChecked ? "checked" : ""} aria-label="Toggle fix for ${escapeHtml(f.rule_id)}" />`
        : `<span class="manual-dot" title="Advisory rule — manual review"></span>`;

      return `
        <div class="finding ${isChecked ? "resolved" : ""}">
          <div class="fix-check-wrap">${checkboxHtml}</div>
          <span class="badge ${sevClass}">${sevLabel}</span>
          <div>
            <div class="rule-head">
              <span class="rule-id">${escapeHtml(f.rule_id)}</span>
              <span class="tag-cat">${escapeHtml(f.category)}</span>
              ${f.is_claude ? '<span class="badge badge-claude">Claude Quota</span>' : ""}
              <span class="file-loc">${escapeHtml(f.file)}:${f.line}</span>
              ${f.fixable ? '<span class="badge sev-fixed">auto-fixable</span>' : '<span class="tag-cat">advisory</span>'}
            </div>
            <div class="msg">${escapeHtml(f.message)}</div>
            <div class="tip">${isChecked ? "Patch active: " + escapeHtml(f.fix_description) : "Tip: " + escapeHtml(f.suggestion)}</div>
          </div>
          <div class="finding-meta">
            <div class="m-save">${f.minutes > 0 ? `~${f.minutes}m/mo` : "hygiene"}</div>
          </div>
        </div>
      `;
    }).join("");
  }

  renderWorkbench();
  updateCalculator();
}

function initDrawer() {
  const chipsEl = document.getElementById("sampleChips");
  const hintEl = document.getElementById("drawerHint");
  const auditBtn = document.getElementById("runLiveAuditBtn");
  const samples = WORKSPACE_STATE.samples || [];

  if (WORKSPACE_STATE.studio_mode) {
    document.getElementById("drawerSub").textContent =
      "Live Server Mode: Paste any GitHub Actions YAML and click Audit Live to run every rule in Python.";
    hintEl.innerHTML = "Powered by local <code>POST /api/audit</code> — 100% private, never leaves <code>127.0.0.1</code>.";
    auditBtn.textContent = "Audit Live";
  } else {
    document.getElementById("drawerSub").textContent =
      "Offline Mode: Switch between pre-audited sample workflows below, or run `action-trim studio` to audit arbitrary YAML live.";
    hintEl.innerHTML = "For live arbitrary YAML auditing &amp; Apply to Disk, run <code>action-trim studio</code> locally.";
    auditBtn.textContent = "Copy `action-trim studio`";
  }

  chipsEl.innerHTML = samples.map((s) => `
    <button class="pill" data-sample-id="${escapeHtml(s.id)}" type="button">Try: ${escapeHtml(s.label)}</button>
  `).join("");

  if (samples.length) {
    document.getElementById("pasteYamlArea").value = samples[0].yaml;
    document.getElementById("pasteFilename").value = samples[0].filename;
  }

  chipsEl.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-sample-id]");
    if (!btn) return;
    const sample = samples.find((s) => s.id === btn.dataset.sampleId);
    if (!sample) return;
    document.getElementById("pasteYamlArea").value = sample.yaml;
    document.getElementById("pasteFilename").value = sample.filename;
    if (!WORKSPACE_STATE.studio_mode && sample.state) {
      STATE = sample.state;
      isCustomView = true;
      activeFileIdx = 0;
      selectedIds = new Set();
      render();
      showToast(`Loaded pre-audited sample: ${sample.label}`);
    }
  });
}

function copyFixedYaml() {
  const wf = getActiveWorkflow();
  if (!wf) return;
  copyText(getActiveFixedYaml(), `Copied fixed ${wf.filename} to clipboard`);
}

function downloadFixedYaml() {
  const wf = getActiveWorkflow();
  if (!wf) return;
  const text = getActiveFixedYaml();
  const blob = new Blob([text], { type: "text/yaml;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = wf.filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  showToast(`Downloaded ${wf.filename}`);
}

async function applyFixesToDisk() {
  if (!WORKSPACE_STATE.studio_mode) {
    copyText("action-trim studio", "Copied `action-trim studio` — run locally for 1-click Apply to Disk");
    return;
  }
  const wf = getActiveWorkflow();
  const indices = Array.from(selectedIds);
  if (!indices.length) return;
  const btn = document.getElementById("applyDiskBtn");
  btn.disabled = true;
  btn.textContent = "Applying...";
  try {
    const resp = await fetch("/api/apply", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        patch_indices: indices,
        file: STATE.workflows.length === 1 && wf ? wf.file : undefined,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      showToast("Apply error: " + (data.error || resp.status));
      return;
    }
    if (data.state) {
      Object.assign(WORKSPACE_STATE, data.state);
      STATE = WORKSPACE_STATE;
      isCustomView = false;
      selectedIds = new Set();
      render();
      showToast(`Applied ${data.applied} fix(es) to disk — Score: ${STATE.score}/100 (${STATE.grade})`);
    }
  } catch (err) {
    showToast("Failed to reach Studio server: " + String(err));
  } finally {
    render();
  }
}

async function runLiveAudit() {
  if (!WORKSPACE_STATE.studio_mode) {
    copyText("action-trim studio", "Copied `action-trim studio` — run locally to audit arbitrary YAML live");
    return;
  }
  const yamlText = document.getElementById("pasteYamlArea").value;
  const filename = document.getElementById("pasteFilename").value.trim() || "ci.yml";
  if (!yamlText.trim()) {
    showToast("Paste a GitHub Actions workflow YAML first.");
    return;
  }
  const btn = document.getElementById("runLiveAuditBtn");
  btn.disabled = true;
  btn.textContent = "Auditing...";
  try {
    const resp = await fetch("/api/audit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ yaml: yamlText, filename }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      showToast("Audit error: " + (data.error || resp.status));
      return;
    }
    STATE = data;
    isCustomView = true;
    activeFileIdx = 0;
    selectedIds = new Set();
    render();
    showToast(`Audited ${filename}: ${data.score}/100 (${data.grade}) — ${data.findings.length} finding(s)`);
  } catch (err) {
    showToast("Audit request failed: " + String(err));
  } finally {
    btn.disabled = false;
    btn.textContent = "Audit Live";
  }
}

// Event bindings
document.getElementById("themeToggleBtn").addEventListener("click", () => {
  const cur = document.documentElement.getAttribute("data-theme") || "light";
  setTheme(cur === "dark" ? "light" : "dark");
});

document.getElementById("simBtn").addEventListener("click", () => {
  const fixable = STATE.findings.filter((f) => f.fixable);
  const allSelected = fixable.length > 0 && fixable.every((f) => selectedIds.has(f.id));
  selectedIds = allSelected ? new Set() : new Set(fixable.map((f) => f.id));
  render();
});

document.getElementById("selectAllFixesBtn").addEventListener("click", () => {
  selectedIds = new Set(STATE.findings.filter((f) => f.fixable).map((f) => f.id));
  render();
});

document.getElementById("clearAllFixesBtn").addEventListener("click", () => {
  selectedIds = new Set();
  render();
});

document.getElementById("findingsList").addEventListener("change", (e) => {
  const cb = e.target.closest(".fix-check");
  if (!cb) return;
  const id = Number(cb.dataset.findingId);
  if (cb.checked) selectedIds.add(id);
  else selectedIds.delete(id);
  render();
});

document.getElementById("filterPills").addEventListener("click", (e) => {
  const target = e.target.closest(".pill");
  if (!target) return;
  document.querySelectorAll("#filterPills .pill").forEach((p) => p.classList.remove("active"));
  target.classList.add("active");
  activeFilter = target.dataset.filter;
  render();
});

document.getElementById("searchBox").addEventListener("input", (e) => {
  searchQuery = e.target.value.trim().toLowerCase();
  render();
});

document.getElementById("viewTabs").addEventListener("click", (e) => {
  const btn = e.target.closest(".tab-btn");
  if (!btn) return;
  document.querySelectorAll("#viewTabs .tab-btn").forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");
  activeView = btn.dataset.view;
  renderWorkbench();
});

document.getElementById("fileTabs").addEventListener("click", (e) => {
  const btn = e.target.closest("[data-wf-idx]");
  if (!btn) return;
  activeFileIdx = Number(btn.dataset.wfIdx);
  renderWorkbench();
});

function buildClientScorecardSvg() {
  const fixable = STATE.findings.filter((f) => f.fixable);
  const selected = fixable.filter((f) => selectedIds.has(f.id));
  const useSelected = selected.length > 0;
  const afterScore = useSelected
    ? computeScoreAndGrade(STATE.findings.filter((f) => !(f.fixable && selectedIds.has(f.id))), STATE.workflows_scanned).score
    : STATE.sim_score;
  const afterGrade = useSelected
    ? computeScoreAndGrade(STATE.findings.filter((f) => !(f.fixable && selectedIds.has(f.id))), STATE.workflows_scanned).grade
    : STATE.sim_grade;
  const fixedCnt = useSelected ? selected.length : fixable.length;
  const totalCnt = STATE.findings.length;
  const minsSaved = useSelected
    ? selected.reduce((a, f) => a + (f.minutes || 0), 0)
    : Math.max(0, STATE.minutes - STATE.sim_minutes);
  const co2Grams = Math.round(minsSaved * 1.8);
  const delta = afterScore - STATE.score;
  const repoEsc = escapeHtml(STATE.repo_name || "repository");
  const beforeColor = scoreColor(STATE.score);
  const afterColor = scoreColor(afterScore);

  return `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="800" height="420" viewBox="0 0 800 420" role="img" aria-label="action-trim CI Efficiency Scorecard">
  <rect width="800" height="420" rx="18" fill="#FAF9F5"/>
  <rect x="24" y="24" width="752" height="372" rx="14" fill="#FFFFFF" stroke="#E5E3DC" stroke-width="1.5"/>
  <rect x="24" y="24" width="752" height="6" rx="3" fill="#D97757"/>
  <text x="52" y="72" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica Neue,sans-serif" font-size="22" font-weight="800" fill="#141413">action-trim CI Efficiency Scorecard</text>
  <text x="52" y="96" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="13" fill="#5C5A52">Repository: ${repoEsc} • ${STATE.workflows_scanned} workflow(s) • 0 runtime deps</text>
  <rect x="52" y="122" width="290" height="156" rx="12" fill="#FAF9F5" stroke="#E5E3DC"/>
  <text x="76" y="152" font-family="-apple-system,Segoe UI,sans-serif" font-size="12" font-weight="700" fill="#5C5A52">BEFORE --fix</text>
  <text x="76" y="218" font-family="-apple-system,Segoe UI,sans-serif" font-size="58" font-weight="800" fill="${beforeColor}">${escapeHtml(STATE.grade)}</text>
  <text x="76" y="252" font-family="ui-monospace,Menlo,monospace" font-size="16" font-weight="700" fill="#141413">${STATE.score} / 100</text>
  <text x="385" y="212" font-family="-apple-system,Segoe UI,sans-serif" font-size="36" font-weight="800" fill="#D97757">→</text>
  <rect x="444" y="122" width="304" height="156" rx="12" fill="#ECFDF5" stroke="#A7F3D0"/>
  <text x="468" y="152" font-family="-apple-system,Segoe UI,sans-serif" font-size="12" font-weight="700" fill="#047857">AFTER --fix (${delta >= 0 ? "+" + delta : delta} pts)</text>
  <text x="468" y="218" font-family="-apple-system,Segoe UI,sans-serif" font-size="58" font-weight="800" fill="${afterColor}">${escapeHtml(afterGrade)}</text>
  <text x="468" y="252" font-family="ui-monospace,Menlo,monospace" font-size="16" font-weight="700" fill="#047857">${afterScore} / 100</text>
  <rect x="52" y="298" width="218" height="66" rx="10" fill="#FAF9F5" stroke="#E5E3DC"/>
  <text x="68" y="322" font-family="-apple-system,Segoe UI,sans-serif" font-size="11" font-weight="700" fill="#5C5A52">AUTO-FIXED ISSUES</text>
  <text x="68" y="348" font-family="ui-monospace,Menlo,monospace" font-size="20" font-weight="800" fill="#141413">${fixedCnt} / ${totalCnt} fixed</text>
  <rect x="288" y="298" width="222" height="66" rx="10" fill="#FAF9F5" stroke="#E5E3DC"/>
  <text x="304" y="322" font-family="-apple-system,Segoe UI,sans-serif" font-size="11" font-weight="700" fill="#5C5A52">CI MINUTES SAVED</text>
  <text x="304" y="348" font-family="ui-monospace,Menlo,monospace" font-size="20" font-weight="800" fill="#059669">~${minsSaved.toLocaleString()} min/mo</text>
  <rect x="528" y="298" width="220" height="66" rx="10" fill="#FAF9F5" stroke="#E5E3DC"/>
  <text x="544" y="322" font-family="-apple-system,Segoe UI,sans-serif" font-size="11" font-weight="700" fill="#5C5A52">EST. CO₂ REDUCED</text>
  <text x="544" y="348" font-family="ui-monospace,Menlo,monospace" font-size="20" font-weight="800" fill="#059669">~${co2Grams.toLocaleString()} g/mo</text>
  <text x="52" y="386" font-family="ui-monospace,Menlo,monospace" font-size="11" fill="#7B786F">Generated locally by action-trim • uvx action-trim . --fix</text>
</svg>`;
}

function downloadScoreCardSvg() {
  const svg = buildClientScorecardSvg();
  const blob = new Blob([svg], { type: "image/svg+xml;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "ci-scorecard.svg";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  showToast("Downloaded ci-scorecard.svg");
}

function copyReadmeBadge() {
  const remaining = STATE.findings.filter((f) => !(f.fixable && selectedIds.has(f.id)));
  const { score, grade } = computeScoreAndGrade(remaining, STATE.workflows_scanned);
  const color = score >= 85 ? "059669" : (score >= 65 ? "D97706" : "DC2626");
  const md = `[![CI Efficiency ${grade} ${score}/100](https://img.shields.io/badge/CI%20Efficiency-${encodeURIComponent(grade + " " + score + "/100")}-${color})](https://github.com/YOUR_USERNAME/action-trim)`;
  copyText(md, `Copied README badge Markdown (${grade} ${score}/100)`);
}

document.getElementById("copyYamlBtn").addEventListener("click", copyFixedYaml);
document.getElementById("wbCopyBtn").addEventListener("click", copyFixedYaml);
document.getElementById("downloadYamlBtn").addEventListener("click", downloadFixedYaml);
document.getElementById("wbDownloadBtn").addEventListener("click", downloadFixedYaml);
document.getElementById("downloadScoreCardBtn").addEventListener("click", downloadScoreCardSvg);
document.getElementById("copyReadmeBadgeBtn").addEventListener("click", copyReadmeBadge);
document.getElementById("applyDiskBtn").addEventListener("click", applyFixesToDisk);

document.getElementById("copyClaudeSetupBtn").addEventListener("click", () => {
  copyText("action-trim claude-setup", "Copied `action-trim claude-setup`");
});
document.getElementById("copySwarmInitBtn").addEventListener("click", () => {
  copyText("action-trim swarm-init", "Copied `action-trim swarm-init`");
});
document.getElementById("copyClaudeFmtCmdBtn").addEventListener("click", () => {
  copyText("action-trim . --format claude", "Copied `action-trim . --format claude`");
});
document.getElementById("copyClaudeBriefBtn").addEventListener("click", () => {
  copyText(STATE.claude_brief || "", "Copied 90%-compressed Claude brief to clipboard");
});
document.getElementById("toggleBriefBtn").addEventListener("click", () => {
  const box = document.getElementById("claudeBriefBox");
  box.classList.toggle("open");
  document.getElementById("toggleBriefBtn").textContent = box.classList.contains("open")
    ? "Hide Claude Brief"
    : "Preview Claude Brief";
});

document.getElementById("pasteDrawerBtn").addEventListener("click", () => {
  document.getElementById("pasteDrawer").classList.toggle("open");
});
document.getElementById("closeDrawerBtn").addEventListener("click", () => {
  document.getElementById("pasteDrawer").classList.remove("open");
});
document.getElementById("runLiveAuditBtn").addEventListener("click", runLiveAudit);
document.getElementById("backWorkspaceBtn").addEventListener("click", () => {
  STATE = WORKSPACE_STATE;
  isCustomView = false;
  activeFileIdx = 0;
  selectedIds = new Set();
  render();
});

["slPrs", "slDur", "slMac"].forEach((id) => {
  document.getElementById(id).addEventListener("input", updateCalculator);
});

initDrawer();
render();
</script>
</body>
</html>
"""


def format_html(report: AuditReport, *, studio_mode: bool = False) -> str:
    """Render an interactive, self-contained HTML5 efficiency Studio dashboard."""
    state = build_studio_state(report, studio_mode=studio_mode, include_samples=True)
    safe_json = json.dumps(state).replace("</", "<\\/")
    title_repo = html.escape(state["repo_name"])

    return (
        _HTML_TEMPLATE.replace("__STUDIO_TITLE__", title_repo)
        .replace("__STUDIO_VERSION__", html.escape(__version__))
        .replace("__STUDIO_STATE_JSON__", safe_json)
    )
