import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from action_trim.cli import main
from action_trim.config import load_config


class ConfigTests(unittest.TestCase):
    def test_sources_and_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text('[project]\nname="example"\n[tool.action-trim]\nignore=["AT005"]\nfail_on="warning"\n')
            self.assertEqual(load_config(root), {"ignore": ["AT005"], "fail_on": "warning"})
            config = root / ".action-trim.toml"
            config.write_text('ignore = [\n "AT007", # test\n]\nfail_on = "none"\n')
            self.assertEqual(load_config(root), {"ignore": ["AT007"], "fail_on": "none"})
            with patch("action_trim.config.tomllib", None):
                self.assertEqual(load_config(root), {"ignore": ["AT007"], "fail_on": "none"})
                config.unlink()
                self.assertEqual(load_config(root), {"ignore": ["AT005"], "fail_on": "warning"})

    def test_cli_threshold_override_and_bad_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ci.yml").write_text("jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hello\n")
            config = root / ".action-trim.toml"
            config.write_text('fail_on="warning"\n')
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(root)]), 1)
                self.assertEqual(main([str(root), "--fail-on", "none"]), 0)
                config.write_text('ignore="AT002"\n')
                self.assertEqual(main([str(root)]), 2)
