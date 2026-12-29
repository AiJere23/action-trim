"""AT001: Detect CI workflows missing `concurrency` with `cancel-in-progress: true`."""

from __future__ import annotations

from typing import List

from action_trim.claude_rules import workflow_has_claude_action
from action_trim.models import Category, Finding, FixPatch, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule

_DEPLOY_HINT_WORDS = ("deploy", "release", "publish", "production", "prod", "cd")


class MissingConcurrencyRule(Rule):
    meta = RuleMeta(
        rule_id="AT001",
        slug="missing-concurrency",
        title="Missing concurrency cancel-in-progress",
        description=(
            "Pull request and branch CI workflows without `concurrency.cancel-in-progress: true` "
            "keep running obsolete commits whenever new commits are pushed."
        ),
        category=Category.COST,
        default_severity=Severity.WARNING,
        fixable=True,
        estimated_minutes_saved=45,
    )

    def _looks_like_deploy_workflow(self, doc: WorkflowDoc) -> bool:
        haystack = f"{doc.file_path.stem} {doc.name or ''}".lower()
        return any(word in haystack for word in _DEPLOY_HINT_WORDS)

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        if doc.trigger is None:
            return []

        # Handled by AT014 (PR/issue-scoped Claude concurrency) without double-inserting
        if workflow_has_claude_action(doc):
            return []

        events = set(doc.trigger.events.keys())
        # Only suggest auto-cancel for PR or branch-push workflows, not deploy/release/schedule-only.
        if self._looks_like_deploy_workflow(doc):
            return []

        has_pr = "pull_request" in events or "pull_request_target" in events
        has_branch_push = "push" in events and not doc.trigger.event_has_tags.get("push", False)
        if not (has_pr or has_branch_push):
            return []

        # Skip if job-level concurrency is already defined for all jobs
        if doc.jobs and all(job.concurrency_line is not None for job in doc.jobs):
            return []

        if doc.concurrency_line is None:
            insert_after = doc.trigger.end_line
            fix = FixPatch(
                file_path=doc.file_path,
                start_line=insert_after + 1,
                end_line=insert_after,
                new_lines=[
                    "",
                    "concurrency:",
                    "  group: ${{ github.workflow }}-${{ github.ref }}",
                    "  cancel-in-progress: true",
                ],
                description="Add top-level concurrency block with cancel-in-progress: true",
            )
            return [
                Finding(
                    rule_id=self.meta.rule_id,
                    slug=self.meta.slug,
                    severity=self.meta.default_severity,
                    category=self.meta.category,
                    file_path=doc.file_path,
                    line=doc.trigger.line,
                    message=(
                        "Workflow lacks a `concurrency` block; rapid pushes and AI agent "
                        "commits will run obsolete CI pipelines in parallel."
                    ),
                    suggestion=(
                        "Add `concurrency: { group: ${{ github.workflow }}-${{ github.ref }}, "
                        "cancel-in-progress: true }` or run `action-trim --fix`."
                    ),
                    estimated_minutes_saved=self.meta.estimated_minutes_saved,
                    fix=fix,
                )
            ]

        if doc.concurrency_cancel_in_progress is not True:
            return [
                Finding(
                    rule_id=self.meta.rule_id,
                    slug=self.meta.slug,
                    severity=Severity.INFO,
                    category=self.meta.category,
                    file_path=doc.file_path,
                    line=doc.concurrency_line,
                    message=(
                        "`concurrency` is configured without `cancel-in-progress: true`, "
                        "so superseded runs queue instead of cancelling."
                    ),
                    suggestion="Set `cancel-in-progress: true` under `concurrency:` for non-deploy CI workflows.",
                    estimated_minutes_saved=25,
                )
            ]

        return []
