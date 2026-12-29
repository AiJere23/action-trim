"""Markdown formatter for GitHub Actions Job Summaries (`$GITHUB_STEP_SUMMARY`) and PR comments."""

from __future__ import annotations

from pathlib import Path
from typing import List

from action_trim.models import AuditReport, Severity

_ICON = {
    Severity.ERROR: "🔴",
    Severity.WARNING: "🟡",
    Severity.INFO: "🔵",
}


def _rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def format_markdown(report: AuditReport) -> str:
    lines: List[str] = [
        f"## `action-trim` CI Efficiency Report — Grade **{report.grade}** ({report.score}/100)",
        "",
        f"- **Workflows scanned:** {len(report.workflows)}",
        f"- **Findings:** {report.error_count} errors, {report.warning_count} warnings, {report.info_count} info",
        f"- **Auto-fixable:** {report.fixable_count}",
        "",
    ]

    if not report.findings:
        lines.append("✅ All checked GitHub Actions workflows follow efficiency best practices!")
        return "\n".join(lines)

    lines.extend(
        [
            "| Severity | Rule | File | Line | Message | Fixable |",
            "| --- | --- | --- | ---: | --- | :---: |",
        ]
    )
    for f in report.findings:
        rel = _rel(f.file_path, report.root_path)
        fix_col = "✅" if f.fix is not None else "—"
        msg = f.message.replace("|", "\\|")
        lines.append(
            f"| {_ICON[f.severity]} {f.severity.value} | `{f.rule_id}` ({f.slug}) "
            f"| `{rel}` | {f.line} | {msg} | {fix_col} |"
        )

    if report.fixable_count > 0:
        lines.extend(
            [
                "",
                "> 💡 Run `uvx action-trim --fix` locally to apply all safe optimizations automatically.",
            ]
        )

    return "\n".join(lines)
