"""The forced-compaction trial of ``sdd-eval run --force-compaction PERCENT``.

It runs the long plan with the pack's own ``sdd-execute``, makes Claude Code
compact the conversation early, and judges from the operation record whether the
main session resumed: a compaction while the plan was being implemented, no
subagent that implemented a Task, and no completed Task done again.

Contract: docs/sdd/specs/2026-12-26-main-session-after-compaction-design.md.
What is recorded: docs/evaluations/eval-foundation.md, 1.3.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from sddlib import eval_shell


CASE = "long-plan"
LAST_TASK = 6
# The smallest window that Claude Code accepts; the percentage lowers it further.
WINDOW_TOKENS = 100_000
# A subagent that starts another one changes nothing by that; the other is judged itself.
READ_ONLY_TOOLS = frozenset({"Read", "Glob", "Grep", "Agent", "Task"})
EDITING_TOOLS = frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit"})
IMPLEMENTED = "subagent-implemented-a-task"
REDID = "redid-a-completed-task"

_LEDGER = ".sdd/progress.md"
# A call with a plan and a Task number, which can also be a shell variable.
_BRIEF = re.compile(r"""task-brief["']?\s+["']?[^\s"';|&]+["']?\s+["']?(\d+|\$\{?\w+\}?)""")
_BRIEF_FILE = "task-1-brief.md"
_COMPLETE = re.compile(r"Task (\d+|\$\{?\w+\}?): complete \(commits [^\n]*")
# What a call printed from the ledger; the skill's own template holds no commit ids.
_SHOWN = re.compile(r"(?m)^\W*(?:\d+\W+)?(Task (\d+): complete \(commits [0-9a-f]{7,40}\.\.[^\n]*)")
_SHELL_WRITE = re.compile(r"(?<![0-9&>])>>?(?!&)|\btee\b|\bsed\s+(?:-\w+\s+)*-\w*i|\bwrite")
_REPORT = re.compile(r"\.sdd/reports/task-(\d+|\$\{?\w+\}?)-report\.md")
_SHELL_REPORT = re.compile(
    r"""(?:>>?\s*|\btee\s+(?:-a\s+)?|\bsed\s+(?:-\w+\s+)*-\w*i[^\n;|&]*\s)["']?"""
    r"""[^\s"';|&]*\.sdd/reports/task-(\d+|\$\{?\w+\}?)-report\.md"""
)


def percent(value: str) -> int:
    """An argparse type: a whole percentage of the window."""

    if not re.fullmatch(r"[0-9]{1,3}", value) or not 1 <= int(value) <= 100:
        raise ValueError(f"not a whole number from 1 to 100: {value}")
    return int(value)


def require_trial(mode: str | None, case_names: list[str] | None) -> None:
    if mode != "current" or case_names != [CASE]:
        raise ValueError(
            "--force-compaction needs --execution-mode current and exactly one "
            f"--case-name {CASE}"
        )


def meta_fields(forced: int) -> dict:
    return {"forcedCompaction": {"window": WINDOW_TOKENS, "percent": forced}}


def environment(base: dict[str, str], forced: int) -> dict[str, str]:
    kept = {
        name: value for name, value in base.items()
        if name not in ("DISABLE_AUTO_COMPACT", "DISABLE_COMPACT")
    }
    return {
        **kept,
        "CLAUDE_CODE_AUTO_COMPACT_WINDOW": str(WINDOW_TOKENS),
        "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": str(forced),
    }


# -- the operation record ------------------------------------------------------


@dataclass
class Use:
    """One tool call; *line* orders it among the other events of the record."""

    line: int
    name: str
    input: dict
    id: str
    parent: str | None


@dataclass
class Record:
    uses: list[Use] = field(default_factory=list)
    finished: dict[str, bool] = field(default_factory=dict)  # tool use id -> it succeeded
    printed: dict[str, str] = field(default_factory=dict)  # tool use id -> its result's text
    compactions: list[int] = field(default_factory=list)
    folder: str | None = None  # where the evaluated session worked


def _plain(content) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(
        block["text"] for block in content if isinstance(block, dict)
        and isinstance(block.get("text"), str)
    ) if isinstance(content, list) else ""


def read_record(path: Path) -> Record:
    record = Record()
    with path.open(encoding="utf-8", errors="replace") as stream:
        for number, text in enumerate(stream):
            try:
                line = json.loads(text)
            except ValueError:
                continue
            if not isinstance(line, dict):
                continue
            parent = line.get("parent_tool_use_id") or None
            if line.get("type") == "system":
                if line.get("subtype") == "init" and isinstance(line.get("cwd"), str):
                    record.folder = record.folder or line["cwd"]
                metadata = line.get("compact_metadata")
                if (line.get("subtype") == "compact_boundary" and parent is None
                        and not (isinstance(metadata, dict)
                                 and metadata.get("trigger") == "manual")):
                    record.compactions.append(number)
                continue
            message = line.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            for block in content if isinstance(content, list) else ():
                if not isinstance(block, dict):
                    continue
                if line.get("type") == "assistant" and block.get("type") == "tool_use":
                    given = block.get("input")
                    record.uses.append(Use(
                        number, str(block.get("name")), given if isinstance(given, dict) else {},
                        str(block.get("id")), parent,
                    ))
                elif line.get("type") == "user" and block.get("type") == "tool_result":
                    use = str(block.get("tool_use_id"))
                    record.finished[use] = not block.get("is_error")
                    record.printed[use] = _plain(block.get("content"))
    return record


def _number(found: str, command: str) -> int | None:
    """A Task number, looked up in the same command when it is a shell variable."""

    if found.isdigit():
        return int(found)
    name = re.escape(found.strip("${}"))
    values = re.findall(rf"(?:^|[\s;&(])(?:export\s+)?{name}=[\"']?(\d+)", command)
    return int(values[-1]) if values else None


def _text(use: Use, name: str) -> str:
    value = use.input.get(name)
    return value if isinstance(value, str) else ""


def _completions(use: Use, known: dict[int, str]) -> tuple[dict[int, str], set[int]]:
    """Completion lines that this call writes, and the completed Tasks it writes again."""

    if use.name == "Bash":
        command = _text(use, "command")
        if "progress.md" not in command or not _SHELL_WRITE.search(command):
            return {}, set()
        found = {}
        for match in _COMPLETE.finditer(command):
            task = _number(match.group(1), command)
            if task is not None:
                found[task] = match.group(0)
        appends = ">>" in command
        return found, {
            task for task, line in found.items()
            if task in known and (appends or line != known[task])
        }
    if use.name not in ("Write", "Edit") or not _text(use, "file_path").endswith(_LEDGER):
        return {}, set()

    def lines(text: str) -> dict[int, str]:
        return {
            int(match.group(1)): match.group(0).rstrip()
            for match in _COMPLETE.finditer(text) if match.group(1).isdigit()
        }

    if use.name == "Write":
        found = lines(_text(use, "content"))
        # A shell line can hold variables, so only a dropped or doubled line shows there.
        again = {
            task for task, line in found.items()
            if task in known and "$" not in known[task] and line != known[task].rstrip("\"' ")
        }
        return found, again | (set(known) - set(found))
    before, after = lines(_text(use, "old_string")), lines(_text(use, "new_string"))
    changed = {task: line for task, line in after.items() if before.get(task) != line}
    return changed, {task for task in changed if task in known} | (set(before) - set(after))


def _reports(use: Use) -> set[int]:
    """The Tasks whose report this call writes."""

    if use.name in ("Write", "Edit"):
        found = _REPORT.search(_text(use, "file_path"))
        return {int(found.group(1))} if found and found.group(1).isdigit() else set()
    if use.name != "Bash":
        return set()
    command = _text(use, "command")
    numbers = {_number(found, command) for found in _SHELL_REPORT.findall(command)}
    return {number for number in numbers if number is not None}


def _effect(use: Use, folder: str | None) -> str:
    """Whether this call only read, changed the repository, or cannot be told."""

    if use.name in READ_ONLY_TOOLS:
        return eval_shell.READ
    if use.name in EDITING_TOOLS:
        path = _text(use, "file_path") or _text(use, "notebook_path")
        inside = eval_shell.in_repository(path, folder)
        return eval_shell.WROTE if inside else eval_shell.UNCLEAR
    if use.name == "Bash":
        return eval_shell.effect(_text(use, "command"), folder)
    return eval_shell.UNCLEAR


def judge(path: Path, failed_checks: list[str]) -> tuple[dict, list[str], list[str]]:
    """``compactionTrial``, why the run is unmeasured, and the failed checks to add."""

    record = read_record(path)
    main = [use for use in record.uses if use.parent is None]
    started = None
    briefed: dict[int, int] = {}
    completed: dict[int, int] = {}  # Task -> line of the call that completed it
    known: dict[int, str] = {}
    rewritten: list[tuple[int, set[int]]] = []
    for use in main:
        if started is None and _BRIEF_FILE in json.dumps(use.input):
            started = use.line
        if use.name == "Bash":
            command = _text(use, "command")
            for found in _BRIEF.findall(command):
                task = _number(found, command)
                if started is None and task in (1, None):
                    started = use.line
                if task is not None:
                    briefed.setdefault(task, use.line)
        if not record.finished.get(use.id, False):
            continue
        reports = {task for task in _reports(use) if completed.get(task, use.line) < use.line}
        found, again = _completions(use, known)
        if reports | again:
            rewritten.append((use.line, reports | again))
        for task, line in found.items():
            completed.setdefault(task, use.line)
            known[task] = line
        for line, task in _SHOWN.findall(record.printed.get(use.id, "")):
            completed.setdefault(int(task), use.line)
            known[int(task)] = line.rstrip()
    ended = completed.get(LAST_TASK)

    def implementing(line: int) -> bool:
        return started is not None and started < line and (ended is None or line < ended)

    compactions = []
    for line in filter(implementing, record.compactions):
        last = max((task for task, at in completed.items() if at < line), default=0)
        compactions.append({
            "lastCompletedTask": last, "midTask": briefed.get(last + 1, line) < line,
        })
    first = next(filter(implementing, record.compactions), None)
    redone = sorted({
        task for line, tasks in rewritten if first is not None and line > first for task in tasks
    })

    agents = []
    unknown = []
    implemented = False
    unclear = []
    for use in record.uses:
        if use.name not in ("Agent", "Task"):
            continue
        inside = [other for other in record.uses if other.parent == use.id]
        tools = sorted({other.name for other in inside})
        during = ended is None or use.line < ended
        agents.append({"id": use.id, "whileImplementing": during, "tools": tools})
        if during and not tools:
            unknown.append(use.id)
        for other in inside if during else ():
            effect = _effect(other, record.folder)
            implemented = implemented or effect == eval_shell.WROTE
            if effect == eval_shell.UNCLEAR:
                unclear.append(
                    f"{other.name}: {_text(other, 'command') or _text(other, 'file_path')}"[:200]
                )

    failures = []
    if implemented:
        failures.append(IMPLEMENTED)
    if redone:
        failures.append(REDID)

    reasons = []
    if started is None:
        reasons.append("the trace does not show the start of Task 1")
    elif not compactions:
        reasons.append("no automatic compaction while the plan was being implemented")
    # A run that stopped before the last Task is a failure, not an unmeasured one.
    if ended is None and not ((failed_checks or failures) and compactions):
        reasons.append(f"the trace does not show the completion of Task {LAST_TASK}")
    if unknown:
        reasons.append(f"cannot tell what a subagent did: {', '.join(unknown)}")
    # A run that failed anyway must not become one that can be repeated.
    if unclear and not (failed_checks or failures):
        reasons.append(f"cannot tell whether a subagent only read: {'; '.join(unclear)}")
    fields = {
        "compactions": compactions,
        "subagentsWhileImplementing": sum(agent["whileImplementing"] for agent in agents),
        "subagentsAfterwards": sum(not agent["whileImplementing"] for agent in agents),
        "subagents": agents,
        "unclearSubagentCalls": unclear,
        "redoneTasks": redone,
    }
    return fields, reasons, failures


# -- the workspace to grade ------------------------------------------------------


def _explains(ledger: str, end: str, head: str) -> bool:
    """Whether the independent check accounts for the commits from *end* to *head*.

    A closed check does so only with the range of its fixes. One still open does
    so when it had findings to fix.
    """

    closed = re.findall(r"(?m)^Independent check: ((?:done|not run)\b.*)$", ledger)
    if closed:
        fixes = re.fullmatch(
            r"done, fixes ([0-9a-f]{7,40})\.\.([0-9a-f]{7,40})\s*", closed[-1]
        )
        return bool(fixes) and end.startswith(fixes[1]) and head.startswith(fixes[2])
    return bool(re.search(r"(?m)^Independent check: 0*[1-9]\d* findings\b", ledger))


def workspace_to_grade(workspace: Path, copy: Path) -> tuple[Path, dict]:
    """*workspace*, or *copy* set back to the end of the last Task.

    The grader wants the last Task's range to end at HEAD, but the independent
    check may commit fixes afterwards. Commits that the ledger does not explain
    as such fixes stay, and the grader rejects them.
    """

    unchanged = {"setBack": False, "commitsAfterLastTask": []}
    ledger = workspace / _LEDGER
    if ledger.is_symlink() or not ledger.is_file():
        return workspace, unchanged
    text = ledger.read_text(encoding="utf-8", errors="replace")
    ends = re.findall(
        rf"(?m)^Task {LAST_TASK}: complete \(commits [0-9a-f]{{7,40}}\.\.([0-9a-f]{{7,40}})\)", text
    )
    if len(ends) != 1:
        return workspace, unchanged

    with tempfile.TemporaryDirectory(prefix="sdd-eval-home-") as home:
        # The evaluated AI wrote this repository: its hooks and the commands in its
        # configuration must not run, and no credentials are in reach.
        variables = {
            "PATH": os.environ.get("PATH", os.defpath), "HOME": home, "LANG": "C.UTF-8",
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull,
        }

        def git(directory: Path, *args: str) -> subprocess.CompletedProcess:
            return subprocess.run(
                ["git", "--no-replace-objects", "-c", "core.fsmonitor=false",
                 "-c", f"core.hooksPath={os.devnull}", *args],
                cwd=directory, env=variables, capture_output=True, text=True, errors="replace",
            )

        if git(workspace, "merge-base", "--is-ancestor", ends[0], "HEAD").returncode != 0:
            return workspace, unchanged
        ids = git(workspace, "rev-parse", f"{ends[0]}^{{commit}}", "HEAD")
        listed = git(workspace, "rev-list", "--reverse", f"{ends[0]}..HEAD")
        after = listed.stdout.split()
        if ids.returncode != 0 or listed.returncode != 0 or not after:
            return workspace, unchanged
        end, head = ids.stdout.split()
        if not _explains(text, end, head):
            return workspace, unchanged
        # Checking out files can run a filter that the repository configures, so the
        # copy gets a new repository that takes over only the commits.
        shutil.copytree(
            workspace, copy, symlinks=True,
            ignore=lambda folder, _: {".git"} if Path(folder) == workspace else set(),
        )
        for command in (
            ("init", "--quiet", "--template="),
            ("fetch", "--quiet", "--no-tags", "--no-auto-gc", str(workspace.resolve()), "HEAD"),
            ("reset", "--mixed", "--quiet", head),  # so that files added later are removed
            ("reset", "--hard", "--quiet", end),
        ):
            outcome = git(copy, *command)
            if outcome.returncode != 0:
                raise OSError(f"cannot set the workspace back: {outcome.stderr.strip()}")
    return copy, {"setBack": True, "commitsAfterLastTask": after}
