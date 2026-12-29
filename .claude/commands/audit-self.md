Run a complete self-audit and quality gate check on `action-trim`:

1. Run `PYTHONPATH=src python3 -m unittest discover -s tests -v` and confirm 100% pass.
2. Run `PYTHONPATH=src python3 -m action_trim . --fail-on warning` and confirm A+ score with zero findings.
3. Verify JSON, SARIF v2.1.0, Markdown, `--diff`, and `--list-rules` CLI modes all succeed with exit code 0.
4. Search the repository for any remaining placeholder tokens (`YOUR_USERNAME`, `Your Name`, `you@example.com`) and report exact file paths and line numbers.
5. Verify `pyproject.toml` still has `dependencies = []` (zero third-party runtime dependencies).
6. Report a concise pass/fail summary table.
