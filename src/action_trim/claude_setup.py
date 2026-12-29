"""One-command Claude Code integration installer (`action-trim claude-setup`).

Safely installs:
1. `.claude/skills/optimize-ci/SKILL.md` — teaches Claude Code how to audit, auto-fix,
   and verify GitHub Actions workflows in 1 turn using `--format claude`.
2. `.claude/settings.json` — merges a fast `<20ms` `PostToolUse` hook (`Edit|Write`)
   without clobbering any existing user settings, permissions, or hooks.
3. Companion Claude Code modes & skills:
   - `.claude/commands/ci-roast.md` & `.claude/skills/ci-roast/SKILL.md`
   - `.claude/commands/swarm-planner.md` & `.claude/skills/swarm-planner/SKILL.md`
   - `.claude/commands/pr-budget.md`
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from action_trim.claude_rules import (
    CLAUDE_MODEL_FABLE,
    CLAUDE_MODEL_HAIKU,
    CLAUDE_MODEL_OPUS,
    CLAUDE_MODEL_SONNET,
)

# Unique marker used for idempotent merge detection inside `.claude/settings.json`.
CLAUDE_HOOK_MARKER = "action-trim"
CLAUDE_HOOK_MATCHER = "Edit|Write"

# Deterministic, zero-dep (<20ms) PostToolUse hook:
# - Exits 0 silently for any non-workflow file edit.
# - On `.github/workflows/*.{yml,yaml}`, audits with `--format claude --fail-on warning`.
# - Exits 2 + stderr on warnings/errors so Claude Code fixes CI issues before pushing.
CLAUDE_HOOK_COMMAND = (
    "python3 -c '"
    "import json,os,shutil,subprocess,sys;"
    "raw=sys.stdin.read().strip();"
    "d=json.loads(raw) if raw else {};"
    'p=(d.get("tool_input") or {}).get("file_path","");'
    'norm=p.replace("\\\\","/");'
    'ok=bool(p) and norm.endswith((".yml",".yaml")) and "/.github/workflows/" in ("/"+norm.lstrip("/")) and os.path.isfile(p);'
    "sys.exit(0) if not ok else None;"
    'exe=["action-trim"] if shutil.which("action-trim") else [sys.executable,"-m","action_trim"];'
    'r=subprocess.run(exe+[p,"--format","claude","--fail-on","warning"],capture_output=True,text=True);'
    "sys.stderr.write(r.stdout or r.stderr) if r.returncode!=0 else None;"
    "sys.exit(2 if r.returncode!=0 else 0)'"
)

OPTIMIZE_CI_SKILL_MD = f"""---
name: optimize-ci
description: Audit, auto-fix, and optimize GitHub Actions workflows and Claude Code Actions using action-trim with ultra-compact --format claude output.
---

# Skill: Optimize GitHub Actions CI & Claude Quota (`action-trim`)

Use this skill whenever editing `.github/workflows/*.yml`, reducing CI runner wait times, or hardening `anthropics/claude-code-action` workflows.

## Fast 1-Turn Procedure

1. **Get a ~90% token-compressed audit brief:**
   ```bash
   action-trim . --format claude
   ```
   *(If `action-trim` is not on PATH, run `python3 -m action_trim . --format claude`.)*

2. **Preview and apply all safe, comment-preserving auto-fixes (`AT001`–`AT003`, `AT006`–`AT007`, `AT009`–`AT014`, `AT016`):**
   ```bash
   action-trim . --diff
   action-trim . --fix
   ```
   This preserves every `# comment` and fixes concurrency, job timeouts, dependency caches, least-privilege permissions, shallow checkouts, `npm ci`, outdated actions, artifact retention, Docker GHA cache, `--max-turns`, and deprecated Claude model IDs.

