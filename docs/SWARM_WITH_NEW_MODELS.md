# Multi-Agent Swarms with Claude 5.6 / 5.5 / 5.2 & `action-trim`

Running 5–8 parallel Claude agents on one codebase ships features dramatically faster — but it also creates **two immediate cost multipliers** if left unmanaged:

1. **The All-Flagship Token Tax:** Putting every coding worker, monitor, and log scraper on `claude-opus-5-6` costs **~2.5x more** than tiered routing without improving throughput.
2. **The Swarm CI Stampede:** Five parallel workers pushing 4 commits each fire **20 overlapping GitHub Actions pipelines** in minutes — burning runner minutes and spawning overlapping `claude-code-action` review sessions unless `concurrency`, `paths-ignore`, and `--max-turns` are enforced.

`action-trim swarm-init` solves both in one zero-dependency command.

---

## 1. Verified Swarm Model Router (December 2026)

All model IDs below are canonical, dateless Anthropic API IDs (all 1M context / 128K max output):

| Swarm Role | Model ID | Pricing (In / Out per 1M) | Cached Read | Cost vs. Opus 5.6 | Best Used For |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **`coordinator`**, **`architect`**, **`verifier`** | **`claude-opus-5-6`** | $4.00 / $20.00 | $0.20 | 1x (baseline) | Task planning, interface contracts, security & end-to-end verification (adaptive thinking) |
| **`worker`** *(parallel coding & tests)* | **`claude-sonnet-5-6`** | $2.00 / $10.00 | $0.10 | **2x cheaper** | Parallel file slices, unit tests, bug fixes, PR reviews, CI patches (adaptive thinking) |
| **`monitor`**, **`triage`**, **`log-filter`** | **`claude-haiku-5-5`** | $0.10 / $0.50 | $0.01 | **40x cheaper** | Stall monitoring, issue/PR classification, condensing verbose CI/test logs |
| **`migration`** *(opt-in frontier)* | **`claude-fable-5-2`** | $8.00 / $40.00 | $0.20 | 2x flagship | Deep multi-hour autonomous refactors and formal repo-wide migrations |

---

## 2. Real Numbers: Tiered Routing + CI Stampede Protection

For a typical **5-worker swarm** (4 pushes/worker, 8-minute average CI job, 20 swarm sessions/month) computed via `action_trim.swarm_kit.estimate_swarm_savings()`:

- **API Token Spend (per session):**
  - All-Opus 5.6 swarm (2 flagship + 5 workers + 3 support roles): **$25.80 / session**
  - Tiered Opus 5.6 + Sonnet 5.6 + Haiku 5.5 routing: **$10.11 / session**
  - **Savings: ~61% lower API spend ($15.69/session, ~$313.80/month)**
- **GitHub Actions CI Stampede:**
  - Unoptimized swarm pushes: **20 runs × 8 min = 160 min/session**
  - With `action-trim --fix` (`concurrency.cancel-in-progress: true` cancels 15 superseded runs + dependency caching trims surviving runs ~25%): **45 min/session**
  - **Savings: 115 min/session (~72% less CI wait & runner burn, 2,300 min/month)**

---

## 3. One-Command Swarm Setup

Run inside any repository:

```bash
# 1. Install the Multi-Agent Swarm Kit (model router + skill + Opus/Haiku subagents)
action-trim swarm-init

# 2. Install the <20ms Claude Code PostToolUse auto-hook for .github/workflows/*.yml
action-trim claude-setup

# 3. Auto-fix CI & Claude quota guardrails (AT001–AT016) before spawning workers
action-trim . --fix
```

### What `action-trim swarm-init` Installs (Idempotently)

| File | Purpose |
| :--- | :--- |
| **`.claude/swarm-models.json`** | Machine-readable model routing table (`claude-opus-5-6`, `claude-sonnet-5-6`, `claude-haiku-5-5`, `claude-fable-5-2`), required `action-trim` guardrail rules, and baseline savings estimate |
| **`.claude/skills/swarm-ci/SKILL.md`** | Shared swarm playbook preventing CI stampedes and enforcing `--format claude` handoffs |
| **`.claude/agents/ci-verifier.md`** | Ready-to-use **`claude-opus-5-6`** independent verifier subagent for CI, security, and regression sign-off |
| **`.claude/agents/ci-triage.md`** | Ready-to-use **`claude-haiku-5-5`** ultra-fast log-filter & triage subagent that keeps raw CI noise out of Opus/Sonnet context windows |

---

## 4. Swarm Best Practices Checklist

1. **Enforce `AT013`–`AT016` on every Claude Action workflow:** cap `--max-turns 10`, enable `concurrency.cancel-in-progress: true`, scope triggers with `paths-ignore` or `@claude` comments, and upgrade legacy `claude-3-*` model strings.
2. **Pass `--format claude`, never raw YAML:** `action-trim . --format claude` compresses diagnostics by **~87–90%** (`LINE|SEV|RULE|MODE|ACTION`), keeping prompt caches warm across parallel agents.
3. **Isolate noisy logs in Haiku 5.5:** delegate log scraping to `ci-triage` (`claude-haiku-5-5`) at **$0.10/1M input** ($0.01 cached read) so Opus 5.6 adaptive thinking focuses exclusively on architecture, security, and verification.
4. **Batch pushes per milestone:** combine `concurrency.cancel-in-progress: true` with disciplined per-task commits so GitHub runners stay fast for the entire team.
