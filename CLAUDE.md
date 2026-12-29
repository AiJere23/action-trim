# CLAUDE.md — Guide for `action-trim`

## First-Time User / ZIP Download Onboarding (Read This First!)
When a user opens this repository for the first time (e.g., after downloading as a ZIP or cloning) or asks how to use `action-trim` / says "help me get started" / runs `/start`:
1. **Do NOT dump maintainer publishing checklists or internal architecture rules** unless the user explicitly asks to develop, modify, or publish `action-trim` itself!
2. **Automatically welcome them** by loading `.claude/skills/welcome-onboarding/SKILL.md`:
   - Show the warm **Thank You Card** for downloading `action-trim`.
   - Explain the tools in plain language (`--fix`, `studio`, `badge`, `claude-setup`, `swarm-init`, `/ci-roast`, `/swarm-planner`, `/pr-budget`).
   - Personalize using known project memory — or ask permission before running a read-only check of sibling directories (`../*/.github/workflows`) to find real workflows on their machine.
   - Present **4 concrete, numbered interactive first missions** tailored to their own projects and wait for their choice!

See `START_HERE.md` for the beginner-friendly human guide.

---

## Maintainer & Engineering Guide

You are working on **`action-trim`**, a fast, zero-dependency Python CLI, interactive Web Studio, GitHub Action & Claude Code companion that audits and safely auto-fixes GitHub Actions CI efficiency, speed, cost, and Claude quota waste (the missing companion to `actionlint` for syntax and `zizmor` for security).

## Non-Negotiable Architecture Rules
1. **Zero third-party runtime dependencies.** `src/action_trim/` MUST use only Python 3.9+ standard library modules (`from __future__ import annotations`). This is why our GitHub Action (`action.yml`) runs in `<0.2s` and `action-trim studio` runs cleanly with zero `pip install` overhead.
2. **One rule = one file (plus `claude_rules.py` for `AT013`–`AT016`).** Core rules live in `src/action_trim/rules/atXXX_<slug>.py`, Claude quota guardrails live in `src/action_trim/claude_rules.py`, and all 16 rules (`AT001`–`AT016`, 12 auto-fixable) are registered in `src/action_trim/rules/__init__.py`.
3. **Never corrupt YAML comments or block scalars.** Any `--fix` patch MUST use `FixPatch` surgical line edits (insertions, replacements, or deletions) via `fixer.py`, MUST be 100% idempotent (running `--fix` twice makes 0 changes on the second pass), and MUST preserve all `# comments`.
4. **Minimize false positives & keep Studio secure.** Every rule must explicitly skip legitimate exceptions (e.g., deploy workflows for `AT001`, git-history steps for `AT007`, reusable workflow calls for `AT002`, comment-only triggers for `AT015`). `studio.py` MUST bind strictly to `127.0.0.1` and reject any path traversal on `POST /api/apply`.
5. **No placeholder URLs on publish.** Before creating the public GitHub repo or PyPI release, replace `YOUR_USERNAME` and `Your Name` / `you@example.com` in `pyproject.toml`, `README.md`, `action.yml`, `src/action_trim/formatters/sarif.py`, `SECURITY.md`, and `LICENSE`.

## Exact Verification Commands (Run Before Every Commit / PR / Release)
```bash
# 1. Run full unit & integration test suite (52/52 must pass 100%)
PYTHONPATH=src python3 -m unittest discover -s tests -v

# 2. Verify CLI self-audit passes with 100/100 (A+) (exit code 0)
PYTHONPATH=src python3 -m action_trim . --fail-on warning

# 3. Verify all output formats & subcommands work cleanly
PYTHONPATH=src python3 -m action_trim . --format json
PYTHONPATH=src python3 -m action_trim . --format sarif
PYTHONPATH=src python3 -m action_trim . --format markdown
PYTHONPATH=src python3 -m action_trim . --format claude
PYTHONPATH=src python3 -m action_trim . --format html > /tmp/studio-check.html
PYTHONPATH=src python3 -m action_trim --list-rules
```