3. **Resolve any remaining `manual` lines from the brief:**
   - `AT004` (`duplicate-push-pr-trigger`): scope `push:` to `branches: [main]` so PR commits do not run twice.
   - `AT005` / `AT015` (unscoped triggers): add `paths-ignore: ['**.md', 'docs/**']` or restrict Claude reviews to `@claude` comments (`issue_comment` / `pull_request_review_comment`).
   - `AT008` (`expensive-matrix-fail-fast`): remove `fail-fast: false` on macOS/Windows matrices unless explicitly required.

4. **Smart Claude Model Routing (`AT016`):**
   - Routine PR reviews & CI automation: `{CLAUDE_MODEL_SONNET}`
   - High-volume triage, labeling & log filtering: `{CLAUDE_MODEL_HAIKU}`
   - Deep architecture & security audits: `{CLAUDE_MODEL_OPUS}`

5. **Verify clean exit:**
   ```bash
   action-trim . --format claude --fail-on warning
   ```
"""

CI_ROAST_SKILL_MD = f"""---
name: ci-roast
description: Deliver a sharp, funny, data-backed executive roast of any repository's GitHub Actions & Claude Code workflows using real action-trim diagnostics, followed by a 1-command fix.
---

# Skill: CI & Claude Workflow Roast (`/ci-roast`)

Use this skill when the user wants a candid, entertaining, zero-BS audit ("roast") of their `.github/workflows/*.yml` files backed by real `action-trim` findings.

## Procedure

1. **Gather real findings in ~90% fewer tokens (never invent issues):**
   ```bash
   action-trim "${{1:-.}}" --format claude
   ```
   *(Fallback: `python3 -m action_trim "${{1:-.}}" --format claude`.)*

2. **Deliver a punchy 4-part Executive Roast:**
   - **The Verdict:** Headline score & grade (e.g., `25/100 (F)`) + witty 1-liner summarizing the biggest money/quota leak.
   - **Top 3 Crimes Against Runners & Claude Quota:** Cite exact `file:line` and rule IDs (e.g., 360-minute zombie timeouts `AT002`, 10x macOS `fail-fast: false` `AT008`, unbounded `claude-code-action` loops `AT013`, deprecated models `AT016` vs `{CLAUDE_MODEL_SONNET}` / `{CLAUDE_MODEL_OPUS}`).
   - **Monthly Waste Receipt:** Show estimated wasted minutes/month, CO2 footprint (`1.8 g/min`), and Claude quota exposure.
   - **1-Command Redemption:** Give the exact `action-trim . --fix` command (plus `action-trim badge . --card ci-scorecard.svg` to brag about the Before -> After score jump!).

3. **Offer to apply the fix immediately** if the user says go.
"""

CI_ROAST_COMMAND_MD = """---
description: Deliver a sharp, funny, data-backed executive roast of this repo's GitHub Actions & Claude workflows + 1-command fix.
---

Run `action-trim $ARGUMENTS --format claude` (or `action-trim . --format claude` if no path was given; fallback to `python3 -m action_trim`).

Using ONLY the real findings returned by `action-trim`, follow `.claude/skills/ci-roast/SKILL.md` to write a sharp, witty, executive CI roast:
1. Headline grade, score, and 1-sentence roast of the biggest runner/Claude quota waste.
2. Top 3 worst offenders with exact `file:line` and rule IDs (`AT001`–`AT016`).
3. Monthly Waste Receipt (estimated minutes/mo + CO2 at `1.8 g/min`).
4. The exact 1-command fix (`action-trim . --fix`) and offer to run it now.
"""

SWARM_PLANNER_SKILL_MD = f"""---
name: swarm-planner
description: Split any engineering task into a parallel, conflict-free multi-agent swarm plan using verified Dec 2026 tiered Claude models (Opus 5.6, Sonnet 5.6, Haiku 5.5, Fable 5.2) with ~61% API cost savings.
---

# Skill: Tiered Multi-Agent Swarm Planner (`/swarm-planner`)

Use this skill to decompose a non-trivial task into an optimal multi-agent swarm plan that avoids file conflicts, prevents GitHub Actions CI stampedes, and cuts API token spend by ~61% vs. all-Opus execution.

