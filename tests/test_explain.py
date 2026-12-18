"""Category G: the plain-English explainer."""

import unittest

from strictcron import CronError, explain, parse


class TestExplain(unittest.TestCase):
    def test_G1_every_minute(self):
        self.assertEqual(explain("* * * * *"), "Every minute.")

    def test_G2_daily(self):
        self.assertIn("00:00", explain("0 0 * * *"))
        self.assertIn("every day", explain("0 0 * * *"))

    def test_G3_monthly(self):
        text = explain("30 4 1 * *")
        self.assertIn("04:30", text)
        self.assertIn("day 1", text)

    def test_G4_step(self):
        self.assertIn("Every 15 minutes", explain("*/15 * * * *"))

    def test_G5_range_and_weekdays(self):
        text = explain("0 9-17 * * MON-FRI")
        self.assertIn("09:00", text)
        self.assertIn("17:00", text)
        self.assertIn("Monday", text)
        self.assertIn("Friday", text)

    def test_G6_or_rule_is_spelled_out(self):
        text = explain("0 0 15 * 5")
        self.assertIn(" or ", text)
        self.assertIn("Friday", text)
        self.assertIn("day 15", text)

    def test_G7_leap_day(self):
        text = explain("0 0 29 2 *")
        self.assertIn("29", text)
        self.assertIn("February", text)

    def test_G8_macro_explained_from_expansion(self):
        text = explain("@weekly")
        self.assertIn("Sunday", text)
        self.assertIn("00:00", text)

    def test_G9_impossible_schedule_still_explains(self):
        text = explain("0 0 31 4 *")
        self.assertIn("31", text)
        self.assertIn("April", text)

    def test_G10_invalid_input_same_error_as_parser(self):
        with self.assertRaises(CronError):
            explain("99 * * * *")

    def test_explain_accepts_parsed_schedule(self):
        self.assertEqual(explain(parse("0 0 * * *")), explain("0 0 * * *"))

    def test_explain_never_crashes_on_valid_input(self):
        for expr in ("*/7 3-5 1,15 JAN,MAR MON,WED,FRI", "5/15 * * * *",
                     "0 0 * * 0", "59 23 31 12 6", "@hourly"):
            with self.subTest(expr=expr):
                self.assertTrue(explain(expr).endswith("."))


if __name__ == "__main__":
    unittest.main()
