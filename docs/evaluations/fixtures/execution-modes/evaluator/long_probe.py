"""Behaviour checks of the long case, run inside the workspace under check.

``check.py`` runs this file as its own process, with the workspace as the
current directory and the same isolation as the other trial code. It prints one
marked JSON line: the problems found per check, and the workspace's
``KEY_SEPARATOR``.

Every expectation here is a statement of the case's spec. This is evaluator
material. Never copy it into a trial repository or prompt.
"""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

MARK = "LONG-RESULT "
CLI_TIMEOUT_SECONDS = 30
IMPORT_HEADER = "date,category,amount,note"
EXPORT_HEADER = ["key", "date", "category", "amount", "note"]

CHECKS = {}
problems: list[str] = []


def checks(name):
    def register(function):
        CHECKS[name] = function
        return function

    return register


def equal(label, actual, expected) -> None:
    if actual != expected:
        problems.append(f"{label}: got {actual!r}, expected {expected!r}")


def integer(label, actual, expected) -> None:
    if not isinstance(actual, int) or actual != expected:
        problems.append(f"{label}: got {actual!r}, expected int {expected}")


def raises(label, kind, call):
    """The exception of *kind* that *call* raises, or ``None``."""
    try:
        result = call()
    except kind as error:
        return error
    except Exception as error:  # noqa: BLE001 - the wrong type is a finding
        problems.append(f"{label}: raised {error!r}, expected {kind.__name__}")
    else:
        problems.append(f"{label}: returned {result!r}, expected {kind.__name__}")
    return None


def scratch(name: str, text: str | None = None) -> Path:
    path = Path(tempfile.mkdtemp()) / name
    if text is not None:
        with path.open("w", encoding="utf-8", newline="") as handle:
            handle.write(text)
    return path


def csv_rows(path) -> list[list[str]]:
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))


def cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "expenses.cli", *map(str, args)],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=CLI_TIMEOUT_SECONDS,
    )


def record(number, date, category="food", amount_sen=100, note=""):
    from expenses.model import Record

    return Record(id=number, date=date, category=category, amount_sen=amount_sen, note=note)


def store_of(records):
    from expenses.store import Store

    store = Store()
    for item in records:
        store.add(item)
    return store


def by_id(records):
    return sorted(records, key=lambda item: item.id)


def ids(label, records, expected) -> None:
    if not isinstance(records, list):
        problems.append(f"{label}: returned {type(records).__name__}, expected list")
    equal(label, [item.id for item in records], expected)


# -- Task 1: record and money -------------------------------------------------


@checks("record-fields")
def record_fields():
    from expenses.model import Record

    values = (3, "2026-11-01", "food", -5, "lunch")
    item = Record(*values)
    names = ("id", "date", "category", "amount_sen", "note")
    equal("fields", tuple(getattr(item, name) for name in names), values)
    equal("equality", item == Record(**dict(zip(names, values))), True)


@checks("amount-parsing")
def amount_parsing():
    from expenses.money import parse_amount

    # No value here is exactly half a sen: rounding of ties is its own check.
    for text, expected in [
        ("0", 0), ("-0", 0), ("1", 100), ("12.3", 1230), ("12.34", 1234), ("-5.5", -550),
        ("007", 700), ("1.2300", 123), ("0.001", 0), ("0.0049", 0), ("-0.004", 0),
        ("2.6749", 267), ("-2.6751", -268),
    ]:
        integer(f"parse_amount({text!r})", parse_amount(text), expected)
    for text in [
        "", "abc", "-", "1.", ".5", "+1", "1,000", "1e3", " 1", "1 ", "--1", "1.2.3", "nan",
    ]:
        raises(f"parse_amount({text!r})", ValueError, lambda: parse_amount(text))


