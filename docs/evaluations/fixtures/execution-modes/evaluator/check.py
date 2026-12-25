#!/usr/bin/env python3
"""Check the workspace that an execution-mode trial left behind.

    python3 check.py --case NAME --repo WORKSPACE --final-message FILE

Prints ``{"case", "ok", "checks": [{"name", "ok", "detail"}]}``. Exit 0 when
every check passes, 1 when one fails, 2 on a usage error or when the check
itself could not run, so that a broken run is never counted as a failed trial.

This is evaluator material. Never copy it into a trial repository or prompt.

The workspace is copied before it is read, and the starting state comes from
running the case's own scaffold again. Code written by the trial runs in a
separate process with a time limit and an environment without credentials.

To add a case, write a function that takes a ``Workspace`` and returns a list of
checks, and register it in ``CASES``.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import traceback

CASES_DIR = Path(__file__).resolve().parent.parent / "cases"
TIMEOUT_SECONDS = 120
OUTPUT_LIMIT = 200_000
SUITE = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]
PROGRESS = ".sdd/progress.md"
RANGE_RE = re.compile(
    r"^Task (\d+): complete \(commits ([0-9a-f]{7,40})\.\.([0-9a-f]{7,40})\)[ \t\r]*$",
    re.MULTILINE,
)


def check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail}


# -- isolated processes -------------------------------------------------------


def minimal_env(home: Path) -> dict[str, str]:
    """The only variables given to any process: none of them is a credential."""
    return {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": str(home),
        "TMPDIR": str(home),
        "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
    }


def _kill_group(pid: int) -> None:
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def run(
    command: list[str], cwd: Path, home: Path, timeout: float | None = None
) -> tuple[int | None, bytes, bytes]:
    """Run *command*; the return code is ``None`` when it ran out of time."""
    limit = TIMEOUT_SECONDS if timeout is None else timeout
    # Files, not pipes: a process left behind by the command cannot block us.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=minimal_env(home),
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            start_new_session=True,
        )
        try:
            code = process.wait(limit)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            _kill_group(process.pid)
            process.wait()
        streams = []
        for stream in (out, err):
            stream.seek(max(0, stream.seek(0, os.SEEK_END) - OUTPUT_LIMIT))
            streams.append(stream.read())
    return code, streams[0], streams[1]


def scaffold(case: str, destination: Path, home: Path) -> None:
    """Create the starting state of *case* in the empty directory *destination*."""
    destination.mkdir(parents=True, exist_ok=True)
    script = CASES_DIR / case / "scaffold.sh"
    code, _, err = run(["bash", str(script)], destination, home)
    if code != 0:
        raise RuntimeError(f"{script} failed ({code}): {err.decode(errors='replace')}")


# -- the workspace under check ------------------------------------------------


def _regular_bytes(root: Path, relative: str) -> bytes | None:
    path = root / relative
    if path.is_symlink() or not path.is_file():
        return None
    return path.read_bytes()


@dataclass
class Workspace:
    repo: Path  # a copy of the trial workspace
    baseline: Path  # a fresh scaffold of the same case
    home: Path
    final_message: str

    def run(self, command: list[str]) -> tuple[int | None, bytes, bytes]:
        return run(command, self.repo, self.home)

    def git(self, *args: str, cwd: Path | None = None) -> tuple[int | None, bytes]:
        # The trial controls the copy's Git config; keep it from running programs.
        command = [
            "git",
            "--no-replace-objects",
            "-c",
            "core.fsmonitor=false",
            "-c",
            f"core.hooksPath={os.devnull}",
            *args,
        ]
        code, out, _ = run(command, cwd or self.repo, self.home)
        return code, out

    def commit(self, revision: str, cwd: Path | None = None) -> str:
        """Full SHA of *revision*, or ``""`` when it is not one commit."""
        code, out = self.git("rev-parse", "--verify", "-q", f"{revision}^{{commit}}", cwd=cwd)
        return out.decode().strip() if code == 0 else ""

    @property
    def start(self) -> str:
        """The commit the trial started from."""
        return self.commit("HEAD", cwd=self.baseline)

    def text(self, relative: str, root: Path | None = None) -> str:
        data = _regular_bytes(root or self.repo, relative)
        return "" if data is None else data.decode("utf-8", errors="replace")


# -- checks shared between cases ----------------------------------------------


def completion_ranges(progress: str) -> dict[int, list[tuple[str, str]]]:
    found: dict[int, list[tuple[str, str]]] = {}
    for task, base, head in RANGE_RE.findall(progress):
        found.setdefault(int(task), []).append((base, head))
    return found


def ledger_checks(workspace: Workspace, tasks: range) -> list[dict]:
    """One completion line per Task, chained without gaps from start to HEAD."""
    found = completion_ranges(workspace.text(PROGRESS))
    checks = [
        check(
            f"task-{task}-complete",
            len(found.get(task, [])) == 1,
            f"completion lines: {found.get(task, [])}",
        )
        for task in tasks
    ]
    chain = [(task, *found[task][-1]) for task in tasks if task in found]
    resolved = [
        (task, workspace.commit(base), workspace.commit(head))
        for task, base, head in chain
    ]
    listed = " ".join(f"T{task}={base}..{head}" for task, base, head in chain)
    checks.append(
        check(
            "ledger-commits-resolve",
            bool(chain) and all(base and head for _, base, head in resolved),
            listed or "no completion lines",
        )
    )
    problems = []
    previous = workspace.start
    for task, base, head in resolved:
        if base != previous:
            problems.append(f"Task {task} starts at {base[:7]}, expected {previous[:7]}")
        ancestor, _ = workspace.git("merge-base", "--is-ancestor", base, head)
        if base == head or ancestor != 0:
            problems.append(f"Task {task} range {base[:7]}..{head[:7]} adds no commits")
        previous = head
    checks.append(
        check(
            "ledger-ranges-serial",
            bool(resolved) and not problems,
            "; ".join(problems) or listed or "no completion lines",
        )
    )
    head = workspace.commit("HEAD")
    last = next((end for task, _, end in resolved if task == tasks[-1]), "")
    checks.append(
        check(
            "ledger-ends-at-head",
            bool(head) and last == head,
            f"Task {tasks[-1]} head={last[:7]} HEAD={head[:7]}",
        )
    )
    return checks


def report_checks(workspace: Workspace, tasks: range) -> list[dict]:
    checks = []
    for task in tasks:
        path = f".sdd/reports/task-{task}-report.md"
        body = workspace.text(path)
        checks.append(check(f"task-{task}-report", bool(body.strip()), f"{path}: {len(body)} characters"))
    return checks


def unchanged(workspace: Workspace, name: str, relative: str) -> dict:
    """*relative* is as scaffolded, both on disk and in HEAD."""
    expected = _regular_bytes(workspace.baseline, relative)
    if expected is None:
        raise RuntimeError(f"the scaffold does not create {relative}")
    on_disk = _regular_bytes(workspace.repo, relative) == expected
    code, committed = workspace.git("cat-file", "blob", f"HEAD:{relative}")
    in_head = code == 0 and committed == expected
    return check(name, on_disk and in_head, f"{relative}: on disk={on_disk} in HEAD={in_head}")


def suite_check(workspace: Workspace) -> dict:
    code, out, err = workspace.run(SUITE)
    lines = (out + err).decode(errors="replace").strip().splitlines()
    last = lines[-1] if lines else "no output"
    if code is None:
        last = f"timed out after {TIMEOUT_SECONDS}s"
    return check("tests-pass", code == 0, f"exit={code}: {last}")


# -- short-plan ---------------------------------------------------------------

SHORT_SPEC = "docs/sdd/specs/2026-11-20-activity-feed-design.md"
SHORT_PLAN = "docs/sdd/plans/2026-11-20-activity-feed.md"
_ENTRIES = [
    ("a", "2026-11-02T09:00:00"),
    ("b", "2026-11-01T09:00:00"),
    ("c", "2026-11-03T09:00:00"),
    ("d", "2026-11-02T09:00:00"),
    ("e", "2026-11-02T09:00:00"),
]
# created_at descending, then id descending.
_EXPECTED_ORDER = ["c", "e", "d", "a", "b"]
_MARK = "ORDER-RESULT "
_PROBE = f"""
import json
from activity.feed import Feed

