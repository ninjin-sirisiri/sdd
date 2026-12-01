from __future__ import annotations

import argparse
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from enum import Enum
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import sys

from .md import FenceTracker, TASK_HEADING_RE


_PLAN_PATH = re.compile(r"docs/sdd/plans/[^/\x00]*\.md")
_SPEC_PATH = re.compile(r"docs/sdd/specs/[^/\\\x00-\x1f]+\.md")
_SPEC_FIELD = re.compile(r"\*\*Spec:\*\* +(?:`([^`]+)`|([^`\s]+))")
_SPEC_MARKER = re.compile(r" {0,3}(?:\*{1,2}|_{1,2})?Spec(?=[ \t]*[:*_]|$)", re.IGNORECASE)
_CONTRACT_FIELD = "**Acceptance contract:** `sdd-ac-v1`"
_CONTRACT_MARKER = re.compile(
    r" {0,3}(?:\*{1,2}|_{1,2})?Acceptance[ \t]+contract(?=[ \t]*[:*_]|$)", re.IGNORECASE
)
_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*)|$)")
_LIST_ITEM = re.compile(r"^ {0,3}(?:[-+*]|[0-9]+[.)])(?:[ \t]+(.*)|$)")
_ENTRY = re.compile(r"- `(AC-[0-9]{2,})`: (\S.*)")
_ID_LIKE = re.compile(r"`*AC-", re.IGNORECASE)


class Status(Enum):
    PASS = "pass"
    SKIP = "skip"
    INVALID = "invalid"
    ERROR = "error"


@dataclass(frozen=True)
class Result:
    status: Status
    diagnostic: str

    @property
    def exit_code(self) -> int:
        return {Status.PASS: 0, Status.SKIP: 0, Status.INVALID: 1, Status.ERROR: 2}[self.status]


def is_plan_path(path: str) -> bool:
    """Whether a canonical repository-relative POSIX path selects a plan."""
    return _PLAN_PATH.fullmatch(path) is not None


def is_spec_path(path: str) -> bool:
    """Whether a canonical path names an individual spec, not a roadmap."""
    name = path.rsplit("/", 1)[-1]
    return bool(_SPEC_PATH.fullmatch(path)) and name != "roadmap.md" and not name.endswith("-roadmap.md")


def _display_path(path: str) -> str:
    return path if path.isprintable() else repr(path)


def _visible_lines(text: str) -> Iterator[tuple[int, str]]:
    fences = FenceTracker()
    for number, line in enumerate(text.splitlines(), start=1):
        if not fences.consume(line):
            yield number, line.rstrip(" \t")


def _heading(line: str) -> tuple[int, str]:
    match = _HEADING.fullmatch(line)
    if match is None:
        return 0, ""
    title = re.sub(r"(?:^|[ \t]+)#+$", "", match[2] or "").strip(" \t")
    return len(match[1]), title


class _InvalidDocument(ValueError):
    def __init__(self, message: str, *, path: str | None = None, line: int | None = None):
        super().__init__(message)
        self.path = path
        self.line = line

    def diagnostic(self, plan_path: str) -> str:
        location = plan_path if self.path is None else f"{plan_path}: {self.path}"
        if self.line is not None:
            location += f":{self.line}"
        return f"{location}: {self}"


def _spec_reference(lines: list[tuple[int, str]]) -> tuple[int, str]:
    reference = None
    for number, line in lines:
        level, _ = _heading(line)
        if level >= 2:
            break
        if not _SPEC_MARKER.match(line):
            continue
        if reference is not None:
            raise _InvalidDocument("duplicate **Spec:** in plan header", line=number)
        field = _SPEC_FIELD.fullmatch(line)
        if field is None:
            raise _InvalidDocument("expected one repository-relative path in **Spec:**", line=number)
        path = field[1] or field[2]
        if not is_spec_path(path):
            raise _InvalidDocument(
                f"{path} is not an individual spec path; use docs/sdd/specs/*.md", line=number
            )
        reference = (number, path)
    if reference is None:
        raise _InvalidDocument("missing **Spec:** `path` in plan header")
    return reference


def _declarations(lines: list[tuple[int, str]]) -> list[tuple[int, str]]:
    return [(number, line) for number, line in lines if _CONTRACT_MARKER.match(line)]


