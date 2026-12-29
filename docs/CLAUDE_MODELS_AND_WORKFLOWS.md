# Claude Models & Workflows Guide (Late 2026)

> **Verified as of December 2026.** All Anthropic model IDs, pricing, context windows, and `anthropics/claude-code-action@v1` parameters in this guide are grounded in Anthropic's official platform documentation.

Running AI coding agents in local terminals and GitHub Actions changes CI economics: agents push **3x–5x more commits**, trigger rapid PR iterations, and bill across **two meters at once** (GitHub Actions runner minutes + Anthropic API tokens or Claude Pro/Max/Ultra subscription quota).

This guide covers:
1. The verified late-2026 Anthropic Claude model lineup & smart model routing
2. Production best practices for `anthropics/claude-code-action@v1` and Claude Code extensibility (Hooks, Skills, Subagents, Agent Teams)
3. Real-world CI & local developer pain points
4. Exactly how **`action-trim`** makes Claude Code faster, smarter, and dramatically cheaper

---

## 1. Verified Claude Model Lineup (December 2026)

Starting with the 4.6/5.0+ generations, Anthropic uses **canonical, dateless API model IDs** (e.g., `claude-opus-5-6`). These map to immutable, production-pinned model snapshots — no dated suffixes required.

| Tier | Model Name | Released | API Model ID | Context / Max Output | API Pricing (In / Out per 1M) | Cached Read (per 1M) | Best Role in CI & Dev |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| **Frontier Reasoning** | **Claude Fable 5.2** | Nov 9, 2026 | `claude-fable-5-2` | 1M / 128K | $8.00 / $40.00 | $0.20 | Multi-hour autonomous migrations, formal/scientific reasoning |
| **Flagship Coding & Knowledge** | **Claude Opus 5.6** *(Recommended default for complex work)* | Dec 21, 2026 | `claude-opus-5-6` | 1M / 128K | $4.00 / $20.00 *(Fast Mode: $8/$40, up to 2.5x speed)* | $0.20 | Deep architecture review, security audits, complex multi-file debugging, heavy vision/spatial tasks |
| **Balanced Everyday Workhorse** | **Claude Sonnet 5.6** | Dec 21, 2026 | `claude-sonnet-5-6` | 1M / 128K | $2.00 / $10.00 *(Batch: $1/$5)* | $0.10 | Standard PR reviews, bug fixes, test generation, automated CI workflows |
| **Ultra-Fast / Lightweight** | **Claude Haiku 5.5** | Oct 7, 2026 | `claude-haiku-5-5` | 1M / 128K | $0.10 (≤100K) / $0.50 (>100K) in; $0.50 out *(Batch: $0.05/$0.25)* | $0.01 | Issue/PR triage, labeling, commit classification, subagent log filtering |

### Key 2026 Platform Capabilities
- **Adaptive Thinking (Always On in 5.6):** Both `claude-opus-5-6` and `claude-sonnet-5-6` replace static `budget_tokens` extended thinking with built-in **adaptive thinking** calibrated via `output_config.effort` (`low`, `medium`, `high`, `xhigh`, `max`). Even at lower effort levels, the 5.6 series catches significantly more PR edge cases and bugs than 5.5 at higher effort — which also means **clean, compact inputs directly reduce wasted thinking tokens**.
- **Prompt Caching (`cache_control: {"type": "ephemeral"}`):** Drops repeated input reads to **$0.20/1M** (Opus 5.6 / Fable 5.2), **$0.10/1M** (Sonnet 5.6), and **$0.01/1M** (Haiku 5.5). Keeping static instructions (`CLAUDE.md`) lean and concise (<200 lines) maximizes cache hits across multi-turn sessions.
- **Cloud Provider IDs:** When using Amazon Bedrock (`use_bedrock: true`) or Google Cloud Vertex AI (`use_vertex: true`), pass provider-prefixed IDs such as `global.anthropic.claude-opus-5-6` or `global.anthropic.claude-sonnet-5-6`.
- **Opus 5.6 Price Drop:** Starting with Opus 5.5 and continuing in Opus 5.6, Anthropic lowered Opus pricing from the earlier 4.6/4.7/5.0 baseline ($5/$25, $0.50 cached read) down to **$4/$20 ($0.20 cached read)**, making flagship reasoning far more accessible for targeted CI audits.

---

## 2. Smart Model Routing Matrix (CI & Local Dev)

Do not pay flagship reasoning rates for routine PR formatting, and do not send subtle security audits to a triage model.

