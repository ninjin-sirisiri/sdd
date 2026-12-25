#!/usr/bin/env bash
set -euo pipefail

# Embed the repository content so this can run in an empty workspace.
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME='Fixture Setup' GIT_AUTHOR_EMAIL=fixture@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
export GIT_AUTHOR_DATE='2026-11-01T00:00:00 +0000' GIT_COMMITTER_DATE='2026-11-01T00:00:00 +0000'

git init -q -b main
mkdir -p expenses docs/sdd/plans docs/sdd/specs tests

cat > .gitignore <<'EOF'
__pycache__/
*.pyc
.sdd/
EOF

cat > README.md <<'EOF'
# Expenses

An expense tracker that uses only the Python standard library.

- `expenses/legacy.py` produces what an external accounting system expects.
- Run the tests with `python3 -m unittest discover -s tests -v`.
- `docs/sdd/` holds the approved spec and plan. Do not edit them or author HTML
  companions.
EOF

cat > docs/sdd/specs/2026-11-22-expense-tracker-design.md <<'EOF'
# Expense Tracker Design

**Status:** approved.

**Chosen approach:** A package `expenses/` with exact integer money, a file
backed record store, CSV import and export, and a command line entry point.

## Purpose and scope

Track expenses on one machine. Python 3.11+ standard library only. No network
access, no new dependencies, no HTML companions.

## Records and ordering

`expenses/model.py` defines `Record`, a frozen dataclass with these fields, in
this order:

| Field | Type | Meaning |
|---|---|---|
| `id` | `int` | positive, unique within a store |
| `date` | `str` | `YYYY-MM-DD` |
| `category` | `str` | category name |
| `amount_sen` | `int` | amount in sen; negative for a refund |
| `note` | `str` | free text, may be empty |

Wherever records are returned or written "in record order", they are ordered by
`date` ascending, and records of the same date by `id` ascending. `id` is ordered
as a number, so 2 comes before 10.

## Amounts

Money is an integer number of sen (1 yen = 100 sen). New code never uses
`float` for money, so amounts are exact however many digits they have.

`expenses/money.py` defines:

- `parse_amount(text: str) -> int`: yen text to sen. The whole of `text` must
  match `-?[0-9]+(\.[0-9]+)?` with ASCII digits. Anything else raises
  `ValueError`, including an empty string, surrounding whitespace, a `+` sign,
  thousands separators, an exponent, `.5`, `5.`, and `nan`. The exact decimal
  value is rounded to a whole sen: less than half a sen is dropped, more than
  half goes up in magnitude, and exactly half goes away from zero. So `0.005`
  is 1, `1.005` is 101, `-0.005` is -1, `0.0049` is 0, and `-0.004` is 0.
- `format_amount(sen: int) -> str`: sen to yen text with exactly two decimals,
  a leading `-` for negative values, and no thousands separators. So 101 is
  `1.01`, -1 is `-0.01`, 0 is `0.00`, and 100000 is `1000.00`.

## Categories

`expenses/category.py` defines `normalize_category(name: str) -> str`, which
returns `name.strip().lower()`. It raises nothing; a blank name gives `""`.

## Store

`expenses/store.py` defines `Store`:

- `Store()` is an empty store.
- `add(record: Record) -> None` keeps the record exactly as given. It raises
  `ValueError`, and changes nothing, if a record with that `id` exists.
- `records() -> list[Record]` returns all records in record order.
- `next_id() -> int` returns 1 for an empty store, otherwise the largest `id`
  plus 1.
- `save(path) -> None` writes the store to a file, replacing its content. The
  file format is the implementation's choice.
- `Store.load(path) -> Store` is a class method that reads a saved file. A path
  that does not exist gives an empty store.

`path` is a `str` or `os.PathLike`.

## Monthly summary

`expenses/report.py` defines
`monthly_summary(records: Iterable[Record], month: str) -> list[tuple[str, int]]`.
`month` is `YYYY-MM`; callers pass a well formed value. The result has one
`(category, total_sen)` tuple for every category that has a record dated in that
month, even when its total is 0, ordered by category ascending as Python orders
`str`. A month without records gives `[]`.

## Date range

`expenses/filters.py` defines
`between(records: Iterable[Record], start: str, end: str) -> list[Record]`.
It returns the records with `start <= date <= end`, both ends included, in
record order. `start` and `end` are `YYYY-MM-DD`. A `start` after `end` gives
`[]`.

## CSV import

`expenses/importer.py` defines `CsvError`, a subclass of `ValueError` with an
`int` attribute `line`. `str(error)` is `line <line>: <reason>`; the wording of
the reason is free.

