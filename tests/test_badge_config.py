import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from action_trim.cli import main


class BadgeConfigTests(unittest.TestCase):
    def test_combines_ignores_and_stops_on_invalid_config(self) -> None:
        with TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            root = Path(directory)
            config = root / ".action-trim.toml"
            config.write_text('ignore = ["AT005"]', encoding="utf-8")
            output = root / "badge.svg"
            args = ["badge", directory, "--ignore", "AT007", "--out", str(output)]
            from action_trim.engine import audit_path

            with patch("action_trim.cli.audit_path", wraps=audit_path) as audit:
                self.assertEqual(main(args), 0)
                self.assertEqual(audit.call_args.kwargs["ignore_ids"], {"AT005", "AT007"})
            output.unlink()
            config.write_text('ignore = 5', encoding="utf-8")
            with redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(main(args), 2)
            self.assertIn("invalid configuration", errors.getvalue())
            self.assertFalse(output.exists())
