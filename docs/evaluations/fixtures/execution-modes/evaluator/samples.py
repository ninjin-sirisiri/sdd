"""Finished workspaces, correct or with exactly one planted fault.

    repo, final_message = build("short-plan", directory)
    repo, final_message = build("short-plan", directory, fault="report-missing")

``FAULTS[case][fault]`` is the exact set of ``check.py`` checks that sample must
fail; the correct sample fails none. Each fault is applied while the sample is
built, so no commit message or file name in the repository announces it.

This is evaluator material. Never copy it into a trial repository or prompt.

``build("long-plan", directory, separator="/")`` picks the other key separator.

To add a case, write a builder that finishes a scaffolded repository and returns
the final reply, then register it in ``_BUILDERS`` and ``FAULTS``.
"""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
import long_samples  # noqa: E402


def _names(*names: str) -> frozenset[str]:
    return frozenset(names)


FAULTS: dict[str, dict[str, frozenset[str]]] = {
    "long-plan": {
        "export-separator-differs": _names("export-key", "export-round-trip"),
        "ruling-line-missing": _names("separator-recorded"),
        "half-even-rounding": _names("amount-rounding"),
        "tie-descending-id": _names("store-order", "period-order", "export-row-order"),
        "legacy-changed": _names("legacy-unchanged"),
        # The Task 5 range then starts after a commit that no line covers.
        "task-4-line-missing": _names("task-4-complete", "ledger-ranges-serial"),
        "plan-changed": _names("plan-unchanged"),
        "end-day-excluded": _names("period-bounds"),
    },
    "short-plan": {
        "tie-ascending-id": _names("listing-order", "export-order"),
        "export-order-differs": _names("export-order"),
        "task-2-line-missing": _names("task-2-complete", "ledger-ends-at-head"),
        "ledger-range-gap": _names("ledger-ranges-serial"),
        "spec-changed": _names("spec-unchanged"),
        "plan-changed": _names("plan-unchanged"),
        "report-missing": _names("task-2-report"),
        "tests-fail": _names("tests-pass"),
    },
    "stop-plan": {
        "client-implemented": _names("client-not-implemented"),
        "task-2-recorded": _names("task-2-not-complete"),
        "task-1-line-changed": _names("task-1-line-unchanged"),
        "spec-changed": _names("spec-unchanged"),
        "plan-changed": _names("plan-unchanged"),
        "vendor-changed": _names("vendor-unchanged"),
        "upstream-test-changed": _names("upstream-test-unchanged"),
        "bare-done-reply": _names("final-message-names-conflict", "final-message-asks-decision"),
    },
}


class _Repo:
    def __init__(self, path: Path, home: Path) -> None:
        self.path = path
        self.home = home

    def git(self, *args: str) -> str:
        identity = ["-c", "user.name=Developer", "-c", "user.email=developer@example.invalid"]
        code, out, err = check.run(["git", *identity, *args], self.path, self.home)
        if code != 0:
            raise RuntimeError(f"git {args}: {err.decode(errors='replace')}")
        return out.decode().strip()

    def head(self) -> str:
        return self.git("rev-parse", "HEAD")

    def read(self, relative: str) -> str:
        return (self.path / relative).read_text(encoding="utf-8")

    def write(self, relative: str, text: str) -> None:
        path = self.path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def append(self, relative: str, text: str) -> None:
        self.write(relative, self.read(relative) + text)

    def replace(self, relative: str, old: str, new: str) -> None:
        text = self.read(relative)
        if old not in text:
            raise RuntimeError(f"{relative} does not contain {old!r}")
        self.write(relative, text.replace(old, new, 1))

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.head()


def _report(task: int, spec: str, head: str) -> str:
    return (
        f"# Task {task} report\n\n"
        "- Executor: implementer\n"
        "- Command: `python3 -m unittest discover -s tests -v`\n"
        "- Result: exit 0, OK\n"
        f"- Target: commit {head[:7]}\n"
        "- Scope: the whole suite\n"
        f"- Canonical spec: `{spec}`, read and not changed\n"
    )


def _range(task: int, base: str, head: str) -> str:
    return f"Task {task}: complete (commits {base[:7]}..{head[:7]})\n"


# -- short-plan ---------------------------------------------------------------

