# Launch Posts & Community Copy for `action-trim`

Ready-to-paste, authentic, zero-hype launch copy written from a Finnish student/builder perspective. Every metric and URL below is verified against `https://github.com/AiJere23/action-trim` and `https://aijere23.github.io/action-trim/`.

---

## 1. Hacker News (`Show HN`)

**Title:**
`Show HN: Action-trim – Zero-dep linter, auto-fixer and Studio for GitHub Actions & Claude CI`

**Text:**
Hi HN,

I'm a student from Finland and built `action-trim` after noticing how quickly AI coding agents (Claude Code, Codex, Cursor, multi-agent swarms) rack up GitHub Actions minutes and API quota when workflows aren't configured for rapid commit loops.

`actionlint` already catches YAML syntax bugs and `zizmor` catches security flaws, so I focused strictly on the efficiency and quota-burn gap:
- 360-minute default job timeouts (`AT002`)
- Duplicate `push` + `pull_request` triggers (`AT004`) and missing `concurrency.cancel-in-progress: true` (`AT001`, `AT014`)
- Missing `setup-*` caches, `npm install` vs `npm ci`, 90-day artifact retention, `fetch-depth: 0`, outdated `@v3` actions, missing Docker GHA cache (`AT003`, `AT007`–`AT012`)
- `anthropics/claude-code-action` guardrails: missing `--max-turns`, overlapping Claude PR runs, unscoped docs triggers, and deprecated `claude-3-*` model strings (`AT013`–`AT016`)

A few design choices I cared a lot about:
- **Zero third-party runtime dependencies** (Python 3.9+ stdlib only) so local audits finish in ~15ms and the composite GitHub Action starts in <0.2s with no `pip install` wait.
- **Surgical, comment-preserving `--fix`** (12 of 16 rules auto-fixable). Instead of parsing and re-dumping YAML (which wipes comments and formatting), it applies bottom-up line patches that are 100% idempotent. It also includes an `AT006` write-scope safety guard so it won't blindly insert `contents: read` on workflows that need PR/release write permissions.
- **Token-compressed `--format claude` output (~87% fewer tokens vs raw YAML+JSON)** plus a `<20ms` Claude Code `PostToolUse` hook (`action-trim claude-setup`) and a multi-agent swarm router (`action-trim swarm-init`) for tiered Opus 5.6 / Sonnet 5.6 / Haiku 5.5 usage.
- **Local interactive Web Studio (`action-trim studio`)** bound strictly to `127.0.0.1` so you can toggle fixes, inspect Side-by-Side Before/After YAML, and export an SVG badge/scorecard offline.

On the included `demo/sample-repo` (`ci.yml` + `claude-review.yml`), `--fix` takes the score from `25/100 (F)` to `86/100 (B+)` with 16/21 safe fixes (`~590 min/mo` and `~1,062 g CO2/mo` saved) while leaving write-requiring `claude-review.yml` permissions intact for manual review.

Repo (MIT, 63/63 tests passing): https://github.com/AiJere23/action-trim
Live overview & calculator: https://aijere23.github.io/action-trim/

Would love feedback on false positives, edge cases in real-world workflows, or rules you think should be next!

---

## 2. Reddit Posts (Tailored by Subreddit)

### r/devops
**Title:** `I built a zero-dependency GitHub Actions efficiency linter & comment-preserving auto-fixer (16 rules, local Web Studio, <20ms)`

**Body:**
When devs (and especially AI coding agents) push 4–5 rapid commits to a PR, unoptimized GitHub Actions workflows quietly burn a lot of runner minutes: 360m default timeouts, missing `concurrency.cancel-in-progress: true`, duplicate `push` + `pull_request` runs, uncached `setup-*`/Docker builds, and 90-day artifact retention.

