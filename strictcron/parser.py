"""Strict parser for 5-field POSIX cron expressions.

This module is the single validation gate: the explainer, the next-fire
search and the CLI all consume the model produced here, so an expression
that parses is valid everywhere and one that fails, fails here first --
with the character position and the reason.

Deliberately rejected (documented non-goals, each with its own message):
a seconds field, Quartz extensions (``?``, ``L``, ``W``, ``#``),
``@reboot``, ``@every``, full month/weekday names, ``+5``, reversed
ranges such as ``FRI-SUN``, and multi-line input.
"""

import re

from .errors import CronError
from .model import CronSchedule

MAX_EXPRESSION_LENGTH = 1000

MONTH_NAMES = {
    name: i + 1
    for i, name in enumerate(
        ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
         "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    )
}
WEEKDAY_NAMES = {
    name: i
    for i, name in enumerate(["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"])
}

MACROS = {
    "@yearly": "0 0 1 1 *",
    "@annually": "0 0 1 1 *",
    "@monthly": "0 0 1 * *",
    "@weekly": "0 0 * * 0",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@hourly": "0 * * * *",
}

# name, low, high, names-or-None. Day-of-week high is 7 (7 == Sunday).
_FIELDS = [
    ("minute", 0, 59, None),
    ("hour", 0, 23, None),
    ("day-of-month", 1, 31, None),
    ("month", 1, 12, MONTH_NAMES),
    ("day-of-week", 0, 7, WEEKDAY_NAMES),
]

_QUARTZ_HINTS = {
    "?": "'?' (Quartz) is not supported; use '*' for 'any value'",
    "L": "'L' (Quartz) is not supported",
    "W": "'W' (Quartz) is not supported",
    "#": "'#' (Quartz) is not supported",
}


def parse(expression):
    """Parse ``expression`` into a :class:`CronSchedule`.

    Raises ``TypeError`` for non-string input and :class:`CronError`
    (with ``position``) for every malformed expression. Never guesses,
    never repairs silently.
    """
    if isinstance(expression, bool) or not isinstance(expression, str):
        raise TypeError(
            f"cron expression must be a string, got {type(expression).__name__}"
        )
    if len(expression) > MAX_EXPRESSION_LENGTH:
        raise CronError(
            f"expression is too long ({len(expression)} characters, "
            f"limit {MAX_EXPRESSION_LENGTH})",
            position=MAX_EXPRESSION_LENGTH,
            expression=expression[:MAX_EXPRESSION_LENGTH],
        )
    for i, ch in enumerate(expression):
        if ch in "\n\r":
            raise CronError(
                "expression must be a single line", position=i, expression=expression
            )

    stripped = expression.strip()
    if not stripped:
        raise CronError("expression is empty", position=0, expression=expression)
    lead = len(expression) - len(expression.lstrip())

    if stripped.startswith("@"):
        return _parse_macro(stripped, lead, expression)

    tokens = [(m.group(), lead + m.start()) for m in re.finditer(r"\S+", stripped)]
    if len(tokens) != 5:
        if len(tokens) > 5:
            pos = tokens[5][1]
            hint = (
                " (a seconds field is not supported)"
                if len(tokens) == 6
                else ""
            )
            raise CronError(
                f"expected 5 fields, got {len(tokens)}{hint}",
                position=pos,
                expression=expression,
            )
        raise CronError(
            f"expected 5 fields, got {len(tokens)}",
            position=len(expression.rstrip()),
            expression=expression,
        )

    parsed = []
    for (text, offset), spec in zip(tokens, _FIELDS):
        parsed.append(_parse_field(text, offset, spec, expression))

    return CronSchedule(
        minutes=parsed[0],
        hours=parsed[1],
        days_of_month=parsed[2],
        months=parsed[3],
        days_of_week=parsed[4],
        dom_restricted=tokens[2][0] != "*",
        dow_restricted=tokens[4][0] != "*",
        source=expression,
    )


def _parse_macro(stripped, lead, expression):
    parts = stripped.split()
    name = parts[0].lower()
    if name == "@reboot":
        raise CronError(
            "@reboot has no calendar schedule and is not supported",
            position=lead,
            expression=expression,
        )
    if name not in MACROS:
        raise CronError(
            f"unknown macro {parts[0]!r} (supported: "
            + ", ".join(sorted(MACROS))
            + ")",
            position=lead,
            expression=expression,
        )
    if len(parts) > 1:
        # Point at the extra field itself. Searching for parts[1] from
        # the start would match inside the macro name ("@daily daily").
        extra = re.search(r"\S+", stripped[len(parts[0]):])
        raise CronError(
            "a macro cannot be combined with other fields",
            position=lead + len(parts[0]) + extra.start(),
            expression=expression,
        )
    schedule = parse(MACROS[name])
    return CronSchedule(
        minutes=schedule.minutes,
        hours=schedule.hours,
        days_of_month=schedule.days_of_month,
        months=schedule.months,
        days_of_week=schedule.days_of_week,
        dom_restricted=schedule.dom_restricted,
        dow_restricted=schedule.dow_restricted,
        source=expression,
    )


def _parse_field(text, offset, spec, expression):
    name, lo, hi, names = spec
    values = set()
    pos = offset
    for element in text.split(","):
        if element == "":
            raise CronError(
                f"empty element in {name} list (check the commas)",
                position=pos,
                expression=expression,
            )
        values |= _parse_element(element, pos, spec, expression)
        pos += len(element) + 1
    if name == "day-of-week":
        values = {0 if v == 7 else v for v in values}
    return frozenset(values)


def _parse_element(element, offset, spec, expression):
    name, lo, hi, names = spec
    if element.count("/") > 1:
        raise CronError(
            f"too many '/' in {name} element {element!r}",
            position=offset + element.index("/", element.index("/") + 1),
            expression=expression,
        )
    base, slash, step_text = element.partition("/")
    step = 1
    if slash:
        step_pos = offset + len(base) + 1
        if not step_text:
            raise CronError(
                f"missing step after '/' in {name} field",
                position=step_pos,
                expression=expression,
            )
        if step_text.startswith("-"):
            raise CronError(
                f"step in {name} field must be positive, got {step_text!r}",
                position=step_pos,
                expression=expression,
            )
        if not step_text.isdigit() or not step_text.isascii():
            raise CronError(
                f"step in {name} field must be a positive integer, "
                f"got {step_text!r}",
                position=step_pos,
                expression=expression,
            )
        if len(step_text.lstrip("0")) > 10:
            raise CronError(
                f"step in {name} field is unreasonably large",
                position=step_pos,
                expression=expression,
            )
        step = int(step_text)
        if step == 0:
            raise CronError(
                f"step in {name} field must not be 0",
                position=step_pos,
                expression=expression,
            )
    if not base:
        raise CronError(
            f"missing value before '/' in {name} field",
            position=offset,
            expression=expression,
        )

    if base == "*":
        start, end = lo, hi
    elif "*" in base:
        raise CronError(
            f"misplaced '*' in {name} element {element!r}",
            position=offset + base.index("*"),
            expression=expression,
        )
    elif "-" in base:
        if base.count("-") > 1:
            raise CronError(
                f"too many '-' in {name} element {element!r}",
                position=offset + base.index("-", base.index("-") + 1),
                expression=expression,
            )
        left, _, right = base.partition("-")
        if not left:
            raise CronError(
                f"range in {name} field is missing its start",
                position=offset,
                expression=expression,
            )
        if not right:
            raise CronError(
                f"range in {name} field is missing its end",
                position=offset + len(base),
                expression=expression,
            )
        start = _parse_value(left, offset, spec, expression)
        end = _parse_value(right, offset + len(left) + 1, spec, expression)
        if start > end:
            raise CronError(
                f"reversed range {base!r} in {name} field "
                f"({start} > {end}); ranges do not wrap around",
                position=offset,
                expression=expression,
            )
    else:
        start = _parse_value(base, offset, spec, expression)
        # "N/step" means N..max step; a bare "N" is just N.
        end = hi if slash else start

    return set(range(start, end + 1, step))


def _parse_value(token, offset, spec, expression):
    name, lo, hi, names = spec
    upper = token.upper()
    for ch in token:
        if ch in _QUARTZ_HINTS and not (names and upper in names):
            # 'L'/'W' inside a name field still means Quartz, not a name.
            if ch.isalpha() and names and len(token) == 3 and upper.isalpha():
                break  # fall through to the unknown-name error below
            raise CronError(
                _QUARTZ_HINTS[ch], position=offset + token.index(ch),
                expression=expression,
            )
    if token.isdigit() and token.isascii():
        if len(token.lstrip("0")) > 10:
            raise CronError(
                f"{name} value {token[:12]}... is out of range {lo}-{hi}",
                position=offset,
                expression=expression,
            )
        value = int(token)
        if not lo <= value <= hi:
            raise CronError(
                f"{name} value {value} is out of range {lo}-{hi}",
                position=offset,
                expression=expression,
            )
        return value
    if token.isalpha() and token.isascii():
        if names is None:
            raise CronError(
                f"{name} field does not accept names, got {token!r}",
                position=offset,
                expression=expression,
            )
        if len(token) != 3:
            raise CronError(
                f"{name} names must be 3 letters (e.g. "
                f"{next(iter(names))}), got {token!r}",
                position=offset,
                expression=expression,
            )
        if upper not in names:
            raise CronError(
                f"unknown {name} name {token!r}",
                position=offset,
                expression=expression,
            )
        return names[upper]
    raise CronError(
        f"invalid {name} value {token!r}",
        position=offset,
        expression=expression,
    )
