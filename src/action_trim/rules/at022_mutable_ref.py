"""AT022: Flag mutable branch references in third-party GitHub Actions."""
from __future__ import annotations

from typing import List
from action_trim.models import Category, Finding, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule


class MutableActionRefRule(Rule):
    meta = RuleMeta(
        rule_id="AT022", slug="unpinned-mutable-action-ref",
        title="Third-party action uses a mutable branch",
        description="Pin third-party action references to a reviewed commit SHA.",
        category=Category.SECURITY, default_severity=Severity.WARNING,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for job in doc.jobs:
            # Include reusable workflows, whose refs are subject to the same risk.
            refs = [(step.uses, step.uses_line or step.line) for step in job.steps]
            if job.uses:
                refs.append((job.uses, job.first_property_line or job.line))
            for uses, line in refs:
                if not uses or uses.startswith(("./", "docker://")):
                    continue
                name, sep, ref = uses.rpartition("@")
                if not sep or ref not in {"main", "master"} or "/" not in name:
                    continue
                owner = name.split("/", 1)[0].lower()
                if owner in {"actions", "github"}:
                    continue
                findings.append(Finding(
                    rule_id=self.meta.rule_id, slug=self.meta.slug,
                    severity=self.meta.default_severity, category=self.meta.category,
                    file_path=doc.file_path, line=line,
                    message=f"Third-party action `{uses}` uses a mutable branch.",
                    suggestion="Pin to a reviewed full commit SHA; update deliberately.",
                ))
        return findings
