from pathlib import Path
import subprocess
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
BRIEF = SCRIPTS / "task-brief"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _run(cwd: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(BRIEF), *args],
        cwd=cwd,
        text=True,
        capture_output=True,
    )


def test_extracts_only_task_two(tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text((FIXTURES / "plan" / "2026-01-01-example.md").read_text())
    result = _run(tmp_path, [str(plan), "2"])
    assert result.returncode == 0, result.stderr
    out = Path(result.stdout.strip())
    assert out == tmp_path / ".sdd" / "briefs" / "task-2-brief.md"
    text = out.read_text()
    assert text.startswith("## Task 2: Second thing")
    assert "UNIQUE_TASK_TWO" in text
    assert "UNIQUE_TASK_ONE" not in text
    assert "**Goal:**" not in text
    assert "GLOBAL_CONSTRAINT_TOKEN" not in text
    assert "## Global Constraints" not in text


def test_skips_headings_inside_fences(tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text(
        "# Plan\n\n"
        "## Task 1: Real one\n\n"
        "alpha\n\n"
        "```markdown\n"
        "## Task 2: Fake inside fence\n"
        "```\n\n"
        "still task one\n\n"
        "## Task 2: Real two\n\n"
        "beta\n"
    )
    result = _run(tmp_path, [str(plan), "1"])
    assert result.returncode == 0, result.stderr
    text = Path(result.stdout.strip()).read_text()
    assert "still task one" in text
    assert "Fake inside fence" in text  # fenced content is still inside Task 1
    assert "## Task 2: Real two" not in text
    result2 = _run(tmp_path, [str(plan), "2"])
    assert result2.returncode == 0
    text2 = Path(result2.stdout.strip()).read_text()
    assert text2.startswith("## Task 2: Real two")
    assert "beta" in text2
    assert "still task one" not in text2


def test_skips_tilde_and_long_fences(tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text(
        "# Plan\n\n"
        "## Task 1: Real one\n\n"
        "~~~markdown\n"
        "## Task 2: Fake tilde\n"
        "~~~\n\n"
        "````\n"
        "## Task 2: Fake long\n"
        "````\n\n"
        "## Task 2: Real two\n\n"
        "beta\n"
    )
    result = _run(tmp_path, [str(plan), "2"])
    assert result.returncode == 0, result.stderr
    text = Path(result.stdout.strip()).read_text()
    assert text.startswith("## Task 2: Real two")
    assert "Fake tilde" not in text
    assert "Fake long" not in text


def test_missing_task_is_exit_3(tmp_path: Path) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text((FIXTURES / "plan" / "2026-01-01-example.md").read_text())
    result = _run(tmp_path, [str(plan), "9"])
    assert result.returncode == 3
    assert not (tmp_path / ".sdd" / "briefs" / "task-9-brief.md").exists()


@pytest.mark.parametrize("fence", ["```", "~~~"])
@pytest.mark.parametrize("task", ["1", "2", "9"])
def test_unclosed_fence_stops_before_writing(
    tmp_path: Path, fence: str, task: str
) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text(
        "# Plan\n\n"
        "## Task 1: First\n\n"
        f"{fence}text\n"  # line 5
        "never closed\n\n"
        "## Task 2: Second\n\n"
        "beta\n"
    )
    brief = tmp_path / ".sdd" / "briefs" / "task-1-brief.md"
    brief.parent.mkdir(parents=True)
    brief.write_bytes(b"earlier brief\r\n")
    result = _run(tmp_path, [str(plan), task])
    assert result.returncode == 3
    assert str(plan) in result.stderr
    assert "line 5" in result.stderr
    assert result.stdout == ""
    assert brief.read_bytes() == b"earlier brief\r\n"
    assert list(brief.parent.iterdir()) == [brief]


@pytest.mark.parametrize("heading", ["## Closing notes", "# Appendix"])
def test_last_task_excludes_following_section(tmp_path: Path, heading: str) -> None:
    plan = tmp_path / "plan.md"
    plan.write_text(
        "# Plan\n\n"
        "## Task 1: Only\n\n"
        "### Verification\n\n"
        "~~~\n"
        "## Inside fence\n"
        "~~~\n\n"
        f"{heading}\n\n"
        "OUTSIDE_TASK\n"
    )
    result = _run(tmp_path, [str(plan), "1"])
    assert result.returncode == 0, result.stderr
    text = Path(result.stdout.strip()).read_text()
    assert "### Verification" in text
    assert "## Inside fence" in text
    assert heading not in text
    assert "OUTSIDE_TASK" not in text
