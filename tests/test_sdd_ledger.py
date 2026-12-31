from pathlib import Path
import subprocess
import sys

import pytest

from gitutil import git, init_repo
from sddlib.ledger import parse_ledger

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "sdd-ledger"

PLAN_A = "docs/sdd/plans/2026-01-01-alpha.md"
PLAN_B = "docs/sdd/plans/2026-02-02-beta.md"

RUN_A = (
    f"Plan: {PLAN_A}\n"
    "Worktree: in-place\n"
    "Branch baseline: abc1234\n"
    "Task 1: complete (commits abc1234..def5678)\n"
)


def _repo(tmp_path: Path) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    init_repo(tmp_path)
    (tmp_path / ".gitignore").write_text(".sdd/\n")
    for plan in (PLAN_A, PLAN_B):
        path = tmp_path / plan
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# Plan\n\n## Task 1: One\n\nbody\n")
    return tmp_path


def _write(repo: Path, relative: str, text: str) -> Path:
    path = repo / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=repo,
        text=True,
        capture_output=True,
    )


def _records(repo: Path) -> dict[str, str]:
    base = repo / ".sdd"
    return {
        path.relative_to(base).as_posix(): path.read_text()
        for path in sorted(base.rglob("*"))
        if path.is_file()
    }


def _previous_run(repo: Path) -> None:
    _write(repo, ".sdd/progress.md", RUN_A)
    _write(repo, ".sdd/briefs/task-1-brief.md", "alpha brief\n")
    _write(repo, ".sdd/reports/task-1-report.md", "alpha report\n")


