# Test plan (written before the build window, as the rules allow)

The edge cases below were inventoried before any submission code was
written, then translated into the test suite inside the window. Test
names carry these category IDs (e.g. `test_C6_year_2100_is_not_a_leap_year`)
so coverage can be traced case by case.

- **A — Basic syntax (20 cases):** wildcard, single values, lists,
  ranges, steps on `*`/range/value, 0 and 7 both Sunday, range touching
  7, step 1, full ranges, duplicate/unsorted list normalisation,
  single-value range, all-maximum values.
- **B — Names and macros (18):** month/weekday names, case-insensitivity,
  name ranges/lists/steps, all seven `@macros`, `@reboot` rejected,
  macro combined with fields rejected.
- **C — Calendar semantics (17):** leap day across years, 2100 not a
  leap year, day 31 skipping short months, 31 April / 30 February
  impossible, POSIX DOM/DOW OR rule including `*/2` and `1-31` counting
  as restricted, month/year rollovers.
- **D — Timezones and DST (14):** spring-forward gap skipped (not
  shifted), fall-back overlap fires once at first occurrence, no-DST
  zone, 45-minute offsets (Kathmandu, Eucla), wall-clock stability
  (Berlin), half-hourly across fall-back, southern-hemisphere DST
  (Auckland), leap day in a DST zone, cross-zone reference, naive
  reference rejected, unknown zone rejected.
- **E — Invalid input (47):** empty/whitespace, wrong field counts
  (incl. the seconds-field case), every out-of-range boundary, step
  0/negative, reversed ranges, unknown names, full names, empty list
  elements, dangling range/step punctuation, double wildcard, floats,
  `+5`, leading zeros accepted, huge numbers, multi-line input, tabs
  and extra spaces accepted, unicode and look-alike digits, Quartz
  `?`/`L`/`W`/`#`, `@every`, unknown macros, trailing garbage,
  very long input, oversized-but-legal steps.
- **F — Next-fire behaviour (14):** strictly-after at and around fire
  times, seconds/microseconds, fast multi-year search, bounded
  impossible search, `next_n` ordering and argument validation,
  datetime-max and year-1 boundaries, monotonic iteration.
- **G — Explainer (10):** every-minute, daily, monthly, step,
  range+weekdays, the OR rule spelled out, leap day, macro expansion,
  impossible schedule still explains, invalid input raises the
  parser's error.
- **H — Fuzz (7 scenarios, seeded and deterministic):** 10,000 random
  strings from a cron alphabet, 10,000 mutations of valid expressions,
  2,000 random unicode strings — each must parse or raise `CronError`,
  never anything else; parsed schedules must round-trip through their
  canonical form and yield a strictly-after fire or a clean
  `NoFireError`; bytes/None/wrong types raise `TypeError`.

Total inventoried: 147 cases. The suite implements them as 166 test
methods (some cases split, plus CLI and regression tests added during
the build, e.g. a reference time inside the second pass of a fall-back
overlap).
