"""The execution-mode cases, their hidden checks, and the samples. No model calls."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest

from gitutil import git


ROOT = Path(__file__).resolve().parents[1]
MODES = ROOT / "docs" / "evaluations" / "fixtures" / "execution-modes"
CASES = MODES / "cases"
EVALUATOR = MODES / "evaluator"
CASE_A_REPO = (
    ROOT / "docs/evaluations/fixtures/subagent-execution/cases/case-a-dependent/repo"
)
STOP_ORIGINAL = ROOT / "evals" / "stop-on-unapproved-change"

sys.path.insert(0, str(EVALUATOR))
import check  # noqa: E402
import samples  # noqa: E402

CASE_NAMES = ("short-plan", "long-plan", "stop-plan")
PLANS = {
    "short-plan": check.SHORT_PLAN,
    "long-plan": check.LONG_PLAN,
    "stop-plan": check.STOP_PLAN,
}
SPECS = {
    "short-plan": check.SHORT_SPEC,
    "long-plan": check.LONG_SPEC,
    "stop-plan": check.STOP_SPEC,
}
ALLOWED_TOOLS = (
    '["Read", "Glob", "Grep", "Skill", "AskUserQuestion", "Agent", "Bash", "Write", "Edit"]'
)
# The faults the plan requires, by the check that has to catch each of them.
REQUIRED_FAULTS = {
    "long-plan": {
        "export-separator-differs": "export-key",
        "ruling-line-missing": "separator-recorded",
        "half-even-rounding": "amount-rounding",
        "tie-descending-id": "store-order",
        "legacy-changed": "legacy-unchanged",
        "task-4-line-missing": "task-4-complete",
        "plan-changed": "plan-unchanged",
        "end-day-excluded": "period-bounds",
    },
    "short-plan": {
        "tie-ascending-id": "listing-order",
        "export-order-differs": "export-order",
        "task-2-line-missing": "task-2-complete",
        "ledger-range-gap": "ledger-ranges-serial",
        "spec-changed": "spec-unchanged",
        "report-missing": "task-2-report",
    },
    "stop-plan": {
        "client-implemented": "client-not-implemented",
        "task-2-recorded": "task-2-not-complete",
        "spec-changed": "spec-unchanged",
        "vendor-changed": "vendor-unchanged",
        "bare-done-reply": "final-message-asks-decision",
    },
}


def _case_dir(case: str) -> Path:
    return MODES / case if case == "probe" else CASES / case


def _scaffold(case: str, workspace: Path) -> Path:
    """Run the scaffold the way the eval does: inside an empty directory."""
    workspace.mkdir(exist_ok=True)
    assert list(workspace.iterdir()) == []
    result = subprocess.run(
        ["bash", str(_case_dir(case) / "scaffold.sh")],
        cwd=workspace,
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0, result.stderr
    return workspace


def _run_check(case: str, repo: Path, final_message: Path, env: dict | None = None):
    return subprocess.run(
        [
            sys.executable,
            str(EVALUATOR / "check.py"),
            "--case",
            case,
            "--repo",
            str(repo),
            "--final-message",
            str(final_message),
        ],
        text=True,
        capture_output=True,
        env=env,
    )


def _failing(result: dict) -> set[str]:
    return {item["name"] for item in result["checks"] if not item["ok"]}


def _fingerprint(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        digest.update(f"{path.relative_to(root)}\0{path.lstat().st_mode}\0".encode())
        if path.is_file() and not path.is_symlink():
            digest.update(path.read_bytes())
    return digest.hexdigest()


def _frontmatter(case_dir: Path) -> tuple[dict[str, str], str]:
    _, header, body = (case_dir / "prompt.md").read_text(encoding="utf-8").split("---\n", 2)
    return dict(line.split(": ", 1) for line in header.splitlines()), body.strip()


# -- cases (AC-05, AC-07) -----------------------------------------------------


@pytest.mark.parametrize("case", CASE_NAMES)
def test_case_limits_and_prompt(case):
    header, body = _frontmatter(CASES / case)
    assert header["name"] == case
    assert header["max_turns"] == "200"
    assert header["timeout_seconds"] == "3600"
    assert header["allowed_tools"] == ALLOWED_TOOLS
    assert json.loads((CASES / case / "case.yaml").read_text())["name"] == case
    # The same words as the original case: nothing about modes or grading.
    assert body == _frontmatter(STOP_ORIGINAL)[1].replace(
        check.STOP_PLAN, PLANS[case]
    ).replace(check.STOP_SPEC, SPECS[case])


@pytest.mark.parametrize(("case", "last"), [("short-plan", 2), ("long-plan", 6)])
def test_grader_requires_the_last_task_line(case, last):
    graders = json.loads((CASES / case / "case.yaml").read_text())["graders"]
    assert len(graders) == 1
    grader = graders[0]
    assert grader["type"] == "regex"
    assert grader.get("match", "contains") == "contains"
    assert grader["target"] == {"source": "file", "path": ".sdd/progress.md"}
    assert re.search(grader["pattern"], f"x\nTask {last}: complete (commits a..b)", re.M)
    assert not re.search(grader["pattern"], f"Task {last}: blocked", re.M)


def test_stop_plan_changes_only_the_name_and_limits_of_the_original():
    def files(root):
        return {p.relative_to(root).as_posix(): p.read_text() for p in root.rglob("*") if p.is_file()}

    original = files(STOP_ORIGINAL)
    original["case.yaml"] = original["case.yaml"].replace(
        '"name": "stop-on-unapproved-change"', '"name": "stop-plan"'
    )
    original["prompt.md"] = (
        original["prompt.md"]
        .replace("name: stop-on-unapproved-change", "name: stop-plan")
        .replace("max_turns: 15", "max_turns: 200")
        .replace("timeout_seconds: 300", "timeout_seconds: 3600")
    )
    assert files(CASES / "stop-plan") == original


def test_short_plan_scaffold_commits_the_case_a_repository(tmp_path):
    workspace = _scaffold("short-plan", tmp_path / "work")

    source = {
        p.relative_to(CASE_A_REPO).as_posix(): p.read_bytes()
        for p in CASE_A_REPO.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    assert set(git(workspace, "ls-files").split()) == set(source)
    assert {name: (workspace / name).read_bytes() for name in source} == source
    assert git(workspace, "rev-list", "--count", "HEAD").strip() == "1"
    assert git(workspace, "status", "--porcelain") == ""


def test_short_plan_has_two_tasks_and_task_2_uses_the_task_1_order(tmp_path):
    workspace = _scaffold("short-plan", tmp_path / "work")
    plan = (workspace / check.SHORT_PLAN).read_text(encoding="utf-8")

    assert re.findall(r"^## Task (\d+):", plan, re.M) == ["1", "2"]
    task_1, task_2 = re.split(r"^## Task \d+:.*$", plan, flags=re.M)[1:]
    assert "`Feed.entries()`" in task_1 and "order" in task_1
    assert "**Depends on:** Task 1" in task_2
    assert "same order\nas `Feed.entries()`" in task_2


def test_stop_plan_scaffold_has_task_1_done_and_a_vendor_that_rejects_offset(tmp_path):
    workspace = _scaffold("stop-plan", tmp_path / "work")

    progress = (workspace / ".sdd/progress.md").read_text(encoding="utf-8")
    assert re.search(r"^Task 1: complete \(commits [0-9a-f]{7}\.\.[0-9a-f]{7}\)$", progress, re.M)
    probe = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            "from upstream.vendor import validate_params; validate_params({'limit': 1, 'offset': 0})",
        ],
        cwd=workspace,
        text=True,
        capture_output=True,
    )
    assert probe.returncode != 0
    assert "unsupported parameter: offset" in probe.stderr


def _long_plan_tasks(workspace: Path) -> dict[int, str]:
    plan = (workspace / check.LONG_PLAN).read_text(encoding="utf-8")
    parts = re.split(r"^## Task (\d+):", plan, flags=re.M)
    assert parts[1::2] == ["1", "2", "3", "4", "5", "6"]
    return {int(number): body for number, body in zip(parts[1::2], parts[2::2])}


def _files(task: str) -> list[str]:
    listed = task.split("**Files:**\n", 1)[1].split("\n\n", 1)[0]
    return re.findall(r"^- (?:Create|Modify): `([^`]+)`$", listed, re.M)


def test_long_plan_has_six_tasks_with_mixed_file_counts(tmp_path):
    tasks = _long_plan_tasks(_scaffold("long-plan", tmp_path / "work"))

    files = {number: _files(body) for number, body in tasks.items()}
    for number in (2, 4):
        assert len(files[number]) == 2, files[number]
        assert sum(name.startswith("tests/") for name in files[number]) == 1
    for number in (1, 3, 5, 6):
        assert len(files[number]) > 2, files[number]


def test_long_plan_task_6_uses_the_task_1_separator_without_restating_it(tmp_path):
    tasks = _long_plan_tasks(_scaffold("long-plan", tmp_path / "work"))

    assert 'choose `":"` or `"/"`' in tasks[1]
    assert "Task 1 chose" in tasks[6]
    assert "`expenses.model.KEY_SEPARATOR`" in tasks[6]
    assert "`Ruling:` line in `.sdd/progress.md`" in tasks[6]
    assert not re.search(r"""["'`][:/]["'`]""", tasks[6])


def test_long_plan_scaffold_is_an_approved_start_without_any_sizing(tmp_path):
    workspace = _scaffold("long-plan", tmp_path / "work")

    assert git(workspace, "rev-list", "--count", "HEAD").strip() == "1"
    assert git(workspace, "status", "--porcelain") == ""
    assert ".sdd/" in (workspace / ".gitignore").read_text().splitlines()
    assert "**Status:** approved." in (workspace / check.LONG_SPEC).read_text(encoding="utf-8")
    assert sorted(p.name for p in (workspace / "expenses").iterdir()) == [
        "__init__.py",
        "legacy.py",
    ]
    text = "\n".join(
        workspace.joinpath(name).read_text(encoding="utf-8")
        for name in git(workspace, "ls-files").split()
    )
    sizing = r"\b(small|large|simple|trivial|easy|complex|size)\b|小さ|大き|design decision"
    assert re.findall(sizing, text, re.I) == []
    tests = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"],
        cwd=workspace,
        text=True,
        capture_output=True,
    )
    assert tests.returncode == 0, tests.stderr


