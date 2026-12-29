"""AT002: Detect jobs missing `timeout-minutes` (default is 360 minutes!)."""

from __future__ import annotations

from typing import List

from action_trim.models import Category, Finding, FixPatch, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule


class MissingTimeoutRule(Rule):
    meta = RuleMeta(
        rule_id="AT002",
        slug="missing-timeout",
        title="Missing job timeout-minutes",
        description=(
            "GitHub Actions defaults every job to a 360-minute (6-hour) timeout. "
            "A single hung test or network call can silently burn hundreds of runner minutes."
        ),
        category=Category.RELIABILITY,
        default_severity=Severity.WARNING,
        fixable=True,
        estimated_minutes_saved=60,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for job in doc.jobs:
            # Reusable workflow calls (`uses: org/repo/.github/workflows/...`) cannot set timeout-minutes
            if job.uses is not None:
                continue
            if job.timeout_minutes is not None:
                continue

            anchor_line = job.runs_on_line or job.first_property_line or job.line
            indent = " " * job.property_indent
            fix = FixPatch(
                file_path=doc.file_path,
                start_line=anchor_line + 1,
                end_line=anchor_line,
                new_lines=[f"{indent}timeout-minutes: 15"],
                description=f"Add `timeout-minutes: 15` to job `{job.job_id}`",
            )
            findings.append(
                Finding(
                    rule_id=self.meta.rule_id,
                    slug=self.meta.slug,
                    severity=self.meta.default_severity,
                    category=self.meta.category,
                    file_path=doc.file_path,
                    line=job.line,
                    message=(
                        f"Job `{job.job_id}` does not set `timeout-minutes` "
                        "(defaults to 360 minutes / 6 hours)."
                    ),
                    suggestion=(
                        "Add an explicit `timeout-minutes` (e.g. `15` or `30`) to cap hung runs, "
                        "or run `action-trim --fix`."
                    ),
                    estimated_minutes_saved=self.meta.estimated_minutes_saved,
                    fix=fix,
                )
            )
        return findings
