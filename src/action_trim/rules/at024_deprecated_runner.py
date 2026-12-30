"""AT024: Report retired GitHub-hosted runner labels."""
from __future__ import annotations

from action_trim.models import Category, Finding, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule

REPLACEMENTS = {
    "ubuntu-20.04": "ubuntu-latest",
    "macos-12": "macos-15",
    "macos-13": "macos-15",
    "windows-2019": "windows-latest",
}


class DeprecatedRunnerRule(Rule):
    meta = RuleMeta(
        rule_id="AT024", slug="deprecated-runner-image",
        title="Deprecated GitHub-hosted runner image",
        description="Migrate retired GitHub-hosted runner labels to supported images.",
        category=Category.RELIABILITY, default_severity=Severity.WARNING,
    )

    def check(self, doc: WorkflowDoc) -> list[Finding]:
        findings: list[Finding] = []
        for job in doc.jobs:
            # Only direct hosted labels are certain: self-hosted arrays,
            # custom runner groups and unresolved expressions may reuse names.
            replacement = REPLACEMENTS.get(job.runs_on or "")
            if replacement:
                findings.append(Finding(
                    rule_id=self.meta.rule_id, slug=self.meta.slug,
                    severity=self.meta.default_severity, category=self.meta.category,
                    file_path=doc.file_path, line=job.runs_on_line or job.line,
                    message=f"Job `{job.job_id}` uses deprecated runner `{job.runs_on}`.",
                    suggestion=f"Migrate to {replacement} after checking tool compatibility.",
                ))
        return findings
