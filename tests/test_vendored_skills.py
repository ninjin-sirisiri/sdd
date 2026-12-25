"""Checks for the skills adopted from Superpowers: run the commands the text gives."""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import textwrap

import pytest

from gitutil import git, init_repo
from sddlib.md import FenceTracker

ROOT = Path(__file__).resolve().parents[1]


def read_skill(name: str, filename: str = "SKILL.md") -> str:
    return (ROOT / "skills" / name / filename).read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """From *heading* up to the next heading of the same or a higher level."""
    level = len(heading) - len(heading.lstrip("#"))
    tracker = FenceTracker()
    found: list[str] = []
    for line in text.splitlines():
        fenced = tracker.consume(line)
        if found:
            if not fenced and re.match(rf"#{{1,{level}}} ", line):
                break
            found.append(line)
        elif not fenced and line == heading:
            found.append(line)
    assert found, f"missing heading: {heading}"
    return "\n".join(found) + "\n"


def code_blocks(text: str, language: str) -> list[str]:
    """Bodies of the fenced blocks marked *language*, without list indentation."""
    tracker = FenceTracker()
    blocks: list[str] = []
    body: list[str] | None = None
    for line in text.splitlines():
        was_open = tracker.open_line is not None
        tracker.consume(line)
        is_open = tracker.open_line is not None
        if not was_open and is_open:
            body = [] if line.strip().lstrip("`~").strip() == language else None
        elif was_open and body is not None:
            if is_open:
                body.append(line)
            else:
                blocks.append(textwrap.dedent("\n".join(body) + "\n"))
                body = None
    return blocks


# using-git-worktrees

VERIFY_BASE = "#### Verify the base commit (after 1a or 1b, before Step 1c)"


def worktrees_skill() -> str:
    return read_skill("using-git-worktrees")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    path = tmp_path / "repo"
    path.mkdir()
    init_repo(path)
    git(path, "config", "user.name", "sdd")
    git(path, "config", "user.email", "sdd@test")
    return path


def bash(script: str, cwd: Path, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", "-c", script],
        cwd=cwd,
        env={**os.environ, **env},
        text=True,
        capture_output=True,
    )


def head(cwd: Path) -> str:
    return git(cwd, "rev-parse", "HEAD").strip()


def commit(cwd: Path, name: str, content: str) -> str:
    (cwd / name).write_text(content, encoding="utf-8")
    git(cwd, "add", name)
    git(cwd, "commit", "-m", name)
    return head(cwd)


def base_check() -> str:
    [block] = code_blocks(section(worktrees_skill(), VERIFY_BASE), "bash")
    assert "<START_HEAD>" in block
    return block


def new_worktree(repo: Path, at: str) -> Path:
    path = repo.parent / "worktree"
    git(repo, "worktree", "add", "-b", "feature", str(path), at)
    return path


def run_base_check(worktree: Path, start: str) -> subprocess.CompletedProcess[str]:
    result = bash(base_check().replace("<START_HEAD>", start), worktree)
    print(f"exit {result.returncode}: {result.stdout}{result.stderr}".strip())
    return result


def test_step_0_prints_the_commit_before_creation(repo):
    step_0 = section(worktrees_skill(), "### Step 0: Detect Existing Isolation")
    block = code_blocks(step_0, "bash")[0]

    assert f"START_HEAD={head(repo)}" in bash(block, repo).stdout.splitlines()

    unborn = repo.parent / "unborn"
    unborn.mkdir()
    git(unborn, "init")
    assert "START_HEAD=unborn" in bash(block, unborn).stdout.splitlines()


def test_base_check_leaves_a_matching_worktree(repo):
    start = head(repo)
    worktree = new_worktree(repo, start)

    result = run_base_check(worktree, start)

    assert result.returncode == 0
    assert head(worktree) == start
    assert "DIVERGED:" not in result.stdout


def test_base_check_fast_forwards_a_worktree_that_is_behind(repo):
    old = head(repo)
    start = commit(repo, "plan.md", "plan\n")
    worktree = new_worktree(repo, old)

    result = run_base_check(worktree, start)

    assert result.returncode == 0
    assert head(worktree) == start


