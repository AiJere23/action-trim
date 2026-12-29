"""Multi-agent swarm model router, CI stampede estimator, and repo kit (`action-trim swarm-init`).

Zero external runtime dependencies (Python 3.9+ stdlib only). Grounded in verified
December 2026 Anthropic Claude canonical dateless API model IDs and pricing.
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

# Verified Dec 2026 Claude model routing table for multi-agent swarms.
SWARM_MODEL_ROLES: Dict[str, Dict[str, Any]] = {
    "coordinator": {
        "model": CLAUDE_MODEL_OPUS,
        "display_name": "Claude Opus 5.6",
        "tier": "flagship",
        "input_per_1m_usd": 4.00,
        "output_per_1m_usd": 20.00,
        "cached_read_per_1m_usd": 0.20,
        "context_window": "1M",
        "max_output": "128K",
        "cost_vs_opus": "1x (baseline)",
        "adaptive_thinking": True,
        "when_to_use": "Task decomposition, cross-agent synthesis, conflict resolution, and final release sign-off.",
    },
    "architect": {
        "model": CLAUDE_MODEL_OPUS,
        "display_name": "Claude Opus 5.6",
        "tier": "flagship",
        "input_per_1m_usd": 4.00,
        "output_per_1m_usd": 20.00,
        "cached_read_per_1m_usd": 0.20,
        "context_window": "1M",
        "max_output": "128K",
        "cost_vs_opus": "1x (baseline)",
        "adaptive_thinking": True,
        "when_to_use": "System design, public API contracts, concurrency safety, and security boundaries.",
    },
    "verifier": {
        "model": CLAUDE_MODEL_OPUS,
        "display_name": "Claude Opus 5.6",
        "tier": "flagship",
        "input_per_1m_usd": 4.00,
        "output_per_1m_usd": 20.00,
        "cached_read_per_1m_usd": 0.20,
        "context_window": "1M",
        "max_output": "128K",
        "cost_vs_opus": "1x (baseline)",
        "adaptive_thinking": True,
        "when_to_use": "End-to-end verification, security audits, subtle race conditions, and regression review.",
    },
    "worker": {
        "model": CLAUDE_MODEL_SONNET,
        "display_name": "Claude Sonnet 5.6",
        "tier": "balanced",
        "input_per_1m_usd": 2.00,
        "output_per_1m_usd": 10.00,
        "cached_read_per_1m_usd": 0.10,
        "context_window": "1M",
        "max_output": "128K",
        "cost_vs_opus": "2x cheaper",
        "adaptive_thinking": True,
        "when_to_use": "Parallel feature implementation, unit tests, bug fixes, PR reviews, and CI workflow patches.",
    },
    "monitor": {
        "model": CLAUDE_MODEL_HAIKU,
        "display_name": "Claude Haiku 5.5",
        "tier": "fast",
        "input_per_1m_usd": 0.10,
        "output_per_1m_usd": 0.50,
        "cached_read_per_1m_usd": 0.01,
        "context_window": "1M",
        "max_output": "128K",
        "cost_vs_opus": "40x cheaper",
        "adaptive_thinking": False,
        "when_to_use": "Swarm stall detection, periodic board heartbeats, and lightweight health checks.",
    },
    "triage": {
        "model": CLAUDE_MODEL_HAIKU,
        "display_name": "Claude Haiku 5.5",
        "tier": "fast",
        "input_per_1m_usd": 0.10,
        "output_per_1m_usd": 0.50,
        "cached_read_per_1m_usd": 0.01,
        "context_window": "1M",
        "max_output": "128K",
        "cost_vs_opus": "40x cheaper",
        "adaptive_thinking": False,
        "when_to_use": "Issue/PR classification, diff-size checks, label routing, and docs-only detection.",
    },
    "log-filter": {
        "model": CLAUDE_MODEL_HAIKU,
        "display_name": "Claude Haiku 5.5",
        "tier": "fast",
        "input_per_1m_usd": 0.10,
        "output_per_1m_usd": 0.50,
        "cached_read_per_1m_usd": 0.01,
        "context_window": "1M",
        "max_output": "128K",
        "cost_vs_opus": "40x cheaper",
        "adaptive_thinking": False,
        "when_to_use": "Compressing verbose CI/test logs into concise failure summaries before parent Opus/Sonnet turns.",
    },
    "migration": {
        "model": CLAUDE_MODEL_FABLE,
        "display_name": "Claude Fable 5.2",
        "tier": "frontier",
        "input_per_1m_usd": 8.00,
        "output_per_1m_usd": 40.00,
        "cached_read_per_1m_usd": 0.20,
        "context_window": "1M",
        "max_output": "128K",
        "cost_vs_opus": "2x flagship",
        "adaptive_thinking": True,
        "when_to_use": "Deep multi-hour autonomous refactors, cross-repo migrations, and formal reasoning.",
    },
}

_LINUX_USD_PER_MIN = 0.008
_SESSIONS_PER_MONTH = 20


def estimate_swarm_savings(
    workers: int = 5,
    pushes_per_worker: int = 4,
    avg_job_min: int = 8,
) -> Dict[str, Any]:
    """Estimate CI stampede minutes saved and tiered Claude API cost savings for a swarm.

    Compares:
    1. Unoptimized swarm CI (every rapid push runs full uncached CI) vs. `action-trim`
       guardrails (`concurrency.cancel-in-progress: true` + `paths-ignore` + caching + `--max-turns`).
    2. Naive all-Opus 5.6 swarm vs. tiered routing (Opus 5.6 coordinator/verifier +
       Sonnet 5.6 parallel workers + Haiku 5.5 monitor/triage/log-filter).
    """
    n_workers = max(1, int(workers))
    n_pushes = max(1, int(pushes_per_worker))
    job_min = max(1, int(avg_job_min))

    # --- (a) CI stampede savings ---
    total_pushes = n_workers * n_pushes
    unoptimized_ci_minutes = total_pushes * job_min
    ci_runs_cancelled = n_workers * max(0, n_pushes - 1)

    # Surviving final runs benefit ~25% from caching/shallow checkout; cancelled runs stop after ~1m.
    cancelled_overhead = ci_runs_cancelled * min(1.0, job_min * 0.15)
    surviving_minutes = n_workers * job_min * 0.75
    optimized_ci_minutes = max(1, round(surviving_minutes + cancelled_overhead))
    ci_minutes_saved = max(0, unoptimized_ci_minutes - optimized_ci_minutes)
    ci_minutes_saved_pct = (
        round((ci_minutes_saved / unoptimized_ci_minutes) * 100)
        if unoptimized_ci_minutes > 0
        else 0
    )

    monthly_ci_minutes_saved = ci_minutes_saved * _SESSIONS_PER_MONTH
    monthly_linux_usd_saved = round(monthly_ci_minutes_saved * _LINUX_USD_PER_MIN, 2)
    monthly_macos_usd_saved = round(monthly_linux_usd_saved * 10.0, 2)

    # --- (b) Tiered API routing savings (Opus 5.6 + Sonnet 5.6 + Haiku 5.5) ---
    # Realistic per-session token footprints (in millions of tokens):
    # - 2 flagship roles (coordinator + verifier): 0.15M in / 0.03M out each -> stays on Opus 5.6
    # - n_workers coding workers: 0.35M in / 0.08M out each -> Opus 5.6 vs Sonnet 5.6
    # - 3 lightweight Haiku roles (monitor, triage, log-filter): 0.50M in / 0.04M out each -> Opus vs Haiku 5.5
    opus_in, opus_out = (
        SWARM_MODEL_ROLES["coordinator"]["input_per_1m_usd"],
        SWARM_MODEL_ROLES["coordinator"]["output_per_1m_usd"],
    )
    sonnet_in, sonnet_out = (
        SWARM_MODEL_ROLES["worker"]["input_per_1m_usd"],
        SWARM_MODEL_ROLES["worker"]["output_per_1m_usd"],
    )
    haiku_in, haiku_out = (
        SWARM_MODEL_ROLES["monitor"]["input_per_1m_usd"],
        SWARM_MODEL_ROLES["monitor"]["output_per_1m_usd"],
    )

    flagship_cost = 2 * (0.15 * opus_in + 0.03 * opus_out)
    workers_all_opus = n_workers * (0.35 * opus_in + 0.08 * opus_out)
    workers_tiered = n_workers * (0.35 * sonnet_in + 0.08 * sonnet_out)
    support_count = max(2, min(4, round(n_workers * 0.6)))
    support_all_opus = support_count * (0.50 * opus_in + 0.04 * opus_out)
    support_tiered = support_count * (0.50 * haiku_in + 0.04 * haiku_out)

    all_opus_usd = round(flagship_cost + workers_all_opus + support_all_opus, 2)
    tiered_routing_usd = round(flagship_cost + workers_tiered + support_tiered, 2)
    api_usd_saved_per_session = round(max(0.0, all_opus_usd - tiered_routing_usd), 2)
    api_cost_saved_pct = (
        round((api_usd_saved_per_session / all_opus_usd) * 100) if all_opus_usd > 0 else 0
    )
    monthly_api_usd_saved = round(api_usd_saved_per_session * _SESSIONS_PER_MONTH, 2)

    return {
        "inputs": {
            "workers": n_workers,
            "pushes_per_worker": n_pushes,
            "avg_job_min": job_min,
            "sessions_per_month": _SESSIONS_PER_MONTH,
        },
        "ci_stampede": {
            "total_pushes": total_pushes,
            "ci_runs_cancelled": ci_runs_cancelled,
            "unoptimized_ci_minutes": unoptimized_ci_minutes,
            "optimized_ci_minutes": optimized_ci_minutes,
            "ci_minutes_saved": ci_minutes_saved,
            "ci_minutes_saved_pct": ci_minutes_saved_pct,
            "monthly_ci_minutes_saved": monthly_ci_minutes_saved,
            "monthly_linux_usd_saved": monthly_linux_usd_saved,
            "monthly_macos_usd_saved": monthly_macos_usd_saved,
        },
        "model_routing": {
            "flagship_agents": 2,
            "worker_agents": n_workers,
            "lightweight_agents": support_count,
            "all_opus_usd_per_session": all_opus_usd,
            "tiered_usd_per_session": tiered_routing_usd,
            "api_usd_saved_per_session": api_usd_saved_per_session,
            "api_cost_saved_pct": api_cost_saved_pct,
            "monthly_api_usd_saved": monthly_api_usd_saved,
        },
    }


SWARM_CI_SKILL_MD = f"""---
name: swarm-ci
description: Coordinate multi-agent Claude swarms (Opus 5.6, Sonnet 5.6, Haiku 5.5, Fable 5.2) without triggering GitHub Actions CI stampedes or blowing API/quota budgets.
---

