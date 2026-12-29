"""AT012: Detect `docker/build-push-action` without GitHub Actions layer caching."""

from __future__ import annotations

from typing import List

from action_trim.models import Category, Finding, FixPatch, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule


class DockerMissingGhaCacheRule(Rule):
    meta = RuleMeta(
        rule_id="AT012",
        slug="docker-missing-gha-cache",
        title="Docker Buildx missing layer cache",
        description=(
            "`docker/build-push-action` without `cache-from` / `cache-to` rebuilds Docker "
            "layers from scratch on every ephemeral GitHub runner."
        ),
        category=Category.SPEED,
        default_severity=Severity.WARNING,
        fixable=True,
        estimated_minutes_saved=75,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for job in doc.jobs:
            for step in job.steps:
                if not step.uses:
                    continue
                action_name = step.uses.split("@", 1)[0].strip()
                if action_name != "docker/build-push-action":
                    continue
                if "cache-from" in step.with_params:
                    continue

                if step.with_line is not None and step.with_end_line is not None:
                    # Match indentation of existing `with:` parameters when present
                    indent_len = step.indent + 4
                    if step.with_param_lines:
                        first_param_line = next(iter(step.with_param_lines.values()))
                        if 1 <= first_param_line <= len(doc.lines):
                            raw = doc.lines[first_param_line - 1]
                            indent_len = len(raw) - len(raw.lstrip(" "))
                    param_indent = " " * indent_len
                    new_lines = [f"{param_indent}cache-from: type=gha"]
                    if "cache-to" not in step.with_params:
                        new_lines.append(f"{param_indent}cache-to: type=gha,mode=max")
                    fix = FixPatch(
                        file_path=doc.file_path,
                        start_line=step.with_end_line + 1,
                        end_line=step.with_end_line,
                        new_lines=new_lines,
                        description=(
                            "Add `cache-from: type=gha` and `cache-to: type=gha,mode=max` "
                            "to `docker/build-push-action`"
                        ),
                    )
                else:
                    prop_indent = " " * (step.indent + 2)
                    param_indent = " " * (step.indent + 4)
                    anchor = step.uses_line or step.line
                    fix = FixPatch(
                        file_path=doc.file_path,
                        start_line=anchor + 1,
                        end_line=anchor,
                        new_lines=[
                            f"{prop_indent}with:",
                            f"{param_indent}cache-from: type=gha",
                            f"{param_indent}cache-to: type=gha,mode=max",
                        ],
                        description=(
                            "Add `with:` with `cache-from: type=gha` and "
                            "`cache-to: type=gha,mode=max` to `docker/build-push-action`"
                        ),
                    )

                findings.append(
                    Finding(
                        rule_id=self.meta.rule_id,
                        slug=self.meta.slug,
                        severity=self.meta.default_severity,
                        category=self.meta.category,
                        file_path=doc.file_path,
                        line=step.uses_line or step.line,
                        message=(
                            f"`docker/build-push-action` in job `{job.job_id}` has no layer cache configured."
                        ),
                        suggestion=(
                            "Add `cache-from: type=gha` and `cache-to: type=gha,mode=max` under `with:` "
                            "to dramatically speed up Docker builds, or run `action-trim --fix`."
                        ),
                        estimated_minutes_saved=self.meta.estimated_minutes_saved,
                        fix=fix,
                    )
                )
        return findings
