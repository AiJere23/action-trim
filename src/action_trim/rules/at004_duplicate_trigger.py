"""AT004: Detect unbounded `push` + `pull_request` double-triggering."""

from __future__ import annotations

from typing import List

from action_trim.models import Category, Finding, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule


class DuplicatePushPrTriggerRule(Rule):
    meta = RuleMeta(
        rule_id="AT004",
        slug="duplicate-push-pr-trigger",
        title="Duplicate push + pull_request trigger",
        description=(
            "Triggering on both unrestricted `push` and `pull_request` executes the entire "
            "workflow twice for every commit pushed to a same-repository pull request."
        ),
        category=Category.COST,
        default_severity=Severity.ERROR,
        fixable=False,
        estimated_minutes_saved=90,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        if doc.trigger is None:
            return []

        events = doc.trigger.events
        if "push" not in events or "pull_request" not in events:
            return []

        # Safe if `push` is scoped to specific branches (e.g. `main`) or tags
        if doc.trigger.event_has_branches.get("push", False):
            return []
        if doc.trigger.event_has_tags.get("push", False):
            return []

        return [
            Finding(
                rule_id=self.meta.rule_id,
                slug=self.meta.slug,
                severity=self.meta.default_severity,
                category=self.meta.category,
                file_path=doc.file_path,
                line=events["push"],
                message=(
                    "Workflow triggers on both unrestricted `push` and `pull_request`, "
                    "causing 2x duplicate CI runs on every PR branch push."
                ),
                suggestion=(
                    "Scope `push` to default branches (e.g. `push: { branches: [main] }`) "
                    "so feature branches only run via `pull_request`."
                ),
                estimated_minutes_saved=self.meta.estimated_minutes_saved,
            )
        ]