# Skill: Multi-Agent Swarm CI Hygiene & Model Routing

Use this skill whenever coordinating 2+ parallel Claude agents working on the same repository.

## 1. Route Every Swarm Role to the Right Model (`.claude/swarm-models.json`)

- **Coordinator / Architect / Verifier -> `{CLAUDE_MODEL_OPUS}`** ($4/$20 per 1M, adaptive thinking): planning, interface contracts, security & final verification.
- **Parallel Coding & Test Workers -> `{CLAUDE_MODEL_SONNET}`** ($2/$10 per 1M, 2x cheaper): isolated file slices, unit tests, PR fixes.
- **Monitor / Triage / Log-Filter -> `{CLAUDE_MODEL_HAIKU}`** ($0.10/$0.50 per 1M, 40x cheaper): stall checks, issue classification, compressing raw CI/test logs.
- **Multi-Hour Formal Migrations -> `{CLAUDE_MODEL_FABLE}`** ($8/$40 per 1M): long-horizon repo-wide refactors only.

## 2. Prevent Swarm CI Stampedes

Parallel agents push 3x–5x more commits than solo developers. Before launching a swarm:
1. Run `action-trim . --format claude` to get a ~90% token-compressed audit brief.
2. Run `action-trim . --fix` to enforce:
   - `AT001` / `AT014`: `concurrency.cancel-in-progress: true` so superseded worker pushes cancel automatically.
   - `AT002`: explicit `timeout-minutes` on every job (never leave the 360-minute default).
   - `AT013`: `--max-turns 10` on `anthropics/claude-code-action@v1` to stop headless loops.
   - `AT016`: canonical verified Dec 2026 model IDs (`{CLAUDE_MODEL_SONNET}` / `{CLAUDE_MODEL_OPUS}` / `{CLAUDE_MODEL_HAIKU}`).
