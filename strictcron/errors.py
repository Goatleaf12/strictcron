"""The single error type for every domain failure in StrictCron."""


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
            lines.append(f"  {self.expression}")
            lines.append("  " + " " * self.position + "^")
        return "\n".join(lines)


class NoFireError(CronError):
    """The schedule has no fire time within the search horizon.

    Raised for impossible schedules such as ``0 0 31 4 *`` (31 April)
    instead of looping forever or silently returning a wrong date.
    """
