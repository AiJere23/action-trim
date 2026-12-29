"""AT007: Detect `actions/checkout` using `fetch-depth: 0` when git history is unused."""

from __future__ import annotations

from typing import List, Optional, Tuple

from action_trim.models import Category, Finding, FixPatch, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule

_HISTORY_HINTS = (
    "git log",
    "git diff",
    "git describe",
    "git rev-list",
    "git merge-base",
    "git blame",
    "git tag",
    "semantic-release",
    "changesets",
    "goreleaser",
    "git-cliff",
    "sonar",
    "codecov",
    "nx affected",
    "turbo",
)


def _split_inline_comment(line: str) -> Tuple[str, str]:
    """Split `line` into `(code_part, comment_part)` outside quotes."""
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


class UnnecessaryFullHistoryRule(Rule):
    meta = RuleMeta(
        rule_id="AT007",
        slug="unnecessary-full-history",
        title="Full git history checkout without history usage",
        description=(
            "`actions/checkout` with `fetch-depth: 0` clones the entire repository git history "
            "on every run, slowing down CI and consuming bandwidth unnecessarily when only HEAD is needed."
        ),
        category=Category.SPEED,
        default_severity=Severity.INFO,
        fixable=True,
        estimated_minutes_saved=15,
    )

    def _build_fix(self, doc: WorkflowDoc, step_with_line: Optional[int], step_line: int, with_params: dict[str, str], fd_line: Optional[int]) -> Optional[FixPatch]:
        if fd_line is None or not (1 <= fd_line <= len(doc.lines)):
            return None

        fd_raw = doc.lines[fd_line - 1]
        fd_code, fd_comment = _split_inline_comment(fd_raw)
        fd_indent = " " * (len(fd_raw) - len(fd_raw.lstrip(" ")))

        # Check if `with:` has ONLY `fetch-depth` and can be cleanly removed too.
        can_remove_with = (
            len(with_params) == 1
            and step_with_line is not None
            and step_with_line != step_line
            and 1 <= step_with_line < fd_line
        )
        if can_remove_with:
            assert step_with_line is not None
            with_raw = doc.lines[step_with_line - 1]
            with_code, with_comment = _split_inline_comment(with_raw)
            if with_code.strip() != "with:":
                can_remove_with = False
            else:
                preserved: List[str] = []
                with_indent = " " * (len(with_raw) - len(with_raw.lstrip(" ")))
                if with_comment:
                    preserved.append(f"{with_indent}{with_comment}")
                # Preserve any comment lines located between `with:` and `fetch-depth: 0`
                for ln in range(step_with_line + 1, fd_line):
                    mid_line = doc.lines[ln - 1]
                    if mid_line.lstrip().startswith("#"):
                        preserved.append(mid_line)
                if fd_comment:
                    preserved.append(f"{fd_indent}{fd_comment}")
                return FixPatch(
                    file_path=doc.file_path,
                    start_line=step_with_line,
                    end_line=fd_line,
                    new_lines=preserved,
                    description="Remove `fetch-depth: 0` (and empty `with:`) on `actions/checkout`",
                )

        # Keep `with:` and remove only the `fetch-depth: 0` line (preserving any inline comment).
        if not fd_code.lstrip().startswith("fetch-depth"):
            return None
        replacement = [f"{fd_indent}{fd_comment}"] if fd_comment else []
        return FixPatch(
            file_path=doc.file_path,
            start_line=fd_line,
            end_line=fd_line,
            new_lines=replacement,
            description="Remove `fetch-depth: 0` on `actions/checkout`",
        )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for job in doc.jobs:
            job_text = " ".join(
                f"{s.uses or ''} {s.run or ''} {s.name or ''}" for s in job.steps
            ).lower()
            if any(hint in job_text for hint in _HISTORY_HINTS):
                continue

            for step in job.steps:
                if not step.uses or not step.uses.startswith("actions/checkout@"):
                    continue
                if step.with_params.get("fetch-depth") == "0":
                    fd_line = step.with_param_lines.get("fetch-depth")
                    fix = self._build_fix(
                        doc,
                        step.with_line,
                        step.line,
                        step.with_params,
                        fd_line,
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
                                f"Job `{job.job_id}` uses `fetch-depth: 0` on `actions/checkout`, "
                                "but no step appears to inspect git history."
                            ),
                            suggestion=(
                                "Remove `fetch-depth: 0` (defaults to shallow `fetch-depth: 1`) "
                                "unless a downstream tool genuinely requires full git history, "
                                "or run `action-trim --fix`."
                            ),
                            estimated_minutes_saved=self.meta.estimated_minutes_saved,
                            fix=fix,
                        )
                    )
        return findings
