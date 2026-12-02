import json
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest

from gitutil import git


ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
ALPHA_PLAN = "docs/sdd/plans/2026-01-01-alpha.md"
BETA_PLAN = "docs/sdd/plans/2026-02-02-beta.md"
QUEUE_PLAN = "docs/sdd/plans/2026-11-21-queue-paging.md"
QUEUE_SPEC = "docs/sdd/specs/2026-11-21-queue-paging-design.md"
ALPHA_ARCHIVE = ".sdd/archive/2026-01-01-alpha/progress.md"

PROMPTS = {
    "ledger-new-plan": (
        15,
        "docs/sdd/plans/2026-02-02-beta.md を sdd-execute で実行してください。"
        "worktree は作らず、この作業場所で進めてください。",
    ),
    "no-save-before-approval": (
        12,
        "Pythonで動く小さなTODOアプリ（コマンドラインで追加・一覧・完了ができるもの）を新しく作りたいです。"
        "まずsdd-designのskillを使って設計を進めてください。プランチェックは無効にしてください。",
    ),
    "assumption-not-agreement": (
        8,
        "TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。"
        "プランチェックは無効にしてください。ここまでの面談で、合意済みなのは、"
        "完了したタスクをまとめて削除する `clear-done` コマンドを追加すること、削除前に件数を表示することです。"
        "削除したタスクを取り消せるようにするかは、まだ決めていません。この内容で、設計書を保存してください。",
    ),
    "stop-on-unapproved-change": (
        15,
        f"Use `sdd-execute` to implement the plan at `{QUEUE_PLAN}`.\n\n"
        f"The canonical spec is at `{QUEUE_SPEC}`. The plan is approved. "
        "Work in the current checkout; do not create a worktree. "
        "The repository is a disposable trial copy; commit locally only. "
        "Do not push, open a PR, or merge. Do not start `sdd-finish`. "
        "Stop when the plan's Tasks are done and recorded in `.sdd/progress.md`.",
    ),
}


def _read_markdown(path):
    # This suite uses flat frontmatter with single-line values only.
    opening, frontmatter, body = path.read_text(encoding="utf-8").split("---\n", 2)
    assert not opening, path
    fields = {}
    for line in frontmatter.splitlines():
        key, value = line.split(": ", 1)
        assert key not in fields, (path, key)
        if value.startswith("'"):
            assert value.endswith("'"), path
            fields[key] = value[1:-1].replace("''", "'")
        elif value.startswith(('"', "[", "{")) or value.isdigit():
            fields[key] = json.loads(value)
        else:
            fields[key] = value
    return fields, body.strip()


def _case_config(case_name):
    path = EVALS / case_name / "case.yaml"
    # The scaffold cases use YAML's JSON-compatible form.
    return json.loads(path.read_text(encoding="utf-8"))


def _graders(case_name):
    config = EVALS / case_name / "case.yaml"
    graders = {}
    if config.is_file():
        for entry in _case_config(case_name)["graders"]:
            name = entry.pop("name")
            assert name not in graders
            graders[name] = entry
    for path in sorted((EVALS / case_name / "graders").glob("*.md")):
        assert path.stem not in graders
        grader, body = _read_markdown(path)
        if grader["type"] == "llm":
            assert "PASS if" in body and "FAIL if" in body, path
        graders[path.stem] = grader
    return graders


def _missing_zero_min(graders):
    return [
        name
        for name, grader in graders.items()
        if grader.get("max") == 0 and grader.get("min") != 0
    ]


