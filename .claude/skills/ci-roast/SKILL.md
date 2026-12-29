---
name: ci-roast
description: Deliver a sharp, funny, data-backed executive roast of any repository's GitHub Actions & Claude Code workflows using real action-trim diagnostics, followed by a 1-command fix.
---

# Skill: CI & Claude Workflow Roast (`/ci-roast`)

Use this skill when the user wants a candid, entertaining, zero-BS audit ("roast") of their `.github/workflows/*.yml` files backed by real `action-trim` findings.

## Procedure

1. **Gather real findings in ~90% fewer tokens (never invent issues):**
   ```bash
   action-trim "${1:-.}" --format claude
   ```
   *(Fallback: `python3 -m action_trim "${1:-.}" --format claude`.)*

2. **Deliver a punchy 4-part Executive Roast:**
   - **The Verdict:** Headline score & grade (e.g., `25/100 (F)`) + witty 1-liner summarizing the biggest money/quota leak.
   - **Top 3 Crimes Against Runners & Claude Quota:** Cite exact `file:line` and rule IDs (e.g., 360-minute zombie timeouts `AT002`, 10x macOS `fail-fast: false` `AT008`, unbounded `claude-code-action` loops `AT013`, deprecated models `AT016` vs `claude-sonnet-5-6` / `claude-opus-5-6`).
   - **Monthly Waste Receipt:** Show estimated wasted minutes/month, CO2 footprint (`1.8 g/min`), and Claude quota exposure.
   - **1-Command Redemption:** Give the exact `action-trim . --fix` command (plus `action-trim badge . --card ci-scorecard.svg` to brag about the Before -> After score jump!).

3. **Offer to apply the fix immediately** if the user says go.
