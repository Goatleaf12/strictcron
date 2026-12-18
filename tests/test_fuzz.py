"""Category H: fuzz / hostile input.

Deterministic (fixed seed) so the suite is reproducible. The invariant:
every input either parses or raises CronError -- never any other
exception, never a hang. Anything that parses must round-trip through
its canonical form and produce a next fire strictly after the reference
(or a clean NoFireError).
"""

import random
import string
import unittest
from datetime import datetime, timezone

from strictcron import CronError, NoFireError, explain, next_fire, parse

SEED = 20261219
REFERENCE = datetime(2026, 12, 19, tzinfo=timezone.utc)
ALPHABET = "0123456789*,-/@JANFEBMON "


def check_invariants(testcase, expr, deep=False):
    try:
        schedule = parse(expr)
    except CronError:
        return None
    # Round trip: canonical form parses to the identical schedule.
    testcase.assertEqual(parse(schedule.canonical()), schedule)
    testcase.assertTrue(explain(schedule))
    if deep:
        try:
            fire = next_fire(schedule, REFERENCE)
        except NoFireError:
            return schedule
        testcase.assertGreater(fire, REFERENCE)
    return schedule


class TestFuzz(unittest.TestCase):
    def test_H1_random_strings_from_cron_alphabet(self):
        rng = random.Random(SEED)
        parsed = 0
        fragments = ["*", "0", "59", "*/15", "1-5", "JAN", "MON",
                     "0,30", "5/10", "7", "31", "12"]
        for i in range(10_000):
            if i % 2:
                # Structured fuzz: plausible fields, often valid, so the
                # success path and round trip get exercised hard.
                expr = " ".join(rng.choice(fragments) for _ in range(5))
            else:
                expr = "".join(rng.choice(ALPHABET)
                               for _ in range(rng.randrange(0, 30)))
            if check_invariants(self, expr, deep=(i % 50 == 0)):
                parsed += 1
        # The fuzzer must actually reach the parser's success path.
        self.assertGreater(parsed, 100)

    def test_H2_mutations_of_valid_expressions(self):
        rng = random.Random(SEED + 1)
        seeds = ["*/15 9-17 * * MON-FRI", "0 0 29 2 *", "30 4 1,15 JAN,JUL *",
                 "@daily", "5/15 0-23/2 * * 0"]
        for i in range(10_000):
            expr = list(rng.choice(seeds))
            for _ in range(rng.randrange(1, 4)):
                if not expr:
                    break
                op = rng.randrange(3)
                pos = rng.randrange(len(expr))
                if op == 0:
                    del expr[pos]
                elif op == 1:
                    expr[pos] = rng.choice(ALPHABET)
                else:
                    expr.insert(pos, rng.choice(ALPHABET))
            check_invariants(self, "".join(expr), deep=(i % 50 == 0))

    def test_H3_random_unicode(self):
        rng = random.Random(SEED + 2)
        pool = string.printable + "☃é٥​\x00\x1b"
        for _ in range(2_000):
            expr = "".join(rng.choice(pool) for _ in range(rng.randrange(0, 40)))
            check_invariants(self, expr)

    def test_H4_bytes_rejected_with_type_error(self):
        with self.assertRaises(TypeError):
            parse(b"* * * * *")

    def test_H5_none_rejected_with_type_error(self):
        with self.assertRaises(TypeError):
            parse(None)
        with self.assertRaises(TypeError):
            parse(42)
        with self.assertRaises(TypeError):
            parse(["* * * * *"])

    def test_H6_parsed_fuzz_schedules_never_hang(self):
        # Covered by deep checks in H1/H2; here: every macro and a few
        # pathological-but-valid schedules resolve or fail cleanly.
        for expr in ("0 0 31 2 *", "0 0 29 2 *", "*/1 */1 */1 */1 */1",
                     "0 0 31 4,6,9,11 *"):
            check_invariants(self, expr, deep=True)

    def test_H7_round_trip_of_known_expressions(self):
        for expr in ("* * * * *", "0 0 1-31 * 5", "*/15 9-17 * JAN-MAR MON-FRI",
                     "0 0 * * 7", "15,15,15 * * * *", "@weekly"):
            with self.subTest(expr=expr):
                schedule = parse(expr)
                self.assertEqual(parse(schedule.canonical()), schedule)


if __name__ == "__main__":
    unittest.main()
