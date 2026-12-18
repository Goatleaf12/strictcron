"""The parsed model: one frozenset of allowed values per field."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CronSchedule:
    """A validated cron schedule.

    ``minutes``, ``hours``, ``days_of_month``, ``months`` and
    ``days_of_week`` (0 = Sunday .. 6 = Saturday; 7 is normalised to 0 at
    parse time) hold every value the field allows.

    ``dom_restricted`` / ``dow_restricted`` record whether the field text
    was something other than exactly ``*``. That distinction drives the
    POSIX day-of-month/day-of-week OR rule: ``1-31`` covers every day yet
    still counts as restricted, exactly as in classic cron.
    """

    minutes: frozenset
    hours: frozenset
    days_of_month: frozenset
    months: frozenset
    days_of_week: frozenset
    dom_restricted: bool
    dow_restricted: bool
    source: str = ""

    def day_matches(self, day):
        """Whether a ``datetime.date`` satisfies month + DOM/DOW rules."""
        if day.month not in self.months:
            return False
        # Python: Monday=0..Sunday=6. Cron: Sunday=0..Saturday=6.
        cron_dow = (day.weekday() + 1) % 7
        dom_ok = day.day in self.days_of_month
        dow_ok = cron_dow in self.days_of_week
        if self.dom_restricted and self.dow_restricted:
            return dom_ok or dow_ok  # POSIX OR rule
        if self.dom_restricted:
            return dom_ok
        if self.dow_restricted:
            return dow_ok
        return True

    def canonical(self):
        """A normalised expression that parses back to this schedule.

        Restricted full ranges stay ranges (``1-31``) so the DOM/DOW
        restricted flags survive the round trip.
        """
        return " ".join(
            [
                _field(self.minutes, 0, 59, True),
                _field(self.hours, 0, 23, True),
                _field(self.days_of_month, 1, 31, self.dom_restricted),
                _field(self.months, 1, 12, True),
                _field(self.days_of_week, 0, 6, self.dow_restricted),
            ]
        )

    def __eq__(self, other):
        if not isinstance(other, CronSchedule):
            return NotImplemented
        return (
            self.minutes,
            self.hours,
            self.days_of_month,
            self.months,
            self.days_of_week,
            self.dom_restricted,
            self.dow_restricted,
        ) == (
            other.minutes,
            other.hours,
            other.days_of_month,
            other.months,
            other.days_of_week,
            other.dom_restricted,
            other.dow_restricted,
        )

    __hash__ = None  # equality is semantic; schedules are not dict keys


def _field(values, lo, hi, restricted):
    if not restricted:
        return "*"
    if values == frozenset(range(lo, hi + 1)):
        # Full but restricted: keep it visibly restricted. For fields
        # without an OR rule this still round-trips to the same set;
        # a bare "*" would too, but only when the source used one,
        # which canonical() cannot know -- ranges are always safe.
        return f"{lo}-{hi}"
    return ",".join(str(v) for v in sorted(values))
