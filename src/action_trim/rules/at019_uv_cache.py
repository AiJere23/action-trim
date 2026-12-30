"""AT019: Detect setup-uv actions missing an explicit cache setting."""

from __future__ import annotations

from typing import List, Optional

from action_trim.models import Category, Finding, FixPatch, RuleMeta, Severity, StepNode, WorkflowDoc
from action_trim.parser import _indent_of, _split_top_level_flow_pairs, _strip_inline_comment
from action_trim.rules.base import Rule


def _cache_fix(doc: WorkflowDoc, step: StepNode) -> Optional[FixPatch]:
    if step.with_line is not None:
        raw = _strip_inline_comment(doc.lines[step.with_line - 1])
        value = raw.split(":", 1)[1].strip()
        if value:
            # Leave inline maps and aliases untouched rather than rewriting user YAML.
            return None
        anchor = step.with_end_line or step.with_line
        if step.with_param_lines:
            indent = _indent_of(doc.lines[next(iter(step.with_param_lines.values())) - 1])
        else:
            indent = _indent_of(doc.lines[step.with_line - 1]) + 2
        lines = [" " * indent + "enable-cache: true"]
    else:
        anchor = step.uses_line or step.line
        lines = [" " * (step.indent + 2) + "with:", " " * (step.indent + 4) + "enable-cache: true"]
    return FixPatch(
        file_path=doc.file_path,
        start_line=anchor + 1,
        end_line=anchor,
        new_lines=lines,
        description="Enable setup-uv caching",
    )


class UvMissingCacheRule(Rule):
    meta = RuleMeta(
        rule_id="AT019",
        slug="uv-missing-cache",
        title="setup-uv action missing explicit cache setting",
        description="Set enable-cache: true to opt in explicitly to uv dependency caching.",
        category=Category.SPEED,
        default_severity=Severity.WARNING,
        fixable=True,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for job in doc.jobs:
            for step in job.steps:
                if not step.uses or not step.uses.lower().startswith("astral-sh/setup-uv@"):
                    continue
                if "enable-cache" in step.with_params:
                    # Respect explicit false and conditional expressions.
                    continue
                if step.with_line is not None:
                    raw = _strip_inline_comment(doc.lines[step.with_line - 1])
                    value = raw.split(":", 1)[1].strip()
                    if value.startswith("{") and value.endswith("}"):
                        if "enable-cache" in _split_top_level_flow_pairs(value):
                            continue
                    elif value:
                        continue
                findings.append(Finding(
                    rule_id=self.meta.rule_id,
                    slug=self.meta.slug,
                    severity=self.meta.default_severity,
                    category=self.meta.category,
                    file_path=doc.file_path,
                    line=step.uses_line or step.line,
                    message=f"setup-uv step in job `{job.job_id}` does not explicitly enable cache.",
                    suggestion="Set enable-cache: true under with: unless caching is intentionally disabled.",
                    fix=_cache_fix(doc, step),
                ))
        return findings
