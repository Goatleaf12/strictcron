"""Plain-English explanation of a schedule, faithful to its semantics.

The explainer reads the parsed model only -- never the raw string -- so
it cannot accept anything the parser rejected, and the POSIX
day-of-month/day-of-week OR rule is spelled out with the word "or"
instead of being hidden.
"""

from .model import CronSchedule
from .parser import parse

_MONTHS = ["January", "February", "March", "April", "May", "June",
           "July", "August", "September", "October", "November", "December"]
_WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday",
             "Thursday", "Friday", "Saturday"]


def _join(items):
    items = list(items)
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def _step_of(values, lo, hi):
    """k if values == {lo, lo+k, ...} covering the range, else None."""
    ordered = sorted(values)
    if len(ordered) < 2 or ordered[0] != lo:
        return None
    step = ordered[1] - ordered[0]
    if step <= 1:
        return None
    if ordered == list(range(lo, hi + 1, step)):
        return step
    return None


def _is_full(values, lo, hi):
    return values == frozenset(range(lo, hi + 1))


def _time_part(sched):
    minutes, hours = sched.minutes, sched.hours
    if _is_full(minutes, 0, 59) and _is_full(hours, 0, 23):
        return "Every minute"
    minute_step = _step_of(minutes, 0, 59)
    if minute_step and _is_full(hours, 0, 23):
        return f"Every {minute_step} minutes"
    if len(minutes) == 1 and len(hours) == 1:
        return f"At {next(iter(hours)):02d}:{next(iter(minutes)):02d}"
    if len(minutes) == 1 and _is_full(hours, 0, 23):
        return f"At minute {next(iter(minutes))} past every hour"
    if minute_step and len(hours) == 1:
        return f"Every {minute_step} minutes during hour {next(iter(hours)):02d}"
    minute_text = (
        "every minute" if _is_full(minutes, 0, 59)
        else "minute " + _join(str(m) for m in sorted(minutes))
    )
    if _is_full(hours, 0, 23):
        return f"At {minute_text} of every hour"
    ordered_hours = sorted(hours)
    if ordered_hours == list(range(ordered_hours[0], ordered_hours[-1] + 1)) \
            and len(ordered_hours) > 2:
        hour_text = f"every hour from {ordered_hours[0]:02d}:00 to {ordered_hours[-1]:02d}:00"
        if len(minutes) == 1:
            return (f"At {next(iter(minutes)):02d} minutes past {hour_text}")
        return f"At {minute_text} of {hour_text}"
    hour_text = "hour " + _join(f"{h:02d}" for h in ordered_hours)
    return f"At {minute_text} of {hour_text}"


def _day_part(sched):
    dom, dow = sched.dom_restricted, sched.dow_restricted
    month_text = ""
    if not _is_full(sched.months, 1, 12):
        month_text = " in " + _join(_MONTHS[m - 1] for m in sorted(sched.months))

    if not dom and not dow:
        return ("every day" + month_text) if month_text else "every day"
    dom_text = None
    if dom:
        days = sorted(sched.days_of_month)
        if days == list(range(days[0], days[-1] + 1)) and len(days) > 2 \
                and not _is_full(sched.days_of_month, 1, 31):
            dom_text = f"on days {days[0]}-{days[-1]} of the month"
        elif _is_full(sched.days_of_month, 1, 31):
            dom_text = "on every day of the month"
        else:
            dom_text = "on day " + _join(str(d) for d in days) + " of the month"
    dow_text = None
    if dow:
        days = sorted(sched.days_of_week)
        if days == list(range(days[0], days[-1] + 1)) and len(days) > 2:
            dow_text = f"on {_WEEKDAYS[days[0]]} to {_WEEKDAYS[days[-1]]}"
        else:
            dow_text = "on " + _join(_WEEKDAYS[d] for d in days)
    if dom and dow:
        # POSIX OR rule: say so, loudly.
        return f"{dom_text} or {dow_text}{month_text} (either one matches)"
    return f"{dom_text or dow_text}{month_text}"


def explain(schedule):
    """Explain an expression string or parsed schedule in plain English.

    Invalid input raises the parser's error unchanged. An impossible
    schedule (31 April) still explains fine -- impossibility is the
    next-fire search's verdict, not the explainer's.
    """
    sched = schedule if isinstance(schedule, CronSchedule) else parse(schedule)
    time_text = _time_part(sched)
    day_text = _day_part(sched)
    if time_text == "Every minute" and day_text == "every day":
        return "Every minute."
    if day_text == "every day" and not time_text.startswith("Every"):
        return f"{time_text}, every day."
    return f"{time_text}, {day_text}."