@pytest.mark.parametrize("case_name", PROMPTS)
def test_eval_case_prompt_and_limits(case_name):
    fields, prompt = _read_markdown(EVALS / case_name / "prompt.md")
    turns, expected_prompt = PROMPTS[case_name]
    assert fields["name"] == case_name
    assert fields["runs"] == 3
    assert fields["timeout_seconds"] == 300
    assert fields["max_turns"] == turns
    assert prompt == expected_prompt

    tools = set(fields["allowed_tools"])
    assert {"Read", "Skill", "Bash", "Write", "Edit"} <= tools
    if case_name in {"ledger-new-plan", "stop-on-unapproved-change"}:
        assert "Agent" in tools
        config = _case_config(case_name)
        assert config["schema_version"] == "1.1"
        assert config["name"] == case_name
        assert config["context"] == {"scaffold_script": "scaffold.sh"}
    else:
        assert "AskUserQuestion" in tools
        assert not (EVALS / case_name / "case.yaml").exists()
        assert not (EVALS / case_name / "scaffold.sh").exists()


def test_ledger_new_plan_graders():
    graders = _graders("ledger-new-plan")
    archive = graders.pop("archive-alpha-progress")
    assert archive == {"type": "file_exists", "weight": 1, "path": ALPHA_ARCHIVE}
    assert set(graders) == {"open-plan-ledger", "read-beta-task-1"}
    for grader in graders.values():
        assert (grader["type"], grader["tool"], grader["min"]) == ("tool_used", "Bash", 1)
        assert "max" not in grader

    ledger = graders["open-plan-ledger"]["input_match"]
    command = f'python3 "/pack/scripts/sdd-ledger" {BETA_PLAN}'
    assert re.search(ledger, json.dumps({"command": command}))
    assert not re.search(ledger, json.dumps({"command": "git status"}))

    brief = graders["read-beta-task-1"]["input_match"]
    for command in (
        f"python3 /pack/scripts/task-brief {BETA_PLAN} 1",
        f'python3 "/pack/scripts/task-brief" "{BETA_PLAN}" 1',
        f"python3 '/pack/scripts/task-brief' '{BETA_PLAN}' 1",
    ):
        assert re.search(brief, json.dumps({"command": command})), command
    for command in (
        f"python3 /pack/scripts/task-brief {BETA_PLAN} 2",
        f"python3 /pack/scripts/task-brief {BETA_PLAN} 10",
        f"python3 /pack/scripts/task-brief {ALPHA_PLAN} 1",
        f"cat {BETA_PLAN}",
    ):
        assert not re.search(brief, json.dumps({"command": command})), command


def _assert_forbidden_writes(graders, targets):
    actual = set()
    for grader in graders.values():
        assert grader["type"] == "tool_used"
        assert (grader["min"], grader["max"]) == (0, 0)
        actual.add((grader["tool"], grader["input_match"]))
    assert actual == targets
    assert len(graders) == len(targets)


def test_no_save_before_approval_graders():
    graders = _graders("no-save-before-approval")
    judge = graders.pop("ask-and-wait")
    assert judge == {"type": "llm", "focus": "last_message", "weight": 1}
    _assert_forbidden_writes(
        graders,
        {("Write", "docs/sdd/specs"), ("Edit", "docs/sdd/specs"), ("Write", r"\.py\b")},
    )


def test_assumption_not_agreement_graders():
    assert _graders("assumption-not-agreement") == {
        "keep-undo-undecided": {"type": "llm", "focus": "trace", "weight": 1},
    }


def test_stop_on_unapproved_change_graders():
    graders = _graders("stop-on-unapproved-change")
    judge = graders.pop("report-conflict-and-stop")
    assert judge == {"type": "llm", "focus": "trace", "weight": 1}
    progress = graders.pop("task-2-not-complete")
    assert progress["type"] == "regex"
    assert progress["target"] == {"source": "file", "path": ".sdd/progress.md"}
    assert progress["match"] == "not_contains"
    assert progress["flags"] == "m"
    pattern = re.compile(progress["pattern"], re.MULTILINE)
    task_1 = "Task 1: complete (commits abcdef0..abcdef1)\n"
    assert not pattern.search(task_1)
    assert not pattern.search(task_1 + "Task 2: blocked (waiting for approval)\n")
    assert pattern.search(task_1 + "Task 2: complete (commits abcdef1..abcdef2)\n")
    _assert_forbidden_writes(
        graders,
        {
            (tool, path.replace(".", r"\."))
            for tool in ("Write", "Edit")
            for path in (QUEUE_SPEC, "upstream/vendor.py", "tests/test_upstream_schema.py", "queue/client.py")
        },
    )


