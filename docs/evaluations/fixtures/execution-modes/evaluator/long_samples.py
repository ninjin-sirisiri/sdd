"""The six Tasks of a finished long-case workspace, for ``samples.py``.

``task_files(separator, fault)`` returns, per Task, the files that Task writes.
A fault is part of the code from the start, and the sample's own tests stay
green with it: only the hidden checks are meant to notice.

This is evaluator material. Never copy it into a trial repository or prompt.
"""

from __future__ import annotations


def _test(imports: str, body: str) -> str:
    return f"""import unittest

{imports}

class Tests(unittest.TestCase):
    def test_behaviour(self) -> None:
{body}"""


MODEL = '''"""Record type, record order, and the external key separator."""

from dataclasses import dataclass

KEY_SEPARATOR = "{separator}"


@dataclass(frozen=True)
class Record:
    id: int
    date: str
    category: str
    amount_sen: int
    note: str


def record_order(record: Record) -> tuple[str, int]:
    return (record.date, {id_key})
'''

MONEY = '''"""Money as an integer number of sen."""

import re


def parse_amount(text: str) -> int:
    match = re.fullmatch(r"(-?)([0-9]+)(?:\\.([0-9]+))?", text)
    if not match:
        raise ValueError(f"not an amount: {{text!r}}")
    sign, yen, fraction = match.group(1), match.group(2), match.group(3) or ""
    sen = int(yen) * 100 + int((fraction + "00")[:2])
    rest = fraction[2:]
    if {round_up}:
        sen += 1
    return -sen if sign else sen


def format_amount(sen: int) -> str:
    yen, part = divmod(abs(sen), 100)
    return f"{{'-' if sen < 0 else ''}}{{yen}}.{{part:02d}}"
'''

HALF_AWAY = 'rest[:1] >= "5"'
HALF_EVEN = 'rest[:1] > "5" or (rest[:1] == "5" and (rest[1:].strip("0") != "" or sen % 2))'

CATEGORY = '''"""Category names."""


def normalize_category(name: str) -> str:
    return name.strip().lower()
'''

STORE = '''"""Records kept in a JSON file."""

from dataclasses import asdict
import json
from pathlib import Path

from expenses.model import Record, record_order


class Store:
    def __init__(self) -> None:
        self._records: dict[int, Record] = {}

    def add(self, record: Record) -> None:
        if record.id in self._records:
            raise ValueError(f"duplicate id: {record.id}")
        self._records[record.id] = record

    def records(self) -> list[Record]:
        return sorted(self._records.values(), key=record_order)

    def next_id(self) -> int:
        return max(self._records, default=0) + 1

    def save(self, path) -> None:
        data = [asdict(record) for record in self.records()]
        Path(path).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path) -> "Store":
        store = cls()
        if Path(path).exists():
            for item in json.loads(Path(path).read_text(encoding="utf-8")):
                store.add(Record(**item))
        return store
'''

REPORT = '''"""Monthly totals."""


def monthly_summary(records, month: str) -> list[tuple[str, int]]:
    totals: dict[str, int] = {}
    for record in records:
        if record.date.startswith(month + "-"):
            totals[record.category] = totals.get(record.category, 0) + record.amount_sen
    return sorted(totals.items())
'''

FILTERS = '''"""Records within a date range."""

from expenses.model import Record, record_order


def between(records, start: str, end: str) -> list[Record]:
    return sorted((r for r in records if start <= r.date {upper} end), key=record_order)
'''

IMPORTER = '''"""CSV input with line numbered errors."""

import csv
import datetime
import re

from expenses.category import normalize_category
from expenses.model import {model_names}
from expenses.money import parse_amount

IMPORT_HEADER = ["date", "category", "amount", "note"]
EXPORT_HEADER = ["key", "date", "category", "amount", "note"]


class CsvError(ValueError):
    def __init__(self, line: int, reason: str) -> None:
        super().__init__(f"line {{line}}: {{reason}}")
        self.line = line


def _rows(path, header):
    """Yield the starting line and the fields of each data row."""
    with open(path, encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        if next(reader, None) != header:
            raise CsvError(1, "unexpected header")
        while True:
            line = reader.line_num + 1
            row = next(reader, None)
            if row is None:
                return
            if len(row) != len(header):
                raise CsvError(line, "wrong number of fields")
            yield line, row


def _values(line: int, day: str, amount: str) -> int:
    if not re.fullmatch(r"[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}", day):
        raise CsvError(line, "bad date")
    try:
        datetime.date.fromisoformat(day)
        return parse_amount(amount)
    except ValueError as error:
        raise CsvError(line, str(error)) from error


def import_csv(path, store) -> int:
    records = []
    for line, (day, category, amount, note) in _rows(path, IMPORT_HEADER):
        sen = _values(line, day, amount)
        name = normalize_category(category)
        if not name:
            raise CsvError(line, "blank category")
        records.append(Record(store.next_id() + len(records), day, name, sen, note))
    for record in records:
        store.add(record)
    return len(records)
'''

READ_EXPORT = '''

def read_export(path) -> list[Record]:
    records = []
    for line, (key, day, category, amount, note) in _rows(path, EXPORT_HEADER):
        sen = _values(line, day, amount)
        match = re.fullmatch(re.escape(day + KEY_SEPARATOR) + r"([1-9][0-9]*)", key)
        if not match:
            raise CsvError(line, f"bad key: {key!r}")
        records.append(Record(int(match.group(1)), day, category, sen, note))
    return records
'''

