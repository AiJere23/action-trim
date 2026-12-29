---
description: Estimate GitHub Actions runner minutes, CO2 footprint, and Claude 5.6 token spend before opening a PR.
---

Before opening or updating a pull request, estimate this branch's CI & Claude cost budget:

1. Inspect changed files (`git diff --stat main...HEAD` or `git status --short`).
2. Run `action-trim . --format claude` (fallback: `python3 -m action_trim . --format claude`) to identify any uncapped timeouts, missing `concurrency`, unscoped triggers, or legacy Claude models.
3. Produce a compact **Pre-PR Budget Receipt**:
   - **Triggered Workflows & Runners:** List workflows affected by the diff (flag `10x` macOS or `2x` Windows matrix multipliers).
   - **Estimated CI Minutes & CO2:** Estimate minutes per push (`1.8 g CO2/min`) and whether `paths-ignore` skips docs-only changes.
   - **Estimated Claude Review Cost:** If `anthropics/claude-code-action` triggers, estimate per-run token cost using verified Dec 2026 rates (`claude-sonnet-5-6` $2/$10, `claude-opus-5-6` $4/$20, `claude-haiku-5-5` $0.10/$0.50) and verify `--max-turns` + `concurrency.cancel-in-progress: true` are set.
   - **Recommended Pre-Push Action:** Suggest `action-trim . --fix` if any auto-fixable waste exists.

Scope / notes: $ARGUMENTS