def test_creates_ledger_naming_the_plan(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    result = _run(repo, PLAN_A)
    assert result.returncode == 0, result.stderr
    assert (repo / ".sdd" / "progress.md").read_text() == f"Plan: {PLAN_A}\n"


def test_resumes_same_plan_without_changes(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _previous_run(repo)
    before = _records(repo)
    for argument in (PLAN_A, f"./{PLAN_A}", str(repo / PLAN_A)):
        result = _run(repo, argument)
        assert result.returncode == 0, result.stderr
        assert _records(repo) == before


def test_other_plan_archives_records_and_starts_empty(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _previous_run(repo)
    _write(repo, ".sdd/design-history.sqlite3", "keep")
    result = _run(repo, PLAN_B)
    assert result.returncode == 0, result.stderr
    records = _records(repo)
    assert records["progress.md"] == f"Plan: {PLAN_B}\n"
    assert parse_ledger(records["progress.md"]) == []
    archive = "archive/2026-01-01-alpha"
    assert records[f"{archive}/progress.md"] == RUN_A
    assert records[f"{archive}/briefs/task-1-brief.md"] == "alpha brief\n"
    assert records[f"{archive}/reports/task-1-report.md"] == "alpha report\n"
    assert "briefs/task-1-brief.md" not in records
    assert "reports/task-1-report.md" not in records
    assert records["design-history.sqlite3"] == "keep"


def test_returning_to_archived_plan_restores_its_records(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _previous_run(repo)
    assert _run(repo, PLAN_B).returncode == 0
    _write(repo, ".sdd/reports/task-1-report.md", "beta report\n")
    result = _run(repo, PLAN_A)
    assert result.returncode == 0, result.stderr
    records = _records(repo)
    assert records["progress.md"] == RUN_A
    assert records["briefs/task-1-brief.md"] == "alpha brief\n"
    assert records["reports/task-1-report.md"] == "alpha report\n"
    assert records["archive/2026-02-02-beta/progress.md"] == f"Plan: {PLAN_B}\n"
    assert records["archive/2026-02-02-beta/reports/task-1-report.md"] == "beta report\n"
    assert not (repo / ".sdd" / "archive" / "2026-01-01-alpha").exists()


def test_unlabelled_ledger_asks_and_changes_nothing(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write(repo, ".sdd/progress.md", "Task 1: complete (commits abc1234..def5678)\n")
    before = _records(repo)
    result = _run(repo, PLAN_A)
    assert result.returncode == 3
    assert "--legacy-plan" in result.stderr
    assert _records(repo) == before


def test_unlabelled_ledger_adopted_for_this_plan(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    line = "Task 1: complete (commits abc1234..def5678)\n"
    _write(repo, ".sdd/progress.md", line)
    result = _run(repo, PLAN_A, "--legacy-plan", PLAN_A)
    assert result.returncode == 0, result.stderr
    assert (repo / ".sdd" / "progress.md").read_text() == f"Plan: {PLAN_A}\n{line}"


def test_unlabelled_ledger_of_another_plan_is_archived(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    line = "Task 1: complete (commits abc1234..def5678)\n"
    _write(repo, ".sdd/progress.md", line)
    result = _run(repo, PLAN_B, "--legacy-plan", PLAN_A)
    assert result.returncode == 0, result.stderr
    records = _records(repo)
    assert records["progress.md"] == f"Plan: {PLAN_B}\n"
    assert records["archive/2026-01-01-alpha/progress.md"] == f"Plan: {PLAN_A}\n{line}"


def test_unlabelled_ledger_of_unknown_plan_is_archived(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    line = "Task 1: complete (commits abc1234..def5678)\n"
    _write(repo, ".sdd/progress.md", line)
    result = _run(repo, PLAN_B, "--legacy-plan", "unknown")
    assert result.returncode == 0, result.stderr
    records = _records(repo)
    assert records["progress.md"] == f"Plan: {PLAN_B}\n"
    assert records["archive/unknown/progress.md"] == line


def test_legacy_option_rejected_for_labelled_ledger(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _previous_run(repo)
    before = _records(repo)
    result = _run(repo, PLAN_B, "--legacy-plan", PLAN_B)
    assert result.returncode == 2
    assert "already names" in result.stderr
    assert _records(repo) == before


def test_tracked_records_stay_in_place(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _previous_run(repo)
    git(repo, "add", "-f", ".sdd/reports/task-1-report.md")
    git(repo, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-m", "report")
    result = _run(repo, PLAN_B)
    assert result.returncode == 0, result.stderr
    assert "reports/task-1-report.md" in result.stdout
    records = _records(repo)
    assert records["reports/task-1-report.md"] == "alpha report\n"
    assert records["archive/2026-01-01-alpha/progress.md"] == RUN_A
    assert git(repo, "status", "--porcelain", "--", ".sdd") == ""


KEPT = "left in place (tracked by Git): "
OTHER_NAME = "do not overwrite them: write this plan's records under another name"


@pytest.mark.parametrize("name", ["reports/task-1-report.md", "briefs/task-1-brief.md"])
def test_tracked_records_are_named_in_a_fresh_checkout(tmp_path: Path, name: str) -> None:
    # A new clone has the tracked files of an older plan, but no ledger.
    repo = _repo(tmp_path)
    _write(repo, f".sdd/{name}", "older plan\n")
    git(repo, "add", "-f", f".sdd/{name}")
    git(repo, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-m", "record")

    for first in (f"created: {PLAN_A}", f"resumed: {PLAN_A}"):
        result = _run(repo, PLAN_A)
        assert result.returncode == 0, result.stderr
        assert first in result.stdout
        assert f"{KEPT}.sdd/{name}\n" in result.stdout
        assert OTHER_NAME in result.stdout
    assert _records(repo)[name] == "older plan\n"


def test_untracked_records_are_not_named(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    assert _run(repo, PLAN_A).stdout == f"created: {PLAN_A}\n"
    _write(repo, ".sdd/reports/task-1-report.md", "this plan\n")
    assert _run(repo, PLAN_A).stdout == f"resumed: {PLAN_A}\n"


def test_tracked_ledger_is_refused(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _previous_run(repo)
    git(repo, "add", "-f", ".sdd/progress.md")
    before = _records(repo)
    result = _run(repo, PLAN_B)
    assert result.returncode == 1
    assert _records(repo) == before


def test_existing_archive_is_never_overwritten(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _previous_run(repo)
    _write(repo, ".sdd/archive/2026-01-01-alpha/note.md", "older\n")
    result = _run(repo, PLAN_B)
    assert result.returncode == 0, result.stderr
    records = _records(repo)
    assert records["archive/2026-01-01-alpha/note.md"] == "older\n"
    assert records["archive/2026-01-01-alpha-2/progress.md"] == RUN_A


def test_restore_conflict_changes_nothing(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _previous_run(repo)
    assert _run(repo, PLAN_B).returncode == 0
    # A tracked report now occupies the path the archived report would return to.
    _write(repo, ".sdd/reports/task-1-report.md", "committed\n")
    git(repo, "add", "-f", ".sdd/reports/task-1-report.md")
    before = _records(repo)
    result = _run(repo, PLAN_A)
    assert result.returncode == 1
    assert _records(repo) == before


@pytest.mark.parametrize("name", ["progress.md", "reports/task-1-report.md"])
def test_restoring_tracked_archive_is_refused(tmp_path: Path, name: str) -> None:
    repo = _repo(tmp_path)
    _previous_run(repo)
    assert _run(repo, PLAN_B).returncode == 0
    archived = f".sdd/archive/2026-01-01-alpha/{name}"
    git(repo, "add", "-f", archived)
    git(repo, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-m", "archive")
    before = _records(repo)
    result = _run(repo, PLAN_A)
    assert result.returncode == 1
    assert archived in result.stderr
    assert "tracked by Git" in result.stderr
    assert _records(repo) == before
    assert git(repo, "status", "--porcelain", "--", ".sdd") == ""


def test_missing_plan_changes_nothing(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _previous_run(repo)
    before = _records(repo)
    result = _run(repo, "docs/sdd/plans/typo.md")
    assert result.returncode == 2
    assert "no such plan file" in result.stderr
    assert _records(repo) == before


def test_plan_path_from_another_worktree_matches(tmp_path: Path) -> None:
    repo = _repo(tmp_path / "main")
    git(repo, "add", "docs", ".gitignore")
    git(repo, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-m", "plans")
    linked = tmp_path / "linked"
    git(repo, "worktree", "add", "-b", "feature", str(linked))
    _write(linked, ".sdd/progress.md", RUN_A)
    before = _records(linked)
    result = _run(linked, str(repo / PLAN_A))
    assert result.returncode == 0, result.stderr
    assert _records(linked) == before