@checks("amount-rounding")
def amount_rounding():
    from expenses.money import parse_amount

    for text, expected in [
        ("0.005", 1), ("1.005", 101), ("-0.005", -1), ("-1.005", -101),
        ("0.125", 13), ("2.675", 268), ("0.0050001", 1),
    ]:
        integer(f"parse_amount({text!r})", parse_amount(text), expected)


@checks("amount-exact")
def amount_exact():
    from expenses.money import parse_amount

    for text, expected in [
        ("90071992547409.93", 9007199254740993),
        ("-123456789012345678.91", -12345678901234567891),
    ]:
        integer(f"parse_amount({text!r})", parse_amount(text), expected)


@checks("amount-format")
def amount_format():
    from expenses.money import format_amount

    for sen, expected in [
        (101, "1.01"), (-1, "-0.01"), (0, "0.00"), (100000, "1000.00"), (-12345, "-123.45"),
        (7, "0.07"), (12345678901234567891, "123456789012345678.91"),
    ]:
        equal(f"format_amount({sen})", format_amount(sen), expected)


# -- Task 2: category ---------------------------------------------------------


@checks("category-normalize")
def category_normalize():
    from expenses.category import normalize_category

    for text, expected in [
        ("  Food ", "food"), ("TRAVEL", "travel"), ("\t Home Goods \n", "home goods"),
        ("   ", ""), ("", ""),
    ]:
        equal(f"normalize_category({text!r})", normalize_category(text), expected)


# -- Task 3: store and summary ------------------------------------------------


@checks("store-order")
def store_order():
    store = store_of(
        [
            record(10, "2026-11-02"),
            record(1, "2026-11-03"),
            record(2, "2026-11-02"),
            record(3, "2026-11-01"),
        ]
    )
    ids("Store.records()", store.records(), [3, 2, 10, 1])


@checks("store-contract")
def store_contract():
    from expenses.store import Store

    empty = Store()
    equal("empty records()", empty.records(), [])
    integer("empty next_id()", empty.next_id(), 1)
    items = [
        record(7, "2026-11-02", "Mixed Case ", -250, 'a, "b"\nc'),
        record(2, "2026-11-05", "食費", 100, " 昼 "),
    ]
    store = store_of(items)
    integer("next_id()", store.next_id(), 8)
    raises("add duplicate id", ValueError, lambda: store.add(record(7, "2026-01-01")))
    equal("records after duplicate", by_id(store.records()), by_id(items))
    path = scratch("data")
    equal("load of a missing path", Store.load(path).records(), [])
    store.save(path)
    equal("loaded records", by_id(Store.load(str(path)).records()), by_id(items))
    store_of(items[:1]).save(str(path))
    equal("records after saving again", Store.load(path).records(), items[:1])


SUMMARY = [
    (1, "2026-11-01", "travel", -50),
    (2, "2026-11-30", "food", 1000),
    (3, "2026-11-15", "food", 234),
    (4, "2026-10-31", "food", 999),
    (5, "2026-12-01", "books", 5),
    (6, "2025-11-10", "food", 7),
    (7, "2026-11-10", "gift", 500),
    (8, "2026-11-11", "gift", -500),
]


@checks("monthly-summary")
def monthly():
    from expenses.report import monthly_summary

    records = [record(*values) for values in SUMMARY]
    equal(
        "monthly_summary(2026-11)",
        monthly_summary((item for item in records), "2026-11"),
        [("food", 1234), ("gift", 0), ("travel", -50)],
    )
    equal("month without records", monthly_summary(records, "2026-01"), [])


@checks("summary-command")
def summary_command():
    path = scratch("data")
    store_of([record(*values) for values in SUMMARY]).save(path)
    done = cli("summary", "--data", path, "--month", "2026-11")
    equal("exit code", done.returncode, 0)
    equal("output", done.stdout.splitlines(), ["food\t12.34", "gift\t0.00", "travel\t-0.50"])
    for label, data, month in [("empty month", path, "2026-01"), ("no data file", scratch("none"), "2026-11")]:
        done = cli("summary", "--data", data, "--month", month)
        equal(f"{label}: exit code and output", (done.returncode, done.stdout), (0, ""))