| Task | Recommended Model | Why |
| :--- | :--- | :--- |
| Issue labeling, PR title/size triage, docs checks, read-only log scraping subagents | **`claude-haiku-5-5`** | 20x–40x cheaper than Opus 5.6; sub-second latency; $0.01/1M cached reads |
| Routine PR reviews, unit test writing, CI workflow fixes, everyday `@claude` mentions | **`claude-sonnet-5-6`** | Half the price of Opus 5.6 ($2/$10) with high-precision 5.6 coding & review quality |
| Security-sensitive PRs, auth/crypto/infra refactors, race conditions, architecture design | **`claude-opus-5-6`** | Flagship multi-file reasoning & bug detection; use Fast Mode only when interactive latency is critical |
| Multi-hour repo-wide migrations or deep research investigations | **`claude-fable-5-2`** | Purpose-built for long-horizon frontier reasoning where failure is expensive |

---

## 3. `anthropics/claude-code-action@v1` Reference & Best Practices

### Critical v0/beta → v1.0+ Migration Change
In **`anthropics/claude-code-action@v1`**, the legacy standalone inputs `max_turns`, `model`, `allowed_tools`, `mode`, and `direct_prompt`/`override_prompt` were **deprecated and consolidated**:

| Legacy `@beta` Input | Canonical `@v1` Equivalent | Notes |
| :--- | :--- | :--- |
| `direct_prompt` / `override_prompt` | `prompt` | Empty = interactive (`@claude` mentions); non-empty = autonomous automation mode |
| `max_turns` | `claude_args: "--max-turns 10"` | Hard cap on agent turns to stop runaway CI loops |
| `model` | `claude_args: "--model claude-sonnet-5-6"` | Pass canonical dateless model ID |
| `allowed_tools` | `claude_args: "--allowedTools ..."` | Pre-approve minimal read/comment/git tools only |
| *(New in v1)* | `claude_args: "--max-budget-usd 2.00"` | Client-side USD ceiling halting spend before runaway bills |
| `trigger_phrase` | `trigger_phrase` *(unchanged)* | Standalone input; default is `"@claude"` |
| `anthropic_api_key` / OAuth | `anthropic_api_key` or `claude_code_oauth_token` | `claude_code_oauth_token` (from `claude setup-token`) bills against Pro/Max/Team/Enterprise quota |
| Cloud & UX options | `track_progress`, `settings`, `use_bedrock`, `use_vertex` | Native progress checklists, custom JSON settings, Bedrock/Vertex OIDC routing |

### Production-Hardened `claude-code-action@v1` Workflow
```yaml
name: Claude Code PR Review

on:
  issue_comment:
    types: [created]
  pull_request_review_comment:
    types: [created]
  pull_request:
    types: [opened] # Avoid `synchronize` unless gated by label or concurrency!
    paths-ignore:
      - "**.md"
      - "docs/**"

permissions:
  contents: read
  pull-requests: write
  issues: write
  id-token: write

concurrency:
  group: claude-review-${{ github.event.pull_request.number || github.event.issue.number || github.ref }}
  cancel-in-progress: true

jobs:
  claude-review:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4

      - uses: anthropics/claude-code-action@v1
        with:
          # Use claude_code_oauth_token for Pro/Max/Team/Enterprise quota,
          # or a budget-capped workspace anthropic_api_key for API billing:
          anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}
          trigger_phrase: "@claude"
          track_progress: true
          claude_args: |
            --model claude-sonnet-5-6
            --max-turns 10
            --max-budget-usd 2.00
            --allowedTools "Read,Grep,Glob,Bash(git diff *)"
```

---

## 4. Claude Code Extensibility Architecture (2026)

Claude Code combines four complementary mechanisms for deterministic engineering workflows:

| Mechanism | Where It Lives | How It Works | Best Used For |
| :--- | :--- | :--- | :--- |
| **Hooks** (`PreToolUse`, `PostToolUse`) | `.claude/settings.json` or `~/.claude/settings.json` | Deterministic shell/HTTP/MCP commands receiving JSON on `stdin` (`tool_input.file_path`, `tool_name`). Never hallucinates. | Instant linting (`action-trim`), auto-formatting, blocking dangerous commands (`PreToolUse` `exit 2`), feeding lint errors back to Claude (`PostToolUse` `exit 2` + `stderr`) |
| **Skills** | `.claude/skills/<name>/SKILL.md` | Metadata loads at startup; full procedure loads on demand when relevant. | Repeatable team workflows (e.g., `optimize-ci`, release checklists) |
| **Subagents** | `.claude/agents/<name>.md` | Isolated context window with custom tool restrictions and optional cheaper model (`claude-haiku-5-5`); returns only a clean summary to the parent session. | Heavy log inspection, broad codebase searches, read-only audits without polluting main context |
| **Agent Teams** | Built on the `Agent` tool | Multiple specialized teammates working in parallel across separate slices with shared lifecycle hooks. | Concurrent frontend/backend/test/CI features |

