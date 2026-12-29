"""AT010: Detect `actions/upload-artifact` missing `retention-days` (defaults to 90 days!)."""

from __future__ import annotations

from typing import List

from action_trim.models import Category, Finding, FixPatch, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule


class MissingArtifactRetentionRule(Rule):
    meta = RuleMeta(
        rule_id="AT010",
        slug="missing-artifact-retention",
        title="Upload artifact missing retention-days",
        description=(
            "`actions/upload-artifact` stores build artifacts for 90 days by default, "
            "silently consuming paid GitHub Actions artifact storage quotas."
        ),
        category=Category.COST,
        default_severity=Severity.WARNING,
        fixable=True,
        estimated_minutes_saved=30,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for job in doc.jobs:
            for step in job.steps:
                if not step.uses:
                    continue
                action_name = step.uses.split("@", 1)[0].strip()
                if action_name != "actions/upload-artifact":
                    continue
                if "retention-days" in step.with_params:
                    continue

                if step.with_line is not None and step.with_end_line is not None:
                    param_indent = " " * (step.indent + 4)
                    fix = FixPatch(
                        file_path=doc.file_path,
                        start_line=step.with_end_line + 1,
                        end_line=step.with_end_line,
                        new_lines=[f"{param_indent}retention-days: 7"],
                        description="Set `retention-days: 7` on `actions/upload-artifact`",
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
                            f"{param_indent}retention-days: 7",
                        ],
                        description="Add `with: retention-days: 7` to `actions/upload-artifact`",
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
                            f"`actions/upload-artifact` in job `{job.job_id}` omits `retention-days` "
                            "(defaults to 90 days of artifact storage)."
                        ),
                        suggestion=(
                            "Set `retention-days: 7` (or `14`) under `with:` to cut storage costs, "
                            "or run `action-trim --fix`."
                        ),
                        estimated_minutes_saved=self.meta.estimated_minutes_saved,
                        fix=fix,
                    )
                )
        return findings
