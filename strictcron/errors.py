"""The single error type for every domain failure in StrictCron."""

import unicodedata


def _display_width(ch):
    """Terminal columns for one character (0, 1, or 2)."""
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def _sanitised(expression, position):
    """Expression safe to print, plus the caret column for ``position``.

    Hostile input must not smuggle terminal escapes into the error
    output, and tabs/control characters must not shift the caret away
    from the character it points at. Every character is replaced
    one-for-one (tab/control/non-printable -> a visible placeholder),
    so columns stay aligned; wide characters pad the caret column.
    """
    chars = []
    caret_column = 0
    for i, ch in enumerate(expression):
        if ch == "\t":
            shown = " "
        elif ch.isprintable():
            shown = ch
        else:
            shown = "?"
        chars.append(shown)
        if position is not None and i < position:
            caret_column += _display_width(shown)
    return "".join(chars), caret_column


class CronError(ValueError):
    """A cron expression, timezone, or schedule that cannot be honoured.

    Carries the character ``position`` of the offending input when one is
    known, so callers can point at the exact spot instead of guessing.
    Subclasses ``ValueError`` so existing ``except ValueError`` code works.
    """

    def __init__(self, message, position=None, expression=None):
        super().__init__(message)
        self.message = message
        self.position = position
        self.expression = expression

    def __str__(self):
        if self.position is None:
            return self.message
        return f"{self.message} (at position {self.position})"

    def render(self):
        """Human-readable rendering with a caret under the bad character."""
        lines = [str(self)]
        if self.expression is not None and self.position is not None:
            shown, caret_column = _sanitised(self.expression, self.position)
            lines.append(f"  {shown}")
            lines.append("  " + " " * caret_column + "^")
        return "\n".join(lines)


class NoFireError(CronError):
    """The schedule has no fire time within the search horizon.

    Raised for impossible schedules such as ``0 0 31 4 *`` (31 April)
    instead of looping forever or silently returning a wrong date.
    """
