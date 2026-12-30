"""AT018: Detect actions/cache v4 steps without restore-key fallbacks."""

from __future__ import annotations

import re
from typing import List

from action_trim.models import Category, Finding, RuleMeta, Severity, WorkflowDoc
from action_trim.parser import _split_top_level_flow_pairs, _strip_inline_comment
from action_trim.rules.base import Rule


_CACHE_V4 = re.compile(r"actions/cache@v4(?:\.[0-9]+){0,2}$", re.IGNORECASE)


class CacheMissingRestoreKeysRule(Rule):
    meta = RuleMeta(
        rule_id="AT018",
        slug="cache-missing-restore-keys",
        title="Cache action has no restore-key fallback",
        description="A cache with a changing key and no restore-keys fallback may miss after each lockfile update.",
        category=Category.SPEED,
        default_severity=Severity.WARNING,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for job in doc.jobs:
            for step in job.steps:
                if not step.uses or not _CACHE_V4.fullmatch(step.uses):
                    continue
                # A YAML flow-form with mapping is not represented by with_params.
                params = dict(step.with_params)
                if step.with_line is not None:
                    raw = _strip_inline_comment(doc.lines[step.with_line - 1])
                    value = raw.split(":", 1)[1].strip()
                    if value.startswith("{") and value.endswith("}"):
                        params.update(_split_top_level_flow_pairs(value))
                    elif value:
                        # Alias or unsupported mapping: do not infer a missing key.
                        continue
                if "restore-keys" in params or params.get("lookup-only", "").strip("'\"").lower() == "true":
                    continue
                findings.append(Finding(
                    rule_id=self.meta.rule_id,
                    slug=self.meta.slug,
                    severity=self.meta.default_severity,
                    category=self.meta.category,
                    file_path=doc.file_path,
                    line=step.uses_line or step.line,
                    message=f"Cache step in job `{job.job_id}` does not set restore-keys.",
                    suggestion="If partial cache reuse is safe, add a restore-keys prefix for compatible cached dependencies.",
                ))
        return findings
