"""AT023: Detect JVM build jobs without dependency caching."""
from __future__ import annotations

import shlex
from action_trim.models import Category, Finding, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule


def _build_command(script: str) -> bool:
    for line in script.splitlines():
        try:
            lexer = shlex.shlex(line, posix=True, punctuation_chars=";&|")
            lexer.whitespace_split = True
            tokens = list(lexer)
        except ValueError:
            continue
        command = []
        for token in tokens + [";"]:
            if token and all(ch in ";&|" for ch in token):
                if command and command[0] in {"./gradlew", "gradle", "mvn", "./mvnw"}:
                    if len(command) > 1 and not any(arg in ("-v", "--version", "-h", "--help") for arg in command[1:]):
                        return True
                command = []
            else:
                command.append(token)
    return False


class JvmMissingCacheRule(Rule):
    meta = RuleMeta(
        rule_id="AT023", slug="jvm-missing-build-cache",
        title="JVM build job missing dependency cache",
        description="Cache Gradle and Maven dependencies in JVM build jobs.",
        category=Category.SPEED, default_severity=Severity.WARNING,
    )

    def check(self, doc: WorkflowDoc) -> list[Finding]:
        findings: list[Finding] = []
        for job in doc.jobs:
            if any((s.uses or "").lower().startswith(("gradle/actions/setup-gradle@", "actions/cache@", "actions/cache/restore@"))
                   or ((s.uses or "").lower().startswith("actions/setup-java@") and "cache" in s.with_params)
                   for s in job.steps):
                continue
            step = next((s for s in job.steps if s.run and _build_command(s.run)), None)
            if step:
                findings.append(Finding(
                    rule_id=self.meta.rule_id, slug=self.meta.slug,
                    severity=self.meta.default_severity, category=self.meta.category,
                    file_path=doc.file_path, line=step.run_line or step.line,
                    message=f"Job `{job.job_id}` runs a JVM build without a dependency cache.",
                    suggestion="Configure setup-java caching, setup-gradle or an appropriate manual cache.",
                ))
        return findings