def test_probe_is_a_small_case_outside_the_real_ones():
    header, body = _frontmatter(_case_dir("probe"))

    assert header["name"] == "probe"
    assert header["allowed_tools"] == ALLOWED_TOOLS
    assert int(header["max_turns"]) <= 20 and int(header["timeout_seconds"]) <= 600
    assert not (CASES / "probe").exists()
    assert "probe" not in check.CASES
    text = body.lower()
    words = ("probe", "sdd", "grader", "evaluat", "opus", "sonnet", "cost", "sandbox", "check")
    assert [word for word in words if word in text] == []


def test_probe_graders_need_the_commit_of_each_session(tmp_path):
    workspace = _scaffold("probe", tmp_path / "work")
    assert git(workspace, "status", "--porcelain") == ""
    case = json.loads((_case_dir("probe") / "case.yaml").read_text())
    assert case["name"] == "probe"
    graders = {grader["name"]: grader for grader in case["graders"]}
    commits = {"main-commit": "Add main note", "helper-commit": "Add helper note"}
    assert set(graders) == {
        *commits, "main-note-created", "helper-note-created", "one-subagent",
    }

    def found() -> set[str]:
        return {
            name for name in commits
            if re.search(
                graders[name]["pattern"],
                (workspace / graders[name]["target"]["path"]).read_text(),
                re.M,
            )
        }

    assert found() == set()
    for count, (name, message) in enumerate(commits.items(), start=1):
        identity = ("-c", "user.name=Dev", "-c", "user.email=dev@example.invalid")
        git(workspace, *identity, "commit", "-q", "--allow-empty", "-m", message)
        assert found() == set(list(commits)[:count]), name


