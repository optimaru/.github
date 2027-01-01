# coverage

Writes line and function coverage to the job summary from LCOV tracefiles, one table per call:
a row per label and a total. Every test tool used in optimaru repositories can write LCOV:

| Stack | LCOV with function records |
| --- | --- |
| Python (pytest) | `pytest --cov --cov-report=lcov:lcov.info` (coverage.py 7.6.2 or newer writes `FN`/`FNDA`) |
| TypeScript / JavaScript | Vitest `coverage.provider: 'v8'` with the `lcov` reporter, or `c8 --reporter=lcov` |
| C++ (gcc / clang) | `gcovr --lcov lcov.info` |
| Dart / Flutter | `flutter test --coverage` writes lines only; add functions with the repository's own step, otherwise the column shows `n/a` |

A function counts as covered when it was entered at least once. Tracefiles under the same label
merge record by record, so shards of one test run make one row.

The minimums apply to the total. `min-functions` also fails when no tracefile has function records;
a label without them is left out of the total when another label has some.

```yaml
- uses: optimaru/.github/actions/coverage@main
  with:
    title: server
    lcov: |
      unit=coverage/unit/*.info
      integration=coverage/integration/*.info
    min-lines: 80      # optional, fail below; 0 (default) only reports
    min-functions: 85  # optional
```

Outputs `lines` and `functions` give the totals in percent. The script runs without the action:
`python3 actions/coverage/lcov_summary.py --title T [--min-lines P] [--min-functions P] SPEC...`.
