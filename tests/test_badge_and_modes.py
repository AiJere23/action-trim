"""Unit tests for SVG badges, Before->After scorecards, CO2 math, and Claude companion modes."""

from __future__ import annotations

import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from action_trim.badge import (
    estimate_co2_grams,
    generate_badge_svg,
    generate_scorecard_svg,
)
from action_trim.claude_rules import (
    CLAUDE_MODEL_HAIKU,
    CLAUDE_MODEL_OPUS,
    CLAUDE_MODEL_SONNET,
)
from action_trim.claude_setup import install_claude_integration

REPO_ROOT = Path(__file__).resolve().parent.parent


class BadgeAndCo2Tests(unittest.TestCase):
    def test_estimate_co2_grams_math_and_bounds(self) -> None:
        self.assertEqual(estimate_co2_grams(0), 0)
        self.assertEqual(estimate_co2_grams(-50), 0)
        self.assertEqual(estimate_co2_grams(100), 180)
        self.assertEqual(estimate_co2_grams(590), 1062)

    def test_generate_badge_svg_valid_xml_and_color_tiers(self) -> None:
        emerald_svg = generate_badge_svg(100, "A+")
        amber_svg = generate_badge_svg(74, "C")
        red_svg = generate_badge_svg(25, "F", label="CI & Claude")

        for svg in (emerald_svg, amber_svg, red_svg):
            root = ET.fromstring(svg)
            self.assertTrue(root.tag.endswith("svg"))

        self.assertIn("#059669", emerald_svg)
        self.assertIn("A+ 100/100", emerald_svg)
        self.assertIn("#D97706", amber_svg)
        self.assertIn("C 74/100", amber_svg)
        self.assertIn("#DC2626", red_svg)
        self.assertIn("CI &amp; Claude", red_svg)
        self.assertIn("F 25/100", red_svg)

    def test_generate_scorecard_svg_valid_xml_and_contents(self) -> None:
        svg = generate_scorecard_svg(
            before_score=25,
            before_grade="F",
            after_score=90,
            after_grade="A",
            fixed_count=17,
            total_count=21,
            minutes_saved=590,
            repo_name="acme/web & api <ci>",
        )
        root = ET.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertEqual(root.attrib.get("width"), "800")
        self.assertEqual(root.attrib.get("height"), "420")

        self.assertIn("#FAF9F5", svg)
        self.assertIn("#D97757", svg)
        self.assertIn("#059669", svg)
        self.assertIn("+65 pts", svg)
        self.assertIn("17/21 issues", svg)
        self.assertIn("~590 min/mo", svg)
        self.assertIn("1,062 g CO2/mo", svg)
        self.assertIn("acme/web &amp; api &lt;ci&gt;", svg)

    def test_demo_embedded_svgs_exist_and_parse_as_valid_xml(self) -> None:
        badge_path = REPO_ROOT / "demo" / "ci-badge.svg"
        card_path = REPO_ROOT / "demo" / "ci-scorecard.svg"
        self.assertTrue(badge_path.is_file(), f"Missing {badge_path}")
        self.assertTrue(card_path.is_file(), f"Missing {card_path}")

        badge_text = badge_path.read_text(encoding="utf-8")
        card_text = card_path.read_text(encoding="utf-8")

        ET.fromstring(badge_text)
        ET.fromstring(card_text)

        self.assertIn("A+ 100/100", badge_text)
        self.assertIn("#059669", badge_text)
        self.assertIn("sample-repo", card_text)
        self.assertIn("16/21 issues", card_text)
        self.assertIn("~590 min/mo", card_text)
        self.assertIn("+61 pts", card_text)


class ClaudeModesAndSetupTests(unittest.TestCase):
    def test_install_claude_integration_installs_all_modes_and_preserves_settings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            settings = root / ".claude" / "settings.json"
            settings.parent.mkdir(parents=True)
            settings.write_text(json.dumps({"userPref": "keep"}), encoding="utf-8")

            installed = install_claude_integration(root)
            expected_rel = {
                ".claude/skills/optimize-ci/SKILL.md",
                ".claude/settings.json",
                ".claude/skills/ci-roast/SKILL.md",
                ".claude/commands/ci-roast.md",
                ".claude/skills/swarm-planner/SKILL.md",
                ".claude/commands/swarm-planner.md",
                ".claude/commands/pr-budget.md",
            }
            actual_rel = {p.relative_to(root.resolve()).as_posix() for p in installed}
            self.assertEqual(actual_rel, expected_rel)

            for path in installed:
                self.assertTrue(path.is_file(), f"Expected file: {path}")

            roast_skill = (root / ".claude/skills/ci-roast/SKILL.md").read_text(encoding="utf-8")
            self.assertIn("name: ci-roast", roast_skill)
            self.assertIn("--format claude", roast_skill)
            self.assertIn("action-trim . --fix", roast_skill)

            planner_skill = (root / ".claude/skills/swarm-planner/SKILL.md").read_text(encoding="utf-8")
            self.assertIn("name: swarm-planner", planner_skill)
            self.assertIn(CLAUDE_MODEL_OPUS, planner_skill)
            self.assertIn(CLAUDE_MODEL_SONNET, planner_skill)
            self.assertIn(CLAUDE_MODEL_HAIKU, planner_skill)

            pr_budget = (root / ".claude/commands/pr-budget.md").read_text(encoding="utf-8")
            self.assertIn(CLAUDE_MODEL_SONNET, pr_budget)
            self.assertIn("1.8 g CO2/min", pr_budget)

            merged = json.loads(settings.read_text(encoding="utf-8"))
            self.assertEqual(merged["userPref"], "keep")
            self.assertEqual(len(merged["hooks"]["PostToolUse"]), 1)

            # Second run is 100% idempotent
            install_claude_integration(root)
            merged_again = json.loads(settings.read_text(encoding="utf-8"))
            self.assertEqual(len(merged_again["hooks"]["PostToolUse"]), 1)

    def test_repo_includes_companion_claude_commands_and_skills(self) -> None:
        required = [
            REPO_ROOT / ".claude/commands/ci-roast.md",
            REPO_ROOT / ".claude/skills/ci-roast/SKILL.md",
            REPO_ROOT / ".claude/commands/swarm-planner.md",
            REPO_ROOT / ".claude/skills/swarm-planner/SKILL.md",
            REPO_ROOT / ".claude/commands/pr-budget.md",
        ]
        for path in required:
            self.assertTrue(path.is_file(), f"Missing repo mode file: {path}")


if __name__ == "__main__":
    unittest.main()
