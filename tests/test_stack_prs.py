from pathlib import Path
import json
import subprocess
import sys

import pytest

from gitutil import git, init_repo
from sddlib.ledger import extract_goal, extract_task_heading, parse_ledger
from sddlib.stack import _default_update_ref, _zero_oid, main as stack_main
from sddlib.stack import parse_pull_request_url, run_stack

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
STACK = SCRIPTS / "stack-prs"

PLAN = """# Example Implementation Plan

**Goal:** Build the example.

## Task 1: First thing

First body UNIQUE_TASK_ONE.

## Task 2: Second thing

Second body UNIQUE_TASK_TWO.
"""


def _two_task_repo(tmp_path: Path) -> tuple[Path, Path]:
    init_repo(tmp_path)
    git(tmp_path, "checkout", "-b", "main")
    c0 = git(tmp_path, "rev-parse", "--short", "HEAD").strip()
    (tmp_path / "t1.txt").write_text("1")
    git(tmp_path, "add", "t1.txt")
    git(tmp_path, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-m", "t1")
    c1 = git(tmp_path, "rev-parse", "--short", "HEAD").strip()
    (tmp_path / "t2.txt").write_text("2")
    git(tmp_path, "add", "t2.txt")
    git(tmp_path, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-m", "t2")
    c2 = git(tmp_path, "rev-parse", "--short", "HEAD").strip()
    ledger = tmp_path / "progress.md"
    ledger.write_text(
        f"Task 1: complete (commits {c0}..{c1}, review clean)\n"
        f"Task 2: complete (commits {c1}..{c2}, review clean)\n"
    )
    plan = tmp_path / "plan.md"
    plan.write_text(PLAN)
    return ledger, plan


def test_parse_ledger_without_review_suffix() -> None:
    text = (
        "Task 1: complete (commits abc1234..def5678)\n"
        "Task 2: complete (commits def5678..aaa9012, review clean)\n"
    )
    items = parse_ledger(text)
    assert [i.number for i in items] == [1, 2]
    assert items[0].base == "abc1234"
    assert items[0].head == "def5678"
    assert items[1].head == "aaa9012"


def test_parse_ledger_ignores_rulings() -> None:
    text = (
        "Ruling: picked names — clarity — low\n"
        "Task 1: complete (commits abc1234..def5678, review clean)\n"
        "Task 2: complete (commits def5678..aaa9012, review clean)\n"
    )
    items = parse_ledger(text)
    assert [i.number for i in items] == [1, 2]
    assert items[0].base == "abc1234"
    assert items[1].head == "aaa9012"


def test_parse_ledger_preserves_file_order() -> None:
    text = (
        "Task 2: complete (commits def5678..aaa9012, review clean)\n"
        "Task 1: complete (commits abc1234..def5678, review clean)\n"
    )
    items = parse_ledger(text)
    assert [i.number for i in items] == [2, 1]


def test_extract_baseline_from_ledger() -> None:
    from sddlib.ledger import extract_baseline

    text = (
        "Branch baseline: abcdef1234567890abcdef1234567890abcdef12\n"
        "Task 1: complete (commits abc1234..def5678, review clean)\n"
    )
    assert extract_baseline(text) == "abcdef1234567890abcdef1234567890abcdef12"
    assert extract_baseline("Task 1: complete (commits abc1234..def5678, review clean)\n") is None


def test_extract_task_heading_skips_fenced_fake() -> None:
    plan = (
        "## Task 1: Real one\n\n"
        "~~~\n"
        "## Task 1: Fake\n"
        "~~~\n\n"
        "## Task 2: Real two\n"
    )
    assert extract_task_heading(plan, 1) == "## Task 1: Real one"
    assert extract_task_heading(plan, 2) == "## Task 2: Real two"


def test_extract_goal_skips_fenced_fake() -> None:
    plan = (
        "# Plan\n\n"
        "```\n"
        "**Goal:** fake\n"
        "```\n\n"
        "**Goal:** real goal.\n\n"
        "## Task 1: One\n"
    )
    assert extract_goal(plan) == "real goal."


def test_dry_run_does_not_create_branches_or_call_hooks(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    before_refs = git(tmp_path, "show-ref")
    called: list[str] = []

    def boom(name: str):
        def _inner(*args, **kwargs):
            called.append(name)
            raise AssertionError(f"{name} called")

        return _inner

    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=True,
        update_ref=boom("update_ref"),
        push=boom("push"),
        gh=boom("gh"),
    )
    assert code == 0
    assert called == []
    assert git(tmp_path, "show-ref") == before_refs
    result = subprocess.run(
        [
            sys.executable,
            str(STACK),
            "--base",
            "main",
            "--ledger",
            str(ledger),
            "--plan",
            str(plan),
            "--dry-run",
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0, result.stderr
    assert "sdd-stack/task-1" in result.stdout
    assert "sdd-stack/task-2" in result.stdout


def test_missing_ledger_nonzero(tmp_path: Path) -> None:
    empty = tmp_path / "progress.md"
    empty.write_text("")
    plan = tmp_path / "plan.md"
    plan.write_text(PLAN)
    result = subprocess.run(
        [
            sys.executable,
            str(STACK),
            "--base",
            "main",
            "--ledger",
            str(empty),
            "--plan",
            str(plan),
            "--dry-run",
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
    )
    assert result.returncode == 1


def test_real_mode_points_branches(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    refs: list[tuple[str, str]] = []
    pushes: list[str] = []
    gh_calls: list[list[str]] = []

    def update_ref(branch: str, sha: str) -> None:
        refs.append((branch, sha))

    def push(branch: str) -> None:
        pushes.append(branch)

    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=False,
        update_ref=update_ref,
        push=push,
        gh=_recording_gh(gh_calls),
    )
    items = parse_ledger(ledger.read_text(encoding="utf-8"))
    head1 = git(tmp_path, "rev-parse", "--verify", items[0].head).strip()
    head2 = git(tmp_path, "rev-parse", "--verify", items[1].head).strip()
    assert code == 0
    assert refs == [("sdd-stack/task-1", head1), ("sdd-stack/task-2", head2)]
    assert pushes == ["sdd-stack/task-1", "sdd-stack/task-2"]
    creates = [c for c in gh_calls if c and c[0] == "pr"]
    bases = []
    titles = []
    bodies = []
    for args in creates:
        bases.append(args[args.index("--base") + 1])
        titles.append(args[args.index("--title") + 1])
        bodies.append(args[args.index("--body") + 1])
    assert bases == ["main", "sdd-stack/task-1"]
    assert "First thing" in titles[0]
    assert "Second thing" in titles[1]
    assert "Build the example" in bodies[0]
    assert "Build the example" in bodies[1]


def _recording_gh(gh_calls: list[list[str]], payloads: list[str] | None = None):
    def gh(args: list[str]) -> str:
        gh_calls.append(list(args))
        if args[:3] == ["api", "--method", "POST"]:
            payload_path = Path(args[args.index("--input") + 1])
            if payloads is not None:
                payloads.append(payload_path.read_text(encoding="utf-8"))
            return '{"number":9,"url":"https://github.com/acme/demo/stacks/9"}'
        creates = [c for c in gh_calls if c and c[0] == "pr"]
        return f"https://github.com/acme/demo/pull/{len(creates)}"

    return gh


def test_fixes_after_the_independent_check_leave_the_task_branches_alone(
    tmp_path: Path,
) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    items = parse_ledger(ledger.read_text(encoding="utf-8"))
    last = items[-1].head
    (tmp_path / "fix.txt").write_text("fix\n")
    git(tmp_path, "add", "fix.txt")
    git(tmp_path, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-m", "fix")
    fix = git(tmp_path, "rev-parse", "--short", "HEAD").strip()
    with ledger.open("a", encoding="utf-8") as stream:
        stream.write(
            f"Independent check: 1 findings at {last}\n"
            f"Independent check: done, fixes {last}..{fix}\n"
        )
    assert parse_ledger(ledger.read_text(encoding="utf-8")) == items
    refs: list[tuple[str, str]] = []
    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=False,
        update_ref=lambda branch, sha: refs.append((branch, sha)),
        push=lambda branch: None,
        gh=_recording_gh([]),
    )
    assert code == 0
    # As sdd-finish tells the human, the fix is in no stacked PR.
    assert refs == [
        (f"sdd-stack/task-{item.number}", git(tmp_path, "rev-parse", item.head).strip())
        for item in items
    ]


def test_parse_pull_request_url() -> None:
    assert parse_pull_request_url("https://github.com/acme/demo/pull/12") == (
        "acme",
        "demo",
        12,
    )
    assert parse_pull_request_url("https://github.com/acme/demo/pull/12/files") == (
        "acme",
        "demo",
        12,
    )
    assert parse_pull_request_url("https://example.test/pr/1") is None


def test_real_mode_creates_github_stack(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    gh_calls: list[list[str]] = []
    payloads: list[str] = []
    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=False,
        update_ref=lambda branch, sha: None,
        push=lambda branch: None,
        gh=_recording_gh(gh_calls, payloads),
    )
    assert code == 0
    api_calls = [c for c in gh_calls if c[:3] == ["api", "--method", "POST"]]
    assert len(api_calls) == 1
    assert api_calls[0][3:7] == [
        "-H",
        "X-GitHub-Api-Version: 2026-03-10",
        "repos/acme/demo/stacks",
        "--input",
    ]
    assert json.loads(payloads[0]) == {"pull_requests": [1, 2]}


def test_single_task_skips_github_stack(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    lines = ledger.read_text(encoding="utf-8").splitlines(keepends=True)
    plan.write_text(
        "# Example Implementation Plan\n\n**Goal:** Build the example.\n\n"
        "## Task 1: First thing\n\nFirst body UNIQUE_TASK_ONE.\n"
    )
    ledger.write_text(lines[0])
    gh_calls: list[list[str]] = []
    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=False,
        update_ref=lambda branch, sha: None,
        push=lambda branch: None,
        gh=_recording_gh(gh_calls),
    )
    assert code == 0
    assert [c[0] for c in gh_calls] == ["pr"]


def test_stack_api_failure_reports_created_urls(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    gh_calls: list[list[str]] = []

    def gh(args: list[str]) -> str:
        gh_calls.append(args)
        if args[:3] == ["api", "--method", "POST"]:
            raise RuntimeError("stacks unavailable")
        creates = [c for c in gh_calls if c and c[0] == "pr"]
        return f"https://github.com/acme/demo/pull/{len(creates)}"

    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=False,
        update_ref=lambda branch, sha: None,
        push=lambda branch: None,
        gh=gh,
    )
    assert code == 1
    err = capsys.readouterr().err
    assert "failed at stack" in err
    assert "https://github.com/acme/demo/pull/1" in err
    assert "https://github.com/acme/demo/pull/2" in err
    assert "remaining: stack" in err


def test_invalid_stack_response_is_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    gh_calls: list[list[str]] = []

    def gh(args: list[str]) -> str:
        gh_calls.append(args)
        if args[:3] == ["api", "--method", "POST"]:
            return "not-json"
        creates = [c for c in gh_calls if c and c[0] == "pr"]
        return f"https://github.com/acme/demo/pull/{len(creates)}"

    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=False,
        update_ref=lambda branch, sha: None,
        push=lambda branch: None,
        gh=gh,
    )
    assert code == 1
    err = capsys.readouterr().err
    assert "failed at stack" in err
    assert "remaining: stack" in err


def _boom(name: str, called: list[str]):
    def _inner(*args, **kwargs):
        called.append(name)
        raise AssertionError(f"{name} called")

    return _inner


def test_missing_plan_task_is_preflight_failure(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    lines = ledger.read_text(encoding="utf-8").splitlines(keepends=True)
    ledger.write_text(lines[0])
    called: list[str] = []
    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=True,
        update_ref=_boom("update_ref", called),
        push=_boom("push", called),
        gh=_boom("gh", called),
    )
    assert code == 1
    assert called == []


def test_duplicate_plan_headings_is_preflight_failure(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    plan.write_text(PLAN + "\n## Task 1: Duplicate heading\n")
    called: list[str] = []
    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=True,
        update_ref=_boom("update_ref", called),
        push=_boom("push", called),
        gh=_boom("gh", called),
    )
    assert code == 1
    assert called == []


def test_empty_range_is_preflight_failure(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    items = parse_ledger(ledger.read_text(encoding="utf-8"))
    ledger.write_text(
        f"Task 1: complete (commits {items[0].head}..{items[0].head}, review clean)\n"
        f"Task 2: complete (commits {items[1].base}..{items[1].head}, review clean)\n"
    )
    called: list[str] = []
    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=True,
        update_ref=_boom("update_ref", called),
        push=_boom("push", called),
        gh=_boom("gh", called),
    )
    assert code == 1
    assert called == []


def test_duplicate_ledger_task_is_preflight_failure(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    first = ledger.read_text(encoding="utf-8").splitlines()[0]
    ledger.write_text(first + "\n" + first + "\n")
    called: list[str] = []
    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=True,
        update_ref=_boom("update_ref", called),
        push=_boom("push", called),
        gh=_boom("gh", called),
    )
    assert code == 1
    assert called == []


def test_bad_sha_is_preflight_failure_even_on_dry_run(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    items = parse_ledger(ledger.read_text(encoding="utf-8"))
    ledger.write_text(
        f"Task 1: complete (commits {items[0].base}..deadbee, review clean)\n"
        f"Task 2: complete (commits {items[1].base}..{items[1].head}, review clean)\n"
    )
    called: list[str] = []
    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=True,
        update_ref=_boom("update_ref", called),
        push=_boom("push", called),
        gh=_boom("gh", called),
    )
    assert code == 1
    assert called == []


def test_reversed_task_range_is_preflight_failure(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    items = parse_ledger(ledger.read_text(encoding="utf-8"))
    ledger.write_text(
        f"Task 1: complete (commits {items[0].head}..{items[0].base}, review clean)\n"
        f"Task 2: complete (commits {items[1].base}..{items[1].head}, review clean)\n"
    )
    called: list[str] = []
    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=True,
        update_ref=_boom("update_ref", called),
        push=_boom("push", called),
        gh=_boom("gh", called),
    )
    assert code == 1
    assert called == []


def test_discontinuous_range_is_preflight_failure(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    items = parse_ledger(ledger.read_text(encoding="utf-8"))
    ledger.write_text(
        f"Task 1: complete (commits {items[0].base}..{items[0].head}, review clean)\n"
        f"Task 2: complete (commits {items[0].base}..{items[1].head}, review clean)\n"
    )
    called: list[str] = []
    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=True,
        update_ref=_boom("update_ref", called),
        push=_boom("push", called),
        gh=_boom("gh", called),
    )
    assert code == 1
    assert called == []


def test_existing_branch_wrong_sha_is_preflight_failure(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    git(tmp_path, "branch", "sdd-stack/task-1", "sdd-base")
    called: list[str] = []
    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=False,
        update_ref=_boom("update_ref", called),
        push=_boom("push", called),
        gh=_boom("gh", called),
    )
    assert code == 1
    assert called == []
    assert git(tmp_path, "rev-parse", "--abbrev-ref", "sdd-stack/task-1").strip() == "sdd-stack/task-1"


def test_checked_out_wrong_sha_is_preflight_failure(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    ledger, plan = _two_task_repo(repo)
    git(repo, "branch", "sdd-stack/task-1", "sdd-base")
    git(repo, "worktree", "add", str(tmp_path / "linked"), "sdd-stack/task-1")
    called: list[str] = []
    code = run_stack(
        cwd=repo,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=True,
        update_ref=_boom("update_ref", called),
        push=_boom("push", called),
        gh=_boom("gh", called),
    )
    assert code == 1
    assert called == []
    assert "checked out" in capsys.readouterr().err


def test_update_ref_create_only_does_not_move_unexpected_tip(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    items = parse_ledger(ledger.read_text(encoding="utf-8"))
    head1 = git(tmp_path, "rev-parse", "--verify", items[0].head).strip()
    git(tmp_path, "branch", "sdd-stack/task-1", "sdd-base")
    before = git(tmp_path, "rev-parse", "refs/heads/sdd-stack/task-1").strip()
    update = _default_update_ref(tmp_path, {"sdd-stack/task-1": _zero_oid(tmp_path)})
    with pytest.raises(subprocess.CalledProcessError):
        update("sdd-stack/task-1", head1)
    assert git(tmp_path, "rev-parse", "refs/heads/sdd-stack/task-1").strip() == before
    assert before != head1


def test_idempotent_when_refs_already_at_heads(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    items = parse_ledger(ledger.read_text(encoding="utf-8"))
    head1 = git(tmp_path, "rev-parse", "--verify", items[0].head).strip()
    head2 = git(tmp_path, "rev-parse", "--verify", items[1].head).strip()
    git(tmp_path, "update-ref", "refs/heads/sdd-stack/task-1", head1)
    git(tmp_path, "update-ref", "refs/heads/sdd-stack/task-2", head2)
    pushes: list[str] = []
    gh_calls: list[list[str]] = []

    def push(branch: str) -> None:
        pushes.append(branch)

    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=False,
        push=push,
        gh=_recording_gh(gh_calls),
    )
    assert code == 0
    assert git(tmp_path, "rev-parse", "refs/heads/sdd-stack/task-1").strip() == head1
    assert git(tmp_path, "rev-parse", "refs/heads/sdd-stack/task-2").strip() == head2
    assert len([c for c in gh_calls if c and c[0] == "pr"]) == 2


def test_real_mode_writes_refs_at_full_sha(tmp_path: Path) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    items = parse_ledger(ledger.read_text(encoding="utf-8"))
    head1 = git(tmp_path, "rev-parse", "--verify", items[0].head).strip()
    head2 = git(tmp_path, "rev-parse", "--verify", items[1].head).strip()
    pushes: list[str] = []
    gh_calls: list[list[str]] = []

    def push(branch: str) -> None:
        pushes.append(branch)

    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=False,
        push=push,
        gh=_recording_gh(gh_calls),
    )
    assert code == 0
    assert git(tmp_path, "rev-parse", "refs/heads/sdd-stack/task-1").strip() == head1
    assert git(tmp_path, "rev-parse", "refs/heads/sdd-stack/task-2").strip() == head2
    assert pushes == ["sdd-stack/task-1", "sdd-stack/task-2"]
    assert len([c for c in gh_calls if c and c[0] == "pr"]) == 2


def test_help_exits_zero() -> None:
    result = subprocess.run(
        [sys.executable, str(STACK), "--help"],
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0
    assert "--dry-run" in result.stdout
    assert stack_main(["--help"]) == 0


def test_ledger_of_another_plan_is_refused_before_side_effects(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    ledger.write_text("Plan: other-plan.md\n" + ledger.read_text())
    before_refs = git(tmp_path, "show-ref")

    def boom(*args: object) -> str:
        raise AssertionError(f"side effect: {args}")

    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=False,
        update_ref=boom,
        push=boom,
        gh=boom,
    )
    assert code == 1
    assert "other-plan.md" in capsys.readouterr().err
    assert git(tmp_path, "show-ref") == before_refs


@pytest.mark.parametrize("written", ["plan.md", "./plan.md", "{root}/plan.md"])
def test_ledger_naming_the_same_plan_is_accepted(tmp_path: Path, written: str) -> None:
    ledger, plan = _two_task_repo(tmp_path)
    line = "Plan: " + written.format(root=tmp_path) + "\n"
    ledger.write_text(line + ledger.read_text())
    code = run_stack(
        cwd=tmp_path,
        base_branch="main",
        ledger_path=ledger,
        plan_path=plan,
        dry_run=True,
    )
    assert code == 0
