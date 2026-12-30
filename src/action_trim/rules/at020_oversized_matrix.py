"""AT020: Detect PR-triggered jobs with oversized static matrices."""

from __future__ import annotations

import math
import re
from typing import List, Optional

from action_trim.models import Category, Finding, JobNode, RuleMeta, Severity, WorkflowDoc
from action_trim.parser import _indent_of, _strip_inline_comment, _strip_quotes
from action_trim.rules.base import Rule

_AXIS_RE = re.compile(r"^\s*([A-Za-z0-9_.-]+)\s*:\s*(.*)$")
# Deliberately conservative: complex YAML, expressions and object axes are unknown.
_SCALAR_RE = re.compile(r"^[\w.+-]+$")


def _scalar(value: str) -> bool:
    return bool(_SCALAR_RE.fullmatch(_strip_quotes(value)))


def _matrix_size(doc: WorkflowDoc, job: JobNode) -> Optional[int]:
    if not job.matrix_line:
        return None
    header = _strip_inline_comment(doc.lines[job.matrix_line - 1])
    if header.split(":", 1)[1].strip():
        return None
    indent = _indent_of(header)
    axes: List[int] = []
    items: Optional[List[str]] = None
    axis_indent: Optional[int] = None
    for line in doc.lines[job.matrix_line:job.end_line]:
        code = _strip_inline_comment(line)
        if not code.strip():
            continue
        current_indent = _indent_of(code)
        if current_indent <= indent:
            break
        match = _AXIS_RE.match(code)
        if match and (axis_indent is None or current_indent == axis_indent):
            if items is not None:
                if not items:
                    return None
                axes.append(len(items))
                items = None
            axis_indent = current_indent
            name, value = match.groups()
            if name in {"include", "exclude"}:
                return None
            if not value:
                items = []
            elif value.startswith("[") and value.endswith("]"):
                values = [part.strip() for part in value[1:-1].split(",")]
                if values[-1] == "":
                    values.pop()
                if not values or not all(_scalar(v) for v in values):
                    return None
                axes.append(len(values))
            else:
                return None
        elif items is not None and current_indent > (axis_indent or 0) and code.lstrip().startswith("- "):
            value = code.lstrip()[2:].strip()
            if not _scalar(value):
                return None
            items.append(value)
        else:
            return None
    if items is not None:
        if not items:
            return None
        axes.append(len(items))
    return math.prod(axes) if axes else None


class OversizedPrMatrixRule(Rule):
    meta = RuleMeta(
        rule_id="AT020",
        slug="oversized-pr-matrix",
        title="Large pull-request matrix",
        description="A static matrix with more than twelve combinations can consume significant CI time on each PR commit.",
        category=Category.COST,
        default_severity=Severity.WARNING,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        if doc.trigger is None or "pull_request" not in doc.trigger.events:
            return []
        findings: List[Finding] = []
        for job in doc.jobs:
            count = _matrix_size(doc, job)
            if count is None or count <= 12:
                continue
            findings.append(Finding(
                rule_id=self.meta.rule_id,
                slug=self.meta.slug,
                severity=self.meta.default_severity,
                category=self.meta.category,
                file_path=doc.file_path,
                line=job.matrix_line or job.line,
                message=f"PR matrix job `{job.job_id}` expands to {count} combinations (more than 12).",
                suggestion="Consider a smaller pull-request matrix and run the full matrix on main or scheduled workflows.",
            ))
        return findings
