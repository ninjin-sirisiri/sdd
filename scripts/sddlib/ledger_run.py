"""Make ``.sdd/`` hold the execution records of one plan.

``.sdd/progress.md``, ``.sdd/briefs/``, and ``.sdd/reports/`` belong to the plan
named on the ledger's ``Plan:`` line. Records of any other plan are moved to
``.sdd/archive/<name>/`` and come back when that plan is opened again. Nothing is
deleted or overwritten, and files tracked by Git are never moved.

Exit codes: 0 ready, 1 refused without changes, 2 usage, 3 the ledger does not
say which plan it belongs to.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

from sddlib.cli import system_exit_code
from sddlib.ledger import extract_plan, plan_id

UNKNOWN = "unknown"


class _Refused(Exception):
    code = 1


class _Usage(_Refused):
    code = 2


class _NeedsOwner(_Refused):
    code = 3


def _tracked(cwd: Path) -> set[Path]:
    inside = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=cwd,
        capture_output=True,
    )
    if inside.returncode != 0:
        return set()
    listed = subprocess.check_output(["git", "ls-files", "-z", "--", ".sdd"], cwd=cwd)
    return {cwd / name.decode() for name in listed.split(b"\0") if name}


def _files(directory: Path) -> list[Path]:
    return sorted(
        path for path in directory.rglob("*") if path.is_file() or path.is_symlink()
    )


def _record_files(sdd: Path) -> list[Path]:
    return [sdd / "progress.md", *_files(sdd / "briefs"), *_files(sdd / "reports")]


def _stored_run(sdd: Path, wanted: str, cwd: Path) -> Path | None:
    found = []
    for ledger in sorted((sdd / "archive").glob("*/progress.md")):
        owner = extract_plan(ledger.read_text(encoding="utf-8"))
        if owner is not None and plan_id(owner, cwd) == wanted:
            found.append(ledger.parent)
    if len(found) > 1:
        listed = ", ".join(str(path) for path in found)
        raise _Refused(f"more than one archived run names {wanted}: {listed}")
    return found[0] if found else None


def _free_directory(parent: Path, name: str) -> Path:
    candidate = parent / name
    number = 2
    while candidate.exists():
        candidate = parent / f"{name}-{number}"
        number += 1
    return candidate


def _move(moves: list[tuple[Path, Path]]) -> None:
    for source, destination in moves:
        destination.parent.mkdir(parents=True, exist_ok=True)
        source.rename(destination)


def _remove_empty(directory: Path) -> None:
    for child in sorted(directory.rglob("*"), reverse=True):
        if child.is_dir() and not any(child.iterdir()):
            child.rmdir()
    if not any(directory.iterdir()):
        directory.rmdir()


def open_run(cwd: Path, plan: str, legacy: str | None) -> list[str]:
    """Switch ``.sdd/`` to ``plan`` and return the lines to report."""
    sdd = cwd / ".sdd"
    ledger = sdd / "progress.md"
    wanted = plan_id(plan, cwd)
    text = ledger.read_text(encoding="utf-8") if ledger.is_file() else None
    owner: str | None = None
    unlabelled = False
    if text is None:
        if legacy is not None:
            raise _Usage("there is no .sdd/progress.md for --legacy-plan to assign")
    elif (labelled := extract_plan(text)) is not None:
        if legacy is not None:
            raise _Usage(
                f".sdd/progress.md already names {labelled}; drop --legacy-plan"
            )
        owner = plan_id(labelled, cwd)
        if owner == wanted:
            return [f"resumed: {wanted}"]
    elif legacy is None:
        raise _NeedsOwner(
            ".sdd/progress.md does not say which plan it belongs to. Ask the human, "
            f"then rerun with --legacy-plan <that plan's path, or {UNKNOWN}>."
        )
    else:
        unlabelled = True
        if legacy != UNKNOWN:
            owner = plan_id(legacy, cwd)
        if owner == wanted:
            ledger.write_text(f"Plan: {wanted}\n{text}", encoding="utf-8")
            return [f"adopted: {wanted}"]

    tracked = _tracked(cwd)
    stored = _stored_run(sdd, wanted, cwd)
    leaving: list[tuple[Path, Path]] = []
    archive: Path | None = None
    if text is not None:
        if ledger in tracked:
            raise _Refused(
                ".sdd/progress.md is tracked by Git, so its records cannot be set "
                "aside. Ask the human how to handle it."
            )
        name = Path(owner).stem if owner is not None else UNKNOWN
        archive = _free_directory(sdd / "archive", name)
        for source in _record_files(sdd):
            if source not in tracked:
                leaving.append((source, archive / source.relative_to(sdd)))
    returning = (
        [(source, sdd / source.relative_to(stored)) for source in _files(stored)]
        if stored is not None
        else []
    )
    held = [source for source, _ in returning if source in tracked]
    if held:
        listed = ", ".join(str(path.relative_to(cwd)) for path in held)
        raise _Refused(
            f"cannot restore {stored}: tracked by Git: {listed}. "
            "Ask the human how to handle it."
        )
    vacated = {source for source, _ in leaving}
    blocked = [
        destination
        for _, destination in returning
        if destination.exists() and destination not in vacated
    ]
    if blocked:
        listed = ", ".join(str(path.relative_to(cwd)) for path in blocked)
        raise _Refused(f"cannot restore {stored}: already present: {listed}")

    if text is not None and unlabelled and owner is not None:
        ledger.write_text(f"Plan: {owner}\n{text}", encoding="utf-8")
    _move(leaving)
    _move(returning)

    lines = []
    if archive is not None:
        lines.append(f"archived: {archive.relative_to(cwd)}")
    if stored is not None:
        _remove_empty(stored)
        lines.append(f"restored: {wanted}")
    else:
        sdd.mkdir(exist_ok=True)
        ledger.write_text(f"Plan: {wanted}\n", encoding="utf-8")
        lines.append(f"created: {wanted}")
    return lines


def tracked_records(cwd: Path) -> list[str]:
    """Name the tracked records, which stay whatever plan they belong to.

    A new clone has them without any ledger, so they are named on every run.
    """
    sdd = cwd / ".sdd"
    tracked = _tracked(cwd)
    kept = [path for path in _record_files(sdd) if path in tracked and path != sdd / "progress.md"]
    if not kept:
        return []
    return [
        *(f"left in place (tracked by Git): {path.relative_to(cwd)}" for path in kept),
        "If these files are not this plan's, do not overwrite them: write this plan's "
        "records under another name.",
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sdd-ledger",
        description="Run from the implementation checkout before reading the ledger.",
    )
    parser.add_argument("plan", help="plan Markdown path being executed")
    parser.add_argument(
        "--legacy-plan",
        help="plan that owns a ledger with no Plan: line, as answered by the human",
    )
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return system_exit_code(exc)
    cwd = Path.cwd()
    if not (cwd / args.plan).is_file():
        print(f"no such plan file: {args.plan}", file=sys.stderr)
        return 2
    try:
        lines = open_run(cwd, args.plan, args.legacy_plan)
        lines.extend(tracked_records(cwd))
    except _Refused as exc:
        print(exc, file=sys.stderr)
        return exc.code
    except (OSError, subprocess.CalledProcessError, UnicodeError) as exc:
        print(f"sdd-ledger failed: {exc}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0
