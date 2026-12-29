---
name: swarm-planner
description: Split any engineering task into a parallel, conflict-free multi-agent swarm plan using verified Dec 2026 tiered Claude models (Opus 5.6, Sonnet 5.6, Haiku 5.5, Fable 5.2) with ~61% API cost savings.
---

# Skill: Tiered Multi-Agent Swarm Planner (`/swarm-planner`)

Use this skill to decompose a non-trivial task into an optimal multi-agent swarm plan that avoids file conflicts, prevents GitHub Actions CI stampedes, and cuts API token spend by ~61% vs. all-Opus execution.

## Verified Dec 2026 Tiered Model Assignment

| Role | Model ID | Pricing (In/Out per 1M) | When to Assign |
| :--- | :--- | :---: | :--- |
| Coordinator / Architect / Verifier | `claude-opus-5-6` | $4 / $20 ($0.20 cached) | Planning, contracts, security & final E2E verification |
| Parallel Coding & Test Workers | `claude-sonnet-5-6` | $2 / $10 ($0.10 cached) | Disjoint file slices, implementation, unit tests |
| Monitor / Triage / Log-Filter | `claude-haiku-5-5` | $0.10 / $0.50 ($0.01 cached) | Stall watch, log compression, issue triage |
| Frontier Migration *(opt-in)* | `claude-fable-5-2` | $8 / $40 ($0.20 cached) | Multi-hour formal refactors only |

## Planning Output Checklist

1. **Disjoint File Ownership Matrix:** Assign each worker exclusive files so zero merge conflicts occur.
2. **Role -> Model Table:** Assign every agent to `claude-opus-5-6`, `claude-sonnet-5-6`, or `claude-haiku-5-5`.
3. **Estimated Savings:** Compare All-Opus vs. Tiered Routing (~61% savings) and note CI stampede protection (`action-trim swarm-init` + `action-trim . --fix`).
4. **Handoff & Verification Order:** Define exact peer-to-peer handoffs ending with an independent `claude-opus-5-6` verifier running `action-trim . --format claude --fail-on warning`.
