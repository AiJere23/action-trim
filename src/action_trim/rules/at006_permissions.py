"""AT006: Detect workflows missing an explicit least-privilege `permissions:` block."""

from __future__ import annotations

from typing import List

from action_trim.models import Category, Finding, FixPatch, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule


class BroadPermissionsRule(Rule):
    meta = RuleMeta(
        rule_id="AT006",
        slug="missing-permissions",
        title="Missing explicit GITHUB_TOKEN permissions",
        description=(
            "Workflows without an explicit `permissions:` block inherit repository defaults, "
            "which may grant overly broad write scopes to `GITHUB_TOKEN`."
        ),
        category=Category.SECURITY,
        default_severity=Severity.WARNING,
        fixable=True,
        estimated_minutes_saved=0,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        if doc.permissions_line is not None:
            return []
        if doc.jobs and all(job.permissions_line is not None for job in doc.jobs):
            return []

        anchor = doc.trigger.end_line if doc.trigger is not None else (doc.name_line or 1)
        fix = FixPatch(
            file_path=doc.file_path,
            start_line=anchor + 1,
            end_line=anchor,
            new_lines=[
                "",
                "permissions:",
                "  contents: read",
            ],
            description="Add least-privilege top-level `permissions: { contents: read }`",
        )
        return [
            Finding(
                rule_id=self.meta.rule_id,
                slug=self.meta.slug,
                severity=self.meta.default_severity,
                category=self.meta.category,
                file_path=doc.file_path,
                line=doc.jobs_line or 1,
                message="Workflow does not declare an explicit `permissions:` block.",
                suggestion=(
                    "Declare `permissions: { contents: read }` at the workflow top level "
                    "(or per-job), or run `action-trim --fix`."
                ),
                estimated_minutes_saved=0,
                fix=fix,
            )
        ]
