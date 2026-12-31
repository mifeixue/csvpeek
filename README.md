# csvpeek

[![Tests](https://github.com/mifeixue/csvpeek/actions/workflows/tests.yml/badge.svg)](https://github.com/mifeixue/csvpeek/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

`csvpeek` is a tiny, dependency-free command-line tool for taking a quick look at
a CSV file before writing an import script or opening a spreadsheet.

It reports column types, missing values, distinct counts, and a few example
values.

## Features

- Automatic detection of `,`, `;`, tab, and `|` delimiters
- Type inference for integers, floats, booleans, ISO dates, and ISO datetimes
- Empty-value and unique-value counts
- Human-readable output or structured JSON
- Multiple files and standard input
- Python standard library only

## Requirements

- Python 3.9 or newer
- No third-party packages

## Installation

Install the command from a local checkout:

```bash
python3 -m pip install .
csvpeek people.csv
```

Or run it directly without installing:

```bash
python3 csvpeek.py people.csv
```

## Usage

Inspect one file:

```bash
python3 csvpeek.py people.csv
```

Inspect several files:

```bash
python3 csvpeek.py data/*.csv
```

Read CSV data from another command:

```bash
cat people.csv | python3 csvpeek.py -
```

Emit JSON for further processing:

```bash
python3 csvpeek.py --json people.csv
```

Override delimiter detection:

```bash
python3 csvpeek.py --delimiter ';' people.csv
```

Use `\t` for a tab-delimited file:

```bash
python3 csvpeek.py --delimiter '\t' people.tsv
```

Example output:

```text
source: people.csv
rows: 3 | columns: 4 | delimiter: ','
- id: integer | non-empty: 3 | empty: 0 | unique: 3 | examples: 1, 2, 3
- name: text | non-empty: 3 | empty: 0 | unique: 3 | examples: Ada, Lin, Sam
- active: boolean | non-empty: 3 | empty: 0 | unique: 2 | examples: true, false
- score: float | non-empty: 2 | empty: 1 | unique: 2 | examples: 9.5, 8.0
```

When `--json` is used with one input, the output is one JSON object. With
multiple inputs, it is an array of profile objects.

## Delimiter and type detection

Delimiter detection uses Python's `csv.Sniffer` on the first 8 KiB. If sniffing
fails, the comma delimiter is used. Type inference looks at all non-empty values
in a column:

- Values `true` and `false`, in any letter case, are recognized as booleans.
- Values that all parse as integers are reported as `integer`.
- Other numeric values that parse as floats are reported as `float`.
- ISO dates such as `2025-01-31` are reported as `date`.
- ISO datetimes such as `2025-01-31T14:30` are reported as `datetime`.
- Any mixed or unrecognized values are reported as `text`.

Empty headers are renamed to `column_N`. Duplicate headers receive `_2`, `_3`,
and later suffixes. Rows with too few or too many fields are padded or trimmed,
and the profile reports how many rows had an unexpected width.

## Development

Run the tests:

```bash
python3 -m unittest -v
```

## Limitations

- The input is read into memory, so this tool is intended for quick inspection
  rather than streaming gigabyte-scale datasets.
- Type inference is heuristic. For example, values such as `00012` are treated
  as integers even if they are identifiers that happen to contain only digits.
- Only comma, semicolon, tab, and pipe delimiters are auto-detected.

## License

MIT
