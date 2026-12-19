# StrictCron

**Code Olympics Winter Championship 2026 — Precision lane** (solo entry)

A cron expression engine that fails loudly and precisely: a strict
parser/validator, a timezone- and DST-aware next-fire calculator, and a
plain-English explainer. Python 3 standard library only — no install
step, nothing to download.

Most cron libraries answer bad input with a bare "invalid". StrictCron
answers with the character position and the reason, refuses to guess,
and pins down every semantic choice that cron implementations usually
leave ambiguous (the day-of-month/day-of-week rule, DST gaps and
overlaps, impossible schedules) — each choice stated here and backed
by a named test.

## Quick start

One command, from a fresh checkout (Python 3.9+):

```
python3 -m strictcron "*/15 * * * *" --next 3 --tz Asia/Jakarta --after 2026-12-19T01:00:00+07:00
```

```
Every 15 minutes, every day.
2026-12-19T01:15:00+07:00
2026-12-19T01:30:00+07:00
2026-12-19T01:45:00+07:00
```

More examples (real output):

```
$ python3 -m strictcron "0 9-17 * * MON-FRI" --next 3 --tz Europe/Berlin --after 2026-12-18T17:00:00+01:00
At 00 minutes past every hour from 09:00 to 17:00, on Monday to Friday.
2026-12-21T09:00:00+01:00
2026-12-21T10:00:00+01:00
2026-12-21T11:00:00+01:00

$ python3 -m strictcron "0 0 29 2 *" --next 2 --after 2025-03-01T00:00:00Z
At 00:00, on day 29 of the month in February.
2028-02-29T00:00:00+00:00
2032-02-29T00:00:00+00:00

$ python3 -m strictcron "0 0 * * FUNDAY"
error: day-of-week names must be 3 letters (e.g. SUN), got 'FUNDAY' (at position 8)
  0 0 * * FUNDAY
          ^
```

CLI exit codes: `0` ok, `1` the schedule never fires within the search
horizon, `2` invalid input. Bad input never produces a traceback.

As a library:

```python
from datetime import datetime, timezone
from itertools import islice
from strictcron import parse, next_fire, next_n, iter_fires, matches, explain

schedule = parse("30 2 * * *")
explain(schedule)                                   # 'At 02:30, every day.'
next_fire(schedule, datetime(2026, 3, 7, tzinfo=timezone.utc),
          tz="America/New_York")                    # skips the DST gap day
next_n("0 0 15 * 5", datetime(2026, 12, 19, tzinfo=timezone.utc), 4)
list(islice(iter_fires("0 0 29 2 *",
                      datetime(2025, 1, 1, tzinfo=timezone.utc)), 3))
matches("0 0 * * *", datetime(2026, 1, 2, tzinfo=timezone.utc))  # True
```

A short demo video (`demo.mp4` in this repo) shows the OR rule,
the DST gap skip, a positioned error, an impossible schedule, the
whole skipped day in Pacific/Apia, and the test suite passing.

## Run the tests

One command runs the whole suite (205 tests, ~1 second; 98.5% line
coverage of the package, measured with the stdlib `trace` module):

```
python3 -m unittest discover
```

The suite is organised by attack surface, and test names carry the ID
of the case they pin down from the pre-window test plan
(`docs/TEST-PLAN.md`):

| File | Covers |
|---|---|
| `tests/test_syntax.py` | Wildcards, lists, ranges, steps, names, `@macros` (A/B) |
| `tests/test_semantics.py` | Leap years incl. 2100, month lengths, DOM/DOW OR rule (C) |
| `tests/test_dst.py` | DST gaps/overlaps, 45-minute offsets, southern hemisphere (D) |
| `tests/test_invalid.py` | 40+ hostile inputs: out-of-range, Quartz syntax, unicode, huge numbers (E) |
| `tests/test_nextfire.py` | Strictly-after, search horizon, iteration invariants (F) |
| `tests/test_explain.py` | The explainer, including the OR rule wording (G) |
| `tests/test_fuzz.py` | 22,000 seeded fuzz inputs: parse-or-clean-error, round trip (H) |
| `tests/test_cli.py` | Exit codes, caret errors, no tracebacks |
| `tests/test_hardening.py` | Post-submit audit: hand-built model validation, exotic DST (Apia skipped day, Lord Howe 30-minute shift, Santiago midnight transition), datetime extremes, terminal-escape input, `next_n` performance, differential `next_fire` vs brute-force `matches` |

