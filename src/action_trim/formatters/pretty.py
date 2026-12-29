"""Human-readable terminal formatter with optional ANSI colors."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Dict, List

from action_trim.models import AuditReport, Finding, Severity


def _use_color(force_no_color: bool = False) -> bool:
    if force_no_color or os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _rel(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path)


def format_pretty(report: AuditReport, no_color: bool = False) -> str:
    color = _use_color(no_color)
    bold = "\033[1m" if color else ""
    dim = "\033[2m" if color else ""
    red = "\033[31m" if color else ""
    yellow = "\033[33m" if color else ""
    cyan = "\033[36m" if color else ""
    green = "\033[32m" if color else ""
    reset = "\033[0m" if color else ""

    lines: List[str] = []
    lines.append(f"{bold}action-trim{reset} — GitHub Actions CI Efficiency Report")
    lines.append(
        f"{dim}Scanned {len(report.workflows)} workflow file(s) under {report.root_path}{reset}"
    )
    lines.append("")

    if not report.workflows:
        lines.append(f"{yellow}No workflow files found (.github/workflows/*.yml).{reset}")
        return "\n".join(lines)

    if report.fixes_applied > 0:
        lines.append(f"{green}Applied {report.fixes_applied} safe auto-fix(es).{reset}")
        lines.append("")

    if not report.findings:
        lines.append(f"{green}{bold}All workflows look lean!{reset} Score: {report.score}/100 ({report.grade})")
        return "\n".join(lines)

    grouped: Dict[Path, List[Finding]] = {}
    for finding in report.findings:
        grouped.setdefault(finding.file_path, []).append(finding)

    for file_path, items in grouped.items():
        lines.append(f"{bold}{_rel(file_path, report.root_path)}{reset}")
        for item in items:
            if item.severity == Severity.ERROR:
                badge = f"{red}ERROR{reset}"
            elif item.severity == Severity.WARNING:
                badge = f"{yellow}WARN {reset}"
            else:
                badge = f"{cyan}INFO {reset}"

            fix_tag = f" {green}[fixable]{reset}" if item.fix is not None else ""
            lines.append(
                f"  L{item.line:<4} {badge} {bold}{item.rule_id}{reset} "
                f"({item.slug}){fix_tag}"
            )
            lines.append(f"         {item.message}")
            lines.append(f"         {dim}Tip: {item.suggestion}{reset}")
        lines.append("")

    grade_color = green if report.score >= 85 else (yellow if report.score >= 65 else red)
    lines.append(
        f"{bold}Summary:{reset} "
        f"{report.error_count} error(s), {report.warning_count} warning(s), "
        f"{report.info_count} info  |  "
        f"Score: {grade_color}{bold}{report.score}/100 ({report.grade}){reset}"
    )
    if report.estimated_monthly_minutes_at_risk > 0:
        lines.append(
            f"{dim}Estimated CI risk/waste indicator: "
            f"~{report.estimated_monthly_minutes_at_risk} min/mo (heuristic){reset}"
        )
    if report.fixable_count > 0:
        lines.append(
            f"{green}Run `action-trim --fix` to automatically apply "
            f"{report.fixable_count} safe optimization(s) (or `--diff` to preview).{reset}"
        )

    return "\n".join(lines)
