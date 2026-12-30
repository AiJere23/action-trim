"""AT025: Detect `actions/checkout` persisting credentials in read-only jobs."""

from __future__ import annotations

from typing import List

from action_trim.models import Category, Finding, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule

# Steps that need the persisted git credential to write back to the
# repository. When any of these appear in the same job, keeping the
# default credential persistence is legitimate, so the rule stays quiet.
_WRITE_HINTS = (
    "git push",
    "gh release",
    "semantic-release",
    "goreleaser",
    "git-cliff",
    "release-please",
    "release-drafter",
    "changesets/action",
    "softprops/action-gh-release",
    "actions/create-release",
    "peter-evans/create-pull-request",
    "stefanzweifel/git-auto-commit-action",
    "git-auto-commit",
    "create-pull-request",
)

_FALSE_VALUES = {"false", "no", "off"}


class CheckoutPersistCredentialsRule(Rule):
    meta = RuleMeta(
        rule_id="AT025",
        slug="checkout-persist-credentials",
        title="Checkout persists git credentials in a read-only job",
        description=(
            "`actions/checkout` persists the workflow token in the local git "
            "config by default, so every later step in the job can push with "
            "it. In jobs that never write back to the repository, setting "
            "`persist-credentials: false` removes that credential from disk."
        ),
        category=Category.SECURITY,
        default_severity=Severity.WARNING,
        fixable=False,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for job in doc.jobs:
            job_text = " ".join(
                f"{s.uses or ''} {s.run or ''} {s.name or ''}" for s in job.steps
            ).lower()
            if any(hint in job_text for hint in _WRITE_HINTS):
                continue
            for step in job.steps:
                if not step.uses:
                    continue
                uses = step.uses.strip()
                if uses != "actions/checkout" and not uses.startswith("actions/checkout@"):
                    continue
                value = step.with_params.get("persist-credentials")
                if value is not None and value.strip().strip("'\"").lower() in _FALSE_VALUES:
                    continue
                findings.append(
                    Finding(
                        rule_id=self.meta.rule_id,
                        slug=self.meta.slug,
                        severity=self.meta.default_severity,
                        category=self.meta.category,
                        file_path=doc.file_path,
                        line=step.uses_line or step.line,
                        message=(
                            f"Job `{job.job_id}` uses `actions/checkout` without "
                            "`persist-credentials: false`, but no step appears to "
                            "push or release, so the persisted token is unused."
                        ),
                        suggestion=(
                            "Add `persist-credentials: false` under the checkout "
                            "step's `with:` block so the workflow token is not "
                            "left in the local git config for later steps."
                        ),
                        estimated_minutes_saved=self.meta.estimated_minutes_saved,
                    )
                )
        return findings
