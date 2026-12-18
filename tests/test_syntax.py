"""Categories A (basic syntax) and B (names and macros) of the test plan."""

import unittest

from strictcron import CronError, parse


class TestBasicSyntax(unittest.TestCase):
    def test_A1_every_minute(self):
        s = parse("* * * * *")
        self.assertEqual(s.minutes, frozenset(range(60)))
        self.assertEqual(s.hours, frozenset(range(24)))

    def test_A2_daily_midnight(self):
        s = parse("0 0 * * *")
        self.assertEqual((s.minutes, s.hours), (frozenset({0}), frozenset({0})))

    def test_A3_single_values(self):
        s = parse("30 4 1 * *")
        self.assertEqual(s.minutes, frozenset({30}))
        self.assertEqual(s.days_of_month, frozenset({1}))

    def test_A4_list(self):
        self.assertEqual(parse("0,15,30,45 * * * *").minutes,
                         frozenset({0, 15, 30, 45}))

    def test_A5_range(self):
        self.assertEqual(parse("0 9-17 * * *").hours, frozenset(range(9, 18)))

    def test_A6_step_on_wildcard(self):
        self.assertEqual(parse("*/15 * * * *").minutes,
                         frozenset({0, 15, 30, 45}))

    def test_A7_step_on_range(self):
        self.assertEqual(parse("0-30/10 * * * *").minutes,
                         frozenset({0, 10, 20, 30}))

    def test_A8_step_from_value(self):
        self.assertEqual(parse("5/15 * * * *").minutes,
                         frozenset({5, 20, 35, 50}))

    def test_A9_dom_list(self):
        self.assertEqual(parse("0 0 1,15 * *").days_of_month, frozenset({1, 15}))

    def test_A10_month_list(self):
        self.assertEqual(parse("0 0 * 1,6 *").months, frozenset({1, 6}))

    def test_A11_weekday_range(self):
        self.assertEqual(parse("0 0 * * 1-5").days_of_week,
                         frozenset({1, 2, 3, 4, 5}))

    def test_A12_zero_and_seven_are_both_sunday(self):
        self.assertEqual(parse("0 0 * * 0"), parse("0 0 * * 7"))
        self.assertEqual(parse("0 0 * * 7").days_of_week, frozenset({0}))

    def test_A13_range_touching_seven(self):
        self.assertEqual(parse("0 0 * * 5-7").days_of_week, frozenset({5, 6, 0}))

    def test_A14_step_one_is_everything(self):
        self.assertEqual(parse("*/1 * * * *").minutes, frozenset(range(60)))

    def test_A15_full_range_is_everything(self):
        self.assertEqual(parse("0-59 * * * *").minutes, frozenset(range(60)))

    def test_A16_full_dom_range(self):
        s = parse("0 0 1-31 * *")
        self.assertEqual(s.days_of_month, frozenset(range(1, 32)))
        self.assertTrue(s.dom_restricted)  # full range is still restricted

    def test_A17_duplicate_list_values_deduplicated(self):
        self.assertEqual(parse("15,15,15 * * * *").minutes, frozenset({15}))

    def test_A18_unsorted_list_normalised(self):
        self.assertEqual(parse("30,10,20 * * * *").minutes,
                         frozenset({10, 20, 30}))

    def test_A19_single_value_range(self):
        self.assertEqual(parse("0 0 * * 7-7").days_of_week, frozenset({0}))

    def test_A20_all_maximum_values(self):
        s = parse("59 23 31 12 6")
        self.assertEqual(
            (s.minutes, s.hours, s.days_of_month, s.months, s.days_of_week),
            (frozenset({59}), frozenset({23}), frozenset({31}),
             frozenset({12}), frozenset({6})),
        )

    def test_mixed_list_of_ranges_and_steps(self):
        self.assertEqual(parse("0,10-20/5,45 * * * *").minutes,
                         frozenset({0, 10, 15, 20, 45}))


class TestNamesAndMacros(unittest.TestCase):
    def test_B1_month_name(self):
        self.assertEqual(parse("0 0 * JAN *").months, frozenset({1}))

    def test_B2_B3_month_name_case_insensitive(self):
        for expr in ("0 0 * jan *", "0 0 * JaN *"):
            with self.subTest(expr=expr):
                self.assertEqual(parse(expr).months, frozenset({1}))

    def test_B4_month_name_range(self):
        self.assertEqual(parse("0 0 * JAN-MAR *").months, frozenset({1, 2, 3}))

    def test_B5_weekday_name(self):
        self.assertEqual(parse("0 0 * * MON").days_of_week, frozenset({1}))

    def test_B6_weekday_name_range(self):
        self.assertEqual(parse("0 0 * * MON-FRI").days_of_week,
                         frozenset({1, 2, 3, 4, 5}))

    def test_B7_weekday_name_lowercase(self):
        self.assertEqual(parse("0 0 * * sun").days_of_week, frozenset({0}))

    def test_B8_month_name_list(self):
        self.assertEqual(parse("0 0 * JAN,JUL *").months, frozenset({1, 7}))

    def test_B9_step_on_name_range(self):
        self.assertEqual(parse("0 0 * JAN-DEC/2 *").months,
                         frozenset({1, 3, 5, 7, 9, 11}))

    def test_B10_weekend_names(self):
        self.assertEqual(parse("0 0 * * SAT,SUN").days_of_week, frozenset({6, 0}))

    def test_B11_yearly_macros(self):
        self.assertEqual(parse("@yearly"), parse("0 0 1 1 *"))
        self.assertEqual(parse("@annually"), parse("0 0 1 1 *"))

    def test_B12_monthly_macro(self):
        self.assertEqual(parse("@monthly"), parse("0 0 1 * *"))

    def test_B13_weekly_macro(self):
        self.assertEqual(parse("@weekly"), parse("0 0 * * 0"))

    def test_B14_daily_macros(self):
        self.assertEqual(parse("@daily"), parse("0 0 * * *"))
        self.assertEqual(parse("@midnight"), parse("0 0 * * *"))

    def test_B15_hourly_macro(self):
        self.assertEqual(parse("@hourly"), parse("0 * * * *"))

    def test_B16_reboot_rejected(self):
        with self.assertRaises(CronError) as ctx:
            parse("@reboot")
        self.assertIn("no calendar schedule", str(ctx.exception))

    def test_B17_macro_case_insensitive(self):
        self.assertEqual(parse("@DAILY"), parse("@daily"))

    def test_B18_macro_with_extra_fields_rejected(self):
        with self.assertRaises(CronError):
            parse("@daily extra")


if __name__ == "__main__":
    unittest.main()