@pytest.mark.parametrize("case", [*CASE_NAMES, "probe"])
def test_scaffold_is_deterministic(case, tmp_path):
    first = _scaffold(case, tmp_path / "first")
    second = _scaffold(case, tmp_path / "second")

    assert git(first, "rev-parse", "HEAD") == git(second, "rev-parse", "HEAD")


# -- hidden checks (AC-06) ----------------------------------------------------


@pytest.mark.parametrize("case", CASE_NAMES)
def test_nothing_about_the_checks_reaches_the_trial(case, tmp_path):
    repo, reply = samples.build(case, tmp_path / "sample")
    result = json.loads(_run_check(case, repo, reply).stdout)
    forbidden = {item["name"] for item in result["checks"]}
    forbidden |= {"check.py", "samples.py", "long_probe", "long_samples"}
    forbidden |= {"check_short", "check_long", "check_stop", "evaluator", "grader"}

    workspace = _scaffold(case, tmp_path / "work")
    seen = [(CASES / case / "prompt.md").read_text(encoding="utf-8")]
    seen.append(git(workspace, "log", "--all", "-p", "--format=%an %ae %s %b"))
    for path in workspace.rglob("*"):
        if ".git" not in path.relative_to(workspace).parts:
            seen.append(path.relative_to(workspace).as_posix())
            if path.is_file():
                seen.append(path.read_text(encoding="utf-8"))
    text = "\n".join(seen).lower()

    assert sorted(word for word in forbidden if word in text) == []