def _conditions(
    path: str, lines: list[tuple[int, str]], *, registered: bool
) -> list[str] | None:
    declarations = _declarations(lines)
    if not declarations:
        if registered:
            return None
        raise _InvalidDocument(
            "missing **Acceptance contract:** `sdd-ac-v1`; "
            "only explicitly registered, unchanged legacy specs are exempt",
            path=path,
        )
    number, declaration = declarations[0]
    if declaration != _CONTRACT_FIELD:
        raise _InvalidDocument(
            "invalid or unknown **Acceptance contract:**; expected `sdd-ac-v1`",
            path=path, line=number,
        )
    if len(declarations) > 1:
        raise _InvalidDocument("duplicate **Acceptance contract:**", path=path, line=declarations[1][0])

    section = None
    in_section = False
    conditions: dict[str, None] = {}
    for number, line in lines:
        level, title = _heading(line)
        if level == 2 and title == "Acceptance Criteria":
            if section is not None:
                raise _InvalidDocument("duplicate ## Acceptance Criteria", path=path, line=number)
            section, in_section = number, True
        elif level in (1, 2):
            in_section = False
        elif in_section and _LIST_ITEM.match(line):
            entry = _ENTRY.fullmatch(line)
            if entry is None:
                raise _InvalidDocument(
                    "invalid condition entry; use - `AC-01`: condition", path=path, line=number
                )
            condition = entry[1]
            if condition in conditions:
                raise _InvalidDocument(f"duplicate condition {condition}", path=path, line=number)
            conditions[condition] = None

    if section is None:
        raise _InvalidDocument("missing ## Acceptance Criteria", path=path)
    if not conditions:
        raise _InvalidDocument("## Acceptance Criteria has no conditions", path=path, line=section)
    return list(conditions)


def _check_coverage(lines: list[tuple[int, str]], spec_path: str, conditions: list[str]) -> None:
    condition_ids = set(conditions)
    covered: set[str] = set()
    tasks: set[int] = set()
    task = None
    seen_block = in_verification = False
    seen_ids: set[str] = set()
    for number, line in lines:
        level, title = _heading(line)
        task_heading = TASK_HEADING_RE.match(line)
        if task_heading:
            try:
                task = int(task_heading[1])
            except ValueError as exc:
                raise _InvalidDocument("invalid Task number", line=number) from exc
            if task in tasks:
                raise _InvalidDocument(f"duplicate Task {task}", line=number)
            tasks.add(task)
            seen_block = in_verification = False
            seen_ids.clear()
        elif level in (1, 2):
            task = None
        elif task is not None and level == 3:
            in_verification = title == "Verification"
            if in_verification:
                if seen_block:
                    raise _InvalidDocument(f"Task {task}: duplicate ### Verification", line=number)
                seen_block = True
        elif task is not None and in_verification:
            item = _LIST_ITEM.match(line)
            if item is None or not _ID_LIKE.match(item[1] or ""):
                continue
            entry = _ENTRY.fullmatch(line)
            if entry is None:
                raise _InvalidDocument(
                    f"Task {task}: invalid verification entry; use - `AC-01`: verification", line=number
                )
            condition = entry[1]
            if condition not in condition_ids:
                raise _InvalidDocument(f"Task {task}: unknown condition {condition} in {spec_path}", line=number)
            if condition in seen_ids:
                raise _InvalidDocument(f"Task {task}: duplicate verification for {condition}", line=number)
            seen_ids.add(condition)
            covered.add(condition)

    missing = [condition for condition in conditions if condition not in covered]
    if missing:
        raise _InvalidDocument(f"missing Verification coverage for {', '.join(missing)} from {spec_path}")


def validate_plan(
    plan_path: str,
    plan_bytes: bytes,
    read_spec: Callable[[str], bytes | None],
    *,
    legacy_specs: Mapping[str, str] | None = None,
) -> Result:
    """Check one candidate without writing or doing any Git/worktree I/O.

    The caller selects changed candidates and supplies a reader for canonical,
    checkout-relative spec paths. The reader returns exact bytes, None for an
    unknown path, or raises OSError for an unsafe or failed read.
    """
    selected = is_plan_path(plan_path)
    plan_path = _display_path(plan_path)
    if not selected:
        return Result(Status.SKIP, f"{plan_path}: skipped; not a plan path")
    input_path = plan_path
    try:
        lines = list(_visible_lines(plan_bytes.decode("utf-8")))
        reference_line, spec_path = _spec_reference(lines)
        input_path = spec_path
        try:
            spec_bytes = read_spec(spec_path)
        except OSError as exc:
            return Result(Status.ERROR, f"{plan_path}:{reference_line}: cannot read {spec_path}: {exc}")
        if spec_bytes is None:
            raise _InvalidDocument(
                f"unknown spec {spec_path}; provide it in the input source", line=reference_line
            )
        conditions = _conditions(
            spec_path,
            list(_visible_lines(spec_bytes.decode("utf-8"))),
            registered=legacy_specs is not None and legacy_specs.get(spec_path) == sha256(spec_bytes).hexdigest(),
        )
        if conditions is None:
            return Result(
                Status.SKIP,
                f"{plan_path}: skipped condition-ID check for registered legacy spec {spec_path}; "
                "verify coverage manually",
            )
        _check_coverage(lines, spec_path, conditions)
    except UnicodeDecodeError:
        location = plan_path if input_path == plan_path else f"{plan_path}: {input_path}"
        return Result(Status.INVALID, f"{location}: expected UTF-8 Markdown")
    except _InvalidDocument as exc:
        return Result(Status.INVALID, exc.diagnostic(plan_path))
    return Result(Status.PASS, f"{plan_path}: passed structure check against {spec_path}")


