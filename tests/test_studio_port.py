import contextlib
import io
import unittest

from action_trim.cli import _build_studio_parser


class StudioPortTests(unittest.TestCase):
    def test_port_boundaries_without_starting_a_server(self):
        parser = _build_studio_parser()
        self.assertEqual(parser.parse_args([]).port, 8765)
        for value in (0, 65535):
            self.assertEqual(parser.parse_args(["--port", str(value)]).port, value)
        for value in ("-1", "65536"):
            with self.subTest(value=value), contextlib.redirect_stderr(io.StringIO()) as errors:
                with self.assertRaises(SystemExit) as error:
                    parser.parse_args(["--port", value])
                self.assertEqual(error.exception.code, 2)
                self.assertIn("between 0 and 65535", errors.getvalue())
