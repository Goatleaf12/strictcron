"""The parsed model: one frozenset of allowed values per field.

The model validates itself at construction. ``CronSchedule`` is part
of the public API, so a hand-built instance gets exactly the same
guarantees as a parsed one: non-empty in-range integer sets, and the
restricted flags consistent with the sets they describe. Without
this, ``explain``/``next_fire`` could be crashed (or silently
misled) by a model the parser would never have produced.
"""

from dataclasses import dataclass

# field name -> (low, high). Day-of-week accepts 7 on input and folds
# it to 0 (Sunday), mirroring the parser.
_RANGES = {
    "minutes": (0, 59),
    "hours": (0, 23),
    "days_of_month": (1, 31),
    "months": (1, 12),
    "days_of_week": (0, 7),
}


def _validated_set(name, values):
    lo, hi = _RANGES[name]
    if isinstance(values, (str, bytes)):
        raise TypeError(f"{name} must be an iterable of integers, not a string")
    try:
        items = list(values)
    except TypeError:
        raise TypeError(
            f"{name} must be an iterable of integers, "
            f"got {type(values).__name__}"
        ) from None
    for value in items:
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(
                f"{name} values must be integers, got {value!r}"
            )
        if not lo <= value <= hi:
            raise ValueError(f"{name} value {value} is out of range {lo}-{hi}")
    result = frozenset(items)
    if name == "days_of_week":
        result = frozenset(0 if v == 7 else v for v in result)
    if not result:
        raise ValueError(f"{name} must not be empty")
    return result


@dataclass(frozen=True)
class CronSchedule:
    """A validated cron schedule.

    ``minutes``, ``hours``, ``days_of_month``, ``months`` and
    ``days_of_week`` (0 = Sunday .. 6 = Saturday; 7 is normalised to 0)
    hold every value the field allows. Any iterable of integers is
    accepted and normalised to a ``frozenset``; empty sets,
    out-of-range values, and non-integers are rejected here, at
    construction, rather than crashing a later consumer.

    ``dom_restricted`` / ``dow_restricted`` record whether the field text
    was something other than exactly ``*``. That distinction drives the
    POSIX day-of-month/day-of-week OR rule: ``1-31`` covers every day yet
    still counts as restricted, exactly as in classic cron. An
    unrestricted flag therefore requires the full value set -- anything
    else would be silently ignored by the day-matching rule, so it is
    rejected instead.
    """

    minutes: frozenset
    hours: frozenset
    days_of_month: frozenset
    months: frozenset
    days_of_week: frozenset
    dom_restricted: bool
    dow_restricted: bool
    source: str = ""

    def __post_init__(self):
        for name in _RANGES:
            object.__setattr__(
                self, name, _validated_set(name, getattr(self, name))
            )
        for flag in ("dom_restricted", "dow_restricted"):
            if not isinstance(getattr(self, flag), bool):
                raise TypeError(f"{flag} must be a bool")
        if not self.dom_restricted and self.days_of_month != frozenset(
            range(1, 32)
        ):
            raise ValueError(
                "dom_restricted=False requires the full day-of-month set "
                "1-31; a partial set would be silently ignored"
            )
        if not self.dow_restricted and self.days_of_week != frozenset(range(7)):
            raise ValueError(
                "dow_restricted=False requires the full day-of-week set "
                "0-6; a partial set would be silently ignored"
            )
        if not isinstance(self.source, str):
            raise TypeError("source must be a string")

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
