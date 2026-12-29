# Security Policy

## Supported Versions

Only the latest minor release of `action-trim` receives security fixes.

## Reporting a Vulnerability

Because `action-trim` performs static local analysis with zero runtime dependencies and zero network calls, its attack surface is minimal. However, if you discover a parser denial-of-service bug, path traversal issue in `--fix`, or GitHub Action script injection flaw:

- **Do not** open a public issue.
- Report it privately via GitHub Security Advisories (`https://github.com/AiJere23/action-trim/security/advisories/new`) or email `AiJere23@users.noreply.github.com`.
- You will receive an acknowledgement within 48 hours.
