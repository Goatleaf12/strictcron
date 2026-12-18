"""Category E: invalid input must fail hard, with position and reason."""

import unittest

from strictcron import CronError, parse


class TestInvalid(unittest.TestCase):
    def assert_invalid(self, expr, fragment=None):
        with self.assertRaises(CronError, msg=repr(expr)) as ctx:
            parse(expr)
        self.assertIsNotNone(ctx.exception.position, repr(expr))
        if fragment:
            self.assertIn(fragment, str(ctx.exception), repr(expr))
        return ctx.exception

    def test_E1_empty(self):
        self.assert_invalid("", "empty")

    def test_E2_whitespace_only(self):
        self.assert_invalid("   ", "empty")

    def test_E3_too_few_fields(self):
        self.assert_invalid("* * * *", "expected 5 fields, got 4")

    def test_E4_six_fields_seconds_not_supported(self):
        self.assert_invalid("* * * * * *", "seconds field is not supported")

    def test_E5_minute_out_of_range(self):
        exc = self.assert_invalid("60 * * * *", "minute value 60 is out of range 0-59")
        self.assertEqual(exc.position, 0)

    def test_E6_hour_out_of_range(self):
        self.assert_invalid("* 24 * * *", "hour value 24")

    def test_E7_day_of_month_zero(self):
        self.assert_invalid("* * 0 * *", "day-of-month value 0")

    def test_E8_day_of_month_32(self):
        self.assert_invalid("* * 32 * *", "day-of-month value 32")

    def test_E9_month_13(self):
        self.assert_invalid("* * * 13 *", "month value 13")

    def test_E10_month_zero(self):
        self.assert_invalid("* * * 0 *", "month value 0")

    def test_E11_day_of_week_8(self):
        self.assert_invalid("* * * * 8", "day-of-week value 8")

    def test_E12_step_zero(self):
        self.assert_invalid("*/0 * * * *", "must not be 0")

    def test_E13_negative_step(self):
        self.assert_invalid("*/-1 * * * *", "must be positive")

    def test_E14_negative_value(self):
        self.assert_invalid("-5 * * * *")

    def test_E15_reversed_range(self):
        self.assert_invalid("5-2 * * * *", "reversed range")

    def test_E15b_reversed_name_range(self):
        self.assert_invalid("0 0 * * FRI-SUN", "reversed range")

    def test_E16_random_letters(self):
        self.assert_invalid("abc * * * *")

    def test_E17_unknown_month_name(self):
        self.assert_invalid("* * * FOO *", "unknown month name")

    def test_E18_unknown_weekday_name(self):
        self.assert_invalid("* * * * FUNDAY")

    def test_E19_full_month_name_rejected(self):
        self.assert_invalid("* * * JANUARY *", "3 letters")

    def test_E20_double_comma(self):
        self.assert_invalid("1,,2 * * * *", "empty element")

    def test_E21_leading_comma(self):
        self.assert_invalid(",1 * * * *", "empty element")

    def test_E22_trailing_comma(self):
        self.assert_invalid("1, * * * *", "empty element")

    def test_E23_range_missing_end(self):
        self.assert_invalid("1- * * * *", "missing its end")

    def test_E25_step_missing(self):
        self.assert_invalid("1/ * * * *", "missing step")

    def test_E26_step_without_base(self):
        self.assert_invalid("/5 * * * *", "missing value")

    def test_E27_double_range(self):
        self.assert_invalid("1-2-3 * * * *")

    def test_E28_double_step(self):
        self.assert_invalid("1/2/3 * * * *")

    def test_E29_double_wildcard(self):
        self.assert_invalid("** * * * *", "misplaced '*'")

    def test_E30_float_rejected(self):
        self.assert_invalid("1.5 * * * *")

    def test_E31_plus_sign_rejected(self):
        self.assert_invalid("+5 * * * *")

    def test_E32_leading_zero_accepted(self):
        self.assertEqual(parse("05 * * * *").minutes, frozenset({5}))

    def test_E33_huge_number_clean_error(self):
        self.assert_invalid("999999999999999999 * * * *", "out of range")

    def test_E33b_absurdly_long_number_clean_error(self):
        self.assert_invalid("9" * 5000 + " * * * *")

    def test_E34_multiline_rejected(self):
        self.assert_invalid("* * * * *\n* * * * *", "single line")

    def test_E35_tabs_accepted_as_separators(self):
        self.assertEqual(parse("0\t0\t*\t*\t*"), parse("0 0 * * *"))

    def test_E36_extra_spaces_accepted(self):
        self.assertEqual(parse("*  *   * * *"), parse("* * * * *"))

    def test_E37_surrounding_space_trimmed(self):
        self.assertEqual(parse("  0 0 * * *  "), parse("0 0 * * *"))

    def test_E38_unicode_rejected_cleanly(self):
        self.assert_invalid("* * * * ☃")
        self.assert_invalid("* * * * *​")  # zero-width space glued to field

    def test_E38b_unicode_digits_rejected(self):
        self.assert_invalid("٥ * * * *")  # Arabic-Indic digit five

    def test_E39_quartz_question_mark(self):
        self.assert_invalid("? * * * *", "Quartz")

    def test_E40_quartz_extensions(self):
        for expr in ("* * * * 5#3", "* * L * *", "* * 15W * *"):
            with self.subTest(expr=expr):
                self.assert_invalid(expr, "Quartz")

    def test_E41_go_cron_every_rejected(self):
        self.assert_invalid("@every 1h", "unknown macro")

    def test_E42_unknown_macro(self):
        self.assert_invalid("@foobar", "unknown macro")

    def test_E43_trailing_garbage(self):
        self.assert_invalid("0 0 * * * extra", "expected 5 fields, got 6")

    def test_E44_very_long_input_rejected_fast(self):
        self.assert_invalid("* " * 5000, "too long")

    def test_E45_step_larger_than_range_accepted(self):
        self.assertEqual(parse("*/999 * * * *").minutes, frozenset({0}))

    def test_E46_step_equal_to_range_size(self):
        self.assertEqual(parse("0-59/60 * * * *").minutes, frozenset({0}))

    def test_E47_step_wider_than_range(self):
        self.assertEqual(parse("1-5/10 * * * *").minutes, frozenset({1}))

    def test_error_render_points_at_character(self):
        exc = self.assert_invalid("0 99 * * *")
        rendered = exc.render()
        self.assertIn("^", rendered)
        caret_line = rendered.splitlines()[-1]
        self.assertEqual(caret_line.index("^"), 2 + exc.position)

    def test_names_in_numeric_fields_rejected(self):
        self.assert_invalid("JAN * * * *", "does not accept names")


if __name__ == "__main__":
    unittest.main()
