# `action-trim` Engineering & Launch Plan

This document is the master blueprint for **Claude Code** and human contributors to take `action-trim` from the working launch-ready foundation (`v0.1.0`) to a widely adopted `v1.0.0` open-source CLI, Web Studio, and GitHub Action.

---

## Phase 1 — Core Foundation (✅ Completed)
- [x] Zero-dependency pure-Python 3.9+ package (`pyproject.toml`, `src/action_trim/`)
- [x] Line-tracking, block-scalar-aware GitHub Actions YAML parser (`parser.py`)
- [x] Comment-preserving surgical auto-fix engine supporting insertions, replacements & deletions + unified diff preview (`fixer.py`)
- [x] Calibrated smooth workflow-normalized scoring engine (`0–100`, `A+..F`) & wasted-minute risk heuristic (`engine.py`)
- [x] 12 core efficiency rules (`AT001`–`AT012`), **9 auto-fixable** (`AT001`, `AT002`, `AT003`, `AT006`, `AT007`, `AT009`, `AT010`, `AT011`, `AT012`)
- [x] 6 output formats: `pretty`, `json`, `sarif` (v2.1.0), `markdown` (`$GITHUB_STEP_SUMMARY`), `html`, and `claude`
- [x] Composite GitHub Action (`action.yml`) + self-dogfooding CI (`.github/workflows/ci.yml`, self-audit `100/100 A+`)

---

## Phase 2 — Interactive Studio, Claude 5.6 & Multi-Agent Swarm Suite (✅ Mostly Completed!)
- [x] **Expanded Core Auto-Fixes (`AT007`, `AT009`, `AT010`, `AT011`, `AT012`):** Full comment-preserving idempotent fixes lifting `demo/sample-repo` from **`25/100 (F)` → `90/100 (A)`** (`+65 pts`, `17/21` findings fixed, `-590 min/mo`).
- [x] **Live Interactive Web Studio (`action-trim studio`):** Zero-dep local `ThreadingHTTPServer` (`127.0.0.1`) + warm-editorial Light theme (with Dark toggle), per-finding interactive checkboxes, live Health Ring, live Side-by-Side Before vs. After YAML, Copy/Download Fixed YAML, Apply to Disk (`POST /api/apply` with path traversal protection), Paste Any Workflow YAML (`POST /api/audit`), and Monthly CI Savings Calculator.
- [x] **Interactive Terminal Fix Wizard (`--interactive` / `-i`):** Step-by-step `[y/n/a/q]` patch approval with inline diffs.
- [x] **Claude Quota & Routing Rules (`AT013`–`AT016`):** Auto-fixable `--max-turns` cap (`AT013`), Claude workflow concurrency (`AT014`), unscoped trigger guard (`AT015`), and deprecated model upgrade to verified Dec 2026 tiers (`claude-sonnet-5-6` / `claude-opus-5-6` / `claude-haiku-5-5`, `AT016`).
- [x] **Claude Code Integration (`action-trim claude-setup` & `--format claude`):** `<20ms` `PostToolUse` hook + `/optimize-ci` skill + ~87% token-compressed brief (`~410 vs ~3,199 tokens`).
- [x] **Multi-Agent Swarm Kit (`action-trim swarm-init`):** Tiered `claude-opus-5-6` / `claude-sonnet-5-6` / `claude-haiku-5-5` / `claude-fable-5-2` routing config + `ci-verifier` & `ci-triage` subagents (`-61%` swarm API spend, `-72%` CI stampede minutes).
- [x] **Full HD Launch Video & Docs:** `demo/build_demo_video.py`, `demo/action-trim-demo.mp4`, `docs/CLAUDE_MODELS_AND_WORKFLOWS.md`, `docs/SWARM_WITH_NEW_MODELS.md`, and `52/52` unit + HTTP integration tests passing.
- [ ] **Config file support:** Read `[tool.action-trim]` from `pyproject.toml` or `.action-trim.toml` (`ignore = [...]`, `fail_on = "warning"`, `default_timeout = 20`) using stdlib `tomllib` (3.11+) + tiny fallback for 3.9–3.10.
- [ ] **Inline ignore comments:** Support `# action-trim: ignore AT005` on a line or previous line so teams can silence intentional exceptions cleanly.

---

## Phase 3 — GitHub Release, Marketplace & PyPI (Run `/publish-github` in Claude Code)
- [ ] Personalize `YOUR_USERNAME`, `Your Name`, and `you@example.com` across the repo.
- [ ] Create public GitHub repo (`gh repo create action-trim --public`) with curated topics.
- [ ] Tag `v0.1.0` + rolling `v1` and publish to **GitHub Actions Marketplace**.
- [ ] Set up **PyPI Trusted Publishing** (OIDC via `.github/workflows/release.yml`) and publish `action-trim` so `uvx action-trim` and `pipx run action-trim` work globally.
- [ ] Embed [`demo/action-trim-demo.mp4`](demo/action-trim-demo.mp4) or animated preview in GitHub README / launch announcement.

---

## Phase 4 — Community & Ecosystem Growth (`v0.2.0` -> `v1.0.0`)
Designed specifically so external developers can contribute clean 1-file PRs:
- [ ] Seed `good first issue` tickets for community-requested rules:
  - `AT017`: Missing `Swatinem/rust-cache` in Rust workflows
  - `AT018`: Missing `actions/cache` `restore-keys` fallback
  - `AT019`: Missing `bun` / `uv` / `pnpm` cache flags (`setup-uv` `enable-cache: true`)
  - `AT020`: Unpinned third-party actions (`@main` / `@master`)
  - `AT021`: Missing `if: github.event_name != 'pull_request'` on release/publish steps
  - `AT022`: Oversized matrix Cartesian explosion warning (>12 combinations on PR triggers)
- [ ] Publish an original empirical benchmark post ("We scanned 50 popular OSS repos with `action-trim` — here's how much CI & Claude quota is wasted") on Hacker News (`Show HN`), Reddit (`r/devops`, `r/github`, `r/Python`, `r/ClaudeAI`), and Dev.to.
- [ ] Add `pre-commit` hook definition (`.pre-commit-hooks.yaml`) so teams can run `action-trim` automatically on workflow edits.
- [ ] Add Homebrew formula (`brew install action-trim`) once traction builds.
