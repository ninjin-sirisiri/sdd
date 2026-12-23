from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import subprocess

from sddlib.md import extract_task_heading, iter_unfenced_lines

LEDGER_RE = re.compile(
    r"^Task (\d+): complete \(commits ([0-9a-f]+)\.\.([0-9a-f]+)(?:, review clean)?\)\s*$"
)
GOAL_RE = re.compile(r"^\*\*Goal:\*\*\s*(.*)$")
BASELINE_RE = re.compile(r"^Branch baseline: ([0-9a-f]+)\s*$")
PLAN_RE = re.compile(r"^Plan:\s*(\S.*?)\s*$")


@dataclass(frozen=True)
class TaskComplete:
    number: int
    base: str
    head: str


def parse_ledger(text: str) -> list[TaskComplete]:
    return [
        TaskComplete(int(m.group(1)), m.group(2), m.group(3))
        for line in text.splitlines()
        if (m := LEDGER_RE.match(line))
    ]


def extract_baseline(text: str) -> str | None:
    for line in text.splitlines():
        match = BASELINE_RE.match(line)
        if match:
            return match.group(1)
    return None


def extract_plan(text: str) -> str | None:
    """Return the plan path a ledger says it belongs to, if it says."""
    for line in text.splitlines():
        match = PLAN_RE.match(line)
        if match:
            return match.group(1)
    return None


def plan_id(value: str, cwd: Path) -> str:
    """Name a plan by its path inside its checkout, so spellings compare equal.

    An absolute path into a linked worktree names the same plan as the relative
    path in this checkout.
    """
    path = Path(value)
    if not path.is_absolute():
        path = cwd / path
    path = path.resolve()
    parent = next(item for item in path.parents if item.is_dir())
    result = subprocess.run(
        ["git", "-C", str(parent), "rev-parse", "--show-toplevel"],
        text=True,
        capture_output=True,
    )
    roots = [Path(result.stdout.strip()).resolve()] if result.returncode == 0 else []
    for root in [*roots, cwd.resolve()]:
        if path.is_relative_to(root):
            return path.relative_to(root).as_posix()
    return path.as_posix()


def extract_goal(plan_text: str) -> str:
    for line in iter_unfenced_lines(plan_text):
        match = GOAL_RE.match(line)
        if match:
            return match.group(1).strip()
    return ""


__all__ = [
    "TaskComplete",
    "extract_baseline",
    "extract_goal",
    "extract_plan",
    "extract_task_heading",
    "parse_ledger",
    "plan_id",
]
