"""Summarize line and function coverage from LCOV files.

Reads one or more LCOV tracefiles (from coverage.py `coverage lcov`, Vitest / c8 / Istanbul,
gcovr, or Dart after `function_coverage`), merges records of the same source file (shards of one
test run), and prints a Markdown table: one row per label plus a total. A function counts as
covered when the tracefile says it was entered at least once (FNDA / FNA hits > 0).

Usage:
  coverage.py [--title T] [--min-lines P] [--min-functions P] [--json OUT] SPEC [SPEC ...]

SPEC is `path`, a glob, or `label=path-or-glob`. Specs with the same label are merged into one row.
Exit status 1 when a minimum is not met, 2 when a spec matches no file.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from dataclasses import dataclass, field


@dataclass
class FileCov:
    lines: dict[int, int] = field(default_factory=dict)
    # function key (name, start line, nth function of that name in the record) -> hits
    functions: dict[tuple[str, int, int], int] = field(default_factory=dict)
    has_function_records: bool = False


@dataclass
class Totals:
    lines_found: int = 0
    lines_hit: int = 0
    functions_found: int = 0
    functions_hit: int = 0
    has_function_records: bool = False

    def add(self, other: "Totals") -> None:
        self.lines_found += other.lines_found
        self.lines_hit += other.lines_hit
        self.functions_found += other.functions_found
        self.functions_hit += other.functions_hit
        self.has_function_records |= other.has_function_records

    @property
    def lines_pct(self) -> float | None:
        return pct(self.lines_hit, self.lines_found)

    @property
    def functions_pct(self) -> float | None:
        if not self.has_function_records:
            return None
        return pct(self.functions_hit, self.functions_found)


def pct(hit: int, found: int) -> float | None:
    if found == 0:
        return None
    return 100.0 * hit / found


def parse_lcov(text: str, files: dict[str, FileCov], prefix: str = "") -> None:
    """Add the records of one tracefile to `files`, keyed by prefix + the SF path as written."""
    current: FileCov | None = None
    # FN name -> start lines in record order. Names need not be unique: Node calls every inline
    # handler `onclick`, so the n-th FNDA of a name belongs to the n-th FN of that name.
    fn_lines: dict[str, list[int]] = {}
    fnda_seen: dict[str, int] = {}
    fnl: dict[str, int] = {}  # lcov 2 FNL index -> start line
    for raw in text.splitlines():
        line = raw.strip()
        if not line or ":" not in line:
            if line == "end_of_record":
                current = None
            continue
        tag, _, value = line.partition(":")
        if tag == "SF":
            current = files.setdefault(prefix + value, FileCov())
            fn_lines = {}
            fnda_seen = {}
            fnl = {}
        elif current is None:
            continue
        elif tag == "DA":
            parts = value.split(",")
            try:
                number, hits = int(parts[0]), int(float(parts[1]))
            except (IndexError, ValueError):
                continue
            current.lines[number] = current.lines.get(number, 0) + hits
        elif tag == "FN":
            # FN:<start>,<name> or FN:<start>,<end>,<name>
            # A C++ name holds commas of its own ("f(int, int)"): the end line is there only when
            # the second field is a number.
            parts = value.split(",", 2)
            try:
                start = int(parts[0])
            except ValueError:
                continue
            if len(parts) == 3 and parts[1].isdigit():
                name = parts[2]
            else:
                name = value.partition(",")[2]
            starts = fn_lines.setdefault(name, [])
            current.functions.setdefault((name, start, len(starts)), 0)
            starts.append(start)
            current.has_function_records = True
        elif tag == "FNDA":
            hits_text, _, name = value.partition(",")
            try:
                hits = int(float(hits_text))
            except ValueError:
                continue
            starts = fn_lines.get(name, [])
            nth = fnda_seen.get(name, 0)
            fnda_seen[name] = nth + 1
            if nth >= len(starts):  # more FNDA than FN of this name: count on the last one
                nth = max(len(starts) - 1, 0)
            key = (name, starts[nth] if starts else 0, nth)
            current.functions[key] = current.functions.get(key, 0) + hits
            current.has_function_records = True
        elif tag == "FNL":
            # FNL:<index>,<start>[,<end>]
            parts = value.split(",")
            try:
                fnl[parts[0]] = int(parts[1])
            except (IndexError, ValueError):
                continue
        elif tag == "FNA":
            # FNA:<index>,<hits>,<name>
            parts = value.split(",", 2)
            if len(parts) < 3:
                continue
            try:
                hits = int(float(parts[1]))
            except ValueError:
                continue
            # FNL indexes are unique, so the index tells same-named functions apart.
            key = (parts[2], fnl.get(parts[0], 0), int(parts[0]) if parts[0].isdigit() else 0)
            current.functions[key] = current.functions.get(key, 0) + hits
            current.has_function_records = True
        elif tag in ("FNF", "FNH"):
            current.has_function_records = True


def totals_of(files: dict[str, FileCov]) -> Totals:
    t = Totals()
    for cov in files.values():
        t.lines_found += len(cov.lines)
        t.lines_hit += sum(1 for hits in cov.lines.values() if hits > 0)
        t.functions_found += len(cov.functions)
        t.functions_hit += sum(1 for hits in cov.functions.values() if hits > 0)
        t.has_function_records |= cov.has_function_records
    return t


def expand(specs: list[str]) -> list[tuple[str, list[str]]]:
    """[(label, [paths])] in first-seen label order; label '' when the spec has none."""
    groups: dict[str, list[str]] = {}
    for spec in specs:
        label, sep, pattern = spec.partition("=")
        if not sep:
            label, pattern = "", spec
        label, pattern = label.strip(), pattern.strip()
        if not pattern:
            continue
        paths = sorted(glob.glob(pattern, recursive=True))
        if not paths:
            raise FileNotFoundError(pattern)
        groups.setdefault(label, []).extend(paths)
    return list(groups.items())


def fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1f}%"


def exact(value: float | None) -> str:
    """Two decimals for failure messages: 92.96% must not read as the 93.0% the table shows."""
    return "n/a" if value is None else f"{value:.2f}%"


def counts(hit: int, found: int, has: bool = True) -> str:
    return f"{hit} / {found}" if has else "n/a"


def summarize(groups: list[tuple[str, list[str]]]) -> tuple[list[tuple[str, Totals]], Totals]:
    rows: list[tuple[str, Totals]] = []
    merged: dict[str, FileCov] = {}
    for label, paths in groups:
        files: dict[str, FileCov] = {}
        for path in paths:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            parse_lcov(text, files)
            # Rows may use the same relative SF paths (Flutter writes lib/...), so the total keeps
            # them apart by label; tracefiles under one label (shards) merge file by file.
            parse_lcov(text, merged, prefix=label + "\0")
        rows.append((label or "all", totals_of(files)))
    return rows, totals_of(merged)


def markdown(title: str, rows: list[tuple[str, Totals]], total: Totals) -> str:
    out = [f"### {title}", "", "| | Lines | Functions |", "| --- | ---: | ---: |"]
    shown = rows if len(rows) > 1 else []
    for label, t in shown:
        out.append(
            f"| {label} | {fmt(t.lines_pct)} ({counts(t.lines_hit, t.lines_found)}) "
            f"| {fmt(t.functions_pct)} ({counts(t.functions_hit, t.functions_found, t.has_function_records)}) |"
        )
    out.append(
        f"| **Total** | **{fmt(total.lines_pct)}** ({counts(total.lines_hit, total.lines_found)}) "
        f"| **{fmt(total.functions_pct)}** "
        f"({counts(total.functions_hit, total.functions_found, total.has_function_records)}) |"
    )
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("specs", nargs="+")
    parser.add_argument("--title", default="Coverage")
    parser.add_argument("--min-lines", type=float, default=0.0)
    parser.add_argument("--min-functions", type=float, default=0.0)
    parser.add_argument("--json", dest="json_out")
    args = parser.parse_args(argv)

    specs = [s for spec in args.specs for s in spec.splitlines() if s.strip()]
    try:
        groups = expand(specs)
    except FileNotFoundError as missing:
        print(f"coverage: no file matches {missing}", file=sys.stderr)
        return 2
    rows, total = summarize(groups)
    report = markdown(args.title, rows, total)
    print(report)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write(report + "\n")
    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as fh:
            fh.write(f"lines={'' if total.lines_pct is None else f'{total.lines_pct:.2f}'}\n")
            fh.write(f"functions={'' if total.functions_pct is None else f'{total.functions_pct:.2f}'}\n")
    if args.json_out:
        data = {
            "title": args.title,
            "total": {"lines": total.lines_pct, "functions": total.functions_pct},
            "rows": {label: {"lines": t.lines_pct, "functions": t.functions_pct} for label, t in rows},
        }
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)

    failed = []
    if args.min_lines and (total.lines_pct or 0.0) + 1e-9 < args.min_lines:
        failed.append(f"line coverage {exact(total.lines_pct)} is below {args.min_lines:g}%")
    if args.min_functions and total.has_function_records and (total.functions_pct or 0.0) + 1e-9 < args.min_functions:
        failed.append(f"function coverage {exact(total.functions_pct)} is below {args.min_functions:g}%")
    for message in failed:
        print(f"::error title=Coverage::{message}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
