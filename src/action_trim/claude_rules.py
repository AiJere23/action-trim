"""Claude Code & Claude GitHub Actions efficiency rules (AT013–AT016).

Designed with zero third-party dependencies (Python 3.9+ stdlib only) to protect
both GitHub Actions runner minutes and Anthropic API / Claude subscription quota.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from action_trim.models import Category, Finding, FixPatch, RuleMeta, Severity, StepNode, WorkflowDoc
from action_trim.rules.base import Rule

# Verified Anthropic Claude canonical dateless API model IDs (December 2026).
CLAUDE_MODEL_OPUS = "claude-opus-5-6"
CLAUDE_MODEL_SONNET = "claude-sonnet-5-6"
CLAUDE_MODEL_HAIKU = "claude-haiku-5-5"
CLAUDE_MODEL_FABLE = "claude-fable-5-2"

VERIFIED_CURRENT_CLAUDE_MODELS = frozenset(
    {
        CLAUDE_MODEL_OPUS,
        CLAUDE_MODEL_SONNET,
        CLAUDE_MODEL_HAIKU,
        CLAUDE_MODEL_FABLE,
    }
)

# Actions that invoke Claude or AI coding/review agents in GitHub Actions.
_CLAUDE_ACTIONS = (
    "anthropics/claude-code-action",
    "anthropics/claude-code-base-action",
)
_AI_REVIEW_ACTION_PREFIXES = (
    "anthropics/claude-code-action",
    "anthropics/claude-code-base-action",
    "coderabbitai/",
    "qodo-ai/",
    "sourcery-ai/",
    "openai/codex-action",
    "google-github-actions/run-gemini-cli",
)

# Legacy/deprecated Claude model patterns -> recommended verified current tier.
_DEPRECATED_MODEL_PATTERNS: Tuple[Tuple[re.Pattern[str], str, str], ...] = (
    # Legacy Opus -> Claude Opus 5.6 (flagship architecture & security audits)
    (
        re.compile(
            r"\b(?P<model>"
            r"claude-3-opus(?:-[A-Za-z0-9._-]+)?|"
            r"claude-4-opus(?:-[A-Za-z0-9._-]+)?|"
            r"claude-opus-4(?:-[0-9]+)?(?:-\d{8})?|"
            r"claude-opus-5-[0-5](?:-\d{8})?"
            r")\b"
        ),
        CLAUDE_MODEL_OPUS,
        "flagship deep architecture/security reviews ($4/$20 per 1M, 1M context)",
    ),
    # Legacy Sonnet -> Claude Sonnet 5.6 (balanced everyday PR reviews & CI)
    (
        re.compile(
            r"\b(?P<model>"
            r"claude-3-7-sonnet(?:-[A-Za-z0-9._-]+)?|"
            r"claude-3-5-sonnet(?:-[A-Za-z0-9._-]+)?|"
            r"claude-3-sonnet(?:-[A-Za-z0-9._-]+)?|"
            r"claude-4-sonnet(?:-[A-Za-z0-9._-]+)?|"
            r"claude-sonnet-4(?:-[0-9]+)?(?:-\d{8})?|"
            r"claude-sonnet-5-[0-5](?:-\d{8})?"
            r")\b"
        ),
        CLAUDE_MODEL_SONNET,
        "routine PR reviews & CI workflows ($2/$10 per 1M, 1M context)",
    ),
    # Legacy Haiku / Instant -> Claude Haiku 5.5 (ultra-fast triage & labeling)
    (
        re.compile(
            r"\b(?P<model>"
            r"claude-3-5-haiku(?:-[A-Za-z0-9._-]+)?|"
            r"claude-3-haiku(?:-[A-Za-z0-9._-]+)?|"
            r"claude-haiku-4(?:-[0-9]+)?(?:-\d{8})?|"
            r"claude-instant-1(?:\.\d+)?"
            r")\b"
        ),
        CLAUDE_MODEL_HAIKU,
        "high-volume triage & log filtering ($0.10/$0.50 per 1M, 1M context)",
    ),
    # Legacy Claude 2.x -> Claude Sonnet 5.6
    (
        re.compile(r"\b(?P<model>claude-2(?:\.[01])?)\b"),
        CLAUDE_MODEL_SONNET,
        "routine PR reviews & CI workflows ($2/$10 per 1M, 1M context)",
    ),
)

_MAX_TURNS_FLAG_RE = re.compile(r"(?:^|\s)--max-turns(?:=|\s+)\S+")
_KEY_VAL_RE = re.compile(
    r'^(?P<indent> *)(?P<key>"[^"]+"|\'[^\']+\'|[A-Za-z0-9_.-]+)\s*:(?P<rest>.*)$'
)
_BLOCK_SCALAR_RE = re.compile(r"^[|>][+-]?\d*$")
_MODEL_CONTEXT_KEYS = frozenset(
    {
        "model",
        "fallback_model",
        "claude_args",
        "anthropic_model",
        "claude_model",
        "claude_code_model",
    }
)


def _split_inline_comment(line: str) -> Tuple[str, str]:
    """Split `line` into `(code_part, comment_part)` outside quotes, preserving spacing."""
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


def _indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _action_name_and_ref(uses: Optional[str]) -> Tuple[str, str]:
    if not uses:
        return "", ""
    if "@" in uses:
        name, ref = uses.split("@", 1)
        return name.strip(), ref.strip()
    return uses.strip(), ""


def is_claude_code_action(uses: Optional[str]) -> bool:
    """Return True if a step `uses:` references `anthropics/claude-code-action`."""
    name, _ = _action_name_and_ref(uses)
    return name in _CLAUDE_ACTIONS


def is_claude_or_ai_action(uses: Optional[str]) -> bool:
    """Return True if a step `uses:` references Claude Code or another AI review action."""
    name, _ = _action_name_and_ref(uses)
    if not name:
        return False
    return any(name == p or name.startswith(p) for p in _AI_REVIEW_ACTION_PREFIXES)


def workflow_has_claude_action(doc: WorkflowDoc) -> bool:
    """Return True if any step in `doc` invokes Claude Code or a recognized AI review action."""
    for job in doc.jobs:
        for step in job.steps:
            if is_claude_or_ai_action(step.uses):
                return True
    return False


def _uses_v1_claude_args(step: StepNode) -> bool:
    """Return True when step uses `@v1+` style `claude_args` rather than legacy `@beta` inputs."""
    if "claude_args" in step.with_params:
        return True
    legacy_keys = {"model", "direct_prompt", "override_prompt", "allowed_tools", "mode"}
    if any(k in step.with_params for k in legacy_keys):
        return False
    _, ref = _action_name_and_ref(step.uses)
    return bool(re.match(r"^v[1-9]\d*(?:\.\d+)*$", ref))


def _with_param_indent(doc: WorkflowDoc, step: StepNode) -> int:
    if step.with_param_lines:
        first_line = next(iter(step.with_param_lines.values()))
        if 1 <= first_line <= len(doc.lines):
            return _indent_of(doc.lines[first_line - 1])
    return step.indent + 4


def _find_block_scalar_end(lines: List[str], header_line_1based: int) -> Tuple[int, int]:
    """Return `(last_nonempty_line_1based, block_indent)` for a YAML block scalar."""
    header_idx = header_line_1based - 1
    parent_indent = _indent_of(lines[header_idx])
    idx = header_idx + 1
    last_line = header_line_1based
    block_indent = parent_indent + 2
    seen_first = False
    while idx < len(lines):
        line = lines[idx]
        if not line.strip():
            idx += 1
            continue
        cur_indent = _indent_of(line)
        if cur_indent <= parent_indent:
            break
        if not seen_first:
            block_indent = cur_indent
            seen_first = True
        last_line = idx + 1
        idx += 1
    return last_line, block_indent


class ClaudeMissingMaxTurnsRule(Rule):
    """AT013: Detect `anthropics/claude-code-action` steps missing `max_turns` / `--max-turns`."""

    meta = RuleMeta(
        rule_id="AT013",
        slug="claude-action-missing-max-turns",
        title="Claude action missing max_turns cap",
        description=(
            "`anthropics/claude-code-action` without `--max-turns` (in `claude_args` on `@v1`) "
            "or `max_turns` (on `@beta`) can loop indefinitely on flaky tests, burning Claude API "
            "and subscription quota."
        ),
        category=Category.COST,
        default_severity=Severity.WARNING,
        fixable=True,
        estimated_minutes_saved=50,
    )

    def _build_fix(self, doc: WorkflowDoc, step: StepNode) -> FixPatch:
        if "claude_args" in step.with_params and "claude_args" in step.with_param_lines:
            args_line_no = step.with_param_lines["claude_args"]
            raw_line = doc.lines[args_line_no - 1]
            code_part, comment_part = _split_inline_comment(raw_line)
            m = _KEY_VAL_RE.match(code_part)
            val_raw = m.group("rest").strip() if m else ""

            if _BLOCK_SCALAR_RE.match(val_raw):
                last_line, block_indent = _find_block_scalar_end(doc.lines, args_line_no)
                return FixPatch(
                    file_path=doc.file_path,
                    start_line=last_line + 1,
                    end_line=last_line,
                    new_lines=[f"{' ' * block_indent}--max-turns 10"],
                    description="Add `--max-turns 10` to `claude_args`",
                )

            # Inline `claude_args: "..."` or unquoted value
            code_trimmed = code_part.rstrip()
            trailing_ws = code_part[len(code_trimmed) :]
            if len(val_raw) >= 2 and val_raw[0] == val_raw[-1] and val_raw[0] in ("'", '"'):
                quote = val_raw[0]
                inner = val_raw[1:-1].rstrip()
                updated_val = (
                    f"{quote}{inner} --max-turns 10{quote}" if inner else f"{quote}--max-turns 10{quote}"
                )
                updated_code = code_trimmed[: code_trimmed.rindex(val_raw)] + updated_val
            elif val_raw:
                updated_code = f"{code_trimmed} --max-turns 10"
            else:
                updated_code = f'{code_trimmed} "--max-turns 10"'

            return FixPatch(
                file_path=doc.file_path,
                start_line=args_line_no,
                end_line=args_line_no,
                new_lines=[updated_code + trailing_ws + comment_part],
                description="Add `--max-turns 10` to `claude_args`",
            )

        use_v1 = _uses_v1_claude_args(step)
        param_line = 'claude_args: "--max-turns 10"' if use_v1 else 'max_turns: "10"'
        desc = (
            'Add `claude_args: "--max-turns 10"` to `claude-code-action`'
            if use_v1
            else 'Add `max_turns: "10"` to `claude-code-action`'
        )

        if step.with_line is not None and step.with_end_line is not None:
            param_indent = " " * _with_param_indent(doc, step)
            return FixPatch(
                file_path=doc.file_path,
                start_line=step.with_end_line + 1,
                end_line=step.with_end_line,
                new_lines=[f"{param_indent}{param_line}"],
                description=desc,
            )

        prop_indent = " " * (step.indent + 2)
        param_indent = " " * (step.indent + 4)
        anchor = step.uses_line or step.line
        return FixPatch(
            file_path=doc.file_path,
            start_line=anchor + 1,
            end_line=anchor,
            new_lines=[
                f"{prop_indent}with:",
                f"{param_indent}{param_line}",
            ],
            description=desc,
        )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for job in doc.jobs:
            for step in job.steps:
                if not is_claude_code_action(step.uses):
                    continue

                has_legacy_max_turns = (
                    "max_turns" in step.with_params or "max-turns" in step.with_params
                )
                claude_args = step.with_params.get("claude_args", "")
                has_v1_max_turns = bool(_MAX_TURNS_FLAG_RE.search(claude_args))
                if has_legacy_max_turns or has_v1_max_turns:
                    continue

                fix = self._build_fix(doc, step)
                extra = (
                    " (and job has no `timeout-minutes`)"
                    if job.timeout_minutes is None
                    else ""
                )
                use_v1 = _uses_v1_claude_args(step)
                suggestion = (
                    'Pass `--max-turns 10` in `claude_args` (e.g. `claude_args: "--max-turns 10"`), '
                    "or run `action-trim --fix`."
                    if use_v1
                    else 'Add `max_turns: "10"` under `with:` (or upgrade to `@v1` with `claude_args: "--max-turns 10"`), '
                    "or run `action-trim --fix`."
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
                            f"`anthropics/claude-code-action` in job `{job.job_id}` has no "
                            f"`max_turns` cap{extra}; runaway loops can drain Claude quota."
                        ),
                        suggestion=suggestion,
                        estimated_minutes_saved=self.meta.estimated_minutes_saved,
                        fix=fix,
                    )
                )
        return findings


class ClaudeMissingConcurrencyRule(Rule):
    """AT014: Detect Claude/AI workflows missing `concurrency.cancel-in-progress: true`."""

    meta = RuleMeta(
        rule_id="AT014",
        slug="claude-action-missing-concurrency",
        title="Claude workflow missing concurrency cancellation",
        description=(
            "Workflows running `claude-code-action` (or AI PR reviewers) without "
            "`concurrency.cancel-in-progress: true` spawn 2–3 overlapping Claude sessions "
            "on rapid commits to the same PR, multiplying API/quota spend."
        ),
        category=Category.COST,
        default_severity=Severity.WARNING,
        fixable=True,
        estimated_minutes_saved=60,
    )

    def _job_has_cancel_in_progress(self, doc: WorkflowDoc, conc_line_1based: int) -> bool:
        idx = conc_line_1based - 1
        parent_indent = _indent_of(doc.lines[idx])
        cur = idx + 1
        while cur < len(doc.lines):
            line = doc.lines[cur]
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                cur += 1
                continue
            if _indent_of(line) <= parent_indent:
                break
            code_part, _ = _split_inline_comment(line)
            m = _KEY_VAL_RE.match(code_part)
            if m and m.group("key").strip("\"'") == "cancel-in-progress":
                return m.group("rest").strip().lower() == "true"
            cur += 1
        return False

    def _fix_existing_concurrency(self, doc: WorkflowDoc) -> FixPatch:
        assert doc.concurrency_line is not None
        conc_idx = doc.concurrency_line - 1
        parent_indent = _indent_of(doc.lines[conc_idx])
        cur = conc_idx + 1
        child_indent = parent_indent + 2
        last_line = doc.concurrency_line

        while cur < len(doc.lines):
            line = doc.lines[cur]
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                cur += 1
                continue
            cur_indent = _indent_of(line)
            if cur_indent <= parent_indent:
                break
            child_indent = cur_indent
            last_line = cur + 1
            code_part, comment_part = _split_inline_comment(line)
            m = _KEY_VAL_RE.match(code_part)
            if m and m.group("key").strip("\"'") == "cancel-in-progress":
                prefix = code_part[: code_part.index(":") + 1]
                trailing_ws = code_part[len(code_part.rstrip()) :]
                return FixPatch(
                    file_path=doc.file_path,
                    start_line=cur + 1,
                    end_line=cur + 1,
                    new_lines=[f"{prefix} true{trailing_ws}{comment_part}"],
                    description="Set `cancel-in-progress: true` in Claude workflow `concurrency:`",
                )
            cur += 1

        return FixPatch(
            file_path=doc.file_path,
            start_line=last_line + 1,
            end_line=last_line,
            new_lines=[f"{' ' * child_indent}cancel-in-progress: true"],
            description="Add `cancel-in-progress: true` to Claude workflow `concurrency:`",
        )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        ai_jobs = [
            job for job in doc.jobs if any(is_claude_or_ai_action(s.uses) for s in job.steps)
        ]
        if not ai_jobs:
            return []

        if doc.concurrency_line is not None and doc.concurrency_cancel_in_progress is True:
            return []

        if all(
            job.concurrency_line is not None
            and self._job_has_cancel_in_progress(doc, job.concurrency_line)
            for job in ai_jobs
        ):
            return []

        if doc.concurrency_line is None:
            insert_after = doc.trigger.end_line if doc.trigger is not None else (doc.name_line or 1)
            fix = FixPatch(
                file_path=doc.file_path,
                start_line=insert_after + 1,
                end_line=insert_after,
                new_lines=[
                    "",
                    "concurrency:",
                    "  group: claude-${{ github.workflow }}-${{ github.event.pull_request.number || github.event.issue.number || github.ref }}",
                    "  cancel-in-progress: true",
                ],
                description="Add PR/issue-scoped `concurrency` block with `cancel-in-progress: true`",
            )
            return [
                Finding(
                    rule_id=self.meta.rule_id,
                    slug=self.meta.slug,
                    severity=self.meta.default_severity,
                    category=self.meta.category,
                    file_path=doc.file_path,
                    line=doc.trigger.line if doc.trigger is not None else (doc.jobs_line or 1),
                    message=(
                        "Claude/AI workflow lacks `concurrency` with `cancel-in-progress: true`; "
                        "rapid pushes will bill overlapping Claude sessions on the same PR."
                    ),
                    suggestion=(
                        "Add top-level `concurrency:` with `cancel-in-progress: true` scoped to the "
                        "PR/issue number, or run `action-trim --fix`."
                    ),
                    estimated_minutes_saved=self.meta.estimated_minutes_saved,
                    fix=fix,
                )
            ]

        fix = self._fix_existing_concurrency(doc)
        return [
            Finding(
                rule_id=self.meta.rule_id,
                slug=self.meta.slug,
                severity=self.meta.default_severity,
                category=self.meta.category,
                file_path=doc.file_path,
                line=doc.concurrency_line,
                message=(
                    "Claude/AI workflow `concurrency` does not enable `cancel-in-progress: true`; "
                    "superseded PR commits queue extra Claude runs instead of cancelling."
                ),
                suggestion=(
                    "Set `cancel-in-progress: true` under `concurrency:`, or run `action-trim --fix`."
                ),
                estimated_minutes_saved=40,
                fix=fix,
            )
        ]


class ClaudeUnscopedTriggerRule(Rule):
    """AT015: Detect Claude workflows firing on unscoped push/pull_request events."""

    meta = RuleMeta(
        rule_id="AT015",
        slug="claude-action-unscoped-trigger",
        title="Claude action triggered on unscoped push/PR events",
        description=(
            "Running `claude-code-action` on `push` or `pull_request` without `paths`/`paths-ignore` "
            "(or comment-only triggers like `issue_comment`) burns Claude quota on README typos "
            "and docs-only commits."
        ),
        category=Category.COST,
        default_severity=Severity.WARNING,
        fixable=False,
        estimated_minutes_saved=40,
    )

    def _event_is_label_only(self, doc: WorkflowDoc, event_line_1based: int) -> bool:
        """Return True if a pull_request event block explicitly restricts `types: [labeled]`."""
        idx = event_line_1based - 1
        if idx < 0 or idx >= len(doc.lines):
            return False
        event_indent = _indent_of(doc.lines[idx])
        cur = idx + 1
        while cur < len(doc.lines):
            line = doc.lines[cur]
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                cur += 1
                continue
            if _indent_of(line) <= event_indent:
                break
            code_part, _ = _split_inline_comment(line)
            m = _KEY_VAL_RE.match(code_part)
            if m and m.group("key").strip("\"'") == "types":
                rest = m.group("rest").strip().strip("[]").strip()
                items = [x.strip().strip("\"'") for x in rest.split(",") if x.strip()]
                if items == ["labeled"]:
                    return True
            cur += 1
        return False

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        if doc.trigger is None or not workflow_has_claude_action(doc):
            return []

        broad_events = [
            ev
            for ev in ("push", "pull_request", "pull_request_target")
            if ev in doc.trigger.events
        ]
        if not broad_events:
            return []

        unscoped: List[str] = []
        for ev in broad_events:
            if ev == "push" and doc.trigger.event_has_tags.get("push", False):
                continue
            if doc.trigger.event_has_paths.get(ev, False) or doc.trigger.event_has_paths_ignore.get(
                ev, False
            ):
                continue
            if ev in ("pull_request", "pull_request_target") and self._event_is_label_only(
                doc, doc.trigger.events[ev]
            ):
                continue
            unscoped.append(ev)

        if not unscoped:
            return []

        ev_list = ", ".join(f"`{ev}`" for ev in unscoped)
        return [
            Finding(
                rule_id=self.meta.rule_id,
                slug=self.meta.slug,
                severity=self.meta.default_severity,
                category=self.meta.category,
                file_path=doc.file_path,
                line=doc.trigger.events[unscoped[0]],
                message=(
                    f"Claude workflow triggers on unscoped {ev_list} without `paths`/`paths-ignore`; "
                    "docs and typo edits will burn Claude quota."
                ),
                suggestion=(
                    "Add `paths-ignore: ['**.md', 'docs/**']` (or switch to on-demand "
                    "`issue_comment` / `pull_request_review_comment` triggers with `@claude`)."
                ),
                estimated_minutes_saved=self.meta.estimated_minutes_saved,
            )
        ]


class ClaudeModelRoutingRule(Rule):
    """AT016: Detect deprecated Claude model strings and recommend verified current model tiers."""

    meta = RuleMeta(
        rule_id="AT016",
        slug="claude-model-routing",
        title="Deprecated Claude model ID in workflow",
        description=(
            "Legacy Claude 3 / 3.5 / 3.7 / 4.x model IDs cost more per token and miss 5.6 adaptive "
            "thinking and 1M context. Route routine CI/PR reviews to `claude-sonnet-5-6`, triage to "
            "`claude-haiku-5-5`, and deep architecture/security reviews to `claude-opus-5-6`."
        ),
        category=Category.COST,
        default_severity=Severity.WARNING,
        fixable=True,
        estimated_minutes_saved=30,
    )

    def _find_deprecated_match(self, text: str) -> Optional[Tuple[str, str, str]]:
        for pattern, target_model, tier_note in _DEPRECATED_MODEL_PATTERNS:
            m = pattern.search(text)
            if m:
                old_model = m.group("model")
                if old_model not in VERIFIED_CURRENT_CLAUDE_MODELS:
                    return old_model, target_model, tier_note
        return None

    def _collect_candidate_lines(self, doc: WorkflowDoc) -> List[int]:
        """Collect 1-based line numbers from step `with:` params and `env:` / `--model` blocks."""
        candidates: List[int] = []
        seen: set[int] = set()

        def _add(line_no: int) -> None:
            if 1 <= line_no <= len(doc.lines) and line_no not in seen:
                seen.add(line_no)
                candidates.append(line_no)

        # 1. Step `with:` model/args parameters (including multi-line `claude_args: |` blocks)
        for job in doc.jobs:
            for step in job.steps:
                for key, line_no in step.with_param_lines.items():
                    if key.lower() not in _MODEL_CONTEXT_KEYS:
                        continue
                    _add(line_no)
                    raw = doc.lines[line_no - 1]
                    code_part, _ = _split_inline_comment(raw)
                    m = _KEY_VAL_RE.match(code_part)
                    if m and _BLOCK_SCALAR_RE.match(m.group("rest").strip()):
                        end_line, _ = _find_block_scalar_end(doc.lines, line_no)
                        for sub_line in range(line_no + 1, end_line + 1):
                            _add(sub_line)

        # 2. Workflow/job/step `env:` blocks & any explicit `--model` CLI flag in run scripts
        idx = 0
        while idx < len(doc.lines):
            raw = doc.lines[idx]
            stripped = raw.strip()
            if not stripped or stripped.startswith("#"):
                idx += 1
                continue
            code_part, _ = _split_inline_comment(raw)
            m = _KEY_VAL_RE.match(code_part)
            if m and m.group("key").strip("\"'").lower() == "env" and not m.group("rest").strip():
                env_indent = _indent_of(raw)
                sub = idx + 1
                while sub < len(doc.lines):
                    sub_line = doc.lines[sub]
                    sub_stripped = sub_line.strip()
                    if not sub_stripped or sub_stripped.startswith("#"):
                        sub += 1
                        continue
                    if _indent_of(sub_line) <= env_indent:
                        break
                    _add(sub + 1)
                    sub += 1
                idx = sub
                continue

            if "--model" in code_part:
                _add(idx + 1)
            idx += 1

        candidates.sort()
        return candidates

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for line_no in self._collect_candidate_lines(doc):
            raw_line = doc.lines[line_no - 1]
            code_part, comment_part = _split_inline_comment(raw_line)
            match = self._find_deprecated_match(code_part)
            if match is None:
                continue

            old_model, target_model, tier_note = match
            idx_pos = code_part.find(old_model)
            before_slice = code_part[:idx_pos] if idx_pos >= 0 else ""
            after_slice = code_part[idx_pos + len(old_model) :] if idx_pos >= 0 else ""
            is_cloud_prefixed = before_slice.endswith("anthropic.") or after_slice.startswith(":")

            fix: Optional[FixPatch] = None
            if not is_cloud_prefixed:
                updated_line = code_part.replace(old_model, target_model, 1) + comment_part
                fix = FixPatch(
                    file_path=doc.file_path,
                    start_line=line_no,
                    end_line=line_no,
                    new_lines=[updated_line],
                    description=f"Upgrade deprecated model `{old_model}` to `{target_model}`",
                )
            findings.append(
                Finding(
                    rule_id=self.meta.rule_id,
                    slug=self.meta.slug,
                    severity=self.meta.default_severity,
                    category=self.meta.category,
                    file_path=doc.file_path,
                    line=line_no,
                    message=(
                        f"Deprecated Claude model `{old_model}` detected; upgrade to "
                        f"`{target_model}` ({tier_note})."
                    ),
                    suggestion=(
                        f"Switch to `{target_model}` (use `{CLAUDE_MODEL_HAIKU}` for fast triage, "
                        f"`{CLAUDE_MODEL_SONNET}` for routine PRs, `{CLAUDE_MODEL_OPUS}` for deep "
                        "architecture/security audits), or run `action-trim --fix`."
                    ),
                    estimated_minutes_saved=self.meta.estimated_minutes_saved,
                    fix=fix,
                )
            )
        return findings


CLAUDE_RULES: List[Rule] = [
    ClaudeMissingMaxTurnsRule(),
    ClaudeMissingConcurrencyRule(),
    ClaudeUnscopedTriggerRule(),
    ClaudeModelRoutingRule(),
]
