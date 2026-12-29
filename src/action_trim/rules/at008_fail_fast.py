"""AT008: Detect `fail-fast: false` on expensive macOS/Windows matrix jobs."""

from __future__ import annotations

from typing import List

from action_trim.models import Category, Finding, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule

_EXPENSIVE_RUNNERS = ("macos", "windows")


class ExpensiveMatrixFailFastRule(Rule):
    meta = RuleMeta(
        rule_id="AT008",
        slug="expensive-matrix-no-fail-fast",
        title="Matrix disables fail-fast on expensive runners",
        description=(
            "GitHub bills macOS runners at 10x and Windows runners at 2x Linux rates. "
            "Setting `fail-fast: false` keeps burning high-multiplier minutes after a failure."
        ),
        category=Category.COST,
        default_severity=Severity.WARNING,
        fixable=False,
        estimated_minutes_saved=80,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for job in doc.jobs:
            if not job.has_matrix:
                continue
            if job.fail_fast != "false":
                continue

            # Check if job runs-on or matrix lines reference macos/windows
            job_slice = "\n".join(doc.lines[job.line - 1 : job.end_line]).lower()
            is_expensive = any(runner in job_slice for runner in _EXPENSIVE_RUNNERS)
            if not is_expensive:
                continue

            findings.append(
                Finding(
                    rule_id=self.meta.rule_id,
                    slug=self.meta.slug,
                    severity=self.meta.default_severity,
                    category=self.meta.category,
                    file_path=doc.file_path,
                    line=job.fail_fast_line or job.matrix_line or job.line,
                    message=(
                        f"Matrix job `{job.job_id}` sets `fail-fast: false` while using "
                        "macOS/Windows runners (2x–10x billing multiplier)."
                    ),
                    suggestion=(
                        "Consider enabling `fail-fast: true` (the default) on PR builds, "
                        "or restrict expensive OS matrices to `main`/release pipelines."
                    ),
                    estimated_minutes_saved=self.meta.estimated_minutes_saved,
                )
            )
        return findings
