"""Repository-local CLI defaults, with a deliberately narrow Python 3.9 fallback."""
from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

try:
    import tomllib
except ImportError:  # Python 3.9 and 3.10
    tomllib = None


def _strip_comment(line: str) -> str:
    # Preserve # inside quoted TOML strings.
    return re.sub(r'''("(?:\\.|[^"\\])*"|'[^']*')|#[^\n]*''',
                  lambda m: m.group(1) or "", line).strip()


def _fallback(text: str, pyproject: bool) -> dict[str, Any]:
    """Parse only the two supported string/string-array settings."""
    result: dict[str, Any] = {}
    active = not pyproject
    pending = ""
    for raw in text.splitlines():
        line = _strip_comment(raw)
        if not line:
            continue
        if pending:
            pending += " " + line
            if not line.endswith("]"):
                continue
            line, pending = pending, ""
        elif line.startswith("["):
            active = pyproject and line == "[tool.action-trim]"
            continue
        if not active:
            continue
        key, sep, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not sep or key not in {"ignore", "fail_on"}:
            continue
        if key in result:
            raise ValueError(f"duplicate configuration key: {key}")
        if value.startswith("[") and not value.endswith("]"):
            pending = line
            continue
        try:
            result[key] = ast.literal_eval(value)
        except (ValueError, SyntaxError) as exc:
            raise ValueError(f"invalid configuration value for {key}") from exc
    if pending:
        raise ValueError("unterminated ignore array")
    return result


def load_config(target: Path) -> dict[str, Any]:
    target = target.resolve()
    root = target.parent if target.is_file() else target
    if root.name == "workflows" and root.parent.name == ".github":
        root = root.parent.parent
    config = root / ".action-trim.toml"
    pyproject = not config.is_file()
    if pyproject:
        config = root / "pyproject.toml"
    if not config.is_file():
        return {}
    text = config.read_text(encoding="utf-8")
    if tomllib is None:
        data = _fallback(text, pyproject)
    else:
        parsed = tomllib.loads(text)
        if pyproject:
            tool = parsed.get("tool", {})
            if not isinstance(tool, dict):
                raise ValueError("pyproject.toml: tool must be a table")
            data = tool.get("action-trim", {})
        else:
            data = parsed
    if not isinstance(data, dict):
        raise ValueError("action-trim configuration must be a table")
    ignore = data.get("ignore", [])
    fail_on = data.get("fail_on", "error")
    if not isinstance(ignore, list) or any(not isinstance(x, str) or not x.strip() for x in ignore):
        raise ValueError("ignore must be an array of nonempty strings")
    if fail_on not in ("none", "error", "warning", "info"):
        raise ValueError("fail_on must be none, error, warning or info")
    return {"ignore": ignore, "fail_on": fail_on}