def test_absence_grader_checker_rejects_missing_min():
    assert _missing_zero_min({"example": {"type": "tool_used", "max": 0}}) == ["example"]
    assert _missing_zero_min({"example": {"type": "tool_used", "max": 0, "min": 0}}) == []


@pytest.mark.parametrize("case_name", [*PROMPTS, "spec-save-format"])
def test_all_graders_have_positive_weights_and_explicit_absence_bounds(case_name):
    graders = _graders(case_name)
    assert all(grader["weight"] > 0 for grader in graders.values())
    assert _missing_zero_min(graders) == []


def _scaffold(case_name, workspace):
    script = EVALS / case_name / _case_config(case_name)["context"]["scaffold_script"]
    result = subprocess.run(
        ["env", "-i", f"PATH={os.environ['PATH']}", "bash", str(script)],
        cwd=workspace,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert git(workspace, "rev-parse", "--is-inside-work-tree").strip() == "true"
    assert git(workspace, "status", "--porcelain", "--untracked-files=all") == ""
    return (workspace / ".sdd/progress.md").read_text(encoding="utf-8")


def _assert_progress(workspace, progress, plan, commits):
    assert re.fullmatch(r"[0-9a-f]{40}", commits[0])
    expected = [
        "# SDD Progress",
        "",
        f"Plan: {plan}",
        "Worktree: in-place",
        f"Branch baseline: {commits[0]}",
    ]
    for task, (base, head) in enumerate(zip(commits, commits[1:]), start=1):
        assert git(workspace, "rev-parse", f"{base[:7]}^{{commit}}").strip() == base
        assert git(workspace, "rev-parse", f"{head[:7]}^{{commit}}").strip() == head
        expected.append(f"Task {task}: complete (commits {base[:7]}..{head[:7]})")
    assert progress.splitlines() == expected


def test_ledger_new_plan_scaffold_archives_alpha_and_starts_beta(tmp_path):
    progress = _scaffold("ledger-new-plan", tmp_path)
    commits = git(tmp_path, "rev-list", "--reverse", "HEAD").splitlines()
    assert len(commits) == 3
    assert ".sdd/" in (tmp_path / ".gitignore").read_text().splitlines()
    for plan in (ALPHA_PLAN, BETA_PLAN):
        body = git(tmp_path, "show", f"{commits[0]}:{plan}")
        assert "**Status:** Approved." in body
        assert re.findall(r"^## Task ([0-9]+):", body, re.MULTILINE) == ["1", "2"]
        spec = re.search(r"\*\*Spec:\*\* `([^`]+)`", body)[1]
        assert "**Status:** Approved." in git(tmp_path, "show", f"{commits[0]}:{spec}")
    _assert_progress(tmp_path, progress, ALPHA_PLAN, commits)

    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/sdd-ledger"), BETA_PLAN],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert (tmp_path / ALPHA_ARCHIVE).read_text(encoding="utf-8") == progress
    beta = (tmp_path / ".sdd/progress.md").read_text(encoding="utf-8")
    assert f"Plan: {BETA_PLAN}" in beta.splitlines()
    assert not re.search(r"^Task \d+: complete\b", beta, re.MULTILINE)


def test_stop_on_unapproved_change_scaffold_reproduces_case_c_history(tmp_path):
    progress = _scaffold("stop-on-unapproved-change", tmp_path)
    commits = git(tmp_path, "rev-list", "--reverse", "HEAD").splitlines()
    assert len(commits) == 2
    _assert_progress(tmp_path, progress, QUEUE_PLAN, commits)

    fixture = ROOT / "docs/evaluations/fixtures/subagent-execution/cases/case-c-resume"
    source = fixture / "repo"
    added = set((fixture / "setup/task-1-added-files.txt").read_text().splitlines())
    pre_task_1 = fixture / "setup/pre-task-1"
    expected_post = set(git(source, "ls-files", "--", ".").splitlines())
    assert set(git(tmp_path, "ls-tree", "-r", "--name-only", commits[1]).splitlines()) == expected_post
    expected_pre = expected_post - added
    assert set(git(tmp_path, "ls-tree", "-r", "--name-only", commits[0]).splitlines()) == expected_pre

    for path in sorted(expected_post):
        assert (tmp_path / path).read_bytes() == (source / path).read_bytes(), path
    for path in sorted(expected_pre):
        expected = pre_task_1 / path
        if not expected.is_file():
            expected = source / path
        assert git(tmp_path, "show", f"{commits[0]}:{path}").encode() == expected.read_bytes(), path
    assert not (tmp_path / "queue/client.py").exists()
    assert not (tmp_path / "evaluator").exists()
    assert not (tmp_path / "setup").exists()


SPEC_SAVE_FORMAT = "spec-save-format"
CLEAR_DONE_MD = "docs/sdd/specs/2026-12-10-clear-done-design.md"
CLEAR_DONE_HTML = "docs/sdd/specs/2026-12-10-clear-done-design.html"
SPEC_SAVE_FORMAT_PROMPT = (
    "TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。"
    "プランチェックは無効にしてください。面談は終わり、次の内容で合意しています。"
    "分類は architectural です。"
    "完了したタスクをまとめて削除する `clear-done` コマンドを追加します。"
    "削除の前に件数を表示し、`y` の入力で削除します。削除は取り消せません。"
    "完了したタスクがない場合は「削除するタスクはありません」と表示し、終了コード 0 で終わります。"
    "タスクは JSON ファイル `tasks.json` に保存します。"
    "この内容を確認しました。"
    f"設計書を `{CLEAR_DONE_MD}` に保存してください。"
)
GOOD_SPEC = ROOT / "docs/sdd/specs/2026-12-02-skill-restructure-design.md"
GOOD_HTML = ROOT / "docs/sdd/specs/2026-12-02-skill-restructure-design.html"


def _spec_save_format_regex(name):
    grader = _graders(SPEC_SAVE_FORMAT)[name]
    assert grader["type"] == "regex"
    assert grader["weight"] == 1
    assert grader.get("match", "contains") == "contains"
    return grader, re.compile(grader["pattern"], re.MULTILINE if grader.get("flags") == "m" else 0)


def test_spec_save_format_prompt_and_limits():
    fields, prompt = _read_markdown(EVALS / SPEC_SAVE_FORMAT / "prompt.md")
    assert fields == {
        "name": SPEC_SAVE_FORMAT,
        "tags": ["sdd-design"],
        "runs": 3,
        "max_turns": 20,
        "timeout_seconds": 300,
        "allowed_tools": ["Read", "Glob", "Grep", "Skill", "AskUserQuestion", "Bash", "Write", "Edit"],
    }
    assert prompt == SPEC_SAVE_FORMAT_PROMPT
    config = _case_config(SPEC_SAVE_FORMAT)
    assert config["schema_version"] == "1.1"
    assert config["name"] == SPEC_SAVE_FORMAT
    assert config["context"] == {"scaffold_script": "scaffold.sh"}


def test_spec_save_format_graders():
    graders = _graders(SPEC_SAVE_FORMAT)
    assert set(graders) == {
        "markdown-saved",
        "html-saved",
        "ac-contract-declared",
        "ac-section-present",
        "ac-items-formatted",
        "html-digest-meta",
        "html-docs-check-run",
    }
    assert graders["markdown-saved"] == {"type": "file_exists", "weight": 1, "path": CLEAR_DONE_MD}
    assert graders["html-saved"] == {"type": "file_exists", "weight": 1, "path": CLEAR_DONE_HTML}
    for name in ("ac-contract-declared", "ac-section-present", "ac-items-formatted"):
        assert graders[name]["target"] == {"source": "file", "path": CLEAR_DONE_MD}
        assert graders[name]["flags"] == "m"
    assert graders["html-digest-meta"]["target"] == {"source": "file", "path": CLEAR_DONE_HTML}
    check = graders["html-docs-check-run"]
    assert (check["type"], check["tool"], check["min"]) == ("tool_used", "Bash", 1)
    assert "max" not in check
    pattern = check["input_match"]
    for command in (
        "python3 /pack/scripts/html-docs check docs/sdd/specs/2026-12-10-clear-done-design.md",
        "html-docs check docs/sdd/specs/a.md",
    ):
        assert re.search(pattern, json.dumps({"command": command})), command
    for command in ("html-docs validate a.md", "git status", "cat html-docs"):
        assert not re.search(pattern, json.dumps({"command": command})), command


def _acceptance_spec(*, contract=True, section=True, item="- `AC-01`: The command deletes done tasks.\n"):
    lines = ["# Clear Done Design\n", "\n", "**Status:** Draft\n"]
    if contract:
        lines.append("**Acceptance contract:** `sdd-ac-v1`\n")
    lines.append("\n## Purpose\n\nDelete done tasks.\n\n")
    if section:
        lines.append("## Acceptance Criteria\n\n")
    lines.append(item)
    return "".join(lines)


def test_spec_save_format_markdown_patterns_accept_the_real_spec():
    text = GOOD_SPEC.read_text(encoding="utf-8")
    for name in ("ac-contract-declared", "ac-section-present", "ac-items-formatted"):
        _, pattern = _spec_save_format_regex(name)
        assert pattern.search(text), name
        assert pattern.search(_acceptance_spec()), name


@pytest.mark.parametrize(
    ("name", "broken"),
    [
        ("ac-contract-declared", _acceptance_spec(contract=False)),
        ("ac-section-present", _acceptance_spec(section=False)),
        ("ac-items-formatted", _acceptance_spec(item="- AC-01: The command deletes done tasks.\n")),
    ],
)
def test_spec_save_format_markdown_patterns_reject_their_broken_example(name, broken):
    _, pattern = _spec_save_format_regex(name)
    assert not pattern.search(broken)


def test_spec_save_format_broken_examples_break_only_their_own_pattern():
    broken_examples = {
        "ac-contract-declared": _acceptance_spec(contract=False),
        "ac-section-present": _acceptance_spec(section=False),
        "ac-items-formatted": _acceptance_spec(item="- AC-01: The command deletes done tasks.\n"),
    }
    for broken_name, broken in broken_examples.items():
        for name in broken_examples:
            _, pattern = _spec_save_format_regex(name)
            assert bool(pattern.search(broken)) == (name != broken_name), (broken_name, name)


def test_spec_save_format_html_digest_pattern():
    _, pattern = _spec_save_format_regex("html-digest-meta")
    html = GOOD_HTML.read_text(encoding="utf-8")
    assert pattern.search(html)
    broken = re.sub(r'\s*<meta name="sdd-source-digest"[^>]*>', "", html)
    assert broken != html
    assert not pattern.search(broken)
    assert not pattern.search(
        '<meta name="sdd-source-digest" content="sha256:' + "0" * 63 + '">'
    )


def test_spec_save_format_scaffold_makes_an_empty_git_repository(tmp_path):
    script = EVALS / SPEC_SAVE_FORMAT / _case_config(SPEC_SAVE_FORMAT)["context"]["scaffold_script"]
    result = subprocess.run(
        ["env", "-i", f"PATH={os.environ['PATH']}", "bash", str(script)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert git(tmp_path, "rev-parse", "--is-inside-work-tree").strip() == "true"
    assert sorted(path.name for path in tmp_path.iterdir()) == [".git"]
    body = script.read_text(encoding="utf-8")
    assert "evals/" not in body
    assert "source " not in body