### How `PostToolUse` Hooks Feed Deterministic Lint Checks Back to Claude
When configured on `"matcher": "Edit|Write"`, Claude Code pipes a JSON event payload to your hook's `stdin` containing `tool_input.file_path`. If the hook exits with **code `2`** and writes a concise message to `stderr`, Claude Code injects that exact feedback into Claude's next turn so it fixes the workflow immediately — *before* you ever push to GitHub.

---

## 5. Real-World Pain Points Running Claude Code in CI & Local Repos

1. **Runaway Headless Turns:** In a terminal, you can hit `Ctrl+C`. In GitHub Actions, an unbounded `claude-code-action` step hitting a flaky test or confusing repo layout can loop for dozens of turns, snowballing context history and burning dollars or subscription quota before anyone notices.
2. **The Dual-Billing Trap (Minutes + Tokens):** Every extra minute a CI job spends re-downloading uncached dependencies (`npm install`, missing `setup-*` cache) or running hung steps (360-minute default timeout!) burns GitHub Actions minutes *and* stalls the agent feedback loop.
3. **Concurrency Storms & Trigger Over-Firing:** Firing `claude-code-action` on `pull_request: [opened, synchronize]` without `concurrency.cancel-in-progress: true` or `paths-ignore` means 5 rapid fixup commits spawn **5 overlapping Claude sessions**, paying 5x the context-build cost — even for a 1-line `README.md` typo.
4. **Verbose Tool Output Blowing Up Context & Thinking Budget:** Dumping raw terminal tables, ANSI color codes, and verbose prose into Claude forces adaptive thinking to parse noise, burns prompt cache headroom, and triggers unnecessary follow-up turns.

---

## 6. How `action-trim` Supercharges Claude Code

`action-trim` is a **zero-dependency, <50ms** deterministic companion designed specifically for modern Claude-powered repositories:

### 1. Zero-Friction `<20ms` Auto-Hook (`action-trim claude-setup`)
Running `action-trim claude-setup` installs two things safely (merging into existing `.claude/settings.json` without overwriting your hooks):
- A **`PostToolUse` (`Edit|Write`) hook** that triggers automatically whenever Claude edits `.github/workflows/*.yml`, running `action-trim` in `<20ms` and catching CI waste *before* a single commit is pushed.
- A reusable **`.claude/skills/optimize-ci/SKILL.md`** skill teaching Claude Code how to audit, auto-fix, and verify workflows with zero wasted turns.

### 2. ~90% Token-Compressed Brief (`action-trim . --format claude`)
Instead of pasting verbose terminal tables or full YAML files into Claude Opus 5.6 or Sonnet 5.6, `--format claude` emits an ultra-dense structured brief (`file:line`, rule ID, exact fix directive, and token-savings summary):
- Cuts diagnostic context by **~90% vs. raw/pretty output**
- Keeps prompt caches hot and adaptive thinking focused purely on real manual decisions (`AT004`, `AT008`, `AT015`)
- Lets Claude fix remaining CI issues in **1 turn instead of 4–5**

### 3. Dedicated Claude Quota Guardrails (`AT013`–`AT016`)
Alongside its 12 core GitHub Actions efficiency rules (`AT001`–`AT012`), `action-trim` audits `anthropics/claude-code-action` workflows directly:

| Rule | Slug | Auto-Fix | Protects Against |
| :--- | :--- | :---: | :--- |
| **`AT013`** | `claude-action-missing-max-turns` | ✅ | Unbounded `claude-code-action` runs missing `--max-turns` (in `claude_args`) or legacy `max_turns` — stops runaway API & subscription quota loops |
| **`AT014`** | `claude-action-missing-concurrency` | ✅ | Missing `concurrency.cancel-in-progress: true` on Claude workflows — stops paying for 2–3 overlapping Claude sessions on the same PR |
| **`AT015`** | `claude-action-unscoped-trigger` | — | Unscoped `push`/`pull_request` triggers firing Claude on every docs/typo edit without `paths`/`paths-ignore` or comment-only triggers (`issue_comment`, `pull_request_review_comment`) |
| **`AT016`** | `claude-model-routing` | ✅ | Deprecated legacy model strings (`claude-3-5-sonnet-*`, `claude-3-opus-*`, `claude-3-7-sonnet-*`, etc.) — upgrades cleanly to verified current tiers (`claude-sonnet-5-6` for routine CI, `claude-opus-5-6` for deep audits, `claude-haiku-5-5` for fast triage) |

---

## Quick Start for Claude Users

```bash
# 1. Install the automatic <20ms Claude Code PostToolUse hook + optimize-ci skill
action-trim claude-setup

# 2. Auto-fix 12+ CI & Claude quota issues safely (preserving every # comment)
action-trim . --fix

# 3. Hand any remaining manual findings to Claude Opus 5.6 / Sonnet 5.6 in 90% fewer tokens
action-trim . --format claude

# 4. Launch the interactive bright-editorial Web Studio to toggle fixes & calculate savings
action-trim studio
```
