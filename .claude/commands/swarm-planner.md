---
description: Split any task into a conflict-free tiered Claude 5.6/5.5 multi-agent swarm plan (~61% lower API spend + zero CI stampedes).
---

Follow `.claude/skills/swarm-planner/SKILL.md` to decompose this task into a parallel multi-agent swarm plan:

Task: $ARGUMENTS

Produce:
1. A crisp **Agent Roster & Disjoint File Ownership** table routing roles to `claude-opus-5-6` (coordinator/verifier), `claude-sonnet-5-6` (parallel coding/test workers), `claude-haiku-5-5` (monitor/triage/log-filter), and optionally `claude-fable-5-2` (deep migrations).
2. A **Cost & CI Stampede Protection** summary (referencing `action-trim swarm-init` and `action-trim . --format claude` for ~61% API savings and ~72% fewer wasted CI minutes).
3. Ready-to-paste per-worker briefs with clear "done" criteria and handoff order.