def test_base_check_keeps_a_worktree_that_is_ahead(repo):
    start = head(repo)
    worktree = new_worktree(repo, start)
    ahead = commit(worktree, "more.txt", "more\n")

    result = run_base_check(worktree, start)

    assert result.returncode == 0
    assert head(worktree) == ahead
    assert "DIVERGED:" not in result.stdout


def test_base_check_reports_a_diverged_worktree_without_moving_it(repo):
    old = head(repo)
    start = commit(repo, "plan.md", "plan\n")
    worktree = new_worktree(repo, old)
    other = commit(worktree, "other.txt", "other\n")

    result = run_base_check(worktree, start)

    assert "DIVERGED:" in result.stdout
    assert head(worktree) == other


def test_base_check_fails_and_keeps_changes_that_block_the_fast_forward(repo):
    old = commit(repo, "notes.txt", "old\n")
    start = commit(repo, "notes.txt", "new\n")
    worktree = new_worktree(repo, old)
    (worktree / "notes.txt").write_text("not committed\n", encoding="utf-8")

    result = run_base_check(worktree, start)

    assert result.returncode != 0
    assert head(worktree) == old
    assert (worktree / "notes.txt").read_text(encoding="utf-8") == "not committed\n"


def test_base_check_is_followed_by_stop_and_ask_without_reset():
    verify = section(worktrees_skill(), VERIFY_BASE)
    following = verify.split(base_check())[1].split("```", 1)[1].strip().split("\n\n")[0]

    for phrase in ("`DIVERGED:`", "`git merge --ff-only` fails", "stop",
                   "ask the human", "Do not reset"):
        assert phrase in following


def test_base_check_covers_both_creation_routes_before_step_1c():
    text = worktrees_skill()
    positions = [text.index(heading) for heading in (
        "#### 1a. Native Worktree Tools (preferred)",
        "#### 1b. Git Worktree Fallback",
        VERIFY_BASE,
        "#### 1c. Prepare the plan check for a new SDD checkout",
    )]
    assert positions == sorted(positions)

    native = section(text, "#### 1a. Native Worktree Tools (preferred)")
    assert "Verify the base commit" in native
    assert "Step 1c, Step 2, Step 3, and all later work at the returned path" in native
    assert "`unborn`" in section(text, VERIFY_BASE)


def test_no_bash_block_assigns_the_variable_path():
    # In Zsh `path` is tied to `PATH`.
    blocks = code_blocks(worktrees_skill(), "bash")
    assert blocks
    for block in blocks:
        assert not re.search(r"(?m)(?:^|;)[ \t]*path=", block), block


def safety_verification() -> str:
    return section(worktrees_skill(), "##### Safety Verification (project-local directories only)")


def test_ignore_check_judges_a_directory_that_does_not_exist_yet(repo):
    (repo / ".gitignore").write_text(".worktrees/\n", encoding="utf-8")
    [block] = code_blocks(safety_verification(), "bash")
    [line] = [line for line in block.splitlines() if "check-ignore" in line]

    assert not (repo / ".worktrees").exists()
    assert bash(line, repo, LOCATION=".worktrees").returncode == 0
    assert bash(line, repo, LOCATION=".worktrees/").returncode == 0
    assert bash(line, repo, LOCATION="worktrees").returncode == 1


def test_ignore_rule_ends_with_a_slash_and_outside_directories_skip_it():
    safety = safety_verification()

    assert "Add `${LOCATION%/}/` to .gitignore" in safety
    assert "outside the repository" in safety
    assert "skip this check and the `.gitignore` edit" in safety


def test_isolate_creation_failure_still_stops_and_asks():
    isolate = section(worktrees_skill(), "## Isolate")
    [paragraph] = [
        p for p in isolate.split("\n\n") if p.startswith("**Creation failure:**")
    ]

    assert "stop" in paragraph
    assert "Ask the human" in paragraph
