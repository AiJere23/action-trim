# AGENTS.md — Agent Guidelines for `action-trim`

This repository follows the open `AGENTS.md` convention alongside `CLAUDE.md` (for Claude Code, Cursor, Codex, Antigravity, and other AI editors).

## First-Time User / ZIP Download Onboarding
When a user opens this repo for the first time or asks how to use it:
- Welcome them warmly with a **Thank You Card** for downloading `action-trim`, load `.claude/skills/welcome-onboarding/SKILL.md` (also see `START_HERE.md`), explain the tools in plain language, and offer **4 interactive first missions** tailored to their own projects/memory (ask permission before scanning nearby sibling repos read-only).
- Do **not** dump maintainer publishing or development instructions unless the user explicitly asks to develop or publish `action-trim` itself.

## Quick Context
`action-trim` is a zero-dependency Python 3.9+ CLI and GitHub Action that lints and safely auto-fixes GitHub Actions workflows (`.github/workflows/*.yml`) for CI cost, speed, reliability, and least-privilege hygiene.

## Core Constraints
- **Stdlib only** in `src/action_trim/` (no external runtime dependencies in `pyproject.toml`).
- **Modular rules:** Add new rules in `src/action_trim/rules/atXXX_<slug>.py` and register in `src/action_trim/rules/__init__.py`.
- **Safe auto-fixes:** All `FixPatch` implementations must preserve comments and be idempotent.
- **Always verify:**
  ```bash
  PYTHONPATH=src python3 -m unittest discover -s tests -v
  PYTHONPATH=src python3 -m action_trim . --fail-on warning
  ```

See `CLAUDE.md` and `PLAN.md` for detailed roadmap and release procedures.