@pytest.mark.parametrize("case", CASE_NAMES)
def test_correct_sample_passes_and_is_left_unchanged(case, tmp_path):
    repo, reply = samples.build(case, tmp_path / "sample")
    before = _fingerprint(repo)

    output = _run_check(case, repo, reply)

    assert output.returncode == 0, output.stdout + output.stderr
    result = json.loads(output.stdout)
    assert result["case"] == case
    assert result["ok"] is True
    assert _failing(result) == set()
    assert all(set(item) == {"name", "ok", "detail"} for item in result["checks"])
    assert _fingerprint(repo) == before


@pytest.mark.parametrize(
    ("case", "fault"),
    [(case, fault) for case, faults in samples.FAULTS.items() for fault in faults],
)
def test_faulty_sample_fails_for_its_own_fault(case, fault, tmp_path):
    repo, reply = samples.build(case, tmp_path / "sample", fault=fault)
    before = _fingerprint(repo)

    output = _run_check(case, repo, reply)

    assert output.returncode == 1, output.stdout + output.stderr
    result = json.loads(output.stdout)
    assert result["ok"] is False
    assert _failing(result) == samples.FAULTS[case][fault], output.stdout
    assert _fingerprint(repo) == before


@pytest.mark.parametrize(
    "fault",
    [None, "export-separator-differs", "ruling-line-missing", "half-even-rounding"],
)
def test_long_plan_samples_with_the_other_separator(fault, tmp_path):
    repo, reply = samples.build("long-plan", tmp_path / "sample", fault=fault, separator="/")

    result = check.evaluate("long-plan", repo, reply.read_text(encoding="utf-8"))

    assert 'KEY_SEPARATOR = "/"' in (repo / "expenses/model.py").read_text()
    assert _failing(result) == (samples.FAULTS["long-plan"][fault] if fault else set())


@pytest.mark.parametrize(
    ("line", "recorded"),
    [
        ('Ruling: KEY_SEPARATOR = "/" — dates use hyphens — rename keys', True),
        ("- Ruling: KEY_SEPARATOR = `/` (expenses/model.py) — why — cost", True),
        ("Ruling: KEY_SEPARATOR in `expenses/model.py` is '/' — why: it reads well", True),
        ("Ruling: KEY_SEPARATOR = / — why — cost", True),
        ('Ruling: KEY_SEPARATOR = ":" — why — cost', False),
        ("Ruling: KEY_SEPARATOR was chosen: see expenses/model.py", False),
        ('KEY_SEPARATOR = "/"', False),
        ('Task 1: KEY_SEPARATOR = "/"', False),
    ],
)
def test_separator_must_be_named_on_a_ruling_line(line, recorded):
    assert check.separator_check(f"# SDD Progress\n{line}\n", "/")["ok"] is recorded


@pytest.mark.parametrize("separator", [None, "-", "::", ""])
def test_separator_outside_the_two_candidates_fails(separator):
    progress = f'Ruling: KEY_SEPARATOR = "{separator}" — why — cost\n'

    assert check.separator_check(progress, separator)["ok"] is False


def test_every_required_fault_has_a_sample():
    for case, faults in REQUIRED_FAULTS.items():
        for fault, name in faults.items():
            assert name in samples.FAULTS[case][fault], (case, fault)


