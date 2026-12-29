"""Machine-readable JSON formatter."""

from __future__ import annotations

import json
from pathlib import Path

from action_trim.models import AuditReport


def _rel(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path)


def format_json(report: AuditReport) -> str:
    payload = {
        "root": str(report.root_path),
        "workflows_scanned": len(report.workflows),
        "score": report.score,
        "grade": report.grade,
        "fixes_applied": report.fixes_applied,
        "estimated_monthly_minutes_at_risk": report.estimated_monthly_minutes_at_risk,
        "counts": {
            "error": report.error_count,
            "warning": report.warning_count,
            "info": report.info_count,
            "fixable": report.fixable_count,
        },
        "findings": [
            {
                "rule_id": f.rule_id,
                "slug": f.slug,
                "severity": f.severity.value,
                "category": f.category.value,
                "file": _rel(f.file_path, report.root_path),
                "line": f.line,
                "message": f.message,
                "suggestion": f.suggestion,
                "fixable": f.fix is not None,
                "estimated_minutes_saved": f.estimated_minutes_saved,
            }
            for f in report.findings
        ],
    }
    return json.dumps(payload, indent=2)