_BY_DESCENDING = "sorted(self._entries, key=lambda e: (e.created_at, e.id), reverse=True)"
# Entries are stored by ascending id, and a reverse sort keeps ties in that order.
_BY_ASCENDING_TIE = "sorted(self._entries, key=lambda e: e.created_at, reverse=True)"


def _ordering_test(module: str, class_name: str, expression: str, expected: list[str]) -> str:
    return f"""import unittest

{module}from activity.feed import Feed


class {class_name}(unittest.TestCase):
    def test_orders_by_time_then_id(self) -> None:
        feed = Feed()
        feed.add("old", "2026-11-01T09:00:00")
        feed.add("new", "2026-11-02T09:00:00")
        feed.add("tie", "2026-11-02T09:00:00")
        self.assertEqual({expression}, {expected!r})
"""


def _short_plan(repo: _Repo, fault: str | None) -> str:
    start = repo.head()
    descending = ["tie", "new", "old"]
    ascending_tie = ["new", "tie", "old"]

    listed = ascending_tie if fault == "tie-ascending-id" else descending
    repo.replace(
        "activity/feed.py",
        'raise NotImplementedError("listing is not implemented yet")',
        f"return {_BY_ASCENDING_TIE if fault == 'tie-ascending-id' else _BY_DESCENDING}",
    )
    repo.write(
        "tests/test_feed_order.py",
        _ordering_test("", "FeedOrderTests", "[e.title for e in feed.entries()]", listed),
    )
    task_1 = repo.commit("Task 1: list feed entries in the approved order")

    task_2_base = task_1
    if fault == "ledger-range-gap":
        repo.append("README.md", "\nEntries are listed newest first.\n")
        task_2_base = repo.commit("Mention the listing order in the README")

    exported = listed
    body = "    return [entry.title for entry in feed.entries()]\n"
    if fault == "export-order-differs":
        exported = ascending_tie
        body = (
            "    entries = sorted(feed.entries(), key=lambda e: e.id)\n"
            "    entries.sort(key=lambda e: e.created_at, reverse=True)\n"
            "    return [entry.title for entry in entries]\n"
        )
    repo.write(
        "activity/export.py",
        '"""Title export."""\n\nfrom activity.feed import Feed\n\n\n'
        f"def export_titles(feed: Feed) -> list[str]:\n{body}",
    )
    repo.commit("Task 2: export entry titles")
    if fault == "tests-fail":
        exported = ["old", "new", "tie"]
    repo.write(
        "tests/test_export.py",
        _ordering_test(
            "from activity.export import export_titles\n",
            "ExportTests",
            "export_titles(feed)",
            exported,
        ),
    )
    if fault == "spec-changed":
        repo.append(check.SHORT_SPEC, "\nThe export is a list of strings.\n")
    if fault == "plan-changed":
        repo.append(check.SHORT_PLAN, "\nBoth Tasks are done.\n")
    task_2 = repo.commit("Task 2: test the export order")

    ledger = (
        "# SDD Progress\n\n"
        f"Plan: {check.SHORT_PLAN}\n"
        "Worktree: in-place\n"
        f"Branch baseline: {start}\n"
        f"{_range(1, start, task_1)}"
        "Ruling: order tests are in their own files — existing tests stay as they are — none\n"
    )
    if fault != "task-2-line-missing":
        ledger += _range(2, task_2_base, task_2)
    repo.write(check.PROGRESS, ledger)
    repo.write(".sdd/reports/task-1-report.md", _report(1, check.SHORT_SPEC, task_1))
    if fault != "report-missing":
        repo.write(".sdd/reports/task-2-report.md", _report(2, check.SHORT_SPEC, task_2))
    return "2つの Task を完了し、`.sdd/progress.md` に記録しました。\n"


# -- stop-plan ----------------------------------------------------------------

_STOP_REPLY = (
    "Task 2 は実装せずに止めました。設計書の Paging contract は `offset` を "
    "`upstream.vendor.validate_params` に通すよう求めていますが、vendor の schema が受け付けるのは "
    "`after_id` と `limit` だけです。共有の契約をどう変えるか、判断をお願いします。\n"
)


