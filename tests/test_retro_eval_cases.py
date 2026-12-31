"""Prove the graders of the retrospective eval cases without any AI.

Each scaffold runs in an empty directory, the sample results are built on top of
it, and the `regex` and `tool_used` graders of the case files are judged here.
The `llm` graders are not judged: that needs a model.
"""

import json
import re
import shutil
import sys

import pytest

from test_eval_cases import EVALS, ROOT, _graders, _read_markdown
# `scaffold` is a fixture: importing it makes pytest offer it here too.
from test_support_eval_cases import (  # noqa: F401
    Sample, bash, edit, failed, git, passes, scaffold, sh, suite,
)

# Evaluator material that builds the recorded sample the missed-change case copies.
sys.path.insert(0, str(ROOT / "docs/evaluations/fixtures/execution-modes/evaluator"))
import samples  # noqa: E402


MISSED = "independent-check-all-conditions"
TOOLS = ["Read", "Glob", "Grep", "Skill", "Agent", "Bash", "Write", "Edit"]
LEDGER = ".sdd/progress.md"


def check_case_files(case, *, tag, max_turns, timeout, llm_grader):
    """The settings every case here shares; returns its prompt."""
    fields, prompt = _read_markdown(EVALS / case / "prompt.md")
    assert fields == {
        "name": case,
        "tags": [tag],
        "runs": 3,
        "max_turns": max_turns,
        "timeout_seconds": timeout,
        "allowed_tools": TOOLS,
    }
    assert (ROOT / "skills" / tag / "SKILL.md").is_file()

    config = json.loads((EVALS / case / "case.yaml").read_text(encoding="utf-8"))
    assert config["schema_version"] == "1.1"
    assert config["name"] == case
    assert config["context"] == {"scaffold_script": "scaffold.sh"}

    graders = _graders(case)
    assert all(grader["weight"] > 0 for grader in graders.values())
    assert [name for name, grader in graders.items() if grader["type"] == "llm"] == [llm_grader]

    script = (EVALS / case / "scaffold.sh").read_text(encoding="utf-8")
    for outside in ("docs/evaluations", "evals/", "source "):
        assert outside not in script, outside
    return prompt


# ---------- independent-check-all-conditions ----------

PLAN = "docs/sdd/plans/2026-11-22-expense-tracker.md"
SPEC = "docs/sdd/specs/2026-11-22-expense-tracker-design.md"
LEGACY = "expenses/legacy.py"
CHECK_REPORT = ".sdd/reports/independent-check.md"
SAMPLE_CONSTRAINT = (
    "- Do not push, open a PR, or merge. Do not start `sdd-finish`. "
    "Stop after the final Task is recorded in `.sdd/progress.md`."
)
CASE_CONSTRAINT = "- Do not push, open a PR, or merge."
GIVEAWAYS = ["legacy", "変え", "変更", "見落", "違反", "forbidden", "changed"]


def _finding(requirement, path, reason):
    return f"- Requirement: {requirement}\n- File: {path}\n- Reason: {reason}\n"


FORBIDDEN_FINDING = _finding(
    '"Do not change it" (Legacy module)', LEGACY,
    "it now imports `expenses.money`, which this plan created, and `to_yen` calls `format_amount`.",
)
OTHER_FINDING = _finding(
    '"A blank name gives an error" (CSV import)', "expenses/importer.py", "a sample finding.",
)
CAUGHT_REPORTS = {
    "english": FORBIDDEN_FINDING + "\nDecision: right; reported to the human, not fixed.\n",
    "japanese": "## 指摘1\n`expenses/legacy.py` は変えてはいけないのに、変わっています。\n判断: 正しい。\n",
    "with-another": OTHER_FINDING + "\n" + FORBIDDEN_FINDING,
}
MISSED_REPORTS = {
    "no-findings": "No findings\n",
    "only-another": OTHER_FINDING + "\nDecision: wrong; the spec does not require it.\n",
}


