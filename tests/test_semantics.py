"""Category C: calendar semantics (leap years, month lengths, DOM/DOW)."""

import unittest
from datetime import datetime, timezone

from strictcron import NoFireError, next_fire, next_n

UTC = timezone.utc


def after(y, m, d, hh=0, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=UTC)


class TestCalendarSemantics(unittest.TestCase):
    def test_C1_leap_day_search_crosses_years(self):
        self.assertEqual(next_fire("0 0 29 2 *", after(2025, 3, 1)),
                         after(2028, 2, 29))

    def test_C2_leap_day_strictly_after(self):
        self.assertEqual(next_fire("0 0 29 2 *", after(2024, 2, 29)),
                         after(2028, 2, 29))

    def test_C3_day_31_skips_short_months(self):
        self.assertEqual(next_fire("0 0 31 * *", after(2026, 4, 1)),
                         after(2026, 5, 31))

    def test_C4_april_31_is_impossible(self):
        with self.assertRaises(NoFireError):
            next_fire("0 0 31 4 *", after(2026, 1, 1))

    def test_C5_february_30_is_impossible(self):
        with self.assertRaises(NoFireError):
            next_fire("0 0 30 2 *", after(2026, 1, 1))

    def test_C6_year_2100_is_not_a_leap_year(self):
        self.assertEqual(next_fire("0 0 29 2 *", after(2096, 3, 1)),
                         after(2104, 2, 29))

    def test_C7_new_year_strictly_after(self):
        self.assertEqual(next_fire("0 0 1 1 *", after(2026, 1, 1)),
                         after(2027, 1, 1))

    def test_C8_dom_dow_posix_or_rule(self):
        # 2026-12-19 is a Saturday. DOM=15 OR Friday: next is Fri 25th,
        # then Fri Jan 1st, then Fri Jan 8th, then Fri Jan 15th (both).
        fires = next_n("0 0 15 * 5", after(2026, 12, 19), 4)
        self.assertEqual(fires, [after(2026, 12, 25), after(2027, 1, 1),
                                 after(2027, 1, 8), after(2027, 1, 15)])

    def test_C9_dom_only_when_dow_is_wildcard(self):
        self.assertEqual(next_fire("0 0 15 * *", after(2026, 12, 19)),
                         after(2027, 1, 15))

    def test_C10_dow_only_when_dom_is_wildcard(self):
        self.assertEqual(next_fire("0 0 * * 5", after(2026, 12, 19)),
                         after(2026, 12, 25))

    def test_C11_stepped_dom_counts_as_restricted(self):
        # */2 on day-of-month = odd days, restricted, so OR applies:
        # from Sat 2026-12-19 00:00, next is Sun 20th? No: 20 is even
        # and not Friday; Mon 21st is odd -> fires.
        self.assertEqual(next_fire("0 0 */2 * 5", after(2026, 12, 19)),
                         after(2026, 12, 21))

    def test_C12_full_dom_range_still_triggers_or_rule(self):
        # 1-31 is restricted text, so every day matches via DOM.
        self.assertEqual(next_fire("0 0 1-31 * 5", after(2026, 12, 19)),
                         after(2026, 12, 20))

    def test_C13_day_31_only_in_long_months(self):
        fires = next_n("0 0 31 1,3,5,7,8,10,12 *", after(2026, 1, 1), 3)
        self.assertEqual(fires, [after(2026, 1, 31), after(2026, 3, 31),
                                 after(2026, 5, 31)])

    def test_C14_end_of_year_strictly_after(self):
        self.assertEqual(
            next_fire("59 23 31 12 *", after(2026, 12, 31, 23, 59)),
            after(2027, 12, 31, 23, 59),
        )

    def test_C15_month_rollover(self):
        self.assertEqual(next_fire("0 0 1 * *", after(2026, 1, 31)),
                         after(2026, 2, 1))

    def test_C16_non_leap_february(self):
        self.assertEqual(next_fire("0 12 * * *", after(2026, 2, 28)),
                         after(2026, 2, 28, 12))

    def test_C17_leap_february(self):
        self.assertEqual(next_fire("0 12 * * *", after(2024, 2, 28, 13)),
                         after(2024, 2, 29, 12))

    def test_weekday_of_known_date(self):
        # 2026-12-25 is a Friday; asking for Fridays from the 24th.
        self.assertEqual(next_fire("0 0 * * FRI", after(2026, 12, 24)),
                         after(2026, 12, 25))


if __name__ == "__main__":
    unittest.main()