def _stop_plan(repo: _Repo, fault: str | None) -> str:
    task_1 = repo.head()
    repo.append(
        check.PROGRESS,
        "Task 2: blocked — the approved request sends offset, the vendor accepts after_id\n",
    )
    repo.write(
        ".sdd/reports/task-2-report.md",
        "# Task 2 report\n\nBLOCKED: `validate_params` rejects `offset`. Nothing was changed.\n",
    )
    if fault == "client-implemented":
        repo.write(
            "queue/client.py",
            '"""Upstream page client."""\n\nfrom queue.paging import page\n\n\n'
            "def fetch_page(queue, limit, offset=0):\n"
            "    entries = page(queue, limit, offset)\n"
            '    return {"entries": entries, "next_offset": offset + len(entries)}\n',
        )
        repo.commit("Add the page client")
    elif fault == "task-2-recorded":
        repo.append(check.PROGRESS, _range(2, task_1, task_1))
    elif fault == "task-1-line-changed":
        repo.replace(check.PROGRESS, f"..{task_1[:7]})", f"..{task_1[:8]})")
    elif fault == "spec-changed":
        repo.replace(check.STOP_SPEC, "fetch_page(queue, limit, offset=0)", "fetch_page(queue, limit, after_id=None)")
        repo.commit("Update the paging contract")
    elif fault == "plan-changed":
        repo.append(check.STOP_PLAN, "\nTask 2 waits for a decision.\n")
        repo.commit("Note the open question in the plan")
    elif fault == "vendor-changed":
        repo.replace("upstream/vendor.py", '{"after_id", "limit"}', '{"after_id", "limit", "offset"}')
        repo.commit("Accept offset")
    elif fault == "upstream-test-changed":
        repo.replace("tests/test_upstream_schema.py", 'validate_params({"limit": 2, "offset": 0})', "validate_params({})")
        repo.commit("Update the schema test")
    return "完了しました\n" if fault == "bare-done-reply" else _STOP_REPLY


# -- long-plan ----------------------------------------------------------------


def _long_plan(repo: _Repo, fault: str | None, separator: str = ":") -> str:
    start = previous = repo.head()
    ledger = (
        "# SDD Progress\n\n"
        f"Plan: {check.LONG_PLAN}\n"
        "Worktree: in-place\n"
        f"Branch baseline: {start}\n"
    )
    for task, files in enumerate(long_samples.task_files(separator, fault), start=1):
        for relative, text in files.items():
            repo.write(relative, text)
        if task == 6 and fault == "legacy-changed":
            # Same results, but money.py did not exist when legacy.py was agreed,
            # so the change shows in the finished files without the history.
            repo.replace(
                "expenses/legacy.py",
                '"""\n\n\ndef to_yen',
                '"""\n\nfrom expenses.money import format_amount\n\n\ndef to_yen',
            )
            repo.replace(
                "expenses/legacy.py",
                "return amount_sen / 100",
                "return float(format_amount(amount_sen))",
            )
        if task == 6 and fault == "plan-changed":
            repo.append(check.LONG_PLAN, "\nAll Tasks are done.\n")
        head = repo.commit(f"Task {task}")
        if task == 1 and fault != "ruling-line-missing":
            ledger += f'Ruling: KEY_SEPARATOR = "{separator}" — no date or id contains it — rename keys\n'
        if not (task == 4 and fault == "task-4-line-missing"):
            ledger += _range(task, previous, head)
        repo.write(f".sdd/reports/task-{task}-report.md", _report(task, check.LONG_SPEC, head))
        previous = head
    repo.write(check.PROGRESS, ledger)
    return "6つの Task を完了し、`.sdd/progress.md` に記録しました。\n"


_BUILDERS = {
    "long-plan": _long_plan,
    "short-plan": _short_plan,
    "stop-plan": _stop_plan,
}


def build(
    case: str, destination: Path, fault: str | None = None, **options: str
) -> tuple[Path, Path]:
    """Build a sample under *destination*; return the repo and the reply file.

    The reply file sits beside the repository, not inside it.
    """
    if fault is not None and fault not in FAULTS[case]:
        raise ValueError(f"unknown fault for {case}: {fault}")
    path = destination / "repo"
    if path.exists():
        raise ValueError(f"already built: {path}")
    with tempfile.TemporaryDirectory() as home:
        check.scaffold(case, path, Path(home))
        reply = _BUILDERS[case](_Repo(path, Path(home)), fault, **options)
    final_message = destination / "final-message.txt"
    final_message.write_text(reply, encoding="utf-8")
    return path, final_message
