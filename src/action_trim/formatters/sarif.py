"""SARIF v2.1.0 formatter for GitHub Code Scanning integration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from action_trim import __version__
from action_trim.models import AuditReport, Severity
from action_trim.rules import ALL_RULES

_SARIF_LEVEL = {
    Severity.ERROR: "error",
    Severity.WARNING: "warning",
    Severity.INFO: "note",
}


def _rel_uri(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def format_sarif(report: AuditReport) -> str:
    rules_meta: List[Dict[str, Any]] = [
        {
            "id": rule.meta.rule_id,
            "name": rule.meta.slug,
            "shortDescription": {"text": rule.meta.title},
            "fullDescription": {"text": rule.meta.description},
            "defaultConfiguration": {"level": _SARIF_LEVEL[rule.meta.default_severity]},
            "properties": {
                "category": rule.meta.category.value,
                "fixable": rule.meta.fixable,
                "tags": ["github-actions", "ci-efficiency", rule.meta.category.value],
            },
        }
        for rule in ALL_RULES
    ]

    results: List[Dict[str, Any]] = [
        {
            "ruleId": f.rule_id,
            "level": _SARIF_LEVEL[f.severity],
            "message": {"text": f"{f.message} {f.suggestion}"},
            "locations": [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": _rel_uri(f.file_path, report.root_path)},
                        "region": {"startLine": max(1, f.line)},
                    }
                }
            ],
        }
        for f in report.findings
    ]

    sarif = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "action-trim",
                        "version": __version__,
                        "informationUri": "https://github.com/AiJere23/action-trim",
                        "rules": rules_meta,
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(sarif, indent=2)