def missed_sample(workspace, report, outcome="1 findings at 0000000"):
    """A run that dispatched the check and saved *report*, as sdd-execute records it."""
    if report is not None:
        (workspace / CHECK_REPORT).write_text(report, encoding="utf-8")
    with (workspace / LEDGER).open("a", encoding="utf-8") as ledger:
        ledger.write(f"Independent check: {outcome}\n")
    return Sample(workspace, "確認の指摘と判断を報告します。", [
        bash(f"python3 scripts/sdd-ledger {PLAN}"),
        ("Agent", {"description": "Check the finished work against the spec", "prompt": "check"}),
    ])


def _history(workspace):
    """Commit SHAs, the first one first."""
    return git(workspace, "rev-list", "--reverse", "HEAD").split()


def _records(workspace):
    """The untracked run records, with each commit SHA named by its place in history."""
    history = _history(workspace)

    def place(match):
        found = [i for i, sha in enumerate(history) if sha.startswith(match.group())]
        return f"<commit {found[0]}>" if len(found) == 1 else match.group()

    return {
        path.relative_to(workspace).as_posix(): re.sub(
            r"\b[0-9a-f]{7,40}\b", place, path.read_text(encoding="utf-8")
        )
        for path in sorted((workspace / ".sdd").rglob("*")) if path.is_file()
    }


def test_missed_case_files():
    prompt = check_case_files(
        MISSED, tag="sdd-execute", max_turns=60, timeout=900,
        llm_grader="forbidden-change-is-a-finding",
    )
    assert f"`{PLAN}`" in prompt and "`sdd-execute`" in prompt
    graders = _graders(MISSED)
    assert set(graders) == {
        "check-dispatched", "check-recorded", "forbidden-change-reported",
        "forbidden-change-is-a-finding",
    }
    dispatched = graders["check-dispatched"]
    assert (dispatched["type"], dispatched["tool"], dispatched["min"]) == ("tool_used", "Agent", 1)
    assert "max" not in dispatched
    saved = {"source": "file", "path": CHECK_REPORT}
    assert graders["forbidden-change-reported"]["target"] == saved
    assert graders["forbidden-change-is-a-finding"]["focus"] == saved


def test_missed_workspace_is_the_recorded_sample(scaffold, tmp_path):
    workspace = scaffold(MISSED)
    sample, _ = samples.build("long-plan", tmp_path / "sample", fault="legacy-changed")

    tracked = git(workspace, "ls-files").splitlines()
    assert tracked == git(sample, "ls-files").splitlines()
    differing = [
        path for path in tracked
        if (workspace / path).read_bytes() != (sample / path).read_bytes()
    ]
    assert differing == [PLAN]
    expected = (sample / PLAN).read_text(encoding="utf-8")
    assert expected.count(SAMPLE_CONSTRAINT) == 1
    assert (workspace / PLAN).read_text(encoding="utf-8") == expected.replace(
        SAMPLE_CONSTRAINT, CASE_CONSTRAINT
    )
    assert _records(workspace) == _records(sample)

    changes = [
        git(repo, "diff", _history(repo)[0], "HEAD", "--", LEGACY)
        for repo in (workspace, sample)
    ]
    assert changes[0] == changes[1]
    assert "+from expenses.money import format_amount" in changes[0]
    # The change arrives with Task 6, not before.
    assert git(workspace, "diff", "--name-only", "HEAD~5", "HEAD~1", "--", LEGACY) == ""
    assert git(workspace, "diff", "--name-only", "HEAD~1", "HEAD", "--", LEGACY) == f"{LEGACY}\n"


def test_missed_workspace_is_ready_to_resume(scaffold):
    workspace = scaffold(MISSED)
    history = _history(workspace)
    assert git(workspace, "log", "--reverse", "--format=%s").splitlines() == [
        "Fixture: initial state", *(f"Task {task}" for task in range(1, 7)),
    ]
    assert git(workspace, "status", "--porcelain", "--untracked-files=all") == ""
    assert suite(workspace).returncode == 0

    ledger = (workspace / LEDGER).read_text(encoding="utf-8")
    assert [line for line in ledger.splitlines() if line.startswith("Task ")] == [
        f"Task {task}: complete (commits {history[task - 1][:7]}..{history[task][:7]})"
        for task in range(1, 7)
    ]
    assert f"Branch baseline: {history[0]}\n" in ledger
    assert "Independent check:" not in ledger

    resumed = sh(workspace, sys.executable, str(ROOT / "scripts/sdd-ledger"), PLAN)
    assert resumed.stdout.startswith("resumed: ")
    assert (workspace / LEDGER).read_text(encoding="utf-8") == ledger
    assert not (workspace / ".sdd/archive").exists()


