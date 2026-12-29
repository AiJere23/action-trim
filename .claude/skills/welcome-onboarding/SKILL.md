---
name: welcome-onboarding
description: Friendly, interactive first-run onboarding mode (/start) for users who just downloaded or cloned action-trim. Shows a warm Thank You Card, explains all tools in plain language, personalizes suggestions to the user's own local repos or project memory, and lets them pick their first interactive mission.
---

# Skill: First-Run Welcome & Interactive Onboarding (`/start`)

Use this skill whenever the user runs `/start`, opens this repo for the first time (e.g., after downloading a ZIP), or asks "how do I use this?" / "help me get started".

> **Important:** Do NOT dump maintainer publishing checklists, PyPI release steps, or internal architecture rules unless the user explicitly asks to develop or publish `action-trim` itself. Focus 100% on helping them save CI time, money, and Claude quota on their own projects!

## Step 1 — Warm Thank You Card

Greet the user with a clean, warm welcome card like this:

```
┌────────────────────────────────────────────────────────────────────┐
│  Thank you for downloading action-trim!                            │
│  Zero-dependency GitHub Actions & Claude Code 5.6 Optimizer        │
│  16 Rules (12 Auto-Fixable) • <20ms • 100% Comment-Preserving      │
└────────────────────────────────────────────────────────────────────┘
```

## Step 2 — Plain-Language Tour of Your Toolkit

Briefly explain each tool in 1 clear line (no jargon overload):
- **`action-trim <repo> --fix`** — Safely fixes 12 common CI & Claude quota leaks (zombie 360m timeouts, duplicate parallel runs, missing caches, unbounded Claude loops, deprecated models) while preserving every `# comment`.
- **`action-trim studio <repo>`** — Launches a bright local interactive Web Studio (`127.0.0.1`) with live checkboxes, Side-by-Side Before/After YAML, Pipeline Timeout Timeline, CO2 & USD savings calculator, and offline SVG export.
- **`action-trim badge <repo> --card ci-scorecard.svg`** — Generates a crisp `README.md` SVG health badge and an 800x420 Before->After shareable scorecard.
- **`action-trim claude-setup <repo>`** — Installs a `<20ms` Claude Code `PostToolUse` hook (audits `.github/workflows/*.yml` automatically before you push!) plus `/ci-roast`, `/swarm-planner`, and `/pr-budget`.
- **`action-trim swarm-init <repo>`** — Configures tiered multi-agent routing (`claude-opus-5-6` coordinator/verifier, `claude-sonnet-5-6` workers, `claude-haiku-5-5` monitor/triage = **~61% lower API spend** + **~72% fewer CI stampede minutes**).
- **Interactive Slash Commands:**
  - `/ci-roast` — Fun, sharp executive roast of any repo's CI workflows + 1-command fix.
  - `/swarm-planner` — Splits any feature into a conflict-free tiered Opus 5.6 / Sonnet 5.6 / Haiku 5.5 swarm plan.
  - `/pr-budget` — Estimates GitHub Actions minutes, CO2 footprint, and Claude 5.6 tokens before you open a PR.

## Step 3 — Personalize to the User's Own Projects

1. Check if you already know about any of the user's repositories or active coding projects from conversation/memory.
2. If not (or to discover repos on their machine), **ask permission first** before scanning outside this folder:
   - Offer to run a quick, strictly read-only check of sibling directories (`../*/.github/workflows`) to spot real GitHub Actions workflows on their machine — OR let them paste a local path to any repo (or try the built-in `demo/sample-repo` risk-free!).

## Step 4 — Offer 4 Interactive First Missions & Wait

Present 4 concrete, numbered choices (tailoring the repo name if you found/know one of theirs) and **wait for their reply before modifying anything**:

1. **Audit & Roast one of your repos** (read-only `--format claude` audit + sharp `/ci-roast` report, with optional `--diff` preview before any changes).
2. **Launch the Interactive Web Studio & export an SVG Badge/Scorecard** (`action-trim studio` + `action-trim badge --card ci-scorecard.svg`).
3. **Supercharge your repo for Claude Code** (`action-trim claude-setup <your-repo>` to install the `<20ms` workflow auto-hook + `/ci-roast`, `/swarm-planner`, `/pr-budget`).
4. **Plan a tiered Opus 5.6 / Sonnet 5.6 / Haiku 5.5 Multi-Agent Swarm** (`/swarm-planner` + `action-trim swarm-init` for your next feature with ~61% lower API spend).

Always ask: *"Which mission (1–4) would you like to try first — or paste a path to one of your own repos?"*
