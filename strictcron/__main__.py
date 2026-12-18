"""Command line: explain an expression and list its next fire times.

    python -m strictcron "*/15 * * * *" --next 5 --tz Asia/Jakarta

Exit codes: 0 = ok, 1 = schedule never fires within the horizon,
2 = invalid input. Bad input prints a positioned error, never a
traceback.
"""

import argparse
import sys
from datetime import datetime, timezone

from .errors import CronError, NoFireError
from .explain import explain
from .nextfire import next_n
from .parser import parse


def _parse_after(text):
    cleaned = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
    try:
        moment = datetime.fromisoformat(cleaned)
    except ValueError:
        raise CronError(
            f"--after must be an ISO 8601 datetime, got {text!r}"
        ) from None
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise CronError(
            "--after must include a UTC offset, e.g. 2026-12-19T01:00:00+07:00"
        )
    return moment


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="strictcron",
        description="Validate a cron expression, explain it in plain "
                    "English, and list its next fire times.",
    )
    parser.add_argument("expression", help='cron expression, e.g. "30 4 1 * *"')
    parser.add_argument("--next", type=int, default=5, metavar="N",
                        help="how many fire times to list (default 5)")
    parser.add_argument("--tz", default="UTC", metavar="ZONE",
                        help="IANA timezone for the schedule (default UTC)")
    parser.add_argument("--after", metavar="ISO",
                        help="reference instant, ISO 8601 with offset "
                             "(default: now)")
    parser.add_argument("--explain-only", action="store_true",
                        help="only print the plain-English explanation")
    args = parser.parse_args(argv)

    try:
        schedule = parse(args.expression)
        print(explain(schedule))
        if args.explain_only:
            return 0
        after = _parse_after(args.after) if args.after else datetime.now(timezone.utc)
        for moment in next_n(schedule, after, args.next, tz=args.tz):
            print(moment.isoformat())
        return 0
    except NoFireError as exc:
        print(f"no fire time: {exc.message}", file=sys.stderr)
        return 1
    except (CronError, TypeError, ValueError) as exc:
        if isinstance(exc, CronError):
            print(f"error: {exc.render()}", file=sys.stderr)
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
