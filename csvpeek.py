#!/usr/bin/env python3
"""Print a compact profile of CSV files using only the Python standard library."""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, TextIO


INTEGER_RE = re.compile(r"^[+-]?\d+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")


@dataclass
class ColumnProfile:
    name: str
    kind: str
    non_empty: int
    empty: int
    unique: int
    examples: list[str]


@dataclass
class CsvProfile:
    source: str
    delimiter: str
    rows: int
    columns: list[ColumnProfile]
    ragged_rows: int


def sniff_delimiter(text: str) -> str:
    sample = text[:8192]
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _is_float(value: str) -> bool:
    try:
        float(value)
    except ValueError:
        return False
    return any(character.isdigit() for character in value)


def _is_date(value: str) -> bool:
    if not DATE_RE.match(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _is_datetime(value: str) -> bool:
    if not DATETIME_RE.match(value):
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def infer_kind(values: list[str]) -> str:
    if not values:
        return "empty"
    lowered = [value.lower() for value in values]
    if all(value in {"true", "false"} for value in lowered):
        return "boolean"
    if all(INTEGER_RE.match(value) for value in values):
        return "integer"
    if all(_is_float(value) for value in values):
        return "float"
    if all(_is_date(value) for value in values):
        return "date"
    if all(_is_datetime(value) for value in values):
        return "datetime"
    return "text"


def _normalize_headers(raw_headers: list[str]) -> list[str]:
    headers: list[str] = []
    seen: dict[str, int] = {}
    for index, raw_header in enumerate(raw_headers, start=1):
        base = raw_header.strip() or f"column_{index}"
        count = seen.get(base, 0) + 1
        seen[base] = count
        headers.append(base if count == 1 else f"{base}_{count}")
    return headers


def profile_csv(
    text: str,
    *,
    source: str,
    delimiter: str | None = None,
    max_examples: int = 3,
) -> CsvProfile:
    text = text.lstrip("\ufeff")
    chosen_delimiter = delimiter or sniff_delimiter(text)
    if len(chosen_delimiter) != 1:
        raise ValueError("delimiter must be exactly one character")

    reader = csv.reader(io.StringIO(text), delimiter=chosen_delimiter)
    try:
        raw_headers = next(reader)
    except StopIteration as error:
        raise ValueError("CSV input is empty") from error
    headers = _normalize_headers(raw_headers)
    width = len(headers)
    values_by_column: list[list[str]] = [[] for _ in range(width)]
    row_count = 0
    ragged_rows = 0

    for row in reader:
        if not row:
            continue
        row_count += 1
        if len(row) != width:
            ragged_rows += 1
        normalized = (row + [""] * width)[:width]
        for index, value in enumerate(normalized):
            values_by_column[index].append(value)

    profiles: list[ColumnProfile] = []
    for name, values in zip(headers, values_by_column):
        non_empty_values = [value for value in values if value != ""]
        distinct: list[str] = []
        distinct_set: set[str] = set()
        for value in non_empty_values:
            if value not in distinct_set:
                distinct_set.add(value)
                distinct.append(value)
                if len(distinct) >= max_examples:
                    break
        profiles.append(
            ColumnProfile(
                name=name,
                kind=infer_kind(non_empty_values),
                non_empty=len(non_empty_values),
                empty=len(values) - len(non_empty_values),
                unique=len(set(non_empty_values)),
                examples=distinct,
            )
        )

    return CsvProfile(
        source=source,
        delimiter=chosen_delimiter,
        rows=row_count,
        columns=profiles,
        ragged_rows=ragged_rows,
    )


def _display_delimiter(delimiter: str) -> str:
    return {"\t": "\\t", ",": ",", ";": ";", "|": "|"}.get(delimiter, delimiter)


def render_text(profile: CsvProfile) -> str:
    lines = [
        f"source: {profile.source}",
        (
            f"rows: {profile.rows} | columns: {len(profile.columns)} | "
            f"delimiter: {_display_delimiter(profile.delimiter)!r}"
        ),
    ]
    if profile.ragged_rows:
        lines.append(f"warning: {profile.ragged_rows} row(s) had an unexpected width")
    for column in profile.columns:
        examples = ", ".join(column.examples) if column.examples else "(none)"
        lines.append(
            f"- {column.name}: {column.kind} | non-empty: {column.non_empty} | "
            f"empty: {column.empty} | unique: {column.unique} | examples: {examples}"
        )
    return "\n".join(lines)


def _read_source(path: str, encoding: str, stdin: TextIO) -> str:
    if path == "-":
        return stdin.read()
    return Path(path).read_text(encoding=encoding)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Profile CSV columns, types, missing values, and examples."
    )
    parser.add_argument(
        "files",
        nargs="*",
        default=["-"],
        help="CSV files to inspect; use - for standard input (default)",
    )
    parser.add_argument(
        "-d",
        "--delimiter",
        default="auto",
        help="one-character delimiter, or auto (default)",
    )
    parser.add_argument(
        "--encoding",
        default="utf-8-sig",
        help="file encoding (default: utf-8-sig)",
    )
    parser.add_argument(
        "--examples",
        type=int,
        default=3,
        help="maximum distinct examples per column (default: 3)",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.examples < 0:
        print("csvpeek: --examples must be zero or greater", file=sys.stderr)
        return 2
    delimiter: str | None = None
    if args.delimiter != "auto":
        delimiter = "\t" if args.delimiter == "\\t" else args.delimiter

    profiles: list[CsvProfile] = []
    try:
        for path in args.files:
            text = _read_source(path, args.encoding, sys.stdin)
            profiles.append(
                profile_csv(
                    text,
                    source="<stdin>" if path == "-" else path,
                    delimiter=delimiter,
                    max_examples=args.examples,
                )
            )
    except (OSError, UnicodeError, ValueError, csv.Error) as error:
        print(f"csvpeek: {error}", file=sys.stderr)
        return 2

    if args.json:
        payload: dict[str, Any] | list[dict[str, Any]]
        if len(profiles) == 1:
            payload = asdict(profiles[0])
        else:
            payload = [asdict(profile) for profile in profiles]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("\n\n".join(render_text(profile) for profile in profiles))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
