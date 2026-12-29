"""AT011: Detect outdated/EOL major versions of official GitHub Actions."""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from action_trim.models import Category, Finding, FixPatch, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule

# action -> (min_recommended_major, recommended_ref)
_MIN_MAJOR: Dict[str, Tuple[int, str]] = {
    "actions/checkout": (4, "v4"),
    "actions/setup-node": (4, "v4"),
    "actions/setup-python": (5, "v5"),
    "actions/setup-go": (5, "v5"),
    "actions/cache": (4, "v4"),
    "actions/upload-artifact": (4, "v4"),
    "actions/download-artifact": (4, "v4"),
}

_VERSION_RE = re.compile(r"^v(\d+)(?:\.\d+)*$")


def _split_inline_comment(line: str) -> Tuple[str, str]:
    """Split `line` into `(code_part, comment_part)` outside quotes, preserving whitespace."""
    in_single = False
    in_double = False
    for idx, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx], line[idx:]
    return line, ""


class OutdatedActionMajorRule(Rule):
    meta = RuleMeta(
        rule_id="AT011",
        slug="outdated-action-major",
        title="Outdated official GitHub Action major version",
        description=(
            "Older major versions of official `actions/*` run on deprecated Node runtimes "
            "or legacy artifact APIs, adding deprecation warnings and slower execution."
        ),
        category=Category.RELIABILITY,
        default_severity=Severity.WARNING,
        fixable=True,
        estimated_minutes_saved=15,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for job in doc.jobs:
            for step in job.steps:
                if not step.uses or "@" not in step.uses:
                    continue
                action_name, ref = step.uses.split("@", 1)
                action_name = action_name.strip()
                ref = ref.strip()
                if action_name not in _MIN_MAJOR:
                    continue

                m = _VERSION_RE.match(ref)
                if not m:
                    # SHA-pinned or custom branch ref — skip
                    continue

                major = int(m.group(1))
                min_major, rec_ref = _MIN_MAJOR[action_name]
                if major < min_major:
                    fix: Optional[FixPatch] = None
                    uses_line = step.uses_line
                    if uses_line is not None and 1 <= uses_line <= len(doc.lines):
                        raw_line = doc.lines[uses_line - 1]
                        code_part, comment_part = _split_inline_comment(raw_line)
                        old_spec = f"{action_name}@{ref}"
                        new_spec = f"{action_name}@{rec_ref}"
                        if old_spec in code_part:
                            updated_line = code_part.replace(old_spec, new_spec, 1) + comment_part
                            fix = FixPatch(
                                file_path=doc.file_path,
                                start_line=uses_line,
                                end_line=uses_line,
                                new_lines=[updated_line],
                                description=f"Upgrade `{old_spec}` to `{new_spec}`",
                            )

                    findings.append(
                        Finding(
                            rule_id=self.meta.rule_id,
                            slug=self.meta.slug,
                            severity=self.meta.default_severity,
                            category=self.meta.category,
                            file_path=doc.file_path,
                            line=step.uses_line or step.line,
                            message=(
                                f"`{action_name}@{ref}` in job `{job.job_id}` is outdated "
                                f"(recommended: `@{rec_ref}` or newer)."
                            ),
                            suggestion=(
                                f"Upgrade to `{action_name}@{rec_ref}` (or pin to its commit SHA), "
                                "or run `action-trim --fix`."
                            ),
                            estimated_minutes_saved=self.meta.estimated_minutes_saved,
                            fix=fix,
                        )
                    )
        return findings
