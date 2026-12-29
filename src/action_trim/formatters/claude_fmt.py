"""Ultra-compact, token-efficient formatter tailored for Claude Code and Opus/Sonnet agents."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List

from action_trim.formatters.json_fmt import format_json
from action_trim.models import AuditReport, Finding, Severity

_SEV_SHORT = {
    Severity.ERROR: "E",
    Severity.WARNING: "W",
    Severity.INFO: "I",
}

_TRAILING_FIX_HINT_RE = re.compile(
    r",?\s*or\s+run\s+`?action-trim(?:\s+--fix)?`?\.?\s*$",
    re.IGNORECASE,
)

# Concise canonical directives for non-fixable / verbose rules so Claude gets exact
# zero-prose instructions without awkward mid-word truncation.
_CONCISE_RULE_ACTIONS: Dict[str, str] = {
    "AT004": "Scope push to branches:[main] to stop duplicate PR+push runs",
    "AT005": "Add paths-ignore:['**.md','docs/**'] on push/pull_request",
    "AT008": "Enable fail-fast:true on expensive OS matrices",
    "AT015": "Add paths-ignore:['**.md','docs/**'] or use issue_comment @claude",
}


def estimate_tokens(text: str) -> int:
    """Fast stdlib approximation of LLM token count (~4 chars/token)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def _rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _truncate_words(text: str, max_len: int = 68) -> str:
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 3]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,;:-") + "..."


def _compact_action(finding: Finding) -> str:
    """Return a single concise, prose-free fix instruction for a finding."""
    if finding.fix is None and finding.rule_id in _CONCISE_RULE_ACTIONS:
        return _CONCISE_RULE_ACTIONS[finding.rule_id]

    if finding.fix is not None and finding.fix.description:
        raw = finding.fix.description
    else:
        raw = finding.suggestion or finding.message

    cleaned = " ".join(raw.replace("`", "").split())
    cleaned = _TRAILING_FIX_HINT_RE.sub("", cleaned).rstrip(".")
    # Trim redundant filler words to keep token density high while staying crystal-clear
    for phrase, repl in (
        ("Add least-privilege top-level ", "Add "),
        ("Add top-level ", "Add "),
        ("Add PR/issue-scoped ", "Add "),
        (" block with ", " "),
        ("Upgrade deprecated model ", "Upgrade "),
        (" on docker/build-push-action", ""),
        (" to docker/build-push-action", ""),
        (" and cache-to:", " & cache-to:"),
    ):
        cleaned = cleaned.replace(phrase, repl)
    if cleaned.startswith("Upgrade "):
        cleaned = cleaned.replace(" to ", " -> ", 1)
    return _truncate_words(cleaned, max_len=72)


def _raw_baseline_tokens(report: AuditReport) -> int:
    """Compute token count of raw workflow YAML + full JSON report for truthful savings comparison."""
    raw_yaml_chars = sum(len(doc.raw_text) for doc in report.workflows)
    raw_json_chars = len(format_json(report))
    total_chars = raw_yaml_chars + raw_json_chars
    return max(1, (total_chars + 3) // 4)


def compute_claude_brief_stats(report: AuditReport, brief_text: str | None = None) -> Dict[str, int]:
    """Return token counts and percentage reduction for the Claude compact brief."""
    text = brief_text if brief_text is not None else format_claude(report)
    brief_tokens = estimate_tokens(text)
    raw_tokens = _raw_baseline_tokens(report)
    if raw_tokens <= brief_tokens:
        saved_pct = 0
    else:
        saved_pct = min(99, max(0, round(((raw_tokens - brief_tokens) / raw_tokens) * 100)))
    return {
        "brief_tokens": brief_tokens,
        "raw_tokens": raw_tokens,
        "tokens_saved": max(0, raw_tokens - brief_tokens),
        "reduction_pct": saved_pct,
    }


def format_claude(report: AuditReport) -> str:
    """Render an ultra-compact (~85-95% fewer tokens) structured brief for Claude Code."""
    header = (
        f"# action-trim|score={report.score}/100({report.grade})"
        f"|files={len(report.workflows)}"
        f"|E:{report.error_count} W:{report.warning_count} I:{report.info_count}"
        f"|fix={report.fixable_count}"
        f"|waste=~{report.estimated_monthly_minutes_at_risk}m/mo"
    )

    lines: List[str] = [header]

    if not report.workflows:
        lines.append("STATUS:NO_WORKFLOWS")
    elif not report.findings:
        lines.append("STATUS:CLEAN")
    else:
        if report.fixable_count > 0:
            lines.append(
                f"FIX: action-trim --fix  # auto-fixes {report.fixable_count}/{len(report.findings)}"
            )
        lines.append("COLS: LINE|SEV|RULE|MODE|ACTION")

        grouped: Dict[str, List[Finding]] = {}
        for finding in report.findings:
            rel = _rel(finding.file_path, report.root_path)
            grouped.setdefault(rel, []).append(finding)

        for rel_path, items in grouped.items():
            lines.append(f"@{rel_path}")
            for item in items:
                sev = _SEV_SHORT[item.severity]
                mode = "auto" if item.fix is not None else "manual"
                action = _compact_action(item)
                lines.append(f"L{item.line}|{sev}|{item.rule_id}|{mode}|{action}")

    body = "\n".join(lines)
    raw_tokens = _raw_baseline_tokens(report)

    # Fixed-point pass (2 iterations) so the footer token figure matches exact output length.
    brief_tokens = estimate_tokens(body) + 12
    saved_pct = 0
    for _ in range(3):
        saved_pct = (
            min(99, max(0, round(((raw_tokens - brief_tokens) / raw_tokens) * 100)))
            if raw_tokens > brief_tokens
            else 0
        )
        footer = f"# tokens:~{brief_tokens} vs ~{raw_tokens} raw YAML+JSON (-{saved_pct}%)"
        brief_tokens = estimate_tokens(body + "\n" + footer)

    saved_pct = (
        min(99, max(0, round(((raw_tokens - brief_tokens) / raw_tokens) * 100)))
        if raw_tokens > brief_tokens
        else 0
    )
    lines.append(f"# tokens:~{brief_tokens} vs ~{raw_tokens} raw YAML+JSON (-{saved_pct}%)")
    return "\n".join(lines)