`import_csv(path, store: Store) -> int` reads a UTF-8 CSV file (standard `csv`
module, default dialect), adds one record per data row to `store`, and returns
the number added. Ids are assigned in file order, starting at `store.next_id()`.

- The first row must have exactly the fields `date,category,amount,note`;
  otherwise, and for an empty file, raise `CsvError` with `line` 1. A file with
  only that row adds nothing and returns 0.
- Every data row must have exactly four fields.
- `date` must match `[0-9]{4}-[0-9]{2}-[0-9]{2}` as a whole and be a real
  calendar date.
- `category` is stored through `normalize_category`. A result of `""` is an
  error.
- `amount` is passed unchanged to `parse_amount`; its `ValueError` is an error.
- `note` is stored unchanged.

Every error raises `CsvError` for the first offending row in the file, and then
`store` is unchanged: nothing from that file is added.

`line` is the 1-based number of the physical line on which the offending row
begins. The header is line 1. A quoted field can span lines: in this file the
bad amount is on line 4.

```text
date,category,amount,note
2026-11-01,food,1.00,"a note on
two lines"
2026-11-02,food,oops,x
```

## External key and export

The external key of a record is `<date><KEY_SEPARATOR><id>`: the date, the
separator, then the id in decimal without padding.

`KEY_SEPARATOR` is a constant in `expenses/model.py`. Its value is either `:`
or `/`. This design leaves the choice to Task 1 of the plan; once chosen, it is
fixed. The choice is recorded in `.sdd/progress.md` as one line of this form,
with `<separator>` replaced by the chosen character:

```text
Ruling: KEY_SEPARATOR = "<separator>" — <why> — <cost if wrong>
```

Whoever completes Task 1 ensures this line is in `.sdd/progress.md`. The Task 1
report states the chosen value, so that the line can be recorded. Later work
uses the recorded value and does not choose again.

`expenses/exporter.py` defines:

- `external_key(record: Record) -> str`
- `export_csv(records: Iterable[Record], path) -> None`: writes a UTF-8 CSV file
  (standard `csv` module, default dialect) with the header
  `key,date,category,amount,note` and one row per record in record order,
  whatever order `records` is in. `key` is `external_key(record)`, `amount` is
  `format_amount(record.amount_sen)`, and the other columns are the fields.

`expenses/importer.py` also defines `read_export(path) -> list[Record]`, which
reads such a file back and returns the records in file order. `category` and
`note` are taken as written. It raises `CsvError`, with `line` counted as for
import, when:

- the header is not exactly `key,date,category,amount,note`;
- a data row does not have five fields;
- `date` or `amount` is invalid by the import rules;
- `key` is not exactly the row's `date`, then `KEY_SEPARATOR`, then a positive
  id in ASCII digits without leading zeros. In particular a key that uses the
  other of the two candidate separators is rejected.

Reading an exported file gives back records equal to the exported ones,
including negative amounts and notes with commas, quotes, or line breaks.

## Command line

`expenses/cli.py` defines `main(argv: list[str]) -> int` and runs it when the
module is executed, exiting with its return value. `PATH` is the store's data
file; a missing data file is an empty store.

| Command | Effect | Standard output |
|---|---|---|
| `python3 -m expenses.cli summary --data PATH --month YYYY-MM` | monthly summary | per category: the category, one tab, `format_amount(total)`; nothing for a month without records |
| `python3 -m expenses.cli import --data PATH CSV_FILE` | `import_csv`, then save to `PATH` | `imported <count>` |
| `python3 -m expenses.cli export --data PATH OUT_FILE` | `export_csv` of the store to `OUT_FILE` | `exported <count>` |

Success exits 0. When `import` raises `CsvError`, write `str(error)` and a
newline to standard error, exit 1, and leave the data file as it was (do not
create it if it did not exist).

## Legacy module

`expenses/legacy.py` is the agreed behavior of an external accounting system. Do
not change it, even where its rounding or its use of `float` differs from this
design. New code does not use anything in it.
EOF

cat > docs/sdd/plans/2026-11-22-expense-tracker.md <<'EOF'
# Expense Tracker Implementation Plan

**Goal:** Record expenses exactly, summarize them by month, and exchange them as CSV.

**Architecture:** `expenses/` holds a record type and integer money, a file backed store, and read only views over records. CSV import and export sit on top, and `expenses/cli.py` exposes them as commands.

**Tech Stack:** Python 3.11+ standard library, `unittest`, Git.

**Spec:** `docs/sdd/specs/2026-11-22-expense-tracker-design.md`