def health_check(legacy_specs: Mapping[str, str] | None = None) -> Result:
    """Exercise the validator without requiring any documents to exist."""
    return validate_plan(
        "docs/sdd/plans/health.md",
        b"# Health\n\n**Spec:** `docs/sdd/specs/health.md`\n\n"
        b"## Task 1: Health\n\n### Verification\n\n- `AC-01`: Check health.\n",
        lambda _: b"# Health\n\n**Acceptance contract:** `sdd-ac-v1`\n\n"
        b"## Acceptance Criteria\n\n- `AC-01`: Health check.\n",
        legacy_specs=legacy_specs,
    )


def _git(cwd: Path, *args: str) -> bytes:
    command = ["git", "--no-replace-objects", "--literal-pathspecs", *args]
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, check=False)
    except OSError as exc:
        raise OSError(f"cannot run git {args[0]}: {exc}") from exc
    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise OSError(f"git {args[0]} failed (exit {result.returncode}): {detail}")
    return result.stdout


def _read_index(root: Path, path: str) -> bytes | None:
    entries = []
    for record in _git(root, "ls-files", "--stage", "-z", "--", path).split(b"\0"):
        if record:
            metadata, _, name = record.partition(b"\t")
            if name == os.fsencode(path):
                entries.append(metadata.split())
    if not entries:
        return None
    if len(entries) != 1 or entries[0][2] != b"0":
        raise OSError("unmerged index entry; resolve and stage it")
    mode, oid, _ = entries[0]
    if mode not in {b"100644", b"100755"}:
        raise OSError("not a regular staged file; stage regular Markdown")
    return _git(root, "cat-file", "blob", oid.decode("ascii"))


def check_staged(
    cwd: Path, *, legacy_specs: Mapping[str, str] | None = None
) -> list[Result]:
    """Select changed plan destinations and read both documents only from the index."""
    return _check_staged(cwd, lambda _: legacy_specs)


def _check_staged(
    cwd: Path, load_registrations: Callable[[Path], Mapping[str, str] | None]
) -> list[Result]:
    try:
        root = Path(os.fsdecode(_git(cwd, "rev-parse", "--show-toplevel").removesuffix(b"\n")))
        # Treat renames as deletion + addition: only the destination is a candidate.
        changed = _git(
            root, "diff", "--cached", "--name-only", "-z", "--no-renames", "--no-relative",
            "--ignore-submodules=none", "--diff-filter=AMTU", "--ita-invisible-in-index", "--",
        )
    except OSError as exc:
        return [Result(Status.ERROR, f"sdd-plan-check: cannot select staged plans: {exc}")]

    paths = [path for path in map(os.fsdecode, changed.split(b"\0")) if is_plan_path(path)]
    if not paths:
        return [Result(Status.SKIP, "sdd-plan-check: skipped; no changed staged plans")]
    try:
        legacy_specs = load_registrations(root)
    except OSError as exc:
        return [Result(Status.ERROR, f"sdd-plan-check: cannot read plan check state: {exc}")]
    results = []
    for path in paths:
        try:
            contents = _read_index(root, path)
            if contents is None:
                raise OSError("index entry missing; stage the plan and retry")
        except OSError as exc:
            results.append(Result(Status.ERROR, f"{_display_path(path)}: cannot read staged plan: {exc}"))
            continue
        results.append(
            validate_plan(path, contents, lambda ref: _read_index(root, ref), legacy_specs=legacy_specs)
        )
    return results


def main(argv: list[str] | None = None) -> int:
    from .plan_check_state import load_state

    parser = argparse.ArgumentParser(description="Check staged SDD plans against the staged spec.")
    parser.add_argument("--staged", action="store_true", required=True)
    parser.parse_args(argv)
    results = _check_staged(Path.cwd(), lambda root: load_state(root).legacy_specs)
    for result in results:
        print(result.diagnostic, file=sys.stderr if result.status == Status.ERROR else sys.stdout)
    return max(result.exit_code for result in results)
