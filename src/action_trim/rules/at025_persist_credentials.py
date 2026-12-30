"""AT025: Recommend non-persistent checkout credentials in read-only jobs."""
from __future__ import annotations

import re
from dataclasses import replace
from action_trim.rules.at006_permissions import _detect_write_intent
from action_trim.models import Category, Finding, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule

# A conservative guard: release/push tooling may need the checkout token.
_WRITE_COMMAND = re.compile(r"\b(?:git\s+(?:[^\n;|&]*\s)?push|gh\s+release|(?:npm|pnpm|yarn)\s+publish|twine\s+upload)\b", re.I)


class CheckoutPersistCredentialsRule(Rule):
    meta = RuleMeta(
        rule_id="AT025", slug="checkout-persist-credentials",
        title="Checkout persists credentials in a read-only job",
        description="Avoid leaving checkout credentials available to later read-only steps.",
        category=Category.SECURITY, default_severity=Severity.WARNING,
    )

    def check(self, doc: WorkflowDoc) -> list[Finding]:
        findings: list[Finding] = []
        for job in doc.jobs:
            if _detect_write_intent(replace(doc, jobs=[job])):
                continue
            if any(_WRITE_COMMAND.search(s.run or "") or re.search(r"(?:release|push|publish|deploy)", (s.uses or "").split("@", 1)[0], re.I)
                   for s in job.steps):
                continue
            if re.search(r"(?:release|publish|deploy)", job.job_id, re.I):
                continue
            for step in job.steps:
                if not (step.uses or "").lower().startswith("actions/checkout@"):
                    continue
                if step.with_params.get("persist-credentials", "").lower() == "false":
                    continue
                # Expressions may evaluate to false; only flag a known omission/true.
                if "persist-credentials" in step.with_params and step.with_params["persist-credentials"].lower() != "true":
                    continue
                findings.append(Finding(
                    rule_id=self.meta.rule_id, slug=self.meta.slug,
                    severity=self.meta.default_severity, category=self.meta.category,
                    file_path=doc.file_path, line=step.uses_line or step.line,
                    message=f"Checkout in job `{job.job_id}` persists credentials.",
                    suggestion="Set persist-credentials: false if subsequent steps do not push or publish.",
                ))
        return findings