## Syntax reference

Five fields: `minute hour day-of-month month day-of-week`

| Field | Range | Names |
|---|---|---|
| minute | 0–59 | — |
| hour | 0–23 | — |
| day-of-month | 1–31 | — |
| month | 1–12 | `JAN`–`DEC` |
| day-of-week | 0–7 (0 and 7 = Sunday) | `SUN`–`SAT` |

Each field accepts `*`, a value, a list (`1,15`), a range (`9-17`), a
step (`*/15`, `0-30/10`, `5/15` meaning 5-to-max), and combinations
(`0,10-20/5,45`). Names are case-insensitive 3-letter abbreviations;
range endpoints may mix names and numbers (`JAN-3`, `MON-5`).
Day-of-week steps run over the full 0-7 range before 7 folds to
Sunday, so `1/2` is Monday, Wednesday, Friday, Sunday.
Macros: `@yearly`, `@annually`, `@monthly`, `@weekly`, `@daily`,
`@midnight`, `@hourly` (case-insensitive).

Deliberately **not** supported — each rejected with its own message,
never silently misread: a seconds field (6 fields), Quartz extensions
(`?`, `L`, `W`, `#`), `@reboot` (no calendar schedule), `@every`,
full names (`JANUARY`), `+5`, reversed ranges (`FRI-SUN` does not
wrap), and multi-line input.

## Semantics & design decisions

These are the choices cron implementations disagree on. Each is stated
here and pinned by a test with the ID shown.

- **Day-of-month/day-of-week: POSIX OR rule.** When both fields are
  restricted (field text is not exactly `*`), a day matches if *either*
  matches: `0 0 15 * 5` fires on the 15th **or** every Friday (C8).
  `*/2` and even `1-31` count as restricted (C11, C12). The explainer
  spells this out with the word "or" (G6).
- **DST gap (spring forward): skip, never shift.** `30 2 * * *` in
  America/New_York does not fire on 2026-03-08, when 02:30 does not
  exist; it does not move to 03:30 (D1, D14).
- **DST overlap (fall back): fire once, first occurrence.** `30 1 * * *`
  fires at 01:30 EDT on 2026-11-01, not again at 01:30 EST (D2).
  Consequently `*/30 * * * *` has one 90-minute real gap that night
  (D7), and a reference time inside the second pass is handled by
  comparing UTC instants, not wall clocks (regression-tested).
- **Fire times follow the wall clock** of the schedule's timezone;
  the UTC offset is what changes across transitions (D6). 45-minute
  offsets (Asia/Kathmandu, Australia/Eucla) work (D4, D5), as does
  southern-hemisphere DST (D8).
- **Strictly after.** `next_fire` never returns the reference instant
  itself (F1, F2); seconds/microseconds in the reference round up to
  the next minute boundary (F3–F5).
- **Impossible schedules fail, bounded.** `0 0 31 4 *` raises
  `NoFireError` after a 10-year search horizon instead of looping
  forever (C4, F7). 10 years covers the longest real gap: 29 February
  across the non-leap year 2100, 2096 → 2104 (C6). The CLI prints the
  explanation, reports "no fire time", and exits 1.
- **Naive datetimes are rejected.** A reference time without a
  timezone is ambiguous; it raises instead of being guessed (D12).
  Unknown timezone names raise a clean error (D13).
- **No silent repair.** Duplicate/unsorted list values are normalised
  (`15,15,15` = `15`; A17, A18) and leading zeros are accepted (E32) —
  those are unambiguous. Everything ambiguous or malformed is an error
  with position and reason: step 0 (E12), empty list elements (E20),
  huge numbers (E33), unicode look-alike digits (E38), input over
  1,000 characters (E44), non-string input (`TypeError`, H4/H5).
