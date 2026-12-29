"""Line-tracking, block-scalar-aware pure-Python parser for GitHub Actions YAML.

Designed specifically for `.github/workflows/*.{yml,yaml}` files with zero
third-party dependencies so action-trim runs in <0.2s on any Python 3.9+ host.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from action_trim.models import JobNode, StepNode, TriggerInfo, WorkflowDoc

_KEY_RE = re.compile(r'^(?P<indent> *)(?P<key>"[^"]+"|\'[^\']+\'|[A-Za-z0-9_.-]+)\s*:(?P<rest>.*)$')
_LIST_ITEM_RE = re.compile(r"^(?P<indent> *)-\s*(?P<rest>.*)$")
_BLOCK_SCALAR_RE = re.compile(r"^[|>][+-]?\d*(?:\s+#.*)?$")


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def _strip_inline_comment(text: str) -> str:
    """Remove trailing `# comment` outside single/double quotes."""
    in_single = False
    in_double = False
    for idx, ch in enumerate(text):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or text[idx - 1].isspace():
                return text[:idx].rstrip()
    return text.rstrip()


def _parse_inline_list(raw: str) -> List[str]:
    inner = raw.strip()
    if inner.startswith("[") and inner.endswith("]"):
        inner = inner[1:-1].strip()
    if not inner:
        return []
    return [_strip_quotes(item.strip()) for item in inner.split(",") if item.strip()]


def _indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _is_blank_or_comment(line: str) -> bool:
    stripped = line.strip()
    return not stripped or stripped.startswith("#")


def _skip_block_scalar(lines: List[str], start_idx: int, parent_indent: int) -> Tuple[int, str]:
    """Skip indented block scalar lines starting after `key: |` or `key: >`."""
    collected: List[str] = []
    idx = start_idx
    block_indent: Optional[int] = None
    while idx < len(lines):
        line = lines[idx]
        if not line.strip():
            collected.append("")
            idx += 1
            continue
        cur_indent = _indent_of(line)
        if cur_indent <= parent_indent:
            break
        if block_indent is None:
            block_indent = cur_indent
        collected.append(line[min(block_indent, len(line)) :])
        idx += 1
    return idx, "\n".join(collected)


def _find_block_end(lines: List[str], start_idx: int, parent_indent: int) -> int:
    """Return 1-based line number of the last meaningful line in a YAML block."""
    last_meaningful = start_idx  # 1-based because start_idx is 0-based index of child
    idx = start_idx
    while idx < len(lines):
        line = lines[idx]
        if _is_blank_or_comment(line):
            idx += 1
            continue
        if _indent_of(line) <= parent_indent:
            break
        last_meaningful = idx + 1
        idx += 1
    return last_meaningful


def _split_top_level_flow_pairs(raw: str) -> Dict[str, str]:
    """Parse top-level `key: value` entries inside a YAML flow mapping `{ ... }`."""
    inner = raw.strip()
    if inner.startswith("{") and inner.endswith("}"):
        inner = inner[1:-1].strip()
    if not inner:
        return {}

    parts: List[str] = []
    cur: List[str] = []
    depth_brace = 0
    depth_bracket = 0
    in_single = False
    in_double = False

    for ch in inner:
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif not in_single and not in_double:
            if ch == "{":
                depth_brace += 1
            elif ch == "}":
                depth_brace = max(0, depth_brace - 1)
            elif ch == "[":
                depth_bracket += 1
            elif ch == "]":
                depth_bracket = max(0, depth_bracket - 1)
            elif ch == "," and depth_brace == 0 and depth_bracket == 0:
                parts.append("".join(cur).strip())
                cur = []
                continue
        cur.append(ch)
    if cur:
        parts.append("".join(cur).strip())

    result: Dict[str, str] = {}
    for part in parts:
        if ":" not in part:
            continue
        k, v = part.split(":", 1)
        result[_strip_quotes(k.strip())] = v.strip()
    return result


def _apply_event_flow_filters(trigger: TriggerInfo, event_name: str, flow_val: str) -> None:
    if not (flow_val.startswith("{") and flow_val.endswith("}")):
        return
    sub = _split_top_level_flow_pairs(flow_val)
    if "branches" in sub or "branches-ignore" in sub:
        trigger.event_has_branches[event_name] = True
    if "paths" in sub:
        trigger.event_has_paths[event_name] = True
    if "paths-ignore" in sub:
        trigger.event_has_paths_ignore[event_name] = True
    if "tags" in sub or "tags-ignore" in sub:
        trigger.event_has_tags[event_name] = True


def _parse_on_block(lines: List[str], on_idx: int, rest: str) -> TriggerInfo:
    on_line_no = on_idx + 1
    cleaned = _strip_inline_comment(rest).strip()
    trigger = TriggerInfo(line=on_line_no, end_line=on_line_no)

    if cleaned:
        if cleaned.startswith("["):
            for ev in _parse_inline_list(cleaned):
                trigger.events[ev] = on_line_no
        elif cleaned.startswith("{") and cleaned.endswith("}"):
            for ev, ev_val in _split_top_level_flow_pairs(cleaned).items():
                trigger.events[ev] = on_line_no
                _apply_event_flow_filters(trigger, ev, ev_val)
        else:
            ev = _strip_quotes(cleaned)
            trigger.events[ev] = on_line_no
        return trigger

    # Multi-line `on:` block (sequence or mapping)
    on_indent = _indent_of(lines[on_idx])
    idx = on_idx + 1
    current_event: Optional[str] = None
    event_indent: Optional[int] = None

    while idx < len(lines):
        line = lines[idx]
        if _is_blank_or_comment(line):
            idx += 1
            continue
        cur_indent = _indent_of(line)
        if cur_indent <= on_indent:
            break

        trigger.end_line = idx + 1

        # List form under `on:`
        list_m = _LIST_ITEM_RE.match(line)
        if list_m and (event_indent is None or cur_indent == event_indent):
            item_val = _strip_quotes(_strip_inline_comment(list_m.group("rest")).strip())
            if item_val and not item_val.endswith(":"):
                trigger.events[item_val] = idx + 1
                event_indent = cur_indent
                idx += 1
                continue

        key_m = _KEY_RE.match(line)
        if key_m:
            key = _strip_quotes(key_m.group("key"))
            key_rest = _strip_inline_comment(key_m.group("rest")).strip()
            if event_indent is None or cur_indent == event_indent:
                event_indent = cur_indent
                current_event = key
                trigger.events[key] = idx + 1
                if key_rest.startswith("{") and key_rest.endswith("}"):
                    _apply_event_flow_filters(trigger, key, key_rest)
                elif _BLOCK_SCALAR_RE.match(key_rest):
                    idx, _ = _skip_block_scalar(lines, idx + 1, cur_indent)
                    continue
            elif current_event is not None and cur_indent > event_indent:
                if key in ("branches", "branches-ignore"):
                    trigger.event_has_branches[current_event] = True
                elif key == "paths":
                    trigger.event_has_paths[current_event] = True
                elif key == "paths-ignore":
                    trigger.event_has_paths_ignore[current_event] = True
                elif key in ("tags", "tags-ignore"):
                    trigger.event_has_tags[current_event] = True
                if _BLOCK_SCALAR_RE.match(key_rest):
                    idx, _ = _skip_block_scalar(lines, idx + 1, cur_indent)
                    continue
        idx += 1

    return trigger


def _parse_steps(lines: List[str], steps_idx: int, steps_indent: int) -> List[StepNode]:
    steps: List[StepNode] = []
    idx = steps_idx + 1
    current_step: Optional[StepNode] = None
    in_with = False
    with_indent = -1

    while idx < len(lines):
        line = lines[idx]
        if _is_blank_or_comment(line):
            idx += 1
            continue
        cur_indent = _indent_of(line)
        if cur_indent <= steps_indent:
            break

        list_m = _LIST_ITEM_RE.match(line)
        if list_m and (current_step is None or cur_indent <= current_step.indent):
            current_step = StepNode(
                index=len(steps),
                line=idx + 1,
                end_line=idx + 1,
                indent=cur_indent,
            )
            steps.append(current_step)
            in_with = False
            with_indent = -1

            rest_after_dash = list_m.group("rest")
            inline_key_m = _KEY_RE.match(" " * (cur_indent + 2) + rest_after_dash)
            if inline_key_m:
                key = _strip_quotes(inline_key_m.group("key"))
                val = _strip_inline_comment(inline_key_m.group("rest")).strip()
                if key == "name":
                    current_step.name = _strip_quotes(val)
                elif key == "uses":
                    current_step.uses = _strip_quotes(val)
                    current_step.uses_line = idx + 1
                elif key == "run":
                    current_step.run_line = idx + 1
                    if _BLOCK_SCALAR_RE.match(val):
                        next_idx, text = _skip_block_scalar(lines, idx + 1, cur_indent)
                        current_step.run = text
                        current_step.run_end_line = max(idx + 1, next_idx)
                        current_step.end_line = next_idx
                        idx = next_idx
                        continue
                    current_step.run = _strip_quotes(val)
                    current_step.run_end_line = idx + 1
                elif key == "with":
                    in_with = True
                    with_indent = cur_indent + 2
                    current_step.with_line = idx + 1
                    current_step.with_end_line = idx + 1
            idx += 1
            continue

        if current_step is None:
            idx += 1
            continue

        current_step.end_line = idx + 1

        if in_with and cur_indent <= with_indent:
            in_with = False

        key_m = _KEY_RE.match(line)
        if key_m:
            key = _strip_quotes(key_m.group("key"))
            val = _strip_inline_comment(key_m.group("rest")).strip()

            if in_with and cur_indent > with_indent:
                current_step.with_param_lines[key] = idx + 1
                if _BLOCK_SCALAR_RE.match(val):
                    next_idx, text = _skip_block_scalar(lines, idx + 1, cur_indent)
                    current_step.with_params[key] = text
                    current_step.with_end_line = next_idx
                    current_step.end_line = next_idx
                    idx = next_idx
                    continue
                current_step.with_params[key] = _strip_quotes(val)
                current_step.with_end_line = idx + 1
                idx += 1
                continue

            if key == "name":
                current_step.name = _strip_quotes(val)
            elif key == "uses":
                current_step.uses = _strip_quotes(val)
                current_step.uses_line = idx + 1
            elif key == "run":
                current_step.run_line = idx + 1
                if _BLOCK_SCALAR_RE.match(val):
                    next_idx, text = _skip_block_scalar(lines, idx + 1, cur_indent)
                    current_step.run = text
                    current_step.run_end_line = max(idx + 1, next_idx)
                    current_step.end_line = next_idx
                    idx = next_idx
                    continue
                current_step.run = _strip_quotes(val)
                current_step.run_end_line = idx + 1
            elif key == "with":
                in_with = True
                with_indent = cur_indent
                current_step.with_line = idx + 1
                current_step.with_end_line = idx + 1
            elif _BLOCK_SCALAR_RE.match(val):
                next_idx, _ = _skip_block_scalar(lines, idx + 1, cur_indent)
                current_step.end_line = next_idx
                idx = next_idx
                continue

        idx += 1

    return steps


def _parse_jobs(lines: List[str], jobs_idx: int, jobs_indent: int) -> List[JobNode]:
    jobs: List[JobNode] = []
    idx = jobs_idx + 1
    job_indent: Optional[int] = None
    current_job: Optional[JobNode] = None
    in_strategy = False
    strategy_indent = -1

    while idx < len(lines):
        line = lines[idx]
        if _is_blank_or_comment(line):
            idx += 1
            continue
        cur_indent = _indent_of(line)
        if cur_indent <= jobs_indent:
            break

        key_m = _KEY_RE.match(line)
        if not key_m:
            if current_job is not None:
                current_job.end_line = idx + 1
            idx += 1
            continue

        key = _strip_quotes(key_m.group("key"))
        val = _strip_inline_comment(key_m.group("rest")).strip()

        if job_indent is None or cur_indent == job_indent:
            job_indent = cur_indent
            current_job = JobNode(
                job_id=key,
                line=idx + 1,
                end_line=idx + 1,
                indent=cur_indent,
                property_indent=cur_indent + 2,
            )
            jobs.append(current_job)
            in_strategy = False
            strategy_indent = -1
            idx += 1
            continue

        if current_job is None:
            idx += 1
            continue

        current_job.end_line = idx + 1
        if current_job.first_property_line is None:
            current_job.first_property_line = idx + 1
            current_job.property_indent = cur_indent

        if in_strategy and cur_indent <= strategy_indent:
            in_strategy = False

        if cur_indent == current_job.property_indent:
            if key == "runs-on":
                current_job.runs_on = _strip_quotes(val)
                current_job.runs_on_line = idx + 1
            elif key == "timeout-minutes":
                current_job.timeout_minutes = _strip_quotes(val)
            elif key == "permissions":
                current_job.permissions_line = idx + 1
            elif key == "concurrency":
                current_job.concurrency_line = idx + 1
            elif key == "uses":
                current_job.uses = _strip_quotes(val)
            elif key == "strategy":
                in_strategy = True
                strategy_indent = cur_indent
            elif key == "steps":
                current_job.steps = _parse_steps(lines, idx, cur_indent)
                steps_end = _find_block_end(lines, idx + 1, cur_indent)
                current_job.end_line = max(current_job.end_line, steps_end)
                idx = steps_end
                continue
            elif _BLOCK_SCALAR_RE.match(val):
                next_idx, _ = _skip_block_scalar(lines, idx + 1, cur_indent)
                current_job.end_line = next_idx
                idx = next_idx
                continue
        elif in_strategy and cur_indent > strategy_indent:
            if key == "matrix":
                current_job.has_matrix = True
                current_job.matrix_line = idx + 1
            elif key == "fail-fast":
                current_job.fail_fast = _strip_quotes(val).lower()
                current_job.fail_fast_line = idx + 1

        idx += 1

    return jobs


def parse_workflow(
    file_path: Path,
    raw_text: Optional[str] = None,
    repo_root: Optional[Path] = None,
) -> WorkflowDoc:
    """Parse a GitHub Actions workflow file into a WorkflowDoc."""
    if raw_text is None:
        raw_text = file_path.read_text(encoding="utf-8")

    lines = raw_text.splitlines()
    doc = WorkflowDoc(
        file_path=file_path,
        raw_text=raw_text,
        lines=lines,
        repo_root=repo_root,
    )

    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if _is_blank_or_comment(line):
            idx += 1
            continue

        cur_indent = _indent_of(line)
        if cur_indent > 0:
            idx += 1
            continue

        key_m = _KEY_RE.match(line)
        if not key_m:
            idx += 1
            continue

        key = _strip_quotes(key_m.group("key"))
        rest = key_m.group("rest")
        val = _strip_inline_comment(rest).strip()

        if key == "name":
            doc.name = _strip_quotes(val)
            doc.name_line = idx + 1
        elif key == "on":
            doc.trigger = _parse_on_block(lines, idx, rest)
            idx = doc.trigger.end_line
            continue
        elif key == "permissions":
            doc.permissions_line = idx + 1
        elif key == "concurrency":
            doc.concurrency_line = idx + 1
            if val.startswith("{") and val.endswith("}"):
                flow = _split_top_level_flow_pairs(val)
                cip = _strip_quotes(flow.get("cancel-in-progress", "")).lower()
                if cip == "true":
                    doc.concurrency_cancel_in_progress = True
                elif cip == "false":
                    doc.concurrency_cancel_in_progress = False
                idx += 1
                continue
            end_line = _find_block_end(lines, idx + 1, 0)
            for sub_idx in range(idx + 1, end_line):
                sub_m = _KEY_RE.match(lines[sub_idx])
                if sub_m and _strip_quotes(sub_m.group("key")) == "cancel-in-progress":
                    sub_val = _strip_inline_comment(sub_m.group("rest")).strip().lower()
                    if sub_val == "true":
                        doc.concurrency_cancel_in_progress = True
                    elif sub_val == "false":
                        doc.concurrency_cancel_in_progress = False
            idx = end_line
            continue
        elif key == "jobs":
            doc.jobs_line = idx + 1
            doc.jobs = _parse_jobs(lines, idx, 0)
            idx = _find_block_end(lines, idx + 1, 0)
            continue
        elif _BLOCK_SCALAR_RE.match(val):
            idx, _ = _skip_block_scalar(lines, idx + 1, 0)
            continue

        idx += 1

    return doc
