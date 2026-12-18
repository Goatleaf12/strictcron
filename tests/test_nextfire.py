"""Category F: next-fire behaviour (strictly after, bounds, iteration)."""

import time
import unittest
from datetime import datetime, timedelta, timezone

from strictcron import CronError, NoFireError, next_fire, next_n, parse

UTC = timezone.utc


def at(y=2026, m=1, d=1, hh=0, mm=0, ss=0, us=0):
    return datetime(y, m, d, hh, mm, ss, us, tzinfo=UTC)


class TestNextFire(unittest.TestCase):
    def test_F1_strictly_after(self):
        self.assertEqual(next_fire("* * * * *", at()), at(mm=1))

    def test_F2_exactly_on_fire_time_moves_to_next(self):
        self.assertEqual(next_fire("0 0 * * *", at()), at(d=2))

    def test_F3_reference_with_seconds(self):
        self.assertEqual(next_fire("0 0 * * *", at(ss=30)), at(d=2))

    def test_F4_seconds_round_up_to_next_minute(self):
        self.assertEqual(next_fire("* * * * *", at(ss=30)), at(mm=1))

    def test_F5_microseconds(self):
        self.assertEqual(next_fire("* * * * *", at(us=1)), at(mm=1))

    def test_F6_four_year_search_is_fast(self):
        start = time.perf_counter()
        fire = next_fire("0 0 29 2 *", at(2025, 3, 1))
        elapsed = time.perf_counter() - start
        self.assertEqual(fire, at(2028, 2, 29))
        self.assertLess(elapsed, 1.0)

    def test_F7_impossible_schedule_stops_at_horizon(self):
        start = time.perf_counter()
        with self.assertRaises(NoFireError):
            next_fire("0 0 31 4 *", at())
        self.assertLess(time.perf_counter() - start, 1.0)

    def test_F8_next_n_strictly_increasing_no_duplicates(self):
        fires = next_n("*/7 * * * *", at(), 200)
        self.assertEqual(len(fires), 200)
        self.assertTrue(all(b > a for a, b in zip(fires, fires[1:])))
        self.assertEqual(len(set(fires)), 200)

    def test_F9_next_n_zero_and_negative(self):
        self.assertEqual(next_n("* * * * *", at(), 0), [])
        with self.assertRaises(ValueError):
            next_n("* * * * *", at(), -1)
        with self.assertRaises(TypeError):
            next_n("* * * * *", at(), 2.5)

    def test_F10_next_n_impossible_schedule(self):
        with self.assertRaises(NoFireError):
            next_n("0 0 31 4 *", at(), 3)

    def test_F11_beyond_datetime_max_is_clean_error(self):
        with self.assertRaises(NoFireError):
            next_fire("0 0 * * *", at(9999, 12, 31, 23))

    def test_F12_year_one_works(self):
        fire = next_fire("0 0 1 1 *", at(1, 1, 1))
        self.assertEqual(fire, at(2, 1, 1))

    def test_F13_iteration_is_monotonic(self):
        cursor = at()
        for _ in range(50):
            following = next_fire("17 3 * * 2", cursor)
            self.assertGreater(following, cursor)
            cursor = following

    def test_F14_almost_a_year_ahead(self):
        self.assertEqual(next_fire("59 23 31 12 *", at()),
                         at(2026, 12, 31, 23, 59))

    def test_parsed_schedule_object_accepted(self):
        self.assertEqual(next_fire(parse("0 12 * * *"), at()), at(hh=12))

    def test_bad_reference_types(self):
        with self.assertRaises(TypeError):
            next_fire("* * * * *", None)
        with self.assertRaises(TypeError):
            next_fire("* * * * *", "2026-01-01")
        with self.assertRaises(CronError):
            next_fire("* * * * *", datetime(2026, 1, 1))  # naive

    def test_every_minute_for_a_day(self):
        fires = next_n("* * * * *", at(), 1440)
        self.assertEqual(fires[-1], at(d=2))
        self.assertTrue(all(b - a == timedelta(minutes=1)
                            for a, b in zip(fires, fires[1:])))


if __name__ == "__main__":
    unittest.main()