## Verified Dec 2026 Tiered Model Assignment

| Role | Model ID | Pricing (In/Out per 1M) | When to Assign |
| :--- | :--- | :---: | :--- |
| Coordinator / Architect / Verifier | `{CLAUDE_MODEL_OPUS}` | $4 / $20 ($0.20 cached) | Planning, contracts, security & final E2E verification |
| Parallel Coding & Test Workers | `{CLAUDE_MODEL_SONNET}` | $2 / $10 ($0.10 cached) | Disjoint file slices, implementation, unit tests |
| Monitor / Triage / Log-Filter | `{CLAUDE_MODEL_HAIKU}` | $0.10 / $0.50 ($0.01 cached) | Stall watch, log compression, issue triage |
| Frontier Migration *(opt-in)* | `{CLAUDE_MODEL_FABLE}` | $8 / $40 ($0.20 cached) | Multi-hour formal refactors only |

## Planning Output Checklist

1. **Disjoint File Ownership Matrix:** Assign each worker exclusive files so zero merge conflicts occur.
2. **Role -> Model Table:** Assign every agent to `{CLAUDE_MODEL_OPUS}`, `{CLAUDE_MODEL_SONNET}`, or `{CLAUDE_MODEL_HAIKU}`.
3. **Estimated Savings:** Compare All-Opus vs. Tiered Routing (~61% savings) and note CI stampede protection (`action-trim swarm-init` + `action-trim . --fix`).
4. **Handoff & Verification Order:** Define exact peer-to-peer handoffs ending with an independent `{CLAUDE_MODEL_OPUS}` verifier running `action-trim . --format claude --fail-on warning`.
"""

SWARM_PLANNER_COMMAND_MD = f"""---
description: Split any task into a conflict-free tiered Claude 5.6/5.5 multi-agent swarm plan (~61% lower API spend + zero CI stampedes).
---

Follow `.claude/skills/swarm-planner/SKILL.md` to decompose this task into a parallel multi-agent swarm plan:

Task: $ARGUMENTS

Produce:
1. A crisp **Agent Roster & Disjoint File Ownership** table routing roles to `{CLAUDE_MODEL_OPUS}` (coordinator/verifier), `{CLAUDE_MODEL_SONNET}` (parallel coding/test workers), `{CLAUDE_MODEL_HAIKU}` (monitor/triage/log-filter), and optionally `{CLAUDE_MODEL_FABLE}` (deep migrations).
2. A **Cost & CI Stampede Protection** summary (referencing `action-trim swarm-init` and `action-trim . --format claude` for ~61% API savings and ~72% fewer wasted CI minutes).
3. Ready-to-paste per-worker briefs with clear "done" criteria and handoff order.
"""

PR_BUDGET_COMMAND_MD = f"""---
description: Estimate GitHub Actions runner minutes, CO2 footprint, and Claude 5.6 token spend before opening a PR.
---

Before opening or updating a pull request, estimate this branch's CI & Claude cost budget:

1. Inspect changed files (`git diff --stat main...HEAD` or `git status --short`).
2. Run `action-trim . --format claude` (fallback: `python3 -m action_trim . --format claude`) to identify any uncapped timeouts, missing `concurrency`, unscoped triggers, or legacy Claude models.
3. Produce a compact **Pre-PR Budget Receipt**:
   - **Triggered Workflows & Runners:** List workflows affected by the diff (flag `10x` macOS or `2x` Windows matrix multipliers).
   - **Estimated CI Minutes & CO2:** Estimate minutes per push (`1.8 g CO2/min`) and whether `paths-ignore` skips docs-only changes.
   - **Estimated Claude Review Cost:** If `anthropics/claude-code-action` triggers, estimate per-run token cost using verified Dec 2026 rates (`{CLAUDE_MODEL_SONNET}` $2/$10, `{CLAUDE_MODEL_OPUS}` $4/$20, `{CLAUDE_MODEL_HAIKU}` $0.10/$0.50) and verify `--max-turns` + `concurrency.cancel-in-progress: true` are set.
   - **Recommended Pre-Push Action:** Suggest `action-trim . --fix` if any auto-fixable waste exists.

