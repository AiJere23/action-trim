---
name: oss-growth
description: Seed good-first-issues for external contributors, audit real open-source repos ethically, and track legitimate eligibility milestones for Anthropic's Claude for Open Source program.
---

# Skill: Open-Source Adoption & Claude for OSS Readiness

Use this skill after publishing `action-trim` to build genuine developer adoption, attract external contributors, and prepare a credible `claude.com/contact-sales/claude-for-oss` application.

## Rules of Integrity
- NEVER farm fake stars, fake downloads, or spam low-effort automated PRs to other repositories. Anthropic explicitly screens out manipulated/trivial metrics.
- Every outreach, issue, and PR must deliver real, verifiable engineering value.

## Actionable Growth Playbook

1. **Seed 6–8 Well-Scoped `good first issue` Tickets Immediately After Launch**
   Create clean GitHub issues using `gh issue create --label "good first issue,help wanted,new-rule"` for self-contained 1-file rules from `PLAN.md`:
   - `AT009`: Detect `actions/cache` missing `restore-keys`
   - `AT010`: Detect deprecated Node 16 / older major action versions (`actions/checkout@v2`/`v3`, `actions/setup-node@v3`)
   - `AT011`: Detect Docker Buildx missing GitHub Actions layer cache (`cache-from: type=gha`)
   - `AT012`: Detect Rust workflows missing `Swatinem/rust-cache` or Cargo cache
   - `AT013`: Detect `npm install` instead of `npm ci` in CI steps
   - `AT014`: Detect missing `retention-days` on `actions/upload-artifact` (defaults to 90 days of paid artifact storage!)
   - `AT015`: Detect redundant `actions/checkout` in jobs that only run container/API steps
   - `AT016`: Support `.action-trim.toml` / `pyproject.toml [tool.action-trim]` config file

2. **Real-World Value Launch Posts (Show HN / Reddit / Dev.to)**
   - Run `action-trim` locally on 3–5 well-known public repos (read-only!) to collect **real, anonymized stats** (e.g., "I audited 50 popular GitHub repos' Actions workflows — 68% lacked `timeout-minutes` and 54% lacked `concurrency` cancel-in-progress").
   - Write a short, honest technical post with concrete before/after terminal screenshots and a 1-line try-it command (`uvx action-trim .`).

3. **Track Claude for Open Source Eligibility (`docs/CLAUDE_FOR_OSS_PLAYBOOK.md`)**
   - Verify baseline requirements (GitHub account >= 2 years old, public activity within last 90 days, MIT license).
   - Track progress across the 3 most achievable tracks simultaneously:
     1. **Community Track:** 20+ unique external contributors with merged PRs in 12 months.
     2. **Registry / Dependent Track:** 200,000+ monthly PyPI downloads OR 500+ dependent repos using the GitHub Action.
     3. **External Contributor Track:** Authoring 100+ genuinely helpful merged PRs into other public OSS repos (e.g., fixing real CI bugs/waste or documentation/test issues thoughtfully — never spam!).