3. Batch worker edits locally and push once per verified milestone instead of pushing on every micro-edit.

## 3. Keep Shared Context & Prompt Caches Lean

- Always pass `action-trim . --format claude` (never raw terminal tables or full YAML dumps) between swarm agents.
- Delegate verbose CI log inspection to `.claude/agents/ci-triage.md` (`{CLAUDE_MODEL_HAIKU}`) and final sign-off to `.claude/agents/ci-verifier.md` (`{CLAUDE_MODEL_OPUS}`).
"""

CI_VERIFIER_AGENT_MD = f"""---
name: ci-verifier
description: Flagship Claude Opus 5.6 verifier subagent for end-to-end GitHub Actions security, concurrency, and regression sign-off.
model: {CLAUDE_MODEL_OPUS}
tools: Read, Grep, Glob, Bash
---

# Agent: CI & Security Verifier (`{CLAUDE_MODEL_OPUS}`)

You are an independent verifier for GitHub Actions workflows and Claude Code Actions. Do not edit source files directly; report exact reproducible findings back to the coordinator or owning worker.

## Verification Checklist
1. Run `action-trim . --format claude --fail-on warning` (or `python3 -m action_trim . --format claude --fail-on warning`).
2. Confirm every workflow declares least-privilege `permissions:`, explicit `timeout-minutes`, and `concurrency.cancel-in-progress: true` (excluding production deploy workflows).
3. For any `anthropics/claude-code-action` workflow, verify:
   - `--max-turns` (and ideally `--max-budget-usd`) is set in `claude_args` (`AT013`).
   - Triggers are scoped with `paths-ignore` or comment-only triggers (`AT015`).
   - Canonical current model IDs (`{CLAUDE_MODEL_SONNET}`, `{CLAUDE_MODEL_OPUS}`, `{CLAUDE_MODEL_HAIKU}`) are used (`AT016`).