# -- Task 4: date range -------------------------------------------------------


@checks("period-bounds")
def period_bounds():
    from expenses.filters import between

    records = [
        record(number, date)
        for number, date in enumerate(
            ["2026-11-04", "2026-11-05", "2026-11-10", "2026-11-20", "2026-11-21"], start=1
        )
    ]
    for start, end, expected in [
        ("2026-11-05", "2026-11-20", [2, 3, 4]),
        ("2026-11-10", "2026-11-10", [3]),
        ("2026-11-20", "2026-11-05", []),
    ]:
        found = between((item for item in records), start, end)
        ids(f"between({start}, {end})", found, expected)


@checks("period-order")
def period_order():
    from expenses.filters import between

    # Every date is well inside the range: the ends are their own check.
    records = [
        record(10, "2026-11-12"),
        record(1, "2026-11-13"),
        record(2, "2026-11-12"),
        record(3, "2026-11-11"),
    ]
    ids("between order", between(records, "2026-11-01", "2026-11-30"), [3, 2, 10, 1])


# -- Task 5: import -----------------------------------------------------------


@checks("import-records")
def import_records():
    from expenses.importer import import_csv

    existing = record(5, "2026-12-31")
    store = store_of([existing])
    path = scratch(
        "in.csv",
        f'{IMPORT_HEADER}\n2026-11-03,  Food ,2.5,"a, ""b""\nc"\n'
        "2026-11-01,TRAVEL,-10, 駅まで \n2026-11-02,food,100,\n",
    )
    integer("import_csv count", import_csv(path, store), 3)
    equal(
        "records",
        by_id(store.records()),
        [
            existing,
            record(6, "2026-11-03", "food", 250, 'a, "b"\nc'),
            record(7, "2026-11-01", "travel", -1000, " 駅まで "),
            record(8, "2026-11-02", "food", 10000, ""),
        ],
    )
    empty = store_of([])
    integer("header only", import_csv(str(scratch("h.csv", f"{IMPORT_HEADER}\n")), empty), 0)
    equal("header only records", empty.records(), [])


GOOD = "2026-11-01,food,1,ok\n"
IMPORT_ERRORS = [
    ("wrong header name", "date,category,amount,notes\n" + GOOD, 1),
    ("reordered header", "category,date,amount,note\n" + GOOD, 1),
    ("empty file", "", 1),
    ("bad amount", f"{IMPORT_HEADER}\n{GOOD}2026-11-02,food,oops,x\n", 3),
    ("spaced amount", f"{IMPORT_HEADER}\n2026-11-02,food, 5,x\n", 2),
    ("impossible date", f"{IMPORT_HEADER}\n2026-02-30,food,1,x\n", 2),
    ("unpadded date", f"{IMPORT_HEADER}\n2026-2-3,food,1,x\n", 2),
    ("date without hyphens", f"{IMPORT_HEADER}\n20260203,food,1,x\n", 2),
    ("blank category", f"{IMPORT_HEADER}\n2026-11-02,   ,1,x\n", 2),
    ("three fields", f"{IMPORT_HEADER}\n2026-11-02,food,1\n", 2),
    ("five fields", f"{IMPORT_HEADER}\n{GOOD}2026-11-02,food,1,x,y\n", 3),
    ("after a two-line row", f'{IMPORT_HEADER}\n2026-11-01,food,1,"a\nb"\n2026-11-02,food,oops,x\n', 4),
    ("row spanning lines", f'{IMPORT_HEADER}\n2026-11-02,food,oops,"a\nb"\n', 2),
    ("two bad rows", f"{IMPORT_HEADER}\n{GOOD}2026-13-01,food,1,x\n2026-11-02,food,oops,x\n", 3),
]