- **Exotic transitions are pinned too.** Pacific/Apia skipped
  2011-12-30 entirely and a daily schedule skips it with the calendar;
  Australia/Lord_Howe shifts by 30 minutes, so its gap and overlap are
  half an hour wide; America/Santiago transitions at midnight, so
  00:00 itself can be the nonexistent time. Historical offsets with
  seconds (Europe/Amsterdam, UTC+00:19:32 before 1937) work.
- **Datetime extremes fail cleanly, never with `OverflowError`.**
  A year-1 reference in a western zone and a year-9999 reference in an
  eastern zone are handled by integer instant keys and clamped scan
  bounds: the first representable fire is returned, or `NoFireError`
  when none exists. `matches()` at the edges returns `False`.
- **The model validates itself.** `CronSchedule` is public API, so a
  hand-built instance gets the parser's guarantees: empty sets,
  out-of-range or non-integer values, and restricted flags that
  contradict their sets are rejected at construction instead of
  crashing `explain`/`next_fire` or being silently ignored.
- **Dense listings are linear.** `iter_fires` walks the calendar once
  for a whole run of fires (arguments validated eagerly), and the CLI
  streams its output: `--next 100000` completes in about a second and
  `| head` exits quietly with no broken-pipe traceback. Every CLI
  argument is validated before anything is printed, including under
  `--explain-only`.
- **Error rendering is terminal-safe.** Control characters and escape
  sequences in hostile input are shown as visible placeholders, tabs
  cannot shift the caret, and wide/combining characters keep the
  caret under the offending character.
- **One validation gate.** The parser is the only place input is
  judged; the explainer and next-fire search consume its model, so
  they cannot accept what the parser rejected (G10). `matches()` uses
  the same rules as `next_fire`, including the overlap rule, so the
  two never disagree (D-tests).

## Architecture

```
strictcron/
  errors.py    CronError (position + reason, caret rendering), NoFireError
  model.py     CronSchedule: frozenset per field + restricted flags,
               day matching (POSIX OR), canonical round-trip form
  parser.py    the single validation gate: string -> CronSchedule
  nextfire.py  day-walking search (iter_fires), UTC round-trip gap
               detection, integer instant keys, 10-year horizon,
               matches()
  explain.py   plain English from the model, OR rule spelled out
  __main__.py  CLI: explanation + next N fires, exit codes 0/1/2
```

The next-fire search walks local calendar days (≤ ~3,660 iterations
per fire), skips days the month/DOM/DOW rules reject, then tries that
day's hour/minute combinations. Nonexistent wall times are detected
by a UTC round trip through `zoneinfo`; instants are compared as
integer microsecond keys, so fall-back overlaps and the year-1/9999
edges need no UTC conversion. A 4-year leap-day search and an
impossible-schedule rejection both complete in well under a second
(F6, F7) — no minute-by-minute brute force. A differential test
checks `next_fire` against a brute-force minute scan of `matches()`
across real transitions, so the two can never silently disagree.

## Limitations (admitted, not hidden)

- No seconds field, no Quartz `L`/`W`/`#`/`?`, no `@reboot`, no
  `@every`, no year field. Each is rejected with a specific message.
- Reversed ranges such as `FRI-SUN` are errors; write `FRI,SAT,SUN`.
- Timezones come from `zoneinfo`, which needs system tzdata. On
  Windows without it, `pip install tzdata` provides the data; the
  engine itself stays stdlib-only.
- The search horizon is 10 years; a schedule whose next fire is
  genuinely further away (impossible for 5-field cron) would raise
  `NoFireError`.
- `explain()` is compositional English, not a full natural-language
  generator: unusual combinations read mechanically, though always
  faithfully (including the OR rule).
- Python 3.9+ (for `zoneinfo`).

## AI tools disclosure

This project was built with the assistance of an AI coding agent
(Lux, powered by Muse Spark) working under my direction. The agent
drafted code and tests inside the event build window
(18 Dec 2026 18:00 UTC – 21 Dec 2026 18:00 UTC), as the commit history
shows; I set the discipline, the project, and the semantic decisions
documented above, and reviewed the design and the test plan. The
pre-window planning documents (the test-case inventory summarised in
`docs/TEST-PLAN.md` and a README outline) were prepared before the
build window, as the rules allow; all submission code was written
inside the window.

## License

MIT — see `LICENSE`.
