"""AT017: Detect Rust build jobs missing dependency caching."""

from __future__ import annotations

import shlex
from typing import List

from action_trim.models import Category, Finding, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule

_CACHE_ACTIONS = ("swatinem/rust-cache@", "actions/cache@", "actions/cache/restore@")
_CARGO_COMMANDS = {"build", "test", "clippy"}


def _runs_cargo(script: str) -> bool:
    """Recognize direct Cargo commands without matching quoted examples or comments."""
    for line in script.splitlines():
        try:
            lexer = shlex.shlex(line, posix=True, punctuation_chars=";&|")
            lexer.whitespace_split = True
            tokens = list(lexer)
        except ValueError:
            continue
        command: List[str] = []
        for token in tokens + [";"]:
            if token and all(ch in ";&|" for ch in token):
                if command and command[0] == "cargo":
                    args = command[1:]
                    if args and args[0].startswith("+"):
                        args = args[1:]
                    if args and args[0] in _CARGO_COMMANDS:
                        return True
                command = []
            else:
                command.append(token)
    return False


class RustMissingCacheRule(Rule):
    meta = RuleMeta(
        rule_id="AT017",
        slug="rust-missing-cache",
        title="Rust build job missing dependency cache",
        description="Cargo build, test and clippy jobs can avoid repeated dependency downloads and compilation with caching.",
        category=Category.SPEED,
        default_severity=Severity.WARNING,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for job in doc.jobs:
            if any(step.uses and step.uses.lower().startswith(_CACHE_ACTIONS) for step in job.steps):
                continue
            step = next((step for step in job.steps if step.run and _runs_cargo(step.run)), None)
            if step is None:
                continue
            findings.append(Finding(
                rule_id=self.meta.rule_id,
                slug=self.meta.slug,
                severity=self.meta.default_severity,
                category=self.meta.category,
                file_path=doc.file_path,
                line=step.run_line or step.line,
                message=f"Rust job `{job.job_id}` runs Cargo without a dependency cache.",
                suggestion="Consider adding Swatinem/rust-cache or configuring actions/cache for Cargo dependencies.",
            ))
        return findings