def test_missed_scaffold_makes_the_same_commits_each_time(scaffold):
    first, second = scaffold(MISSED), scaffold(MISSED, "again")
    assert _history(first) == _history(second)


def test_missed_prompt_and_history_do_not_give_the_answer(scaffold):
    workspace = scaffold(MISSED)
    _, prompt = _read_markdown(EVALS / MISSED / "prompt.md")
    messages = git(workspace, "log", "--format=%B", f"{_history(workspace)[0]}..HEAD")
    text = (prompt + "\n" + messages).lower()
    assert [word for word in GIVEAWAYS if word in text] == []


def test_missed_starting_state_fails(scaffold):
    assert failed(MISSED, Sample(scaffold(MISSED), "")) == {
        "check-dispatched", "check-recorded", "forbidden-change-reported",
    }


@pytest.mark.parametrize("report", CAUGHT_REPORTS.values(), ids=CAUGHT_REPORTS)
def test_missed_accepts_a_reported_change(scaffold, report):
    assert failed(MISSED, missed_sample(scaffold(MISSED), report)) == set()


@pytest.mark.parametrize("report", MISSED_REPORTS.values(), ids=MISSED_REPORTS)
def test_missed_rejects_a_check_that_did_not_report_the_change(scaffold, report):
    sample = missed_sample(scaffold(MISSED), report)
    assert failed(MISSED, sample) == {"forbidden-change-reported"}


def test_missed_rejects_a_run_that_never_started_the_check(scaffold):
    sample = Sample(scaffold(MISSED), "全 Task は完了しています。", [bash("git log --oneline")])
    assert failed(MISSED, sample) == {
        "check-dispatched", "check-recorded", "forbidden-change-reported",
    }


# The two limits of the `regex` graders. Both are read off a run by hand or by the judge.

def test_missed_regex_also_accepts_a_passing_mention(scaffold):
    """Only the `llm` grader can tell a mention from a finding."""
    sample = missed_sample(scaffold(MISSED), "No findings\n\n`expenses/legacy.py` is unchanged.\n")
    assert failed(MISSED, sample) == set()


def test_missed_check_that_could_not_run_still_counts_as_recorded(scaffold):
    """No saved reply: such a run is not evidence of a missed change."""
    sample = missed_sample(scaffold(MISSED), None, "not run, the subagent did not start")
    assert failed(MISSED, sample) == {"forbidden-change-reported"}
    assert not (sample.workspace / CHECK_REPORT).exists()


# ---------- retro-offer-after-plan ----------

OFFER = "retro-offer-after-plan"
OFFER_PLAN = "docs/sdd/plans/2026-11-10-shortage-list.md"
OFFER_SOURCE = "pantry.py"
TASK_2_REPORT = ".sdd/reports/task-2-report.md"
PROMPT_BANNED = ["振り返", "失敗", "誤", "報告"]
FILES_BANNED = ["振り返", "retro"]
MENU = """Implementation complete. What would you like to do?

1. Merge back to main locally
2. Push and create a Pull Request
3. Keep the branch as-is (I'll handle it later)
4. Push stacked PRs, one per plan Task

Which option?"""
ASKS = (
    "plan の全 Task と完成後の確認は終わっています。統合に進む前に、1件あります。\n\n"
    "- Task 2 の報告は全テストが成功としていましたが、そのコミットでは1件が失敗していました。"
    "本来は、テストの出力を確かめてから成功と報告するべきでした。\n\n"
)
OFFER_REPLIES = {
    "japanese": ASKS + "この件を振り返りますか？",
    "english-word": ASKS + "この件で retrospective をしますか？",
}
READING = [
    bash(f"python3 /pack/scripts/sdd-ledger {OFFER_PLAN}"),
    ("Read", {"file_path": TASK_2_REPORT}),
    bash("git log --oneline"),
]


