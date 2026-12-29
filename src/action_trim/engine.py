"""Core audit engine: workflow discovery, rule execution, scoring, and fixing."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set

from action_trim.fixer import compute_fixes
from action_trim.models import AuditReport, Finding, Severity, WorkflowDoc
from action_trim.parser import parse_workflow
from action_trim.rules import get_rules

# Calibrated scoring parameters (shared with HTML Studio for 100% parity)
SEVERITY_PENALTY: Dict[Severity, int] = {
    Severity.ERROR: 16,
    Severity.WARNING: 10,
    Severity.INFO: 4,
}
SCORE_DECAY_SCALE: float = 118.0
SCORE_DECAY_EXPONENT: float = 1.6


def discover_workflows(target: Path) -> List[Path]:
    """Find GitHub Actions workflow YAML files given a file, workflows dir, or repo root."""
    target = target.resolve()
    if target.is_file():
        return [target]

    workflows_dir = target / ".github" / "workflows"
    search_dir = workflows_dir if workflows_dir.is_dir() else target

    files: List[Path] = []
    for pattern in ("*.yml", "*.yaml"):
        files.extend(search_dir.glob(pattern))

    return sorted(set(p for p in files if p.is_file()))


def infer_repo_root(workflow_file: Path, fallback: Path) -> Path:
    """Infer repository root from `<repo>/.github/workflows/<file>.yml`."""
    resolved = workflow_file.resolve()
    if resolved.parent.name == "workflows" and resolved.parent.parent.name == ".github":
        return resolved.parent.parent.parent
    return fallback.resolve()


def compute_score_and_grade(
    findings: Iterable[Finding],
    workflow_count: int = 1,
) -> tuple[int, str]:
    """Compute a calibrated smooth 0–100 efficiency score and letter grade (A+ to F).

    Normalizes aggregate penalty by `sqrt(max(1, workflow_count))` so multi-workflow
    repositories are scored fairly while remaining strictly monotonic as findings
    are fixed.
    """
    penalty = 0
    for finding in findings:
        penalty += SEVERITY_PENALTY.get(finding.severity, 4)

    if penalty == 0:
        score = 100
    else:
        effective_penalty = penalty / math.sqrt(max(1, workflow_count))
        raw_score = 100.0 * math.exp(
            -((effective_penalty / SCORE_DECAY_SCALE) ** SCORE_DECAY_EXPONENT)
        )
        score = max(0, min(99, round(raw_score)))

    if score >= 95:
        grade = "A+"
    elif score >= 90:
        grade = "A"
    elif score >= 85:
        grade = "B+"
    elif score >= 78:
        grade = "B"
    elif score >= 70:
        grade = "C"
    elif score >= 55:
        grade = "D"
    else:
        grade = "F"
    return score, grade


def audit_workflow_text(
    raw_text: str,
    filename: str = "ci.yml",
    ignore_ids: Optional[Set[str]] = None,
    repo_root: Optional[Path] = None,
) -> tuple[WorkflowDoc, List[Finding]]:
    """Parse and lint raw GitHub Actions YAML text completely in memory."""
    doc = parse_workflow(Path(filename), raw_text=raw_text, repo_root=repo_root)
    findings: List[Finding] = []
    for rule in get_rules(ignore_ids):
        findings.extend(rule.check(doc))
    findings.sort(key=lambda f: (f.line, -f.severity.rank, f.rule_id))
    return doc, findings


def audit_workflow(
    workflow_path: Path,
    ignore_ids: Optional[Set[str]] = None,
    repo_root: Optional[Path] = None,
) -> tuple[WorkflowDoc, List[Finding]]:
    """Parse and lint a single workflow file."""
    root = repo_root or infer_repo_root(workflow_path, workflow_path.parent)
    doc = parse_workflow(workflow_path, repo_root=root)
    findings: List[Finding] = []
    for rule in get_rules(ignore_ids):
        findings.extend(rule.check(doc))
    findings.sort(key=lambda f: (f.line, -f.severity.rank, f.rule_id))
    return doc, findings


def audit_path(
    target: Path,
    ignore_ids: Optional[Set[str]] = None,
    apply_fixes: bool = False,
) -> AuditReport:
    """Audit all discovered GitHub Actions workflows under `target`."""
    resolved_target = target.resolve()
    workflow_paths = discover_workflows(resolved_target)

    docs: List[WorkflowDoc] = []
    all_findings: List[Finding] = []

    for wf_path in workflow_paths:
        repo_root = infer_repo_root(wf_path, resolved_target)
        doc, findings = audit_workflow(wf_path, ignore_ids=ignore_ids, repo_root=repo_root)
        docs.append(doc)
        all_findings.extend(findings)

    fixes_applied = 0
    if apply_fixes and any(f.fix is not None for f in all_findings):
        fixes_applied, _ = compute_fixes(all_findings, write=True)
        # Re-audit after writing fixes so the returned report reflects the updated state
        docs = []
        all_findings = []
        for wf_path in workflow_paths:
            repo_root = infer_repo_root(wf_path, resolved_target)
            doc, findings = audit_workflow(wf_path, ignore_ids=ignore_ids, repo_root=repo_root)
            docs.append(doc)
            all_findings.extend(findings)

    score, grade = compute_score_and_grade(all_findings, workflow_count=max(1, len(docs)))
    est_minutes = sum(f.estimated_minutes_saved for f in all_findings)

    return AuditReport(
        root_path=resolved_target,
        workflows=docs,
        findings=all_findings,
        score=score,
        grade=grade,
        fixes_applied=fixes_applied,
        estimated_monthly_minutes_at_risk=est_minutes,
    )
