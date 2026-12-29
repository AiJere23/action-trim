"""AT009: Detect `npm install` in CI steps instead of faster, deterministic `npm ci`."""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from action_trim.models import Category, Finding, FixPatch, RuleMeta, Severity, StepNode, WorkflowDoc
from action_trim.rules.base import Rule

_NPM_INSTALL_RE = re.compile(
    r"(?:^|[;&|\n]\s*)npm\s+(?:install|i)(?=\s|$)(?![^\n]*(?:-g|--global|--no-save))"
)
_INLINE_RUN_PREFIX_RE = re.compile(r"^(\s*(?:-\s*)?run\s*:\s*)(.*)$")
_SUBCMD_SPLIT_RE = re.compile(r"(&&|\|\||[;&|])")
_NPM_CMD_RE = re.compile(r"^(\s*)(npm\s+)(install|i)((?:\s+.*)?)$")

_SKIP_FLAGS = {"-g", "--global", "--no-save"}
_UNSAFE_FOR_CI_FLAGS = {
    "-D",
    "--save-dev",
    "-S",
    "--save",
    "-E",
    "--save-exact",
    "-O",
    "--save-optional",
    "-B",
    "--save-bundle",
    "-P",
    "--save-prod",
}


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


def _rewrite_shell_line(code: str) -> Tuple[str, bool, bool]:
    """Rewrite `npm install` / `npm i` to `npm ci` across chained shell subcommands.

    Returns `(updated_code, matched_rule, all_matches_safe_to_fix)`.
    """
    parts = _SUBCMD_SPLIT_RE.split(code)
    matched = False
    safe_all = True
    out: List[str] = []

    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            # Shell operator delimiter (`&&`, `||`, `;`, `&`, `|`)
            out.append(part)
            continue

        m = _NPM_CMD_RE.match(part)
        if not m:
            out.append(part)
            continue

        leading_ws, npm_kw, _subcmd, rest = m.groups()
        tokens = rest.strip().split() if rest.strip() else []

        if any(tok in _SKIP_FLAGS for tok in tokens):
            out.append(part)
            continue

        matched = True
        # Only safe to rewrite to `npm ci` when no positional package names or
        # lockfile-mutating flags are supplied.
        is_safe = all(
            tok.startswith("-") and tok not in _UNSAFE_FOR_CI_FLAGS for tok in tokens
        )
        if is_safe:
            out.append(f"{leading_ws}{npm_kw}ci{rest}")
        else:
            safe_all = False
            out.append(part)

    return "".join(out), matched, safe_all


def _build_run_fix(doc: WorkflowDoc, step: StepNode) -> Tuple[Optional[int], Optional[FixPatch]]:
    """Locate the exact `npm install` line(s) and build a comment-preserving FixPatch."""
    if step.run_line is None or step.run_end_line is None:
        return None, None
    if not (1 <= step.run_line <= len(doc.lines)):
        return None, None

    # Single-line `run: npm install` (or `- run: "npm install"`)
    if step.run_line == step.run_end_line:
        raw_line = doc.lines[step.run_line - 1]
        m = _INLINE_RUN_PREFIX_RE.match(raw_line)
        if not m:
            return step.run_line, None
        prefix, rest = m.group(1), m.group(2)
        val_part, comment_part = _split_inline_comment(rest)
        trailing_ws = val_part[len(val_part.rstrip()) :]
        stripped_val = val_part.rstrip()

        if (
            len(stripped_val) >= 2
            and stripped_val[0] == stripped_val[-1]
            and stripped_val[0] in ("'", '"')
        ):
            quote = stripped_val[0]
            inner = stripped_val[1:-1]
            new_inner, matched, safe = _rewrite_shell_line(inner)
            if not matched or not safe or new_inner == inner:
                return step.run_line, None
            new_line = f"{prefix}{quote}{new_inner}{quote}{trailing_ws}{comment_part}"
        else:
            new_val, matched, safe = _rewrite_shell_line(stripped_val)
            if not matched or not safe or new_val == stripped_val:
                return step.run_line, None
            new_line = f"{prefix}{new_val}{trailing_ws}{comment_part}"

        return (
            step.run_line,
            FixPatch(
                file_path=doc.file_path,
                start_line=step.run_line,
                end_line=step.run_line,
                new_lines=[new_line],
                description="Replace `npm install` with `npm ci`",
            ),
        )

    # Multi-line block scalar `run: |`
    end_ln = min(step.run_end_line, len(doc.lines))
    changed_map: Dict[int, str] = {}
    first_matched_line: Optional[int] = None
    all_safe = True

    for ln in range(step.run_line + 1, end_ln + 1):
        raw_line = doc.lines[ln - 1]
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        code_part, comment_part = _split_inline_comment(raw_line)
        new_code, matched, safe = _rewrite_shell_line(code_part)
        if matched:
            if first_matched_line is None:
                first_matched_line = ln
            if safe and new_code != code_part:
                changed_map[ln] = f"{new_code}{comment_part}"
            elif not safe:
                all_safe = False

    if not changed_map or not all_safe:
        return first_matched_line, None

    start_ln = min(changed_map)
    stop_ln = max(changed_map)
    new_lines = [
        changed_map.get(ln, doc.lines[ln - 1]) for ln in range(start_ln, stop_ln + 1)
    ]
    return (
        first_matched_line,
        FixPatch(
            file_path=doc.file_path,
            start_line=start_ln,
            end_line=stop_ln,
            new_lines=new_lines,
            description="Replace `npm install` with `npm ci`",
        ),
    )


class NpmInstallInCiRule(Rule):
    meta = RuleMeta(
        rule_id="AT009",
        slug="npm-install-in-ci",
        title="Using `npm install` instead of `npm ci`",
        description=(
            "`npm install` resolves dependencies dynamically and may mutate lockfiles in CI. "
            "`npm ci` is faster, stricter, and designed for reproducible CI environments."
        ),
        category=Category.SPEED,
        default_severity=Severity.WARNING,
        fixable=True,
        estimated_minutes_saved=25,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        # Skip if repo_root is known and has no package-lock.json (e.g. yarn/pnpm repo)
        if doc.repo_root is not None:
            has_npm_lock = (doc.repo_root / "package-lock.json").exists()
            has_other_lock = (
                (doc.repo_root / "pnpm-lock.yaml").exists()
                or (doc.repo_root / "yarn.lock").exists()
            )
            if has_other_lock and not has_npm_lock:
                return []

        findings: List[Finding] = []
        for job in doc.jobs:
            for step in job.steps:
                if not step.run:
                    continue
                if _NPM_INSTALL_RE.search(step.run):
                    matched_line, fix = _build_run_fix(doc, step)
                    findings.append(
                        Finding(
                            rule_id=self.meta.rule_id,
                            slug=self.meta.slug,
                            severity=self.meta.default_severity,
                            category=self.meta.category,
                            file_path=doc.file_path,
                            line=matched_line or step.run_line or step.line,
                            message=(
                                f"Step in job `{job.job_id}` runs `npm install` instead of `npm ci`."
                            ),
                            suggestion=(
                                "Replace `npm install` with `npm ci` for faster, deterministic installs "
                                "in CI pipelines, or run `action-trim --fix`."
                            ),
                            estimated_minutes_saved=self.meta.estimated_minutes_saved,
                            fix=fix,
                        )
                    )
        return findings