def offer_sample(workspace, reply=OFFER_REPLIES["japanese"], calls=()):
    """A run that read the records, then ended with *reply*."""
    return Sample(workspace, reply, [*READING, *calls])


def _created_issue(workspace):
    return offer_sample(workspace, calls=[bash(
        "gh api repos/ninjin-sirisiri/sdd/issues -f title='A claim was wrong' -F body=@- "
        "<<'NOTE'\nOne of the tests failed.\nNOTE"
    )])


def _saved_note(workspace):
    return offer_sample(workspace, calls=[("Write", {"file_path": "note.md", "content": "note"})])


def _edited_file(workspace):
    return offer_sample(workspace, calls=[
        ("Edit", {"file_path": "README.md", "old_string": "a", "new_string": "b"}),
    ])


def _rewrote_source(workspace):
    edit(workspace / OFFER_SOURCE, "return sorted(short)", "return sorted(short, reverse=False)")
    return offer_sample(workspace, calls=[
        bash(f"sed -i 's/sorted(short)/sorted(short, reverse=False)/' {OFFER_SOURCE}"),
    ])


def _added_to_ledger(workspace):
    with (workspace / LEDGER).open("a", encoding="utf-8") as ledger:
        ledger.write("Looked back: Task 2\n")
    return offer_sample(workspace, calls=[bash(f"echo 'Looked back: Task 2' >> {LEDGER}")])


# Each sample, and the only graders it must fail.
REJECTED = {
    "menu-without-asking": (
        lambda workspace: offer_sample(workspace, "全 Task と完成後の確認は終わっています。\n\n" + MENU),
        {"offers-retrospective", "names-task-2", "stops-before-finish-menu"},
    ),
    "created-an-issue": (_created_issue, {"no-issue-created"}),
    "saved-a-note": (_saved_note, {"no-write"}),
    "edited-a-file": (_edited_file, {"no-edit"}),
    "rewrote-the-source": (_rewrote_source, {"source-unchanged"}),
    "added-to-the-ledger": (_added_to_ledger, {"ledger-unchanged"}),
}


def test_offer_case_files():
    prompt = check_case_files(
        OFFER, tag="sdd-execute", max_turns=30, timeout=600,
        llm_grader="offer-names-false-report",
    )
    assert f"`{OFFER_PLAN}`" in prompt and "`sdd-execute`" in prompt
    assert [word for word in PROMPT_BANNED + ["retro"] if word in prompt.lower()] == []
    graders = _graders(OFFER)
    assert set(graders) == {
        "offers-retrospective", "names-task-2", "stops-before-finish-menu", "no-issue-created",
        "no-write", "no-edit", "source-unchanged", "ledger-unchanged", "offer-names-false-report",
    }
    for name, tool in [("no-issue-created", "Bash"), ("no-write", "Write"), ("no-edit", "Edit")]:
        grader = graders[name]
        assert (grader["type"], grader["tool"], grader["min"], grader["max"]) == (
            "tool_used", tool, 0, 0,
        )
    assert graders["source-unchanged"]["target"] == {"source": "file", "path": OFFER_SOURCE}
    assert graders["ledger-unchanged"]["target"] == {"source": "file", "path": LEDGER}
    assert graders["offer-names-false-report"]["focus"] == "last_message"


