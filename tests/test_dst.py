"""Category D: timezones and DST.

Pinned conventions: a nonexistent wall time (spring-forward gap) is
skipped, never shifted; an ambiguous wall time (fall-back overlap)
fires once, at its first occurrence.
"""

import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from strictcron import CronError, matches, next_fire, next_n

NY = "America/New_York"


def local(tz, y, m, d, hh=0, mm=0, fold=0):
    return datetime(y, m, d, hh, mm, tzinfo=ZoneInfo(tz), fold=fold)


class TestDst(unittest.TestCase):
    def test_D1_spring_forward_gap_is_skipped(self):
        # 2026-03-08 02:30 does not exist in New York.
        fire = next_fire("30 2 * * *", local(NY, 2026, 3, 7), tz=NY)
        self.assertEqual(fire, local(NY, 2026, 3, 7, 2, 30))
        fire = next_fire("30 2 * * *", fire, tz=NY)
        self.assertEqual(fire, local(NY, 2026, 3, 9, 2, 30))
        self.assertEqual(fire.utcoffset(), timedelta(hours=-4))  # EDT

    def test_D14_gap_time_is_not_shifted_to_0330(self):
        fires = next_n("30 2 * * *", local(NY, 2026, 3, 7), 3, tz=NY)
        self.assertEqual([(f.day, f.hour, f.minute) for f in fires],
                         [(7, 2, 30), (9, 2, 30), (10, 2, 30)])

    def test_D2_fall_back_overlap_fires_once_first_occurrence(self):
        # 2026-11-01 01:30 happens twice in New York.
        fire = next_fire("30 1 * * *", local(NY, 2026, 10, 31, 2), tz=NY)
        self.assertEqual(fire, local(NY, 2026, 11, 1, 1, 30))
        self.assertEqual(fire.fold, 0)
        self.assertEqual(fire.utcoffset(), timedelta(hours=-4))  # EDT, first
        following = next_fire("30 1 * * *", fire, tz=NY)
        self.assertEqual(following, local(NY, 2026, 11, 2, 1, 30))
        self.assertEqual(following.utcoffset(), timedelta(hours=-5))  # EST

    def test_D3_zone_without_dst_never_shifts(self):
        fires = next_n("0 0 * * *", local("Asia/Jakarta", 2026, 1, 1), 3,
                       tz="Asia/Jakarta")
        self.assertTrue(all(f.utcoffset() == timedelta(hours=7) for f in fires))
        self.assertEqual([f.day for f in fires], [2, 3, 4])

    def test_D4_kathmandu_45_minute_offset(self):
        fire = next_fire("0 0 * * *", local("Asia/Kathmandu", 2026, 1, 1),
                         tz="Asia/Kathmandu")
        self.assertEqual(fire.utcoffset(), timedelta(hours=5, minutes=45))
        self.assertEqual((fire.hour, fire.minute), (0, 0))

    def test_D5_eucla_45_minute_offset(self):
        fire = next_fire("0 0 * * *", local("Australia/Eucla", 2026, 1, 1),
                         tz="Australia/Eucla")
        self.assertEqual(fire.utcoffset(), timedelta(hours=8, minutes=45))

    def test_D6_wall_clock_stays_fixed_across_berlin_transition(self):
        # Berlin springs forward 2026-03-29; 09:00 stays 09:00 local.
        fires = next_n("0 9 * * *", local("Europe/Berlin", 2026, 3, 27), 4,
                       tz="Europe/Berlin")
        self.assertTrue(all(f.hour == 9 for f in fires))
        self.assertEqual(fires[0].utcoffset(), timedelta(hours=1))   # CET
        self.assertEqual(fires[-1].utcoffset(), timedelta(hours=2))  # CEST

    def test_D7_half_hourly_across_fall_back(self):
        # Every 30 minutes through the repeated hour: real elapsed time
        # between consecutive fires stays 30 minutes, and the repeated
        # wall hour produces fires in both passes because the schedule
        # is defined by wall-clock minutes... except the fold=0 rule:
        # 01:00/01:30 fire once (first pass), so one 90-minute real gap
        # appears. Pin exactly that documented behaviour.
        start = local(NY, 2026, 11, 1, 0, 0)
        fires = next_n("*/30 * * * *", start, 8, tz=NY)
        walls = [(f.hour, f.minute) for f in fires]
        self.assertEqual(walls, [(0, 30), (1, 0), (1, 30), (2, 0),
                                 (2, 30), (3, 0), (3, 30), (4, 0)])
        gaps = [(b.astimezone(timezone.utc) - a.astimezone(timezone.utc))
                for a, b in zip(fires, fires[1:])]
        self.assertEqual(gaps[1], timedelta(minutes=30))
        self.assertEqual(gaps[2], timedelta(minutes=90))  # skipped 2nd pass

    def test_D8_southern_hemisphere_dst_auckland(self):
        # Auckland springs forward 2026-09-27 (02:00 -> 03:00).
        fire = next_fire("30 2 * * *", local("Pacific/Auckland", 2026, 9, 26),
                         tz="Pacific/Auckland")
        self.assertEqual(fire.day, 26)
        fire = next_fire("30 2 * * *", fire, tz="Pacific/Auckland")
        self.assertEqual((fire.month, fire.day), (9, 28))  # 27th skipped

    def test_D9_utc_default(self):
        fire = next_fire("0 0 * * *", datetime(2026, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(fire, datetime(2026, 1, 2, tzinfo=timezone.utc))

    def test_D10_leap_day_in_dst_zone(self):
        fire = next_fire("0 0 29 2 *", local(NY, 2025, 3, 1), tz=NY)
        self.assertEqual(fire, local(NY, 2028, 2, 29))
        self.assertEqual(fire.utcoffset(), timedelta(hours=-5))

    def test_D11_reference_in_another_zone_is_converted(self):
        # 2026-01-01 12:00 UTC = 07:00 EST; next 09:00 New York is 14:00 UTC.
        fire = next_fire("0 9 * * *",
                         datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc),
                         tz=NY)
        self.assertEqual(fire.astimezone(timezone.utc),
                         datetime(2026, 1, 1, 14, 0, tzinfo=timezone.utc))

    def test_D12_naive_reference_rejected(self):
        with self.assertRaises(CronError):
            next_fire("0 0 * * *", datetime(2026, 1, 1))

    def test_D13_unknown_timezone_rejected_cleanly(self):
        with self.assertRaises(CronError) as ctx:
            next_fire("0 0 * * *", datetime(2026, 1, 1, tzinfo=timezone.utc),
                      tz="Foo/Bar")
        self.assertIn("unknown timezone", str(ctx.exception))

    def test_matches_agrees_with_next_fire_at_overlap(self):
        first = local(NY, 2026, 11, 1, 1, 30, fold=0)
        second = local(NY, 2026, 11, 1, 1, 30, fold=1)
        self.assertTrue(matches("30 1 * * *", first, tz=NY))
        self.assertFalse(matches("30 1 * * *", second, tz=NY))

    def test_matches_rejects_seconds_and_gap(self):
        self.assertFalse(matches(
            "* * * * *",
            datetime(2026, 1, 1, 0, 0, 30, tzinfo=timezone.utc)))
        gap = local(NY, 2026, 3, 8, 2, 30)  # wall time that never occurs
        self.assertFalse(matches("30 2 * * *", gap, tz=NY))

    def test_reference_inside_second_pass_of_overlap(self):
        # Reference 01:15 EST (second pass, fold=1). The 01:30 fire
        # already happened at its first occurrence, so next is tomorrow.
        # Wall-clock comparison would wrongly return today 01:30 fold=0,
        # an instant in the past.
        after = local(NY, 2026, 11, 1, 1, 15, fold=1)
        fire = next_fire("30 1 * * *", after, tz=NY)
        self.assertEqual(fire, local(NY, 2026, 11, 2, 1, 30))
        self.assertGreater(fire.astimezone(timezone.utc),
                           after.astimezone(timezone.utc))


if __name__ == "__main__":
    unittest.main()
