"""AT021: Detect Bun and pnpm setup without evidence of dependency caching."""
from __future__ import annotations

from action_trim.models import Category, Finding, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule


class ModernJsMissingCacheRule(Rule):
    meta = RuleMeta(
        rule_id="AT021", slug="js-modern-setup-missing-cache",
        title="Bun or pnpm job missing dependency cache",
        description="Cache package downloads for Bun and pnpm jobs.",
        category=Category.SPEED, default_severity=Severity.WARNING,
    )

    def check(self, doc: WorkflowDoc) -> list[Finding]:
        findings: list[Finding] = []
        for job in doc.jobs:
            if any((s.uses or "").lower().startswith(("actions/cache@", "actions/cache/restore@")) for s in job.steps):
                continue
            for step in job.steps:
                action = (step.uses or "").lower()
                if not action.startswith(("oven-sh/setup-bun@", "pnpm/action-setup@")):
                    continue
                # Honor explicit cache settings (including deliberate opt-outs).
                if "cache" in step.with_params or "enable-cache" in step.with_params:
                    continue
                if action.startswith("pnpm/action-setup@") and any(
                    (s.uses or "").lower().startswith("actions/setup-node@")
                    and s.with_params.get("cache", "").lower() == "pnpm"
                    for s in job.steps
                ):
                    continue
                findings.append(Finding(
                    rule_id=self.meta.rule_id, slug=self.meta.slug,
                    severity=self.meta.default_severity, category=self.meta.category,
                    file_path=doc.file_path, line=step.uses_line or step.line,
                    message=f"Job `{job.job_id}` sets up Bun or pnpm without an explicit dependency cache.",
                    suggestion="Use a package-manager-appropriate dependency cache or specify an intentional opt-out.",
                ))
        return findings
