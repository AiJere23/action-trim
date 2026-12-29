"""AT005: Detect CI workflows that run needlessly on docs-only changes."""

from __future__ import annotations

from typing import List

from action_trim.claude_rules import workflow_has_claude_action
from action_trim.models import Category, Finding, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule

_SKIP_WORKFLOW_HINTS = ("docs", "pages", "markdown", "spell", "link", "release", "publish")


class MissingPathsIgnoreRule(Rule):
    meta = RuleMeta(
        rule_id="AT005",
        slug="missing-paths-ignore",
        title="Missing paths / paths-ignore filter",
        description=(
            "Build and test workflows without `paths` or `paths-ignore` run the full CI suite "
            "even when a PR only edits README.md or documentation files."
        ),
        category=Category.COST,
        default_severity=Severity.INFO,
        fixable=False,
        estimated_minutes_saved=20,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        if doc.trigger is None:
            return []

        # Handled specifically by AT015 for Claude/AI review workflows
        if workflow_has_claude_action(doc):
            return []

        haystack = f"{doc.file_path.stem} {doc.name or ''}".lower()
        if any(hint in haystack for hint in _SKIP_WORKFLOW_HINTS):
            return []

        target_events = [ev for ev in ("push", "pull_request") if ev in doc.trigger.events]
        if not target_events:
            return []

        # If push is tag-only, ignore
        if target_events == ["push"] and doc.trigger.event_has_tags.get("push", False):
            return []

        any_filter = any(
            doc.trigger.event_has_paths.get(ev, False)
            or doc.trigger.event_has_paths_ignore.get(ev, False)
            for ev in target_events
        )
        if any_filter:
            return []

        return [
            Finding(
                rule_id=self.meta.rule_id,
                slug=self.meta.slug,
                severity=self.meta.default_severity,
                category=self.meta.category,
                file_path=doc.file_path,
                line=doc.trigger.line,
                message=(
                    "Workflow has no `paths` or `paths-ignore` filter; documentation-only "
                    "edits will trigger full CI runs."
                ),
                suggestion=(
                    "Add `paths-ignore: ['**.md', 'docs/**', 'LICENSE']` to `push` and "
                    "`pull_request` triggers (unless required by branch protection rules)."
                ),
                estimated_minutes_saved=self.meta.estimated_minutes_saved,
            )
        ]
