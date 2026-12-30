"""AT003: Detect language setup actions missing built-in dependency caching."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Tuple

from action_trim.models import Category, Finding, FixPatch, RuleMeta, Severity, WorkflowDoc
from action_trim.rules.base import Rule

_SUPPORTED_SETUPS = {
    "actions/setup-node": ("npm", "node"),
    "actions/setup-python": ("pip", "python"),
    "actions/setup-go": ("true", "go"),
    "actions/setup-java": ("maven", "java"),
}


def _detect_cache_value(action_prefix: str, repo_root: Optional[Path]) -> Tuple[Optional[str], bool]:
    """Return (recommended_cache_value, safe_to_autofix)."""
    if action_prefix == "actions/setup-go":
        # setup-go v4+ enables cache by default only if go.sum exists, explicit `cache: true` is safe
        return ("true", True)

    if repo_root is None:
        return (None, False)

    if action_prefix == "actions/setup-node":
        if (repo_root / "pnpm-lock.yaml").exists():
            return ("pnpm", True)
        if (repo_root / "yarn.lock").exists():
            return ("yarn", True)
        if (repo_root / "package-lock.json").exists():
            return ("npm", True)
        return (None, False)

    if action_prefix == "actions/setup-python":
        if (repo_root / "poetry.lock").exists():
            return ("poetry", True)
        if (repo_root / "Pipfile.lock").exists():
            return ("pipenv", True)
        if (repo_root / "requirements.txt").exists() or (repo_root / "pyproject.toml").exists():
            return ("pip", True)
        return (None, False)

    if action_prefix == "actions/setup-java":
        if (repo_root / "pom.xml").exists():
            return ("maven", True)
        if (repo_root / "build.gradle").exists() or (repo_root / "build.gradle.kts").exists():
            return ("gradle", True)
        return (None, False)

    return (None, False)


class MissingSetupCacheRule(Rule):
    meta = RuleMeta(
        rule_id="AT003",
        slug="missing-setup-cache",
        title="Language setup action missing dependency cache",
        description=(
            "`actions/setup-node`, `setup-python`, `setup-go`, and `setup-java` support built-in "
            "dependency caching via `with: cache: ...`. Omitting it re-downloads packages on every run."
        ),
        category=Category.SPEED,
        default_severity=Severity.WARNING,
        fixable=True,
        estimated_minutes_saved=35,
    )

    def check(self, doc: WorkflowDoc) -> List[Finding]:
        findings: List[Finding] = []
        for job in doc.jobs:
            # If the job already manages its own actions/cache or astral-sh/setup-uv cache, skip
            has_manual_cache = any(
                step.uses and (
                    step.uses.startswith("actions/cache@")
                    or step.uses.startswith("astral-sh/setup-uv@")
                )
                for step in job.steps
            )
            if has_manual_cache:
                continue

            for step in job.steps:
                if not step.uses:
                    continue
                action_name = step.uses.split("@", 1)[0].strip()
                if action_name not in _SUPPORTED_SETUPS:
                    continue
                if "cache" in step.with_params:
                    continue
                # On zero-dependency Python jobs where no pip/poetry/pipenv install runs,
                # enabling `cache: pip` actually causes actions/setup-python post-run to fail.
                if action_name == "actions/setup-python":
                    job_runs = " ".join(s.run or "" for s in job.steps).lower()
                    if not any(
                        tok in job_runs
                        for tok in ("pip install", "pip3 install", "poetry install", "pipenv install", "uv pip", "python -m pip")
                    ):
                        continue

                detected_val, can_fix = _detect_cache_value(action_name, doc.repo_root)
                default_hint = detected_val or _SUPPORTED_SETUPS[action_name][0]

                fix: Optional[FixPatch] = None
                if can_fix and detected_val is not None:
                    if step.with_line is not None and step.with_end_line is not None:
                        param_indent = " " * (step.indent + 4)
                        fix = FixPatch(
                            file_path=doc.file_path,
                            start_line=step.with_end_line + 1,
                            end_line=step.with_end_line,
                            new_lines=[f"{param_indent}cache: '{detected_val}'"]
                            if detected_val != "true"
                            else [f"{param_indent}cache: true"],
                            description=f"Enable built-in `{detected_val}` cache on `{action_name}`",
                        )
                    else:
                        prop_indent = " " * (step.indent + 2)
                        param_indent = " " * (step.indent + 4)
                        cache_line = (
                            f"{param_indent}cache: true"
                            if detected_val == "true"
                            else f"{param_indent}cache: '{detected_val}'"
                        )
                        anchor = step.uses_line or step.line
                        fix = FixPatch(
                            file_path=doc.file_path,
                            start_line=anchor + 1,
                            end_line=anchor,
                            new_lines=[f"{prop_indent}with:", cache_line],
                            description=f"Add `with: cache: {detected_val}` to `{action_name}`",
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
                            f"Step `{action_name}` in job `{job.job_id}` does not enable `cache`."
                        ),
                        suggestion=(
                            f"Set `cache: '{default_hint}'` under `with:` to avoid re-downloading "
                            "dependencies on every CI run."
                        ),
                        estimated_minutes_saved=self.meta.estimated_minutes_saved,
                        fix=fix,
                    )
                )
        return findings