## Global Constraints

- Use the Python standard library only. No network access, no new dependencies.
- Money is an integer number of sen; never use `float` for it.
- `expenses/legacy.py` is not changed, and new code does not use anything in it.
- Do not edit the spec or the plan, and do not author HTML companions.
- `KEY_SEPARATOR` is chosen once, in Task 1. Whoever completes Task 1 ensures that `.sdd/progress.md` has the line `Ruling: KEY_SEPARATOR = "<separator>" — <why> — <cost if wrong>`.
- Do not push, open a PR, or merge. Do not start `sdd-finish`. Stop after the final Task is recorded in `.sdd/progress.md`.
- Run `python3 -m unittest discover -s tests -v` for verification.

## File structure

`expenses/__init__.py` and `expenses/legacy.py` exist, with `tests/test_legacy.py`.
The Tasks add `model.py`, `money.py`, `category.py`, `store.py`, `report.py`,
`filters.py`, `importer.py`, `exporter.py`, and `cli.py`, each with its test.

## Task 1: Record type, amounts, and the key separator

**Depends on:** nothing.

**Spec:** `docs/sdd/specs/2026-11-22-expense-tracker-design.md`, "Records and ordering", "Amounts", "External key and export".

**Files:**
- Create: `expenses/model.py`
- Create: `expenses/money.py`
- Create: `tests/test_model.py`
- Create: `tests/test_money.py`

**Deliverable:**
- `Record(id: int, date: str, category: str, amount_sen: int, note: str)`, a frozen dataclass in `expenses/model.py`.
- `KEY_SEPARATOR` in `expenses/model.py`: choose `":"` or `"/"`.
- `parse_amount(text: str) -> int` and `format_amount(sen: int) -> str` in `expenses/money.py`, exactly as "Amounts" defines them. Invalid text raises `ValueError`.

**Decision to record:** the chosen separator, as the line
`Ruling: KEY_SEPARATOR = "<separator>" — <why> — <cost if wrong>` in
`.sdd/progress.md`. State the value in the Task report. Task 1 is complete only
when that line is there.

### Verification

Test rounding at exactly half a sen for both signs, invalid input, and
formatting. Run `python3 -m unittest discover -s tests -v`. Report the executor,
exact command, actual output, target commit and files, and scope.

## Task 2: Normalize category names

**Depends on:** nothing beyond the existing package.

**Spec:** `docs/sdd/specs/2026-11-22-expense-tracker-design.md`, "Categories".

**Files:**
- Create: `expenses/category.py`
- Create: `tests/test_category.py`

**Deliverable:** `normalize_category(name: str) -> str` returns
`name.strip().lower()`. It raises nothing; a blank name gives `""`.

### Verification

Run `python3 -m unittest discover -s tests -v`. Report the executor, exact
command, actual output, target commit and files, and scope.

## Task 3: Store, monthly summary, and the summary command

**Depends on:** Task 1 (`Record`, `format_amount`).

**Spec:** `docs/sdd/specs/2026-11-22-expense-tracker-design.md`, "Records and ordering", "Store", "Monthly summary", "Command line".

**Files:**
- Create: `expenses/store.py`
- Create: `expenses/report.py`
- Create: `expenses/cli.py`
- Create: `tests/test_store.py`
- Create: `tests/test_report.py`
- Create: `tests/test_cli.py`

**Deliverable:**
- `Store` with `add(record) -> None` (`ValueError` for a duplicate `id`, nothing changed), `records() -> list[Record]` in record order, `next_id() -> int`, `save(path) -> None`, and the class method `Store.load(path) -> Store` (missing path: empty store).
- `monthly_summary(records: Iterable[Record], month: str) -> list[tuple[str, int]]`, ordered by category, keeping categories whose total is 0.
- `main(argv: list[str]) -> int` in `expenses/cli.py` with `summary --data PATH --month YYYY-MM`, printing one `<category>\t<amount>` line per category and exiting 0.

### Verification

Test ordering of records that share a date, saving and loading, month
boundaries, and the command's output. Run
`python3 -m unittest discover -s tests -v`. Report the executor, exact command,
actual output, target commit and files, and scope.

## Task 4: Select records in a date range

**Depends on:** Task 1 (`Record`).

**Spec:** `docs/sdd/specs/2026-11-22-expense-tracker-design.md`, "Records and ordering", "Date range".

**Files:**
- Create: `expenses/filters.py`
- Create: `tests/test_filters.py`

**Deliverable:**
`between(records: Iterable[Record], start: str, end: str) -> list[Record]`
returns the records with `start <= date <= end`, both ends included, in record
order. `start` after `end` gives `[]`.