I'm a student in Finland and built **`action-trim`** (MIT, Python 3.9+ stdlib only, 0 external deps) as a companion to `actionlint` (syntax) and `zizmor` (security):
- **16 rules (`AT001`–`AT016`), 12 safely auto-fixable** via surgical line patches that keep 100% of `# comments` and formatting intact (and include a safety guard on `AT006` so write-requiring workflows aren't broken by `contents: read`).
- **Interactive local Web Studio (`action-trim studio`)** on `127.0.0.1` with per-finding checkboxes, Side-by-Side Before/After YAML, a Pipeline Timeout Timeline, and offline SVG scorecard export.
- **Composite GitHub Action (`<0.2s` startup)** with SARIF and `$GITHUB_STEP_SUMMARY` support.
- **Benchmark on `demo/sample-repo`:** `25/100 (F)` -> `86/100 (B+)` (16/21 safe auto-fixes, `~590 min/mo` saved, 100% idempotent).

Repo: https://github.com/AiJere23/action-trim
Site: https://aijere23.github.io/action-trim/

Curious what CI waste patterns bite your team the hardest — happy to add rules if there are obvious ones missing!

---

### r/github
**Title:** `action-trim: open-source CLI & <0.2s GitHub Action that auto-fixes GitHub Actions runner waste while keeping all your # comments`

**Body:**
Built a small MIT-licensed tool for anyone tired of finding 6-hour hung jobs, duplicate PR runs, or uncached builds across `.github/workflows/*.yml`:

- Runs in `<20ms` locally or `<0.2s` as a GitHub Action (`0` third-party dependencies, pure Python 3.9+ stdlib).
- Auto-fixes 12 of 16 efficiency/quota rules (`concurrency`, `timeout-minutes`, lockfile-aware `setup-*` caches, `npm ci`, `retention-days: 7`, `@v3 -> @v4` upgrades, Docker GHA cache, `fetch-depth: 0` cleanup, and `claude-code-action` guardrails) **without re-serializing YAML or deleting comments**.
- Includes `action-trim badge` to generate a README CI Efficiency SVG badge + Before->After scorecard with estimated CO2 avoided (`1.8 g/min`), and `action-trim studio` for reviewing diffs interactively in the browser.

GitHub: https://github.com/AiJere23/action-trim
Live site: https://aijere23.github.io/action-trim/

Would love any PRs or rule ideas!

---

### r/Python
**Title:** `Built a zero-dependency Python 3.9+ GitHub Actions linter, surgical YAML patcher & local HTTP Studio (stdlib only, 63 tests)`

**Body:**
Wanted to share a pure-stdlib Python project I've been building as a student in Finland: **`action-trim`**.

Instead of pulling in `PyYAML`, `Flask`, or `Rich`, the entire tool — a line-tracking block-scalar-aware YAML parser (`parser.py`), a bottom-up comment-preserving surgical line patcher (`fixer.py`), 16 lint rules (`AT001`–`AT016`), an interactive `http.server.ThreadingHTTPServer` web workbench (`studio.py`), and an SVG badge/scorecard generator (`badge.py`) — runs on **Python 3.9+ stdlib with zero runtime dependencies**.

Why zero deps? Because it lets the CLI run in ~15ms and the composite GitHub Action run in `<0.2s` directly on GitHub's pre-installed Python with zero `pip install` overhead.

Repo (MIT, 63/63 `unittest` tests passing): https://github.com/AiJere23/action-trim
Overview: https://aijere23.github.io/action-trim/

Happy to talk about writing a line-tracking YAML subset parser or surgical patcher in pure stdlib if anyone is interested!

---

### r/ClaudeAI
**Title:** `Built an open-source companion for Claude Code & claude-code-action: <20ms workflow hook, -87% token brief, and tiered Opus 5.6 / Sonnet 5.6 / Haiku 5.5 Swarm Kit`

**Body:**
When running Claude Code and `anthropics/claude-code-action` across repos, I kept hitting three annoying quota leaks:
1. Unbounded `claude-code-action` steps missing `--max-turns`, overlapping parallel runs on rapid PR pushes, and old `claude-3-*` model strings.
2. Feeding verbose CI logs/YAML back into Claude instead of a compact brief.
3. Running every agent in a multi-agent swarm on flagship Opus instead of tiered routing.

So I built **`action-trim`** (MIT, zero deps, Python 3.9+ stdlib):
- **`AT013`–`AT016` Claude CI Guardrails:** Auto-fixes missing `--max-turns 10` (`@v1` `claude_args` & `@beta` `max_turns`), PR/issue-scoped `concurrency.cancel-in-progress: true`, flags unscoped docs triggers, and upgrades legacy models to `claude-sonnet-5-6` / `claude-opus-5-6` / `claude-haiku-5-5`.
- **`action-trim claude-setup`:** Safely merges a `<20ms` `PostToolUse` hook into `.claude/settings.json` (preserving existing settings) so Claude gets instant `--format claude` feedback before pushing broken/wasteful workflows, plus `/start`, `/optimize-ci`, `/ci-roast`, `/swarm-planner`, and `/pr-budget`.
- **`--format claude`:** Compresses audit output by **~87%** (`LINE|SEV|RULE|MODE|ACTION`) so Claude fixes manual findings in 1 turn.
- **`action-trim swarm-init`:** Drops in `.claude/swarm-models.json` + `ci-verifier` (`claude-opus-5-6`) & `ci-triage` (`claude-haiku-5-5`) subagents (~61% lower API spend and ~72% fewer swarm CI stampede minutes).

Repo: https://github.com/AiJere23/action-trim
Live site: https://aijere23.github.io/action-trim/

Try `/ci-roast` on one of your repos if you want a brutally honest CI audit!

---

## 3. Dev.to / Hashnode Technical Article Draft

**Title:** `AI Coding Agents Push 5x More Commits — Here's How I Built a 15ms Zero-Dep Fix for GitHub Actions & Claude Quota Waste`
**Tags:** `githubactions`, `devops`, `python`, `claude`

### The Problem I Kept Running Into
If you use Claude Code, Cursor, or multi-agent coding swarms, your commit cadence changes overnight. Instead of one big push per afternoon, a feature branch gets 4–6 rapid commits in ten minutes.

On default GitHub Actions workflows, that quietly triggers a double-billing trap:
1. **Runner minutes explode:** Jobs default to a **360-minute (6-hour) timeout** (`AT002`), missing `concurrency.cancel-in-progress: true` runs obsolete commits in parallel (`AT001`), unrestricted `push` + `pull_request` runs every PR commit twice (`AT004`), and `fail-fast: false` on macOS runners bills **10x** per minute (`AT008`).
2. **Claude quota drains in the background:** An `anthropics/claude-code-action` workflow without `--max-turns`, PR-scoped concurrency, or `paths-ignore` can spawn 3 overlapping Claude sessions on a 1-line `README.md` typo — or stay pinned to expensive legacy `claude-3-*` models.

We already have `actionlint` for YAML syntax and `zizmor` for security, but nothing lightweight and zero-dependency that **safely auto-fixes efficiency and AI quota waste without destroying YAML comments**.

### Why Pure Stdlib + Surgical Line Patching?
I built **`action-trim`** (MIT, Python 3.9+ standard library only — zero external packages) around two strict engineering rules:
1. **Never re-serialize YAML.** Standard YAML dumpers strip `# comments` and scramble key order. `action-trim` uses a custom line-tracking, block-scalar-aware parser (`parser.py`) paired with a bottom-up `FixPatch` engine (`fixer.py`) that only inserts, replaces, or deletes exact lines. Running `--fix` twice produces 0 changes on the second pass.
2. **Never break write permissions.** `AT006` detects missing `permissions:`, but includes a **write-scope safety guard** so it only auto-inserts `permissions: { contents: read }` on read-only CI jobs — never silently breaking `claude-code-action` PR comments or release workflows.

### Real Benchmark: `25/100 (F)` → `86/100 (B+)` in `<20ms`
On the repository's realistic `demo/sample-repo` (`ci.yml` + `claude-review.yml`):
- **Before `--fix`:** `25/100 (Grade F)` — 21 findings, `~820 min/mo` estimated waste risk.
- **After `action-trim --fix`:** **`86/100 (Grade B+)`** — **16/21 safe auto-fixes** applied in `<20ms`, `~590 min/mo` saved (`~1,062 g CO2/mo` avoided), 100% of `# comments` preserved, and `claude-review.yml` write safety respected.

### Making Claude Code & Multi-Agent Swarms Faster and Cheaper
- **`action-trim claude-setup`** merges a `<20ms` `PostToolUse` hook into `.claude/settings.json` (never clobbering existing settings) so Claude catches CI waste *before* pushing, and installs `/ci-roast`, `/swarm-planner`, and `/pr-budget`.
- **`action-trim . --format claude`** strips verbose tables down to `LINE|SEV|RULE|MODE|ACTION`, cutting prompt tokens by **~87%** so Claude Opus 5.6 or Sonnet 5.6 finishes remaining manual fixes in 1 turn.
- **`action-trim swarm-init`** configures tiered multi-agent routing (`claude-opus-5-6` coordinator/verifier + `claude-sonnet-5-6` workers + `claude-haiku-5-5` monitor/triage/log-filter), cutting swarm API spend by **~61%** (`$313.80/mo` for 5 workers) and CI stampede minutes by **~72%** (`2,300 min/mo`).

### Try It in 30 Seconds
```bash
git clone https://github.com/AiJere23/action-trim.git
cd action-trim
PYTHONPATH=src python3 -m action_trim studio demo/sample-repo
```
- **GitHub:** https://github.com/AiJere23/action-trim
- **Live Overview & Calculator:** https://aijere23.github.io/action-trim/

All 63 tests pass, it's 100% MIT open source, and adding a new rule takes just one file under `src/action_trim/rules/`. Feedback and PRs are super welcome!

---

## 4. X / Twitter & LinkedIn Launch Posts

### X / Twitter (Single Punchy Post — attach `demo/action-trim-fun-demo.gif` or `demo/ci-scorecard.svg`)
AI coding agents push 5x more commits — and unoptimized GitHub Actions quietly burn your runner bill AND Claude quota.

I built `action-trim`: a zero-dep Python CLI, `<0.2s` GitHub Action & local Web Studio that audits 16 CI + Claude rules and safely auto-fixes 12 of them in `<20ms` (100% `# comments` preserved!).

- `25/F` -> `86/B+` on sample-repo (16/21 safe fixes, -590 min/mo)
- `--format claude`: -87% fewer tokens
- `swarm-init`: tiered Opus 5.6 / Sonnet 5.6 / Haiku 5.5 routing (-61% API spend, -72% CI stampede)
- 0 runtime deps • 63/63 tests • MIT

GitHub: https://github.com/AiJere23/action-trim
Site: https://aijere23.github.io/action-trim/

### LinkedIn Post (attach `demo/ci-scorecard.svg`)
Over the past few weeks I built **`action-trim`** — a free, MIT-licensed open-source tool to solve a problem I kept seeing in repos using AI coding assistants and GitHub Actions.

When developers and AI agents iterate fast, default GitHub Actions settings create silent waste: 6-hour default timeouts, duplicate PR builds, uncached dependencies, 90-day artifact storage, and unbounded `claude-code-action` loops.

What `action-trim` does (with **zero external runtime dependencies**, Python 3.9+ stdlib only):
- Audits 16 efficiency & Claude quota rules (`AT001`–`AT016`) in `<20ms`
- Safely auto-fixes 12 rules with comment-preserving surgical patches + a write-scope safety guard (`AT006`) so permissions aren't accidentally broken
- Ships a local interactive Web Studio (`action-trim studio`) with Side-by-Side Before/After YAML, Pipeline Timeout Timeline, and CO2 / USD savings calculator
- Includes `action-trim claude-setup` (`<20ms` Claude Code hook + `/ci-roast`, `/swarm-planner`, `/pr-budget`), `--format claude` (`-87%` tokens), and `action-trim swarm-init` for tiered Opus 5.6 / Sonnet 5.6 / Haiku 5.5 routing (`-61%` API spend)

On the included benchmark repo, one `--fix` run lifts the CI score from **25/100 (F) to 86/100 (B+)** while saving ~590 runner minutes and ~1 kg of CO2 per month.

Open source, 63/63 tests passing, and built in Finland:
- GitHub: https://github.com/AiJere23/action-trim
- Interactive overview: https://aijere23.github.io/action-trim/

Would love your thoughts or rule suggestions!

---

## 5. Curated `awesome-*` List PR Entry & Description

**1-Line Markdown Entry (ready to paste into `awesome-github-actions`, `awesome-claude-code`, `awesome-python`, `awesome-devops`, etc.):**
```markdown
- [action-trim](https://github.com/AiJere23/action-trim) - Zero-dependency Python CLI, comment-preserving auto-fixer, local Web Studio, and GitHub Action for cutting GitHub Actions runner waste and protecting Claude Code quota (16 rules, 12 auto-fixes).
```

**PR Description Template:**
```markdown
### Add `action-trim`

- **Repository:** https://github.com/AiJere23/action-trim
- **Website:** https://aijere23.github.io/action-trim/
- **License:** MIT
- **Why it fits:** `action-trim` is a zero-dependency Python 3.9+ CLI, `<0.2s` composite GitHub Action, and local interactive Web Studio focused on GitHub Actions efficiency, speed, cost hygiene, and `claude-code-action` quota guardrails (complementing `actionlint` for syntax and `zizmor` for security).
- **Highlights:** 16 lint rules (`AT001`–`AT016`), 12 comment-preserving idempotent auto-fixes, `--format claude` (-87% token brief), SVG badge/scorecard generator, and 63 passing unit/integration tests.
```
