"""Next-fire search: timezone- and DST-aware, strictly after, bounded.

Semantics (stated in the README and pinned by tests):

* Fire times follow the **wall clock** of the schedule's timezone:
  ``0 9 * * *`` in Europe/Berlin fires at 09:00 local in winter and
  summer alike; the UTC offset is what changes.
* A wall time that **does not exist** (spring-forward gap) is skipped
  that day -- never shifted to a different time.
* A wall time that occurs **twice** (fall-back overlap) fires **once**,
  at its first occurrence (``fold=0``).
* The result is **strictly after** the reference instant.
* The search horizon is 10 years, which covers the longest possible
  gap between real fires (29 February across a non-leap century year,
  e.g. 2096 -> 2104). Beyond it, :class:`NoFireError` is raised
  instead of looping forever on impossible schedules like 31 April.

Algorithm: walk local calendar days (at most ~3,660 iterations per
fire), skip days the month/DOM/DOW rules reject, then try that day's
sorted hour/minute combinations. A candidate wall time is validated
by a UTC round trip, which is how nonexistent times are detected
with ``zoneinfo``. ``iter_fires`` walks the calendar once for a whole
run of fires, so listing 10,000 every-minute fires is linear, not a
fresh search per fire. Instants are compared as integer microsecond
keys, never as wall clocks (the two passes through a fall-back hour
share a wall time but not an instant) and never via UTC conversion
(which overflows at the year-1 / year-9999 edges).
"""

from datetime import date, datetime, time, timedelta, timezone, tzinfo
from itertools import islice
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .errors import CronError, NoFireError
from .model import CronSchedule
from .parser import parse

SEARCH_HORIZON_DAYS = 366 * 10 + 2
_ONE_DAY = timedelta(days=1)


def _resolve_tz(tz):
    if tz is None:
        return timezone.utc
    if isinstance(tz, str):
        try:
            return ZoneInfo(tz)
        except (ZoneInfoNotFoundError, ValueError, KeyError):
            raise CronError(
                f"unknown timezone {tz!r} (use an IANA name such as "
                f"'Europe/Berlin' or 'Asia/Jakarta')"
            ) from None
    if isinstance(tz, tzinfo):
        # A tzinfo whose utcoffset() is None describes naive times;
        # accepting it would make every comparison ambiguous.
        if datetime(2026, 1, 1, tzinfo=tz).utcoffset() is None:
            raise CronError(
                "tz must define a UTC offset; the given tzinfo "
                "describes naive local times"
            )
        return tz
    raise TypeError(f"tz must be a timezone name or tzinfo, got {type(tz).__name__}")


def _resolve_schedule(schedule):
    if isinstance(schedule, CronSchedule):
        return schedule
    return parse(schedule)  # raises TypeError/CronError for bad input


def _resolve_after(after):
    if after is None:
        raise TypeError("reference time 'after' is required")
    if not isinstance(after, datetime):
        raise TypeError(
            f"'after' must be a datetime, got {type(after).__name__}"
        )
    if after.tzinfo is None or after.utcoffset() is None:
        raise CronError(
            "'after' must be timezone-aware; a naive datetime is ambiguous "
            "and is rejected rather than guessed"
        )
    return after


def _instant_key(moment):
    """Exact integer key for an aware datetime's instant.

    Wall-clock fields minus the UTC offset, in microseconds. Unlike
    ``astimezone(timezone.utc)`` this cannot overflow at the
    representable edges, and unlike direct comparison of datetimes
    sharing a tzinfo it never confuses the two passes through a
    fall-back hour.
    """
    offset = moment.utcoffset()
    offset_us = (
        (offset.days * 86_400 + offset.seconds) * 1_000_000
        + offset.microseconds
    )
    wall_us = (
        (moment.toordinal() * 86_400
         + moment.hour * 3_600 + moment.minute * 60 + moment.second)
        * 1_000_000
        + moment.microsecond
    )
    return wall_us - offset_us


def _wall_time_exists(candidate, tz):
    """True if this local wall time really occurs (not a DST gap).

    ``zoneinfo`` happily constructs gap times with the pre-transition
    offset; converting to UTC and back lands on a different wall time,
    which exposes the gap. Ambiguous times round-trip cleanly at fold=0.
    At the representable edges the round trip itself overflows; a wall
    time there is taken to exist (no real zone transitions at year 1
    or 9999), which keeps the last representable fire reachable.
    """
    try:
        back = candidate.astimezone(timezone.utc).astimezone(tz)
    except OverflowError:
        return True
    return (
        back.replace(tzinfo=None) == candidate.replace(tzinfo=None)
        and back.utcoffset() == candidate.utcoffset()
    )


