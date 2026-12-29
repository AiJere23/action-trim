"""Output formatters for action-trim."""

from __future__ import annotations

from action_trim.formatters.claude_fmt import format_claude
from action_trim.formatters.html_dashboard import format_html
from action_trim.formatters.json_fmt import format_json
from action_trim.formatters.markdown import format_markdown
from action_trim.formatters.pretty import format_pretty
from action_trim.formatters.sarif import format_sarif

__all__ = [
    "format_claude",
    "format_html",
    "format_json",
    "format_markdown",
    "format_pretty",
    "format_sarif",
]
