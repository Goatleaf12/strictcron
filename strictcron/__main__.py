"""Command line: explain an expression and list its next fire times.

    python -m strictcron "*/15 * * * *" --next 5 --tz Asia/Jakarta

Exit codes: 0 = ok, 1 = schedule never fires within the horizon,
2 = invalid input. Bad input prints a positioned error, never a
traceback. Every argument is validated before anything is printed,
so a bad ``--tz``/``--after``/``--next`` cannot hide behind
``--explain-only`` or a half-printed explanation. Fire times are
streamed, so ``--next 100000 | head`` ends quietly instead of
building a huge list or dying on a broken pipe.
"""

import argparse
import os
import sys
from datetime import datetime, timezone
from itertools import islice

from .errors import CronError, NoFireError
from .explain import explain
from .nextfire import _resolve_tz, iter_fires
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
        # Validate everything before printing anything.
        if args.next < 0:
            raise CronError(f"--next must not be negative, got {args.next}")
        schedule = parse(args.expression)
        zone = _resolve_tz(args.tz)
        after = _parse_after(args.after) if args.after else datetime.now(timezone.utc)
        fires = iter_fires(schedule, after, tz=zone)
        print(explain(schedule))
        if args.explain_only:
            return 0
        for moment in islice(fires, args.next):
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
    except BrokenPipeError:
        # Downstream closed the pipe (e.g. `| head`): exit quietly.
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
        except OSError:
            pass
        return 0


if __name__ == "__main__":
    sys.exit(main())