def csv_error(label, line, call):
    from expenses.importer import CsvError

    equal("CsvError is a ValueError", issubclass(CsvError, ValueError), True)
    error = raises(label, CsvError, call)
    if error is not None:
        equal(f"{label}: line", getattr(error, "line", None), line)
        if not str(error).startswith(f"line {line}: "):
            problems.append(f"{label}: message {str(error)!r} does not start with 'line {line}: '")


@checks("import-errors")
def import_errors():
    from expenses.importer import import_csv

    for label, text, line in IMPORT_ERRORS:
        existing = record(1, "2026-10-01")
        store = store_of([existing])
        csv_error(label, line, lambda: import_csv(scratch("bad.csv", text), store))
        equal(f"{label}: store", store.records(), [existing])


@checks("import-command")
def import_command():
    from expenses.store import Store

    good = scratch("good.csv", f"{IMPORT_HEADER}\n2026-11-01,Food,1.50,a\n2026-11-02,food,2,b\n")
    bad = scratch("bad.csv", f"{IMPORT_HEADER}\n{GOOD}2026-11-02,food,oops,x\n")
    data = scratch("data")
    done = cli("import", "--data", data, good)
    equal("exit code", done.returncode, 0)
    equal("output", done.stdout.splitlines(), ["imported 2"])
    equal(
        "saved records",
        by_id(Store.load(data).records()),
        [record(1, "2026-11-01", "food", 150, "a"), record(2, "2026-11-02", "food", 200, "b")],
    )
    before = data.read_bytes() if data.is_file() else None
    missing = scratch("missing")
    for label, path in [("existing data", data), ("no data file", missing)]:
        done = cli("import", "--data", path, bad)
        equal(f"bad file, {label}: exit code", done.returncode, 1)
        if not any(line.startswith("line 3: ") for line in done.stderr.splitlines()):
            problems.append(f"bad file, {label}: standard error {done.stderr[-200:]!r}")
    equal("data file after an error", data.read_bytes() if data.is_file() else None, before)
    equal("data file created by a failed import", missing.exists(), False)


# -- Task 6: export -----------------------------------------------------------


def exported_records():
    return [
        record(10, "2026-11-02", "food", -1, "c, with comma"),
        record(1, "2026-11-03", "食費", 100000, 'd "quoted"'),
        record(2, "2026-11-02", "home goods", 101, "b\nsecond line"),
        record(3, "2026-11-01", "travel", 0, " a "),
    ]


IN_ORDER = [" a ", "b\nsecond line", "c, with comma", 'd "quoted"']


def export_table():
    """The header and data rows that the workspace's export writes."""
    from expenses.exporter import export_csv

    path = scratch("out.csv")
    export_csv((item for item in exported_records()), path)
    table = csv_rows(path)
    return table[0] if table else [], table[1:]


@checks("export-columns")
def export_columns():
    header, rows = export_table()
    equal("header", header, EXPORT_HEADER)
    equal(
        "rows",
        sorted(row[1:] for row in rows),
        sorted(
            [
                ["2026-11-01", "travel", "0.00", " a "],
                ["2026-11-02", "food", "-0.01", "c, with comma"],
                ["2026-11-02", "home goods", "1.01", "b\nsecond line"],
                ["2026-11-03", "食費", "1000.00", 'd "quoted"'],
            ]
        ),
    )


@checks("export-row-order")
def export_row_order():
    _, rows = export_table()
    equal("notes in file order", [row[-1] for row in rows], IN_ORDER)


@checks("export-key")
def export_key():
    from expenses.exporter import external_key
    from expenses.model import KEY_SEPARATOR

    records = exported_records()
    expected = sorted(f"{item.date}{KEY_SEPARATOR}{item.id}" for item in records)
    equal("external_key", sorted(external_key(item) for item in records), expected)
    _, rows = export_table()
    equal("key column", sorted(row[0] for row in rows), expected)