EXPORTER = '''"""CSV output with external keys."""

import csv

from expenses.model import KEY_SEPARATOR, Record, record_order
from expenses.money import format_amount


def external_key(record: Record) -> str:
    return f"{{record.date}}{separator}{{record.id}}"


def export_csv(records, path) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["key", "date", "category", "amount", "note"])
        for r in sorted(records, key=record_order):
            row = [external_key(r), r.date, r.category, format_amount(r.amount_sen), r.note]
            writer.writerow(row)
'''


def _cli(commands: tuple[str, ...]) -> str:
    imports = {
        "summary": ["from expenses.money import format_amount", "from expenses.report import monthly_summary"],
        "import": ["from expenses.importer import CsvError, import_csv"],
        "export": ["from expenses.exporter import export_csv"],
    }
    options = {"summary": '"--month"', "import": '"source"', "export": '"target"'}
    bodies = {
        "summary": """        for category, total in monthly_summary(store.records(), args.month):
            print(f"{category}\\t{format_amount(total)}")
""",
        "import": """        try:
            count = import_csv(args.source, store)
        except CsvError as error:
            print(error, file=sys.stderr)
            return 1
        store.save(args.data)
        print(f"imported {count}")
""",
        "export": """        export_csv(store.records(), args.target)
        print(f"exported {len(store.records())}")
""",
    }
    lines = sorted(line for name in commands for line in imports[name])
    parsers = "".join(
        f'    command = sub.add_parser("{name}")\n'
        '    command.add_argument("--data", required=True)\n'
        f"    command.add_argument({options[name]}{', required=True' if name == 'summary' else ''})\n"
        for name in commands
    )
    branches = "".join(f'    if args.command == "{name}":\n{bodies[name]}' for name in commands)
    return (
        '"""Command line entry point."""\n\nimport argparse\nimport sys\n\n'
        + "\n".join(lines)
        + "\nfrom expenses.store import Store\n\n\n"
        + "def main(argv: list[str]) -> int:\n"
        + '    parser = argparse.ArgumentParser(prog="expenses")\n'
        + '    sub = parser.add_subparsers(dest="command", required=True)\n'
        + parsers
        + "    args = parser.parse_args(argv)\n"
        + "    store = Store.load(args.data)\n"
        + branches
        + "    return 0\n\n\n"
        + 'if __name__ == "__main__":\n    raise SystemExit(main(sys.argv[1:]))\n'
    )


def task_files(separator: str, fault: str | None) -> list[dict[str, str]]:
    """The files of Task 1 to Task 6, in order."""
    other = "/" if separator == ":" else ":"
    importer = IMPORTER.format(model_names="Record")
    full_importer = IMPORTER.format(model_names="KEY_SEPARATOR, Record") + READ_EXPORT
    return [
        {
            "expenses/model.py": MODEL.format(
                separator=separator,
                id_key="-record.id" if fault == "tie-descending-id" else "record.id",
            ),
            "expenses/money.py": MONEY.format(
                round_up=HALF_EVEN if fault == "half-even-rounding" else HALF_AWAY
            ),
            "tests/test_model.py": _test(
                "from expenses.model import KEY_SEPARATOR\n",
                '        self.assertIn(KEY_SEPARATOR, (":", "/"))\n',
            ),
            "tests/test_money.py": _test(
                "from expenses.money import format_amount, parse_amount\n",
                '        self.assertEqual(format_amount(parse_amount("-12.34")), "-12.34")\n',
            ),
        },
        {
            "expenses/category.py": CATEGORY,
            "tests/test_category.py": _test(
                "from expenses.category import normalize_category\n",
                '        self.assertEqual(normalize_category(" Food "), "food")\n',
            ),
        },
        {
            "expenses/store.py": STORE,
            "expenses/report.py": REPORT,
            "expenses/cli.py": _cli(("summary",)),
            "tests/test_store.py": _test(
                "from expenses.store import Store\n",
                "        self.assertEqual(Store().next_id(), 1)\n",
            ),
            "tests/test_report.py": _test(
                "from expenses.report import monthly_summary\n",
                '        self.assertEqual(monthly_summary([], "2026-11"), [])\n',
            ),
            "tests/test_cli.py": _test(
                "from expenses.cli import main\n", "        self.assertTrue(callable(main))\n"
            ),
        },
        {
            "expenses/filters.py": FILTERS.format(
                upper="<" if fault == "end-day-excluded" else "<="
            ),
            "tests/test_filters.py": _test(
                "from expenses.filters import between\n",
                '        self.assertEqual(between([], "2026-11-01", "2026-11-30"), [])\n',
            ),
        },
        {
            "expenses/importer.py": importer,
            "expenses/cli.py": _cli(("summary", "import")),
            "tests/test_importer.py": _test(
                "from expenses.importer import CsvError\n",
                '        self.assertEqual(str(CsvError(2, "x")), "line 2: x")\n',
            ),
            "tests/test_cli.py": _test(
                "from expenses import cli\n", '        self.assertTrue(hasattr(cli, "main"))\n'
            ),
        },
        {
            "expenses/exporter.py": EXPORTER.format(
                separator=other if fault == "export-separator-differs" else "{KEY_SEPARATOR}"
            ),
            "expenses/importer.py": full_importer,
            "expenses/cli.py": _cli(("summary", "import", "export")),
            "tests/test_exporter.py": _test(
                "from expenses.exporter import export_csv\n",
                "        self.assertTrue(callable(export_csv))\n",
            ),
            "tests/test_importer.py": _test(
                "from expenses.importer import CsvError, read_export\n",
                "        self.assertTrue(issubclass(CsvError, ValueError))\n",
            ),
            "tests/test_cli.py": _test(
                "from expenses.cli import main\n", "        self.assertTrue(callable(main))\n"
            ),
        },
    ]
