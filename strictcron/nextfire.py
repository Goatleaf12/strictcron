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

Algorithm: walk local calendar days (at most ~3,660 iterations), skip
days the month/DOM/DOW rules reject, then try that day's sorted
hour/minute combinations. A candidate wall time is validated by a
UTC round trip, which is how nonexistent times are detected with
``zoneinfo``. No minute-by-minute brute force over years.
"""

from datetime import datetime, time, timedelta, timezone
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
    # A tzinfo instance (ZoneInfo, timezone, ...) is used as given.
    from datetime import tzinfo

    if isinstance(tz, tzinfo):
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


def _wall_time_exists(candidate, tz):
    """True if this local wall time really occurs (not a DST gap).

    ``zoneinfo`` happily constructs gap times with the pre-transition
    offset; converting to UTC and back lands on a different wall time,
    which exposes the gap. Ambiguous times round-trip cleanly at fold=0.
    """
    back = candidate.astimezone(timezone.utc).astimezone(tz)
    return (
        back.replace(tzinfo=None) == candidate.replace(tzinfo=None)
        and back.utcoffset() == candidate.utcoffset()
    )


def next_fire(schedule, after, tz=None):
    """The first fire time strictly after ``after``.

    ``schedule`` is an expression string or a parsed ``CronSchedule``.
    ``after`` must be timezone-aware. ``tz`` is the schedule's timezone
    (IANA name or tzinfo; default UTC) and may differ from ``after``'s.
    Returns an aware datetime in ``tz``. Raises :class:`NoFireError`
    when nothing fires within the 10-year horizon.
    """
    sched = _resolve_schedule(schedule)
    after = _resolve_after(after)
    zone = _resolve_tz(tz)

    # Compare instants in UTC, never wall clocks: aware datetimes that
    # share a tzinfo compare by wall time in Python, which would treat
    # the two passes through a fall-back hour as the same moment.
    after_utc = after.astimezone(timezone.utc)
    start_day = after.astimezone(zone).date()

    hours = sorted(sched.hours)
    minutes = sorted(sched.minutes)
    # Start one local day early: cheap insurance around midnight
    # transitions; the strictly-after check filters the rest.
    for offset in range(-1, SEARCH_HORIZON_DAYS):
        try:
            day = start_day + timedelta(days=offset)
        except OverflowError:
            if offset < 0:
                continue  # reference is at date.min; start there instead
            break
        if not sched.day_matches(day):
            continue
        for hour in hours:
            for minute in minutes:
                candidate = datetime.combine(
                    day, time(hour, minute), tzinfo=zone
                )  # fold=0: first occurrence of an ambiguous time
                if candidate.astimezone(timezone.utc) <= after_utc:
                    continue
                if not _wall_time_exists(candidate, zone):
                    continue  # spring-forward gap: skip, never shift
                return candidate
    raise NoFireError(
        f"schedule {sched.source or sched.canonical()!r} has no fire time "
        f"within 10 years after {after.isoformat()} "
        f"(it may be impossible, e.g. 31 April)"
    )


def next_n(schedule, after, n, tz=None):
    """The next ``n`` fire times, strictly increasing.

    ``n=0`` returns ``[]``; a negative or non-integer ``n`` is an error.
    Propagates :class:`NoFireError` for impossible schedules (when
    ``n > 0``).
    """
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError(f"n must be an integer, got {type(n).__name__}")
    if n < 0:
        raise ValueError(f"n must not be negative, got {n}")
    sched = _resolve_schedule(schedule)
    zone = _resolve_tz(tz)
    results = []
    cursor = _resolve_after(after)
    for _ in range(n):
        cursor = next_fire(sched, cursor, tz=zone)
        results.append(cursor)
    return results


def matches(schedule, moment, tz=None):
    """Whether ``moment`` is exactly a fire time of the schedule.

    Seconds/microseconds must be zero, the wall time must exist, and an
    ambiguous wall time matches only at its first occurrence -- the same
    rules :func:`next_fire` uses, so the two never disagree.
    """
    sched = _resolve_schedule(schedule)
    moment = _resolve_after(moment)
    zone = _resolve_tz(tz)
    local = moment.astimezone(zone)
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
    same_instant = candidate.astimezone(timezone.utc) == moment.astimezone(
        timezone.utc
    )
    return same_instant and _wall_time_exists(candidate, zone)
