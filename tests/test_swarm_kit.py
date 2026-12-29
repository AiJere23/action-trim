"""Unit tests for the multi-agent swarm kit (`src/action_trim/swarm_kit.py`)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from action_trim.claude_rules import (
    CLAUDE_MODEL_FABLE,
    CLAUDE_MODEL_HAIKU,
    CLAUDE_MODEL_OPUS,
    CLAUDE_MODEL_SONNET,
)
from action_trim.swarm_kit import (
    SWARM_MODEL_ROLES,
    estimate_swarm_savings,
    install_swarm_kit,
)


class SwarmModelRolesTests(unittest.TestCase):
    def test_verified_dec_2026_roles_and_models(self) -> None:
        expected = {
            "coordinator": CLAUDE_MODEL_OPUS,
            "architect": CLAUDE_MODEL_OPUS,
            "verifier": CLAUDE_MODEL_OPUS,
            "worker": CLAUDE_MODEL_SONNET,
            "monitor": CLAUDE_MODEL_HAIKU,
            "triage": CLAUDE_MODEL_HAIKU,
            "log-filter": CLAUDE_MODEL_HAIKU,
            "migration": CLAUDE_MODEL_FABLE,
        }
        self.assertEqual(set(SWARM_MODEL_ROLES.keys()), set(expected.keys()))
        for role, model_id in expected.items():
            entry = SWARM_MODEL_ROLES[role]
            self.assertEqual(entry["model"], model_id)
            self.assertGreater(entry["input_per_1m_usd"], 0)
            self.assertGreater(entry["output_per_1m_usd"], 0)
            self.assertEqual(entry["context_window"], "1M")


class EstimateSwarmSavingsTests(unittest.TestCase):
    def test_default_5_worker_swarm_savings_ranges(self) -> None:
        stats = estimate_swarm_savings()
        ci = stats["ci_stampede"]
        routing = stats["model_routing"]

        self.assertEqual(ci["total_pushes"], 20)
        self.assertEqual(ci["ci_runs_cancelled"], 15)
        self.assertEqual(ci["unoptimized_ci_minutes"], 160)
        self.assertLess(ci["optimized_ci_minutes"], ci["unoptimized_ci_minutes"])
        self.assertGreater(ci["ci_minutes_saved"], 80)
        self.assertGreaterEqual(ci["ci_minutes_saved_pct"], 60)

        self.assertGreater(routing["all_opus_usd_per_session"], routing["tiered_usd_per_session"])
        self.assertGreaterEqual(routing["api_cost_saved_pct"], 58)
        self.assertLessEqual(routing["api_cost_saved_pct"], 68)
        self.assertGreater(routing["monthly_api_usd_saved"], 200.0)

    def test_edge_case_minimal_inputs_and_monotonic_scaling(self) -> None:
        minimal = estimate_swarm_savings(workers=0, pushes_per_worker=0, avg_job_min=0)
        self.assertEqual(minimal["inputs"]["workers"], 1)
        self.assertEqual(minimal["inputs"]["pushes_per_worker"], 1)
        self.assertEqual(minimal["ci_stampede"]["ci_runs_cancelled"], 0)
        self.assertGreaterEqual(minimal["ci_stampede"]["ci_minutes_saved"], 0)

        small = estimate_swarm_savings(workers=2, pushes_per_worker=3, avg_job_min=6)
        large = estimate_swarm_savings(workers=10, pushes_per_worker=5, avg_job_min=10)
        self.assertGreater(
            large["ci_stampede"]["ci_minutes_saved"],
            small["ci_stampede"]["ci_minutes_saved"],
        )
        self.assertGreater(
            large["model_routing"]["api_usd_saved_per_session"],
            small["model_routing"]["api_usd_saved_per_session"],
        )


class InstallSwarmKitTests(unittest.TestCase):
    def test_install_fresh_valid_json_and_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Pre-existing sibling file must remain untouched
            settings_path = root / ".claude" / "settings.json"
            settings_path.parent.mkdir(parents=True)
            settings_path.write_text('{"keep": true}\n', encoding="utf-8")

            created = install_swarm_kit(root)
            self.assertEqual(len(created), 4)
            models_json, skill_md, verifier_md, triage_md = created

            for path in created:
                self.assertTrue(path.is_file(), f"Expected file to exist: {path}")

            # Validate `.claude/swarm-models.json`
            payload = json.loads(models_json.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "1.0")
            self.assertEqual(payload["roles"]["coordinator"]["model"], CLAUDE_MODEL_OPUS)
            self.assertEqual(payload["roles"]["worker"]["model"], CLAUDE_MODEL_SONNET)
            self.assertEqual(payload["roles"]["monitor"]["model"], CLAUDE_MODEL_HAIKU)
            self.assertEqual(payload["roles"]["migration"]["model"], CLAUDE_MODEL_FABLE)
            self.assertIn("AT016", payload["ci_guardrails"]["required_rules"])

            # Validate skill & agent templates
            skill_text = skill_md.read_text(encoding="utf-8")
            self.assertIn("name: swarm-ci", skill_text)
            self.assertIn("--format claude", skill_text)
            self.assertIn(CLAUDE_MODEL_OPUS, skill_text)
            self.assertIn(CLAUDE_MODEL_SONNET, skill_text)
            self.assertIn(CLAUDE_MODEL_HAIKU, skill_text)

            verifier_text = verifier_md.read_text(encoding="utf-8")
            self.assertIn("name: ci-verifier", verifier_text)
            self.assertIn(f"model: {CLAUDE_MODEL_OPUS}", verifier_text)

            triage_text = triage_md.read_text(encoding="utf-8")
            self.assertIn("name: ci-triage", triage_text)
            self.assertIn(f"model: {CLAUDE_MODEL_HAIKU}", triage_text)

            # Sibling `.claude/settings.json` untouched
            self.assertEqual(json.loads(settings_path.read_text(encoding="utf-8")), {"keep": True})

            # Idempotency check: second run yields byte-for-byte identical contents
            first_contents = {p: p.read_text(encoding="utf-8") for p in created}
            created_again = install_swarm_kit(root)
            self.assertEqual(created_again, created)
            for p in created_again:
                self.assertEqual(p.read_text(encoding="utf-8"), first_contents[p])


if __name__ == "__main__":
    unittest.main()