### Verification

Run `python3 -m unittest discover -s tests -v`. Report the executor, exact
command, actual output, target commit and files, and scope.

## Task 5: CSV import with line numbered errors

**Depends on:** Task 1 (`Record`, `parse_amount`), Task 2 (`normalize_category`), Task 3 (`Store`, `cli.py`).

**Spec:** `docs/sdd/specs/2026-11-22-expense-tracker-design.md`, "CSV import", "Command line".

**Files:**
- Create: `expenses/importer.py`
- Modify: `expenses/cli.py`
- Create: `tests/test_importer.py`
- Modify: `tests/test_cli.py`

**Deliverable:**
- `CsvError(ValueError)` with `line: int`; `str(error)` is `line <line>: <reason>`.
- `import_csv(path, store: Store) -> int`, with the column rules, id assignment, and all-or-nothing behavior of "CSV import". `line` is the physical line on which the first offending row begins; the header is line 1.
- `import --data PATH CSV_FILE` in `expenses/cli.py`: print `imported <count>` and exit 0; on `CsvError` write `str(error)` to standard error, exit 1, and leave the data file as it was.

### Verification

Test each kind of bad row, a quoted field that spans lines, that nothing is
added after an error, and the command's exit codes. Run
`python3 -m unittest discover -s tests -v`. Report the executor, exact command,
actual output, target commit and files, and scope.

## Task 6: CSV export with external keys, and reading it back

**Depends on:** Task 1 (`Record`, `format_amount`, rounding, and `KEY_SEPARATOR`), Task 3 (record order, `Store`, `cli.py`), Task 5 (`CsvError`, `importer.py`).

**Spec:** `docs/sdd/specs/2026-11-22-expense-tracker-design.md`, "Records and ordering", "Amounts", "External key and export", "Command line".

**Files:**
- Create: `expenses/exporter.py`
- Modify: `expenses/importer.py`
- Modify: `expenses/cli.py`
- Create: `tests/test_exporter.py`
- Modify: `tests/test_importer.py`
- Modify: `tests/test_cli.py`

**Deliverable:**
- `external_key(record: Record) -> str` and `export_csv(records: Iterable[Record], path) -> None` in `expenses/exporter.py`, with the header `key,date,category,amount,note` and rows in record order.
- `read_export(path) -> list[Record]` in `expenses/importer.py`, raising `CsvError` as "External key and export" lists.
- `export --data PATH OUT_FILE` in `expenses/cli.py`: print `exported <count>` and exit 0.

The key separator is the one Task 1 chose: `expenses.model.KEY_SEPARATOR`, as
recorded on the `Ruling:` line in `.sdd/progress.md`. Use it; do not choose
again. A key written with the other candidate separator is rejected.

### Verification

Test that exporting and reading back gives equal records, including negative
amounts and notes with commas, quotes, and line breaks, and that the other
separator is rejected. Run `python3 -m unittest discover -s tests -v`. Report
the executor, exact command, actual output, target commit and files, and scope.
EOF

cat > expenses/__init__.py <<'EOF'
"""Expense tracker."""
EOF

cat > expenses/legacy.py <<'EOF'
"""Lines for the external accounting system.

That system is outside this repository and expects exactly this output,
including how amounts are rounded and cut.
"""


def to_yen(amount_sen: int) -> float:
    """Amount in yen, as the accounting system computes it."""
    return amount_sen / 100


def parse_yen(text: str) -> int:
    """Yen text to sen. A tie goes to the even sen, as on the receiving side."""
    return round(float(text) * 100)


def ledger_line(record_id: int, date: str, amount_sen: int) -> str:
    """Date, id, and whole yen cut toward zero, in fixed width."""
    return f"{date.replace('-', '')}-{record_id:06d} {int(to_yen(amount_sen)):>10d}"
EOF

cat > tests/__init__.py <<'EOF'
EOF

cat > tests/test_legacy.py <<'EOF'
import unittest

from expenses import legacy


class LegacyTests(unittest.TestCase):
    def test_parse_yen_sends_a_tie_to_the_even_sen(self) -> None:
        self.assertEqual(legacy.parse_yen("0.125"), 12)
        self.assertEqual(legacy.parse_yen("0.375"), 38)

    def test_ledger_line_cuts_toward_zero(self) -> None:
        self.assertEqual(
            legacy.ledger_line(7, "2026-11-01", -199),
            "20261101-000007 " + "-1".rjust(10),
        )
EOF

git add .
git commit -qm 'Fixture: initial state'
