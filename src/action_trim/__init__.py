"""action-trim: Zero-dependency GitHub Actions efficiency linter & auto-fixer."""

from __future__ import annotations

__version__ = "0.2.0"

from action_trim.engine import audit_path, audit_workflow
from action_trim.models import AuditReport, Finding, FixPatch, RuleMeta, Severity

__all__ = [
    "__version__",
    "AuditReport",
    "Finding",
    "FixPatch",
    "RuleMeta",
    "Severity",
    "audit_path",
    "audit_workflow",
]
