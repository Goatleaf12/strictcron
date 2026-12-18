"""The CLI: one command to run, positioned errors, no tracebacks."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout

from strictcron.__main__ import main


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestCli(unittest.TestCase):
    def test_valid_expression_lists_fires(self):
        code, out, _ = run(["*/15 * * * *", "--next", "3",
                            "--tz", "Asia/Jakarta",
                            "--after", "2026-12-19T01:00:00+07:00"])
        self.assertEqual(code, 0)
        self.assertIn("Every 15 minutes", out)
        self.assertIn("2026-12-19T01:15:00+07:00", out)

    def test_invalid_expression_exit_2_with_caret_no_traceback(self):
        code, _, err = run(["61 * * * *"])
        self.assertEqual(code, 2)
        self.assertIn("position 0", err)
        self.assertIn("^", err)
        self.assertNotIn("Traceback", err)

    def test_impossible_schedule_exit_1(self):
        code, out, err = run(["0 0 31 4 *", "--after", "2026-01-01T00:00:00Z"])
        self.assertEqual(code, 1)
        self.assertIn("April", out)       # explanation still printed
        self.assertIn("no fire time", err)

    def test_explain_only(self):
        code, out, _ = run(["0 0 15 * 5", "--explain-only"])
        self.assertEqual(code, 0)
        self.assertIn(" or ", out)
        self.assertEqual(len(out.strip().splitlines()), 1)

    def test_naive_after_rejected(self):
        code, _, err = run(["0 0 * * *", "--after", "2026-01-01T00:00:00"])
        self.assertEqual(code, 2)
        self.assertIn("offset", err)

    def test_unknown_timezone_rejected(self):
        code, _, err = run(["0 0 * * *", "--tz", "Foo/Bar"])
        self.assertEqual(code, 2)
        self.assertIn("unknown timezone", err)


if __name__ == "__main__":
    unittest.main()
