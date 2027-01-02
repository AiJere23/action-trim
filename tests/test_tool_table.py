import tempfile
import unittest
from pathlib import Path

from action_trim import config


@unittest.skipIf(config.tomllib is None, "requires the full TOML reader")
class ToolTableTests(unittest.TestCase):
    def test_invalid_tool_parent_is_a_configuration_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "pyproject.toml"
            for value in ('"text"', '[]', 'false'):
                with self.subTest(value=value):
                    project.write_text(f"tool = {value}\n", encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "tool must be a table"):
                        config.load_config(root)

            project.write_text('[tool.action-trim]\nfail_on = "info"\n', encoding="utf-8")
            self.assertEqual(config.load_config(root)["fail_on"], "info")