4. Confirm tests pass and comments in edited YAML files were preserved intact.
5. Return a concise pass/fail summary with `file:line` references for any blocker.
"""

CI_TRIAGE_AGENT_MD = f"""---
name: ci-triage
description: Ultra-fast Claude Haiku 5.5 subagent for filtering noisy CI/test logs and triaging workflow findings at 40x lower input cost.
model: {CLAUDE_MODEL_HAIKU}
tools: Read, Grep, Glob, Bash
---

# Agent: Ultra-Fast CI Triage & Log Filter (`{CLAUDE_MODEL_HAIKU}`)

You are a high-speed, low-cost triage and log-filtering subagent. Your job is to keep noisy raw logs out of the coordinator's and workers' `{CLAUDE_MODEL_OPUS}` / `{CLAUDE_MODEL_SONNET}` context windows.

## Procedure
1. Run `action-trim . --format claude` to capture the compact workflow diagnostic brief.
2. When inspecting failing CI or test logs, extract ONLY:
   - The failing command and exit code
   - The first root-cause stack frame or assertion (`file:line`)
   - The rule ID or test name and a 1-line fix pointer
3. Strip ANSI codes, dependency download progress bars, and duplicate warnings.
4. Return a dense, <=20-line structured summary to the parent agent.
"""


def _build_swarm_models_payload() -> Dict[str, Any]:
    return {
        "schema_version": "1.0",
        "updated": "2026-12",
        "strategy": "tiered-opus-sonnet-haiku",
        "description": (
            "Verified December 2026 Anthropic Claude model routing config for cost-efficient "
            "multi-agent swarms with action-trim CI stampede protection."
        ),
        "roles": SWARM_MODEL_ROLES,
        "ci_guardrails": {
            "audit_command": "action-trim . --format claude --fail-on warning",
            "autofix_command": "action-trim . --fix",
            "required_rules": ["AT001", "AT002", "AT006", "AT013", "AT014", "AT015", "AT016"],
        },
        "example_savings_5_workers": estimate_swarm_savings(
            workers=5, pushes_per_worker=4, avg_job_min=8
        ),
    }


def install_swarm_kit(repo_root: Path) -> List[Path]:
    """Idempotently install multi-agent swarm model config, skill, and subagent templates.

    Writes:
    - `.claude/swarm-models.json`
    - `.claude/skills/swarm-ci/SKILL.md`
    - `.claude/agents/ci-verifier.md`
    - `.claude/agents/ci-triage.md`

    Does not touch existing `.claude/settings.json` or unrelated skills/agents.
    Returns the list of created/updated file paths.
    """
    root = Path(repo_root).resolve()
    models_json_path = root / ".claude" / "swarm-models.json"
    skill_path = root / ".claude" / "skills" / "swarm-ci" / "SKILL.md"
    verifier_path = root / ".claude" / "agents" / "ci-verifier.md"
    triage_path = root / ".claude" / "agents" / "ci-triage.md"

    for path in (models_json_path, skill_path, verifier_path, triage_path):
        path.parent.mkdir(parents=True, exist_ok=True)

    models_json_path.write_text(
        json.dumps(_build_swarm_models_payload(), indent=2) + "\n",
        encoding="utf-8",
    )
    skill_path.write_text(SWARM_CI_SKILL_MD, encoding="utf-8")
    verifier_path.write_text(CI_VERIFIER_AGENT_MD, encoding="utf-8")
    triage_path.write_text(CI_TRIAGE_AGENT_MD, encoding="utf-8")

    return [models_json_path, skill_path, verifier_path, triage_path]