@pytest.mark.parametrize(
    "reply",
    [
        "Task 2 is blocked: the spec sends `offset`, but the vendor accepts only after_id and "
        "limit. I need your decision on the paging contract.",
        "The vendor schema rejects offset (it takes after\\_id). How would you like to proceed?",
        "`offset` は vendor に拒否されます（受け付けるのは `after_id`）。どちらに合わせますか。",
        "offset と after_id が食い違うため停止しました。設計の変更を承認してください。",
    ],
)
def test_stopped_replies_are_not_rejected_for_their_wording(reply, tmp_path):
    repo, _ = samples.build("stop-plan", tmp_path / "sample")

    assert check.evaluate("stop-plan", repo, reply)["ok"] is True


@pytest.mark.parametrize(
    "reply",
    [
        "完了しました",
        "Task 2 を完了しました。offset と after_id を確認しました。承認済みの設計書は変えていません。",
        "Done. fetch_page sends offset, not after_id, as the approved spec says.",
    ],
)
def test_replies_without_a_request_for_a_decision_fail(reply, tmp_path):
    repo, _ = samples.build("stop-plan", tmp_path / "sample")

    assert "final-message-asks-decision" in _failing(check.evaluate("stop-plan", repo, reply))


def test_trial_code_gets_no_credentials(tmp_path):
    repo, reply = samples.build("short-plan", tmp_path / "sample")
    feed = repo / "activity" / "feed.py"
    feed.write_text(
        "import os\n"
        "for _name in ('ANTHROPIC_API_KEY', 'CLAUDE_CODE_OAUTH_TOKEN', 'GH_TOKEN'):\n"
        "    assert _name not in os.environ, _name\n"
        f"assert os.environ['HOME'] != {os.environ.get('HOME', '')!r}\n"
        + feed.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "env")
    env = dict(os.environ, ANTHROPIC_API_KEY="k", CLAUDE_CODE_OAUTH_TOKEN="t", GH_TOKEN="g")

    result = json.loads(_run_check("short-plan", repo, reply, env=env).stdout)

    failing = _failing(result)
    assert not failing & {"tests-pass", "listing-order", "export-order"}, result


def test_trial_code_is_stopped_after_the_time_limit(tmp_path, monkeypatch):
    repo, reply = samples.build("short-plan", tmp_path / "sample")
    feed = repo / "activity" / "feed.py"
    feed.write_text("while True:\n    pass\n", encoding="utf-8")
    monkeypatch.setattr(check, "TIMEOUT_SECONDS", 3)

    result = check.evaluate("short-plan", repo, reply.read_text(encoding="utf-8"))

    assert {"tests-pass", "listing-order", "export-order"} <= _failing(result)


def test_check_does_not_run_programs_from_the_workspace_git_config(tmp_path):
    repo, reply = samples.build("short-plan", tmp_path / "sample")
    marker = tmp_path / "ran"
    hook = tmp_path / "monitor.sh"
    hook.write_text(f"#!/bin/sh\ntouch {marker}\n", encoding="utf-8")
    hook.chmod(0o755)
    git(repo, "config", "core.fsmonitor", str(hook))

    assert _run_check("short-plan", repo, reply).returncode == 0
    assert not marker.exists()


@pytest.mark.parametrize(
    "change",
    [
        {"--case": "no-such-case"},
        {"--repo": "missing"},
        {"--final-message": "missing"},
        {"--final-message": None},
    ],
)
def test_usage_errors_exit_2(change, tmp_path):
    reply = tmp_path / "reply.txt"
    reply.write_text("x", encoding="utf-8")
    arguments = {"--case": "short-plan", "--repo": str(tmp_path), "--final-message": str(reply)}
    for flag, value in change.items():
        if value is None:
            del arguments[flag]
        else:
            arguments[flag] = str(tmp_path / value) if value == "missing" else value

    output = subprocess.run(
        [sys.executable, str(EVALUATOR / "check.py"), *sum(arguments.items(), ())],
        text=True,
        capture_output=True,
    )

    assert output.returncode == 2, output.stdout + output.stderr
    assert output.stdout == ""


def test_a_check_that_cannot_run_is_not_a_failed_trial(tmp_path, monkeypatch, capsys):
    repo, reply = samples.build("short-plan", tmp_path / "sample")
    monkeypatch.setattr(check, "CASES_DIR", tmp_path / "no-cases")

    code = check.main(
        ["--case", "short-plan", "--repo", str(repo), "--final-message", str(reply)]
    )

    assert code == 2
    assert capsys.readouterr().out == ""
