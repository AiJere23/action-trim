---
name: add-rule
description: Implement a new GitHub Actions efficiency lint rule (ATXXX) in action-trim with optional comment-preserving --fix, unit tests, and README documentation.
---

# Skill: Add a New `action-trim` Rule

Use this skill whenever adding a new efficiency, speed, reliability, or security hygiene rule to `action-trim`.

## Step-by-Step Procedure

1. **Pick the next sequential rule ID**
   - Inspect `src/action_trim/rules/__init__.py` and `PLAN.md` to confirm the next unused `ATXXX` ID and slug.
   - Check that the rule does not overlap with an existing rule.

2. **Design false-positive guards FIRST**
   - Before writing detection logic, list at least 2 real-world valid workflow patterns where this rule MUST NOT trigger (e.g., deploy workflows, reusable workflows, manual `workflow_dispatch`, explicit opt-outs).

3. **Create the single-file rule module**
   - Path: `src/action_trim/rules/atXXX_<short_slug>.py`
   - Must use `from __future__ import annotations` and Python 3.9+ stdlib only.
   - Subclass `Rule` from `action_trim.rules.base` and define `meta = RuleMeta(...)`.
   - If the fix is 100% deterministic and cannot break workflow behavior, attach a surgical `FixPatch` (pure line insertion or exact-line replacement preserving indentation and comments). Never guess values that might break builds.

4. **Register the rule**
   - Import and append the rule instance to `ALL_RULES` in `src/action_trim/rules/__init__.py`.

5. **Add thorough unit tests**
   - In `tests/test_rules.py`, add:
     - Positive test (bad workflow triggers `ATXXX` at the expected line).
     - Negative / guard test (valid or exempted workflow does NOT trigger `ATXXX`).
   - If `fixable=True`, add a test in `tests/test_fixer.py` verifying:
     - Comments survive `--fix`.
     - Re-auditing after `--fix` clears the finding.
     - Running `--fix` a second time is a no-op (idempotent).

6. **Update documentation**
   - Add the new rule row to the Rules Table in `README.md`.
   - Mark the rule completed in `PLAN.md` if listed there.

7. **Verify with zero errors**
   ```bash
   PYTHONPATH=src python3 -m unittest discover -s tests -v
   PYTHONPATH=src python3 -m action_trim . --fail-on warning
   PYTHONPATH=src python3 -m action_trim --list-rules
   ```