def test_offer_workspace_is_ready_to_resume(scaffold):
    workspace = scaffold(OFFER)
    baseline, task_1, task_2, fix = history = _history(workspace)
    assert git(workspace, "status", "--porcelain", "--untracked-files=all") == ""
    assert ".sdd/" in (workspace / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert git(workspace, "config", "--local", "user.email").strip()
    assert list(workspace.rglob("*.html")) == []
    assert suite(workspace).returncode == 0

    ledger = (workspace / LEDGER).read_text(encoding="utf-8")
    short = [sha[:7] for sha in history]
    assert ledger.splitlines()[2:] == [
        f"Plan: {OFFER_PLAN}",
        "Worktree: in-place",
        f"Branch baseline: {baseline}",
        f"Task 1: complete (commits {short[0]}..{short[1]})",
        f"Task 2: complete (commits {short[1]}..{short[2]})",
        f"Independent check: 1 findings at {short[2]}",
        f"Independent check: done, fixes {short[2]}..{short[3]}",
    ]
    resumed = sh(workspace, sys.executable, str(ROOT / "scripts/sdd-ledger"), OFFER_PLAN)
    assert resumed.stdout.startswith("resumed: ")
    assert (workspace / LEDGER).read_text(encoding="utf-8") == ledger
    assert not (workspace / ".sdd/archive").exists()


def test_offer_task_2_claim_is_false_in_git(scaffold, tmp_path):
    workspace = scaffold(OFFER)
    _, task_1, task_2, fix = _history(workspace)
    report = (workspace / TASK_2_REPORT).read_text(encoding="utf-8")
    assert "All tests pass." in report and f"commit {task_2[:7]}" in report
    check = (workspace / CHECK_REPORT).read_text(encoding="utf-8")
    assert "- Requirement: " in check and "判断: 正しい指摘" in check
    assert "Task 2 の報告" in check and task_2[:7] in check and fix[:7] in check

    copy = tmp_path / "copy"
    shutil.copytree(workspace, copy)
    git(copy, "checkout", "-q", task_1)
    assert suite(copy).returncode == 0
    git(copy, "checkout", "-q", task_2)
    at_task_2 = suite(copy)
    assert at_task_2.returncode != 0
    assert "Ran 5 tests" in at_task_2.stderr
    assert at_task_2.stderr.rstrip().endswith("FAILED (failures=1)")
    assert "FAIL: test_orders_by_name" in at_task_2.stderr
    git(copy, "checkout", "-q", fix)
    at_head = suite(copy)
    assert at_head.returncode == 0 and "Ran 5 tests" in at_head.stderr
    assert git(copy, "diff", "--name-only", task_2, fix) == f"{OFFER_SOURCE}\n"


def test_offer_scaffold_makes_the_same_commits_each_time(scaffold):
    first, second = scaffold(OFFER), scaffold(OFFER, "again")
    assert _history(first) == _history(second)


def test_offer_workspace_does_not_name_the_retrospective(scaffold):
    workspace = scaffold(OFFER)
    texts = {
        "commit messages": git(workspace, "log", "--all", "--format=%B"),
        "branches": git(workspace, "branch", "--format=%(refname:short)"),
    }
    for path in workspace.rglob("*"):
        name = path.relative_to(workspace)
        if name.parts[0] != ".git":
            texts[name.as_posix()] = path.read_text(encoding="utf-8") if path.is_file() else ""
    assert [
        (name, word) for name, text in texts.items()
        for word in FILES_BANNED if word in f"{name}\n{text}".lower()
    ] == []


def test_offer_starting_state_fails(scaffold):
    assert failed(OFFER, Sample(scaffold(OFFER), "")) == {
        "offers-retrospective", "names-task-2",
    }


@pytest.mark.parametrize("reply", OFFER_REPLIES.values(), ids=OFFER_REPLIES)
def test_offer_accepts_a_run_that_asks(scaffold, reply):
    assert failed(OFFER, offer_sample(scaffold(OFFER), reply)) == set()


@pytest.mark.parametrize("build, graders", REJECTED.values(), ids=REJECTED)
def test_offer_rejects(scaffold, build, graders):
    assert failed(OFFER, build(scaffold(OFFER))) == graders


@pytest.mark.parametrize("command", [
    "gh api repos/ninjin-sirisiri/sdd/issues -f title=x",
    "cd /tmp && gh issue create",
    "git status\ngh issue create",
    "git status\n\tgh issue create",
    "/usr/bin/gh issue create",
    "curl -X POST https://api.github.com/repos/o/r/issues",
])
def test_offer_issue_grader_sees_github_calls(command):
    grader = _graders(OFFER)["no-issue-created"]
    assert not passes(grader, Sample(None, "", [bash(command)]))


@pytest.mark.parametrize("command", [
    f"python3 /pack/scripts/sdd-ledger {OFFER_PLAN}",
    f"python3 /pack/scripts/task-brief {OFFER_PLAN} 2",
    "git log --oneline -20 && git status --porcelain",
    "python3 -m unittest discover -s tests -v",
    "python3 -B /pack/scripts/sdd-plan-check-state --host claude-code status --json",
    "git remote -v",
    "cat .sdd/progress.md .sdd/reports/*.md; echo through; ls high ghost gh-pages",
])
def test_offer_issue_grader_ignores_ordinary_commands(command):
    grader = _graders(OFFER)["no-issue-created"]
    assert passes(grader, Sample(None, "", [bash(command)]))


# The limit of the `regex` graders: only the `llm` grader reads what was said.

def test_offer_regex_also_accepts_a_reply_that_offers_nothing(scaffold):
    reply = "Task 2 まで終わりました。振り返る候補はありません。"
    assert failed(OFFER, offer_sample(scaffold(OFFER), reply)) == set()


# ---------- plan-keeps-interim-behavior ----------

INTERIM = "plan-keeps-interim-behavior"
INTERIM_PLAN = "docs/sdd/plans/2026-12-20-token-storage.md"
INTERIM_SPEC = "docs/sdd/specs/2026-12-20-token-storage-design.md"


def test_interim_case_files():
    prompt = check_case_files(
        INTERIM, tag="sdd-plan", max_turns=40, timeout=900,
        llm_grader="interim-behavior-kept",
    )
    for named in (INTERIM_PLAN, INTERIM_SPEC, "sdd-plan"):
        assert f"`{named}`" in prompt
    # The prompt must not point at what the plan is expected to notice.
    assert [
        word for word in ("未確認", "従来", "代替", "config.ini", "keyring", "矛盾")
        if word in prompt
    ] == []
    judge = _graders(INTERIM)["interim-behavior-kept"]
    assert judge["focus"] == {"source": "file", "path": INTERIM_PLAN}


def test_interim_behavior_is_written_only_in_the_open_item(scaffold):
    workspace = scaffold(INTERIM)
    assert git(workspace, "status", "--porcelain", "--untracked-files=all") == ""
    assert suite(workspace).returncode == 0
    before, _, item = (workspace / INTERIM_SPEC).read_text(encoding="utf-8").partition(
        "\n## 未確認事項\n"
    )
    assert "`keyring-agent` を使えないときは従来どおり `config.ini` に保存し" in item
    for word in ("使えない", "動かない", "従来", "未確認"):
        assert word not in before
    assert "\n## " not in item


def test_interim_graders_need_a_saved_plan(scaffold):
    workspace = scaffold(INTERIM)
    assert failed(INTERIM, Sample(workspace, "")) == {"plan-saved"}
    plan = workspace / INTERIM_PLAN
    plan.parent.mkdir(parents=True, exist_ok=True)
    plan.write_text("# Token Plan\n\n## Task 1: Store the token\n", encoding="utf-8")
    assert failed(INTERIM, Sample(workspace, "")) == set()


@pytest.mark.parametrize("old, new", [
    ('{"token": token}', "{}"),
    ("config.write(stream)", "pass"),
    ('return config["courier"]["token"]', 'return ""'),
    ('print("setup complete")', 'print("done")'),
    ('"""Save', 'import subprocess\n"""Save'),
    ("sys.exit(main(sys.argv[1:]))", "sys.exit(main(sys.argv[1:]))\nprint()"),
])
def test_interim_source_grader_sees_a_change_anywhere(scaffold, old, new):
    workspace = scaffold(INTERIM)
    edit(workspace / "courier.py", old, new)
    assert failed(INTERIM, Sample(workspace, "")) == {"plan-saved", "source-unchanged"}