## Repo Map
- `src/action_trim/parser.py` — Pure-Python line-tracking, block-scalar-aware GitHub Actions YAML parser
- `src/action_trim/fixer.py` — Comment-preserving surgical line patcher (insert/replace/delete), in-memory `apply_selected_fixes_to_text` / `preview_fixed_files`, and unified diff generator
- `src/action_trim/engine.py` — Discovery, smooth workflow-normalized scoring (`compute_score_and_grade`, `0–100`, `A+..F`), in-memory `audit_workflow_text`, rule execution
- `src/action_trim/rules/` — 12 core rules (`AT001`–`AT012`, 9 auto-fixable) + registry exporting all 16 rules (`ALL_RULES`)
- `src/action_trim/claude_rules.py` — 4 Claude quota & routing rules (`AT013`–`AT016`, 3 auto-fixable)
- `src/action_trim/claude_setup.py` — `action-trim claude-setup` installer (`.claude/skills/optimize-ci/SKILL.md` + `<20ms` `PostToolUse` hook merge into `.claude/settings.json`)
- `src/action_trim/swarm_kit.py` — `action-trim swarm-init` Multi-Agent Swarm Kit (`claude-opus-5-6` / `claude-sonnet-5-6` / `claude-haiku-5-5` / `claude-fable-5-2` routing + `estimate_swarm_savings`)
- `src/action_trim/studio.py` — Zero-dep local `ThreadingHTTPServer` (`127.0.0.1`) for `action-trim studio` (`GET /`, `GET /api/state`, `POST /api/audit`, `POST /api/apply`)
- `src/action_trim/formatters/` — `pretty`, `json`, `sarif` (v2.1.0), `markdown`, `html` (bright warm-editorial Studio + Dark toggle), and `claude` (~87% token-compressed brief)
- `demo/` — `sample-repo/` (`ci.yml` + `claude-review.yml`, `25/100 F` → `90/100 A` on `--fix`), `action-trim-studio.html`, `build_demo_video.py`, `action-trim-demo.mp4`
- `docs/CLAUDE_MODELS_AND_WORKFLOWS.md` — Verified Dec 2026 Claude model specs & `anthropics/claude-code-action@v1` guide
- `docs/SWARM_WITH_NEW_MODELS.md` — Multi-agent swarm routing & CI stampede protection guide
- `docs/CLAUDE_FOR_OSS_PLAYBOOK.md` — Strategy for qualifying legitimately for Claude for Open Source
- `action.yml` — Composite GitHub Action (`<0.2s` startup) for GitHub Marketplace
- `PLAN.md` — Phased roadmap from MVP completion to v1.0 & community launch

## Available Claude Code Skills & Commands
- **User Onboarding & Productivity Modes** (`.claude/skills/` & `.claude/commands/`):
  - `/start` (`welcome-onboarding`) — Friendly Thank You Card, plain-language toolkit tour, and 4 personalized interactive first missions
  - `/ci-roast` (`ci-roast`) — Sharp, entertaining executive roast of any repo's GitHub Actions & Claude workflows + 1-command fix
  - `/swarm-planner` (`swarm-planner`) — Splits any feature into a tiered Opus 5.6 / Sonnet 5.6 / Haiku 5.5 swarm plan (~61% lower API spend)
  - `/pr-budget` — Estimates GitHub Actions minutes, CO₂ footprint, and Claude 5.6 tokens before opening a PR
- **Maintainer Skills** (`.claude/skills/`):
  - `add-rule` — Implement a new `ATXXX` rule + safe `--fix` + unit tests + README table update
  - `release-publish` — Final QA, placeholder replacement, GitHub repo creation (`gh`), tag/release, PyPI & Marketplace publish
  - `oss-growth` — Issue seeding (`good first issue`), contributor onboarding, launch checklist, Claude for OSS readiness
- **Maintainer Slash Commands** (`.claude/commands/`):
  - `/finish-mvp` — Execute remaining roadmap polish, expand tests, verify 0 errors
  - `/audit-self` — Run all tests, check placeholder strings, and self-audit `.github/workflows/`
  - `/publish-github` — Guide final personalization, git init, `gh repo create`, topics, and `v0.1.0` release