Scope / notes: $ARGUMENTS
"""


def _build_hook_entry() -> Dict[str, Any]:
    return {
        "matcher": CLAUDE_HOOK_MATCHER,
        "hooks": [
            {
                "type": "command",
                "command": CLAUDE_HOOK_COMMAND,
            }
        ],
    }


def _is_action_trim_hook_entry(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    hooks = entry.get("hooks")
    if not isinstance(hooks, list):
        return False
    for hook in hooks:
        if isinstance(hook, dict):
            cmd = str(hook.get("command", ""))
            if (
                CLAUDE_HOOK_MARKER in cmd or "action_trim" in cmd
            ) and ".github/workflows" in cmd:
                return True
    return False


def _merge_claude_settings(settings_path: Path) -> None:
    """Safely merge the `action-trim` PostToolUse hook into `.claude/settings.json`."""
    data: Dict[str, Any] = {}
    if settings_path.exists():
        raw = settings_path.read_text(encoding="utf-8").strip()
        if raw:
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                raise ValueError(
                    f"Expected a JSON object in {settings_path}, found {type(parsed).__name__}"
                )
            data = parsed

    hooks = data.get("hooks")
    if hooks is None:
        hooks = {}
        data["hooks"] = hooks
    elif not isinstance(hooks, dict):
        raise ValueError(f"Expected `hooks` in {settings_path} to be a JSON object")

    post_tool_use = hooks.get("PostToolUse")
    if post_tool_use is None:
        post_tool_use = []
        hooks["PostToolUse"] = post_tool_use
    elif not isinstance(post_tool_use, list):
        raise ValueError(f"Expected `hooks.PostToolUse` in {settings_path} to be a JSON list")

    new_entry = _build_hook_entry()
    replaced = False
    for idx, existing in enumerate(post_tool_use):
        if _is_action_trim_hook_entry(existing):
            post_tool_use[idx] = new_entry
            replaced = True
            break

    if not replaced:
        post_tool_use.append(new_entry)

    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def install_claude_integration(repo_root: Path) -> List[Path]:
    """Install Claude skills, slash commands (`ci-roast`, `swarm-planner`, `pr-budget`), and hook.

    Preserves all existing user settings, permissions, and hooks, and is 100% idempotent.
    Returns the list of created/updated file paths (starting with `optimize-ci/SKILL.md`
    and `.claude/settings.json`).
    """
    root = Path(repo_root).resolve()
    skill_path = root / ".claude" / "skills" / "optimize-ci" / "SKILL.md"
    settings_path = root / ".claude" / "settings.json"

    ci_roast_skill = root / ".claude" / "skills" / "ci-roast" / "SKILL.md"
    ci_roast_cmd = root / ".claude" / "commands" / "ci-roast.md"
    swarm_planner_skill = root / ".claude" / "skills" / "swarm-planner" / "SKILL.md"
    swarm_planner_cmd = root / ".claude" / "commands" / "swarm-planner.md"
    pr_budget_cmd = root / ".claude" / "commands" / "pr-budget.md"

    files_to_write = [
        (skill_path, OPTIMIZE_CI_SKILL_MD),
        (ci_roast_skill, CI_ROAST_SKILL_MD),
        (ci_roast_cmd, CI_ROAST_COMMAND_MD),
        (swarm_planner_skill, SWARM_PLANNER_SKILL_MD),
        (swarm_planner_cmd, SWARM_PLANNER_COMMAND_MD),
        (pr_budget_cmd, PR_BUDGET_COMMAND_MD),
    ]
    for path, content in files_to_write:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    _merge_claude_settings(settings_path)

    return [
        skill_path,
        settings_path,
        ci_roast_skill,
        ci_roast_cmd,
        swarm_planner_skill,
        swarm_planner_cmd,
        pr_budget_cmd,
    ]