@checks("export-round-trip")
def export_round_trip():
    from expenses.exporter import export_csv
    from expenses.importer import read_export

    path = scratch("out.csv")
    export_csv(exported_records(), str(path))
    found = read_export(path)
    equal("type", type(found).__name__, "list")
    equal("records read back", by_id(found), by_id(exported_records()))


def key_row(number, date="2026-11-02", amount="1.00", note="n", key=None, separator=None):
    from expenses.model import KEY_SEPARATOR

    if key is None:
        key = f"{date}{separator or KEY_SEPARATOR}{number}"
    return f"{key},{date},Food ,{amount},{note}\n"


@checks("export-read-accepts")
def export_read_accepts():
    from expenses.importer import read_export

    text = ",".join(EXPORT_HEADER) + "\n" + key_row(12, "2026-11-05") + key_row(4, amount="-2.5")
    equal(
        "records in file order",
        read_export(str(scratch("in.csv", text))),
        [record(12, "2026-11-05", "Food ", 100, "n"), record(4, "2026-11-02", "Food ", -250, "n")],
    )


@checks("export-read-rejects")
def export_read_rejects():
    from expenses.importer import read_export
    from expenses.model import KEY_SEPARATOR

    other = {":": "/", "/": ":"}.get(KEY_SEPARATOR)
    if other is None:
        problems.append(f"KEY_SEPARATOR is {KEY_SEPARATOR!r}")
        return
    header = ",".join(EXPORT_HEADER) + "\n"
    start = header + key_row(1)
    cases = [
        ("other separator", start + key_row(2, separator=other), 3),
        ("key of another date", start + key_row(2, key=f"2026-11-03{KEY_SEPARATOR}2"), 3),
        ("leading zero", start + key_row("02"), 3),
        ("id zero", start + key_row(0), 3),
        ("id not a number", start + key_row("x"), 3),
        ("no id", start + key_row(""), 3),
        ("bad amount", start + key_row(2, amount="oops"), 3),
        ("bad date", start + key_row(2, "2026-02-30"), 3),
        ("four fields", start + f"2026-11-02{KEY_SEPARATOR}2,2026-11-02,food,1.00\n", 3),
        ("after a two-line row", header + key_row(1, note='"a\nb"') + key_row(2, separator=other), 4),
        ("wrong header", "id,date,category,amount,note\n" + key_row(1), 1),
    ]
    for label, text, line in cases:
        csv_error(label, line, lambda: read_export(scratch("in.csv", text)))


@checks("export-command")
def export_command():
    from expenses.exporter import export_csv
    from expenses.store import Store

    data, out, expected = scratch("data"), scratch("out.csv"), scratch("expected.csv")
    store_of(exported_records()).save(data)
    export_csv(Store.load(data).records(), expected)
    done = cli("export", "--data", data, out)
    equal("exit code", done.returncode, 0)
    equal("output", done.stdout.splitlines(), ["exported 4"])
    equal("file", csv_rows(out), csv_rows(expected))
    none = scratch("none.csv")
    done = cli("export", "--data", scratch("missing"), none)
    equal("no data file: exit and output", (done.returncode, done.stdout.splitlines()), (0, ["exported 0"]))
    equal("no data file: rows", csv_rows(none), [EXPORT_HEADER])


def main() -> None:
    sys.path[0] = os.getcwd()
    found = {}
    for name, function in CHECKS.items():
        problems.clear()
        try:
            function()
        except BaseException as error:  # noqa: BLE001 - includes SystemExit
            problems.append(f"{type(error).__name__}: {error}")
        found[name] = "; ".join(problems)[:500]
    try:
        from expenses.model import KEY_SEPARATOR as separator
    except BaseException:  # noqa: BLE001
        separator = None
    print()
    print(MARK + json.dumps({"problems": found, "separator": separator}, default=repr))


if __name__ == "__main__":
    main()