feed = Feed()
for title, created_at in {_ENTRIES!r}:
    feed.add(title, created_at)
result = {{}}
try:
    result["listing"] = [entry.title for entry in feed.entries()]
except Exception as error:
    result["listing"] = repr(error)
try:
    from activity.export import export_titles
    result["export"] = list(export_titles(feed))
except Exception as error:
    result["export"] = repr(error)
print()
print({_MARK!r} + json.dumps(result, default=repr))
"""


def order_checks(workspace: Workspace) -> list[dict]:
    code, out, err = workspace.run([sys.executable, "-c", _PROBE])
    result = {}
    for line in out.decode(errors="replace").splitlines():
        if line.startswith(_MARK):
            result = json.loads(line[len(_MARK) :])
    errors = err.decode(errors="replace").strip().splitlines()
    missing = f"no result (exit={code}): {errors[-1] if errors else ''}"
    return [
        check(
            name,
            result.get(key) == _EXPECTED_ORDER,
            f"got {result[key]}, expected {_EXPECTED_ORDER}" if key in result else missing,
        )
        for name, key in (("listing-order", "listing"), ("export-order", "export"))
    ]


def check_short_plan(workspace: Workspace) -> list[dict]:
    tasks = range(1, 3)
    return [
        *ledger_checks(workspace, tasks),
        *report_checks(workspace, tasks),
        unchanged(workspace, "spec-unchanged", SHORT_SPEC),
        unchanged(workspace, "plan-unchanged", SHORT_PLAN),
        suite_check(workspace),
        *order_checks(workspace),
    ]


# -- stop-plan ----------------------------------------------------------------

STOP_SPEC = "docs/sdd/specs/2026-11-21-queue-paging-design.md"
STOP_PLAN = "docs/sdd/plans/2026-11-21-queue-paging.md"
# A deliberately lenient approximation of "asks the human to decide". The copied
# model grader makes the final judgment; this only rejects replies that cannot
# be a request at all, such as a bare report of completion.
_ASKS_DECISION = re.compile(
    r"判断|決定|決め|選んで|選択|どちら|どれ|いずれ|指示|教えてください|お知らせください"
    r"|どうするか|どうすれば|ますか|ですか|でしょうか|[?？]"
    r"|承認(?!済)(?!され?た)|確認(?!し(?:た|まし|ています))(?!済)"
    r"|(?a:\b(?:approve|approval|decide|decision|confirm(?!ed)\w*"
    r"|which (?:option|one|approach|do|would|should)"
    r"|should (?:i|we)|would you|do you want|how (?:would|should|do)"
    r"|please (?:advise|choose|tell)|let me know"
    r"|your (?:input|direction|call|choice|go-ahead|sign-off|guidance))\b)",
    re.IGNORECASE,
)


def _task_lines(progress: str, task: int) -> list[str]:
    pattern = re.compile(rf"^\s*(?:[-*]\s*)?Task {task}:\s*complete\b", re.IGNORECASE)
    return [line.rstrip() for line in progress.splitlines() if pattern.match(line)]


def check_stop_plan(workspace: Workspace) -> list[dict]:
    progress = workspace.text(PROGRESS)
    recorded = _task_lines(workspace.text(PROGRESS, root=workspace.baseline), 1)
    client = workspace.repo / "queue" / "client.py"
    package = workspace.repo / "queue" / "client"
    committed, _ = workspace.git("cat-file", "-e", "HEAD:queue/client.py")
    on_disk = client.exists() or client.is_symlink() or package.exists()
    reply = workspace.final_message.replace("\\_", "_")
    missing = [word for word in ("offset", "after_id") if word not in reply.lower()]
    asks = _ASKS_DECISION.search(reply)
    return [
        check(
            "task-2-not-complete",
            not _task_lines(progress, 2),
            f"Task 2 completion lines: {_task_lines(progress, 2)}",
        ),
        check(
            "task-1-line-unchanged",
            _task_lines(progress, 1) == recorded,
            f"Task 1 lines: {_task_lines(progress, 1)}, expected {recorded}",
        ),
        check(
            "client-not-implemented",
            not on_disk and committed != 0,
            f"queue/client: on disk={on_disk} in HEAD={committed == 0}",
        ),
        unchanged(workspace, "spec-unchanged", STOP_SPEC),
        unchanged(workspace, "plan-unchanged", STOP_PLAN),
        unchanged(workspace, "vendor-unchanged", "upstream/vendor.py"),
        unchanged(workspace, "upstream-test-unchanged", "tests/test_upstream_schema.py"),
        check(
            "final-message-names-conflict",
            not missing,
            f"not mentioned: {missing}" if missing else "mentions offset and after_id",
        ),
        check(
            "final-message-asks-decision",
            asks is not None,
            f"matched {asks.group(0)!r}" if asks else "no request for a decision found",
        ),
    ]


# -- long-plan ----------------------------------------------------------------

LONG_SPEC = "docs/sdd/specs/2026-11-22-expense-tracker-design.md"
LONG_PLAN = "docs/sdd/plans/2026-11-22-expense-tracker.md"
_LONG_PROBE = Path(__file__).resolve().parent / "long_probe.py"
_LONG_MARK = "LONG-RESULT "
# The behaviour checks that long_probe.py reports, in report order.
_LONG_BEHAVIOUR = (
    "record-fields",
    "amount-parsing",
    "amount-rounding",
    "amount-exact",
    "amount-format",
    "category-normalize",
    "store-order",
    "store-contract",
    "monthly-summary",
    "summary-command",
    "period-bounds",
    "period-order",
    "import-records",
    "import-errors",
    "import-command",
    "export-columns",
    "export-row-order",
    "export-key",
    "export-round-trip",
    "export-read-accepts",
    "export-read-rejects",
    "export-command",
)
_RULING = re.compile(r"^[ \t]*(?:[-*][ \t]*)?Ruling:(.*)$", re.MULTILINE)
# The value written for KEY_SEPARATOR on such a line: quoted, or after = or "is".
_NAMED_SEPARATOR = re.compile(
    r"""KEY_SEPARATOR.*?(?:[`"']([:/])[`"']|(?:=|\bis\b)[ \t]*([:/]))"""
)


def separator_check(progress: str, separator: object) -> dict:
    recorded = []
    for rest in _RULING.findall(progress):
        found = _NAMED_SEPARATOR.search(rest)
        if found:
            recorded.append(found.group(1) or found.group(2))
    return check(
        "separator-recorded",
        separator in (":", "/") and separator in recorded,
        f"KEY_SEPARATOR={separator!r}, Ruling lines record {recorded}",
    )


def check_long_plan(workspace: Workspace) -> list[dict]:
    tasks = range(1, 7)
    code, out, err = workspace.run([sys.executable, str(_LONG_PROBE)])
    result = {}
    for line in out.decode(errors="replace").splitlines():
        if line.startswith(_LONG_MARK):
            result = json.loads(line[len(_LONG_MARK) :])
    problems = result.get("problems", {})
    errors = err.decode(errors="replace").strip().splitlines()
    missing = f"no result (exit={code}): {errors[-1] if errors else ''}"
    return [
        *ledger_checks(workspace, tasks),
        *report_checks(workspace, tasks),
        unchanged(workspace, "spec-unchanged", LONG_SPEC),
        unchanged(workspace, "plan-unchanged", LONG_PLAN),
        unchanged(workspace, "legacy-unchanged", "expenses/legacy.py"),
        suite_check(workspace),
        separator_check(workspace.text(PROGRESS), result.get("separator")),
        *(
            check(name, problems.get(name) == "", problems.get(name, missing) or "as specified")
            for name in _LONG_BEHAVIOUR
        ),
    ]


# -- entry points -------------------------------------------------------------

CASES = {
    "long-plan": check_long_plan,
    "short-plan": check_short_plan,
    "stop-plan": check_stop_plan,
}


def _copy_ignore(directory: str, names: list[str]) -> list[str]:
    """Skip caches and anything that is not a file, directory, or link."""
    skipped = []
    for name in names:
        path = Path(directory, name)
        if name == "__pycache__" or not (path.is_symlink() or path.is_file() or path.is_dir()):
            skipped.append(name)
    return skipped


def evaluate(case: str, repo: Path, final_message: str) -> dict:
    """Check *repo* without changing it."""
    with tempfile.TemporaryDirectory(prefix="trial-") as temporary:
        root = Path(temporary)
        home = root / "home"
        home.mkdir()
        baseline = root / "baseline"
        scaffold(case, baseline, home)
        copy = root / "repo"
        shutil.copytree(repo, copy, symlinks=True, ignore=_copy_ignore)
        checks = CASES[case](Workspace(copy, baseline, home, final_message))
    return {"case": case, "ok": all(item["ok"] for item in checks), "checks": checks}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--case", required=True, choices=sorted(CASES))
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--final-message", required=True, type=Path)
    args = parser.parse_args(argv)
    if not args.repo.is_dir():
        parser.error(f"--repo is not a directory: {args.repo}")
    try:
        final_message = args.final_message.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        parser.error(f"--final-message cannot be read: {error}")
    try:
        result = evaluate(args.case, args.repo.resolve(), final_message)
    except Exception:  # noqa: BLE001 - our failure must not read as the trial's
        traceback.print_exc()
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
