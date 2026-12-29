"""AT006: Detect workflows missing an explicit least-privilege `permissions:` block."""

from __future__ import annotations

from typing import List, Optional

from action_trim.models import Category, Finding, FixPatch, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule

# Actions or shell commands that typically require write scopes on GITHUB_TOKEN.
# Auto-inserting `contents: read` on these workflows could break them, so AT006
# warns with guidance instead of applying an unsafe auto-fix.
_WRITE_ACTION_PREFIXES = (
    "anthropics/claude-code-action",
    "softprops/action-gh-release",
    "peter-evans/create-pull-request",
    "actions/deploy-pages",
    "actions/upload-pages-artifact",
    "github/codeql-action/upload-sarif",
    "pypa/gh-action-pypi-publish",
    "changesets/action",
    "cycjimmy/semantic-release-action",
    "marocchino/sticky-pull-request-comment",
)

_WRITE_RUN_HINTS = (
    "git push",
    "gh release",
    "gh pr comment",
    "gh pr create",
    "gh pr edit",
    "gh pr merge",
    "gh issue comment",
    "gh issue create",
    "npm publish",
    "twine upload",
    "uv publish",
)


def _detect_write_intent(doc: WorkflowDoc) -> Optional[str]:
    """Return a short reason if any step appears to require write permissions."""
    for job in doc.jobs:
        for step in job.steps:
            if step.uses:
                action_name = step.uses.split("@", 1)[0].strip().lower()
                for prefix in _WRITE_ACTION_PREFIXES:
                    if action_name == prefix or action_name.startswith(prefix + "/"):
                        return f"`{action_name}`"
                if action_name == "docker/build-push-action" and step.with_params.get("push", "").lower() == "true":
                    return "`docker/build-push-action` (push: true)"
            if step.run:
                lower_run = step.run.lower()
                for hint in _WRITE_RUN_HINTS:
                    if hint in lower_run:
                        return f"`{hint}`"
    return None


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

        write_reason = _detect_write_intent(doc)
        if write_reason is not None:
            return [
                Finding(
                    rule_id=self.meta.rule_id,
                    slug=self.meta.slug,
                    severity=self.meta.default_severity,
                    category=self.meta.category,
                    file_path=doc.file_path,
                    line=doc.jobs_line or 1,
                    message=(
                        f"Workflow does not declare an explicit `permissions:` block "
                        f"(auto-fix skipped because {write_reason} may require write scopes)."
                    ),
                    suggestion=(
                        "Declare minimal explicit `permissions:` (e.g. `contents: read` plus "
                        "only the specific `pull-requests: write` / `issues: write` / `packages: write` "
                        "scopes required by this workflow)."
                    ),
                    estimated_minutes_saved=0,
                    fix=None,
                )
            ]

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
