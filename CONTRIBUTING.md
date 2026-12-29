# Contributing to `action-trim`

Thank you for helping make GitHub Actions faster, greener, and cheaper for everyone!

`action-trim` is deliberately built with **zero third-party runtime dependencies** and a **1-file-per-rule** architecture so adding a new rule is fast and enjoyable.

## Local Setup (10 Seconds)

All you need is Python 3.9+ (no virtualenv or `pip install` required!):

```bash
git clone https://github.com/AiJere23/action-trim.git
cd action-trim
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## How to Add a New Rule (1-File PR)

1. Check open issues with the `good first issue` or `new-rule` label (or open one to claim a rule ID).
2. Create `src/action_trim/rules/atXXX_<slug>.py` subclassing `Rule` from `action_trim.rules.base`.
   - Use **Python 3.9+ standard library only** (`from __future__ import annotations`).
   - Add false-positive guards for legitimate workflows (e.g. deploy workflows, reusable workflows, explicit opt-outs).
   - If a deterministic, comment-preserving `--fix` is safe, attach a `FixPatch`.
3. Register your rule in `src/action_trim/rules/__init__.py`.
4. Add positive and negative unit tests in `tests/test_rules.py` (and idempotency tests in `tests/test_fixer.py` if fixable).
5. Add your rule to the table in `README.md`.
6. Run the full verification before opening your PR:
   ```bash
   PYTHONPATH=src python3 -m unittest discover -s tests -v
   PYTHONPATH=src python3 -m action_trim . --fail-on warning
   ```

## Commit Style
We follow [Conventional Commits](https://www.conventionalcommits.org/):
- `feat(rules): add AT009 npm-install-in-ci`
- `fix(parser): handle inline comments after block scalars`
- `docs: add SARIF integration example`
