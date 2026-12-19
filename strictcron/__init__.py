"""StrictCron: a cron expression engine that fails loudly and precisely.

Public API:
    parse(expression)            -> CronSchedule (raises CronError)
    next_fire(schedule, after, tz=None)  -> datetime strictly after `after`
    next_n(schedule, after, n, tz=None)  -> list of datetimes
    iter_fires(schedule, after, tz=None) -> iterator of datetimes
    matches(schedule, moment, tz=None)   -> bool
    explain(schedule)            -> plain-English string
"""

from .errors import CronError, NoFireError
from .explain import explain
from .model import CronSchedule
from .nextfire import iter_fires, matches, next_fire, next_n
from .parser import parse

__all__ = [
    "CronError",
    "CronSchedule",
    "NoFireError",
    "explain",
    "iter_fires",
    "matches",
    "next_fire",
    "next_n",
    "parse",
]

__version__ = "1.1.0"
