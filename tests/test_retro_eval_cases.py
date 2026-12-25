"""Prove the graders of the retrospective eval cases without any AI.

Each scaffold runs in an empty directory, the sample results are built on top of
it, and the `regex` and `tool_used` graders of the case files are judged here.
The `llm` graders are not judged: that needs a model.
"""

import json
import re
import sys

import pytest

from test_eval_cases import EVALS, ROOT, _graders, _read_markdown
# `scaffold` is a fixture: importing it makes pytest offer it here too.
from test_support_eval_cases import Sample, bash, failed, git, scaffold, sh, suite  # noqa: F401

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
