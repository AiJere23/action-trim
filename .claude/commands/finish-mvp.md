Finish Phase 2 of `PLAN.md` to make `action-trim` launch-ready at maximum quality.

Follow these exact steps:
1. Read `CLAUDE.md`, `PLAN.md`, and `.claude/skills/add-rule/SKILL.md`.
2. Implement the next 4 high-impact rules cleanly (1 file per rule, zero runtime dependencies, full false-positive guards):
   - `AT009` (`npm-install-in-ci`): Detect `npm install` (without `--no-save`/global flag) instead of `npm ci` when `package-lock.json` is present.
   - `AT010` (`missing-artifact-retention`): Detect `actions/upload-artifact` missing `retention-days` (GitHub defaults to 90 days of paid storage!) — include safe `--fix` adding `retention-days: 7`.
   - `AT011` (`unpinned-mutable-runner-or-old-action`): Detect outdated major versions (`actions/checkout@v2`/`v3`, `actions/setup-node@v2`/`v3`, `actions/setup-python@v3`/`v4`, `actions/cache@v2`/`v3`).
   - `AT012` (`docker-missing-gha-cache`): Detect `docker/build-push-action` missing `cache-from: type=gha`.
3. Add support for `.action-trim.toml` or `pyproject.toml` `[tool.action-trim]` ignore configuration (using stdlib `tomllib` on Python 3.11+ with a tiny clean fallback parser for Python 3.9–3.10 so zero dependencies remain!).
4. Add unit tests for every new rule, fix, and config option.
5. Update the rules table in `README.md` and check off completed items in `PLAN.md`.
6. Run full verification:
   - `PYTHONPATH=src python3 -m unittest discover -s tests -v`
   - `PYTHONPATH=src python3 -m action_trim . --fail-on warning`
   - Confirm 0 test failures and grade A+.