def _clamped_add(day, days):
    try:
        return day + timedelta(days=days)
    except OverflowError:
        return date.max if days > 0 else date.min


def _start_day(after, zone):
    """Local calendar day to begin scanning, clamped to representable.

    Converting a year-1 reference into a western zone (or a year-9999
    reference into an eastern one) lands outside ``date`` range; the
    scan then starts at the nearest representable day and the
    strictly-after key comparison filters everything correctly.
    """
    try:
        return after.astimezone(zone).date()
    except OverflowError:
        return date.min if after.year < 5000 else date.max


def iter_fires(schedule, after, tz=None):
    """Yield fire times strictly after ``after``, strictly increasing.

    Arguments are validated immediately, before the returned iterator
    is consumed. The iterator raises :class:`NoFireError` when the
    next fire would be more than 10 years past the previous one (or
    past ``after`` for the first) -- including impossible schedules
    such as 31 April, which raise on first consumption.
    """
    sched = _resolve_schedule(schedule)
    after = _resolve_after(after)
    zone = _resolve_tz(tz)
    return _iter_fires(sched, after, zone)


def _iter_fires(sched, after, zone):
    last_key = _instant_key(after)
    start_day = _start_day(after, zone)
    # Start one local day early: cheap insurance around midnight
    # transitions; the strictly-after check filters the rest.
    day = _clamped_add(start_day, -1)
    limit_day = _clamped_add(start_day, SEARCH_HORIZON_DAYS)
    hours = sorted(sched.hours)
    minutes = sorted(sched.minutes)
    while day <= limit_day:
        if sched.day_matches(day):
            for hour in hours:
                for minute in minutes:
                    candidate = datetime.combine(
                        day, time(hour, minute), tzinfo=zone
                    )  # fold=0: first occurrence of an ambiguous time
                    key = _instant_key(candidate)
                    if key <= last_key:
                        continue
                    if not _wall_time_exists(candidate, zone):
                        continue  # spring-forward gap: skip, never shift
                    last_key = key
                    limit_day = _clamped_add(day, SEARCH_HORIZON_DAYS)
                    yield candidate
        if day == date.max:
            break
        day += _ONE_DAY
    raise NoFireError(
        f"schedule {sched.source or sched.canonical()!r} has no fire time "
        f"within 10 years after {after.isoformat()} "
        f"(it may be impossible, e.g. 31 April)"
    )


def next_fire(schedule, after, tz=None):
    """The first fire time strictly after ``after``.

    ``schedule`` is an expression string or a parsed ``CronSchedule``.
    ``after`` must be timezone-aware. ``tz`` is the schedule's timezone
    (IANA name or tzinfo; default UTC) and may differ from ``after``'s.
    Returns an aware datetime in ``tz``. Raises :class:`NoFireError`
    when nothing fires within the 10-year horizon.
    """
    return next(iter_fires(schedule, after, tz=tz))


def next_n(schedule, after, n, tz=None):
    """The next ``n`` fire times, strictly increasing.

    ``n=0`` returns ``[]`` (arguments are still validated); a negative
    or non-integer ``n`` is an error. Propagates :class:`NoFireError`
    for impossible schedules (when ``n > 0``). Runs in one calendar
    walk, so large ``n`` on dense schedules stays linear.
    """
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError(f"n must be an integer, got {type(n).__name__}")
    if n < 0:
        raise ValueError(f"n must not be negative, got {n}")
    return list(islice(iter_fires(schedule, after, tz=tz), n))


def matches(schedule, moment, tz=None):
    """Whether ``moment`` is exactly a fire time of the schedule.

    Seconds/microseconds must be zero, the wall time must exist, and an
    ambiguous wall time matches only at its first occurrence -- the same
    rules :func:`next_fire` uses, so the two never disagree. Moments
    whose local representation falls outside the representable date
    range simply do not match.
    """
    sched = _resolve_schedule(schedule)
    moment = _resolve_after(moment)
    zone = _resolve_tz(tz)
    try:
        local = moment.astimezone(zone)
    except OverflowError:
        return False
    if local.second or local.microsecond:
        return False
    if local.minute not in sched.minutes or local.hour not in sched.hours:
        return False
    if not sched.day_matches(local.date()):
        return False
    # Reject the second pass through an ambiguous wall time: rebuild the
    # fold=0 candidate and require it to be the same instant.
    candidate = datetime.combine(
        local.date(), time(local.hour, local.minute), tzinfo=zone
    )
    return (
        _instant_key(candidate) == _instant_key(moment)
        and _wall_time_exists(candidate, zone)
    )
