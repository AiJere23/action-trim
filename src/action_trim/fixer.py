"""Comment-preserving surgical patcher & unified diff preview for `--fix`."""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from action_trim.models import Finding, FixPatch


def _apply_patches_internal(
    raw_text: str,
    patches: Sequence[FixPatch],
) -> Tuple[str, int]:
    """Apply non-overlapping insertions, replacements, and deletions bottom-to-top.

    Returns `(updated_text, patches_applied_count)`.
    """
    if not patches:
        return raw_text, 0

    had_trailing_newline = raw_text.endswith("\n")
    lines = raw_text.splitlines()

    # Sort descending by (start_line, end_line, orig_idx) so:
    # 1. Earlier 1-based line indices stay valid as bottom edits shift lines.
    # 2. At the same start_line, replacements/deletions (end >= start) run before
    #    pure insertions before that line (end == start - 1).
    # 3. Multiple insertions at the exact same anchor keep their input order
    #    (higher orig_idx splices first, lower orig_idx splices above it).
    indexed = list(enumerate(patches))
    indexed.sort(
        key=lambda item: (item[1].start_line, item[1].end_line, item[0]),
        reverse=True,
    )

    last_touched_start: int = len(lines) + 10
    applied_count = 0

    for _, patch in indexed:
        is_insertion = patch.end_line < patch.start_line
        # Guard against overlapping edits in the same pass:
        # - A replacement/deletion [start..end] overlaps if end >= last_touched_start.
        # - A pure insertion before `start` does NOT overlap an edit at `>= start`,
        #   so it is always safe relative to already-applied edits at `>= start`.
        if not is_insertion and patch.end_line >= last_touched_start:
            continue

        start_idx = max(0, min(len(lines), patch.start_line - 1))
        if is_insertion:
            lines[start_idx:start_idx] = list(patch.new_lines)
        else:
            end_idx = max(start_idx, min(len(lines), patch.end_line))
            lines[start_idx:end_idx] = list(patch.new_lines)

        applied_count += 1
        last_touched_start = min(last_touched_start, patch.start_line)

    result = "\n".join(lines)
    if had_trailing_newline or result:
        result += "\n"
    return result, applied_count


def apply_patches_to_text(raw_text: str, patches: Sequence[FixPatch]) -> str:
    """Apply non-overlapping line patches bottom-to-top, preserving all comments."""
    updated, _ = _apply_patches_internal(raw_text, patches)
    return updated


def apply_selected_fixes_to_text(raw_text: str, patches: Sequence[FixPatch]) -> str:
    """Apply a user-selected subset of FixPatch objects to `raw_text` in memory."""
    updated, _ = _apply_patches_internal(raw_text, patches)
    return updated


def unified_diff_text(
    original: str,
    updated: str,
    filename: str = "workflow.yml",
) -> str:
    """Return a unified diff string comparing `original` and `updated`."""
    if updated == original:
        return ""
    diff_lines = list(
        difflib.unified_diff(
            original.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile=f"a/{filename}",
            tofile=f"b/{filename}",
        )
    )
    return "".join(diff_lines)


def preview_fixed_files(
    findings: Sequence[Finding],
    raw_texts: Optional[Dict[Path, str]] = None,
) -> Dict[Path, Tuple[str, str, str]]:
    """Compute exact `(original_text, updated_text, unified_diff)` per file in memory.

    Never writes to disk. When `raw_texts` is provided, uses those in-memory
    strings instead of reading from disk (and includes every file in `raw_texts`
    even if zero fixable findings are selected for it).
    """
    by_file: Dict[Path, List[FixPatch]] = {}
    ordered_paths: List[Path] = []

    if raw_texts:
        for file_path in raw_texts:
            if file_path not in by_file:
                by_file[file_path] = []
                ordered_paths.append(file_path)

    for finding in findings:
        if finding.file_path not in by_file:
            by_file[finding.file_path] = []
            ordered_paths.append(finding.file_path)
        if finding.fix is not None:
            by_file[finding.file_path].append(finding.fix)

    previews: Dict[Path, Tuple[str, str, str]] = {}
    for file_path in ordered_paths:
        patches = by_file[file_path]
        if raw_texts is not None and file_path in raw_texts:
            original = raw_texts[file_path]
        else:
            original = file_path.read_text(encoding="utf-8")
        updated = apply_selected_fixes_to_text(original, patches)
        diff = unified_diff_text(original, updated, filename=file_path.name)
        previews[file_path] = (original, updated, diff)

    return previews


def compute_fixes(
    findings: Sequence[Finding],
    write: bool = False,
) -> Tuple[int, Dict[Path, str]]:
    """Apply or preview all fixable findings grouped by file.

    Returns (number_of_patches_applied, {file_path: unified_diff_text}).
    """
    by_file: Dict[Path, List[FixPatch]] = {}
    for finding in findings:
        if finding.fix is not None:
            by_file.setdefault(finding.file_path, []).append(finding.fix)

    diffs: Dict[Path, str] = {}
    total_applied = 0

    for file_path, patches in by_file.items():
        original = file_path.read_text(encoding="utf-8")
        updated, applied = _apply_patches_internal(original, patches)
        if updated == original:
            continue

        diffs[file_path] = unified_diff_text(original, updated, filename=file_path.name)
        total_applied += applied

        if write:
            file_path.write_text(updated, encoding="utf-8")

    return total_applied, diffs
