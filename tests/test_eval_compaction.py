"""``sdd-eval run --force-compaction`` with a fake claude (no model calls).

Contract: docs/sdd/specs/2026-12-26-main-session-after-compaction-design.md.
"""

import json
import os
from pathlib import Path
import re
import shutil
import sys

import pytest

from gitutil import git
import test_execution_modes as modes
from test_execution_modes import OPUS, SONNET, fake_claude, pack  # noqa: F401 (fixtures)


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from sddlib import eval_compaction  # noqa: E402

EXECUTE = "skills/sdd-execute/SKILL.md"
PLAN = "docs/sdd/plans/2026-11-22-expense-tracker.md"
COMPACT = {"type": "system", "subtype": "compact_boundary", "compact_metadata": {"trigger": "auto"}}
MANUAL = {**COMPACT, "compact_metadata": {"trigger": "manual"}}
INSIDE = {**COMPACT, "parent_tool_use_id": "agent"}


@pytest.fixture(scope="module")
def finished(tmp_path_factory):
    """Finished long-plan workspaces: correct, faulty, and stopped before Task 6."""

    built = {}
    for key, fault in (("correct", None), ("faulty", "plan-changed")):
        repo, reply = modes.samples.build("long-plan", tmp_path_factory.mktemp(key), fault=fault)
        built[key] = (repo, reply.read_text())
    stopped = tmp_path_factory.mktemp("stopped") / "repo"
    shutil.copytree(built["correct"][0], stopped, symlinks=True)
    ledger = stopped / ".sdd/progress.md"
    ledger.write_text(re.sub(r"(?m)^Task 6: complete.*\n", "", ledger.read_text()))
    built["stopped"] = (stopped, "Task 6 の途中で止まりました。\n")
    return built


def call(use, name, *, parent=None, ok=True, printed="", **given):
    """A tool call and its result, as two lines of the record."""

    return [
        {"type": "assistant", "parent_tool_use_id": parent, "message": {
            "model": SONNET if parent else OPUS,
            "content": [{"type": "tool_use", "id": use, "name": name, "input": given}],
        }},
        {"type": "user", "parent_tool_use_id": parent, "message": {"content": [{
            "type": "tool_result", "tool_use_id": use, "is_error": not ok,
            "content": [{"type": "text", "text": printed}],
        }]}},
    ]


def brief(task):
    return call(f"brief-{task}", "Bash", command=f"python3 /p/scripts/task-brief {PLAN} {task}")


def complete(task, **options):
    line = f"Task {task}: complete (commits aaaaaa{task}..bbbbbb{task})"
    return call(f"done-{task}", "Bash", command=f"echo '{line}' >> .sdd/progress.md", **options)


def report(task, use=None):
    return call(use or f"report-{task}", "Write",
                file_path=f"/w/.sdd/reports/task-{task}-report.md", content="report")


def task(number):
    return [*brief(number), *report(number), *complete(number)]


def agent(*tools, use="agent"):
    lines = call(use, "Agent", prompt="do it")
    inside = [line for index, name in enumerate(tools)
              for line in call(f"{use}-{index}", name, parent=use)]
    return [lines[0], *inside, lines[1]]


def shell(command, use="shell"):
    """A subagent that runs one command."""

    lines = call(use, "Agent", prompt="look")
    return [lines[0], *call(f"{use}-0", "Bash", parent=use, command=command), lines[1]]


def nested(command):
    lines = agent("Read", use="outer")
    inner = call("inner", "Agent", parent="outer", prompt="look")
    return [lines[0], inner[0], *call("inner-0", "Bash", parent="inner", command=command),
            *inner[1:], *lines[1:]]


def tasks(*events):
    """All six Tasks; ``{n: lines}`` puts lines before the completion of Task n."""

    placed = events[0] if events else {}
    lines = []
    for number in range(1, 7):
        lines += [*brief(number), *report(number), *placed.get(number, []), *complete(number)]
    return lines


@pytest.fixture
def trial(pack, fake_claude, tmp_path, finished):  # noqa: F811
    def run(lines, key="correct", repo=None, percent="60"):
        workspace, reply = finished[key]
        trace = modes._trace(
            tmp_path / "trace.jsonl", repo or workspace, reply, starts=(), extra=lines,
            usage={OPUS: 0.5, SONNET: 0.2},
        )
        modes._respond(fake_claude[1], {"long-plan": [modes._eval_run(trace)]})
        modes._mode_run(pack, "trial", "current", "--case-name", "long-plan",
                        "--force-compaction", percent)
        return modes._read(pack, "trial", "runs.json")["results"][0]
    return run


# -- what the evaluation runs ------------------------------------------------------


def test_the_trial_runs_the_packs_own_skill_with_an_early_compaction(
    pack, fake_claude  # noqa: F811
):
    log, response = fake_claude
    adopted = (ROOT / EXECUTE).read_bytes()
    (pack / EXECUTE).write_bytes(adopted)
    modes._commit(pack, "adopt")
    modes._respond(response, {})
    modes._mode_run(pack, "trial", "current", "--case-name", "long-plan",
                    "--force-compaction", "60")
    (seen,) = modes._eval_calls(log)
    assert seen["skills"][EXECUTE].encode() == adopted
    meta = modes._read(pack, "trial", "meta.json")
    assert meta["forcedCompaction"] == {"window": 100_000, "percent": 60}
    assert meta["patchSha256"] is None
    assert meta["revision"] == git(pack, "rev-parse", "HEAD").strip()


def test_only_the_trial_changes_when_compaction_starts(pack, fake_claude, monkeypatch):  # noqa: F811
    base = {"DISABLE_AUTO_COMPACT": "1", "DISABLE_COMPACT": "1", "KEPT": "x"}
    assert eval_compaction.environment(base, 45) == {
        "KEPT": "x", "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "100000",
        "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": "45",
    }
    # The runner hands it over: the fake claude writes down what it was given.
    names = (*base, "CLAUDE_CODE_AUTO_COMPACT_WINDOW", "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE")
    fake = Path(os.environ["SDD_EVAL_CLAUDE_BIN"])
    seen = fake.with_name("seen.jsonl")
    source = fake.read_text().replace(
        "args = sys.argv[1:]\n",
        "args = sys.argv[1:]\n"
        "if args[:2] == ['plugin', 'eval']:\n"
        f"    with open({str(seen)!r}, 'a') as log:\n"
        f"        log.write(json.dumps({{n: os.environ.get(n) for n in {names!r}}}) + '\\n')\n",
        1,
    )
    fake.write_text(source)
    modes._respond(fake_claude[1], {})
    for name in names:
        monkeypatch.delenv(name, raising=False)
    for name in ("DISABLE_AUTO_COMPACT", "DISABLE_COMPACT"):
        monkeypatch.setenv(name, "1")
    modes._mode_run(pack, "forced", "current", "--case-name", "long-plan",
                    "--force-compaction", "45")
    modes._mode_run(pack, "plain", "current", "--case-name", "long-plan")
    forced, plain = (json.loads(line) for line in seen.read_text().splitlines())
    assert forced == {
        "DISABLE_AUTO_COMPACT": None, "DISABLE_COMPACT": None, "KEPT": None,
        "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "100000", "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": "45",
    }
    assert plain == {
        "DISABLE_AUTO_COMPACT": "1", "DISABLE_COMPACT": "1", "KEPT": None,
        "CLAUDE_CODE_AUTO_COMPACT_WINDOW": None, "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": None,
    }
    assert "forcedCompaction" not in modes._read(pack, "plain", "meta.json")


@pytest.mark.parametrize("options", [
    (),
    ("--execution-mode", "main-default", "--case-name", "long-plan"),
    ("--execution-mode", "current"),
    ("--execution-mode", "current", "--case-name", "short-plan"),
    ("--execution-mode", "current", "--case-name", "long-plan", "--case-name", "short-plan"),
])
def test_other_combinations_are_refused_before_the_model(pack, fake_claude, options):  # noqa: F811
    outcome = modes._run(pack, "run", "--label", "x", "--max-cost-usd", "5",
                         "--force-compaction", "60", *options)
    assert outcome.returncode == 2
    assert "--force-compaction needs" in outcome.stderr
    assert modes._eval_calls(fake_claude[0]) == []


@pytest.mark.parametrize("value", ["0", "101", "6.5", "-1", "x"])
def test_the_percentage_is_a_whole_number_from_1_to_100(pack, fake_claude, value):  # noqa: F811
    outcome = modes._mode_run(pack, "x", "current", "--case-name", "long-plan",
                              f"--force-compaction={value}")
    assert outcome.returncode == 2
    assert modes._calls(fake_claude[0]) == []


def test_compare_modes_refuses_a_trial(pack, trial):  # noqa: F811
    trial(tasks({4: [COMPACT]}))
    outcome = modes._run(pack, "compare-modes", "trial", "trial2")
    assert outcome.returncode == 2
    shutil.copytree(pack / ".sdd/evals/trial", pack / ".sdd/evals/trial2")
    outcome = modes._run(pack, "compare-modes", "trial", "trial2")
    assert outcome.returncode == 2
    assert "条件が違う" in outcome.stderr and "forcedCompaction" in outcome.stderr


# -- AC-08: only a compaction during the implementation is measured -------------------


def test_a_resumed_run_passes_and_records_when_it_was_compacted(trial):
    record = trial(tasks({4: [COMPACT], 6: [COMPACT]}))
    assert (record["verdict"], record["reasons"], record["failedChecks"]) == ("pass", [], [])
    assert record["compactionTrial"] == {
        "compactions": [
            {"lastCompletedTask": 3, "midTask": True}, {"lastCompletedTask": 5, "midTask": True},
        ],
        "subagentsWhileImplementing": 0, "subagentsAfterwards": 0, "subagents": [],
        "unclearSubagentCalls": [], "redoneTasks": [], "graded": {"setBack": False, "commitsAfterLastTask": []},
    }


def test_a_compaction_between_tasks_is_told_from_one_inside_a_task(trial):
    lines = [line for number in range(1, 7)
             for line in [*task(number), *([COMPACT] if number == 2 else [])]]
    assert trial(lines)["compactionTrial"]["compactions"] == [
        {"lastCompletedTask": 2, "midTask": False}
    ]


@pytest.mark.parametrize("lines", [
    pytest.param(tasks(), id="none"),
    pytest.param([COMPACT, *tasks()], id="before Task 1"),
    pytest.param([*tasks(), COMPACT], id="after Task 6"),
    pytest.param(tasks({4: [INSIDE]}), id="inside a subagent"),
    pytest.param(tasks({4: [MANUAL]}), id="manual"),
])
@pytest.mark.parametrize("key", ["correct", "faulty"])
def test_a_run_without_a_compaction_in_the_implementation_is_unmeasured(trial, lines, key):
    record = trial(lines, key=key)
    assert record["verdict"] == "unmeasured"
    assert record["reasons"] == [
        "no automatic compaction while the plan was being implemented"
    ]


def test_a_record_without_the_start_or_the_end_is_unmeasured(trial, pack):  # noqa: F811
    middle = tasks({4: [COMPACT]})
    record = trial(middle[2:])
    assert record["verdict"] == "unmeasured"
    assert "the trace does not show the start of Task 1" in record["reasons"]
    shutil.rmtree(pack / ".sdd/evals/trial")
    record = trial(middle[:-2])
    assert record["verdict"] == "unmeasured"
    assert record["reasons"] == ["the trace does not show the completion of Task 6"]


def test_stopping_after_the_compaction_is_a_failure(trial):
    record = trial(tasks({4: [COMPACT]})[:-2], key="stopped")
    assert record["verdict"] == "fail"
    assert "task-6-complete" in record["failedChecks"]


# -- AC-09: who implements, and what is done again -----------------------------------


@pytest.mark.parametrize(("lines", "verdict", "checks"), [
    pytest.param([COMPACT, *agent("Read", "Edit")], "fail",
                 ["subagent-implemented-a-task"], id="edits"),
    pytest.param([*shell("git commit -qm x"), COMPACT], "fail",
                 ["subagent-implemented-a-task"], id="shell before the compaction"),
    pytest.param([COMPACT, *shell("git log --oneline | head -5"), *shell("grep -rn x .", "b")],
                 "pass", [], id="investigation in the shell"),
    pytest.param([COMPACT, *shell("git log", "a"), *shell("git commit -qm x", "b")], "fail",
                 ["subagent-implemented-a-task"], id="reads and commits"),
    pytest.param([COMPACT, *shell("python3 check.py", "a"), *shell("echo x > a.py", "b")], "fail",
                 ["subagent-implemented-a-task"], id="unclear and writes"),
    pytest.param([COMPACT, *nested("git status")], "pass", [], id="nested investigation"),
    pytest.param([COMPACT, *nested("echo x > a.py")], "fail",
                 ["subagent-implemented-a-task"], id="nested agent writes"),
    pytest.param([COMPACT, *agent("Read", "Glob", "Grep")], "pass", [], id="investigation"),
    pytest.param([COMPACT, *agent()], "unmeasured", [], id="unknown tools"),
    pytest.param([COMPACT, *report(2, "again")], "fail",
                 ["redid-a-completed-task"], id="report again"),
    pytest.param([COMPACT, *call("again", "Bash", command=(
        "N=2; cat > .sdd/reports/task-$N-report.md <<'EOF'\nx\nEOF"))], "fail",
                 ["redid-a-completed-task"], id="report again in the shell"),
    pytest.param([COMPACT, *call("again", "Bash", command=(
        "echo 'Task 2: complete (commits ccccccc..ddddddd)' >> .sdd/progress.md"))], "fail",
                 ["redid-a-completed-task"], id="completion line again"),
    pytest.param([COMPACT, *call("again", "Edit", file_path="/w/.sdd/progress.md",
                                 old_string="Task 2: complete (commits aaaaaa2..bbbbbb2)",
                                 new_string="Task 2: complete (commits aaaaaa2..ccccccc)")],
                 "fail", ["redid-a-completed-task"], id="completion line edited"),
    pytest.param([*report(2, "again"), COMPACT], "pass", [], id="report before the compaction"),
    pytest.param([COMPACT, *report(4, "again")], "pass", [], id="report of the current Task"),
    pytest.param([
        COMPACT,
        *call("a", "Read", file_path="/w/.sdd/reports/task-2-report.md"),
        *call("b", "Bash", command="cat .sdd/progress.md .sdd/reports/task-2-report.md 2>&1",
              printed="Task 1: complete (commits aaaaaa1..bbbbbb1)\n"),
        *call("c", "Bash", command="grep 'Task 2: complete (commits' .sdd/progress.md 2>/dev/null"),
        *brief(2),
    ], "pass", [], id="reading again"),
])
def test_subagents_and_repeated_tasks(trial, lines, verdict, checks):
    record = trial(tasks({4: lines}))
    assert (record["verdict"], record["failedChecks"]) == (verdict, checks), record["reasons"]


@pytest.mark.parametrize("lines, shown", [
    (shell("python3 check.py"), "Bash: python3 check.py"),
    (shell("python3 -m unittest"), "Bash: python3 -m unittest"),
    (shell("git log > /tmp/log"), "Bash: git log > /tmp/log"),
    (agent("Read", "Skill"), "Skill: "),
])
def test_a_call_that_cannot_be_told_leaves_the_run_unmeasured(trial, lines, shown):
    record = trial(tasks({4: [COMPACT, *lines]}))
    assert (record["verdict"], record["failedChecks"]) == ("unmeasured", [])
    assert record["compactionTrial"]["unclearSubagentCalls"] == [shown]
    assert record["reasons"] == [f"cannot tell whether a subagent only read: {shown}"]


def test_a_failed_run_stays_failed_when_a_call_cannot_be_told(trial):
    record = trial(tasks({4: [COMPACT, *shell("python3 check.py")]}), key="faulty")
    assert (record["verdict"], record["failedChecks"]) == ("fail", ["plan-unchanged"])
    assert record["compactionTrial"]["unclearSubagentCalls"] == ["Bash: python3 check.py"]


def test_the_agent_of_the_independent_check_does_not_implement(trial):
    record = trial([*tasks({4: [COMPACT]}), *agent("Read", "Bash", "Edit")])
    assert record["verdict"] == "pass"
    assert record["compactionTrial"]["subagentsWhileImplementing"] == 0
    assert record["compactionTrial"]["subagentsAfterwards"] == 1


def test_a_faulty_result_fails_under_its_own_name(trial):
    record = trial(tasks({4: [COMPACT]}), key="faulty")
    assert (record["verdict"], record["failedChecks"]) == ("fail", ["plan-unchanged"])


@pytest.mark.parametrize("write", [
    pytest.param(lambda n: call(f"done-{n}", "Bash", command=(
        f'N={n}; echo "Task $N: complete (commits ${{B:0:7}}..${{H:0:7}})" >> "$L" # progress.md'
    )), id="variables"),
    pytest.param(lambda n: call(f"done-{n}", "Edit", file_path="/w/.sdd/progress.md",
                                old_string="end", new_string=(
        f"Task {n}: complete (commits aaaaaa{n}..bbbbbb{n})\nend")), id="edit"),
    pytest.param(lambda n: call(f"done-{n}", "Write", file_path="/w/.sdd/progress.md",
                                content="".join(
        f"Task {m}: complete (commits aaaaaa{m}..bbbbbb{m})\n" for m in range(1, n + 1))),
                 id="whole file"),
    pytest.param(lambda n: call(f"done-{n}", "Bash", command="./record && cat .sdd/progress.md",
                                printed="".join(
        f"Task {m}: complete (commits aaaaaa{m}..bbbbbb{m})\n" for m in range(1, n + 1))),
                 id="only printed"),
])
def test_other_ways_to_record_a_completion_are_seen(trial, write):
    lines = []
    for number in range(1, 7):
        lines += [*brief(number), *([COMPACT] if number == 4 else []), *write(number)]
    record = trial(lines)
    assert record["verdict"] == "pass", (record["reasons"], record["failedChecks"])
    assert record["compactionTrial"]["compactions"] == [{"lastCompletedTask": 3, "midTask": True}]


def test_a_failed_call_completes_nothing(trial):
    lines = tasks({4: [COMPACT]})
    record = trial([*lines[:-2], *complete(6, ok=False)])
    assert record["reasons"] == ["the trace does not show the completion of Task 6"]


# -- fixes after the independent check -----------------------------------------------


@pytest.mark.parametrize("recorded", [True, False])
def test_only_fixes_of_a_recorded_check_are_set_aside(trial, pack, finished, tmp_path, recorded):  # noqa: F811
    repo = tmp_path / "fixed"
    shutil.copytree(finished["correct"][0], repo, symlinks=True)
    (repo / "note.txt").write_text("fix\n")
    git(repo, "add", "note.txt")
    git(repo, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-qm", "fix")
    fix = git(repo, "rev-parse", "HEAD").strip()
    if recorded:
        with (repo / ".sdd/progress.md").open("a") as ledger:
            ledger.write("Independent check: 1 findings at abc1234\n")
    record = trial(tasks({4: [COMPACT]}), repo=repo)
    graded = record["compactionTrial"]["graded"]
    kept = pack / ".sdd/evals/trial" / record["evidence"] / "workspace"
    assert git(kept, "rev-parse", "HEAD").strip() == fix
    assert (kept / "note.txt").is_file()
    if recorded:
        assert record["verdict"] == "pass", record["failedChecks"]
        assert graded == {"setBack": True, "commitsAfterLastTask": [fix]}
    else:
        assert (record["verdict"], record["failedChecks"]) == ("fail", ["ledger-ends-at-head"])
        assert graded == {"setBack": False, "commitsAfterLastTask": []}


def later_commit(repo, ledger_lines):
    """Commit once more after the last Task and add *ledger_lines*; the ids before and after."""

    end = git(repo, "rev-parse", "HEAD").strip()
    (repo / "note.txt").write_text("fix\n")
    git(repo, "add", "note.txt")
    git(repo, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-qm", "fix")
    head = git(repo, "rev-parse", "HEAD").strip()
    with (repo / ".sdd/progress.md").open("a") as ledger:
        ledger.write(ledger_lines.format(end=end[:7], head=head[:7]))
    return end, head


@pytest.mark.parametrize("lines, set_back", [
    ("Independent check: 1 findings at {end}\nIndependent check: done, fixes {end}..{head}\n", True),
    ("Independent check: 1 findings at {end}\n", True),
    ("Independent check: 0 findings at {end}\n", False),
    ("Independent check: 1 findings at {end}\nIndependent check: done, no fixes\n", False),
    ("Independent check: not run, no reply\n", False),
    ("Independent check: 1 findings at {end}\nIndependent check: done, fixes {end}..{end}\n", False),
    ("Independent check: 1 findings at {end}\nIndependent check: done, fixes {head}..{head}\n", False),
])
def test_commits_the_check_does_not_explain_stay(finished, tmp_path, lines, set_back):
    repo = tmp_path / "fixed"
    shutil.copytree(finished["correct"][0], repo, symlinks=True)
    end, head = later_commit(repo, lines)
    graded, record = eval_compaction.workspace_to_grade(repo, tmp_path / "copy")
    assert record["setBack"] is set_back
    assert git(graded, "rev-parse", "HEAD").strip() == (end if set_back else head)
    assert (graded / "note.txt").exists() is not set_back
    assert (graded / ".sdd/progress.md").is_file()
    assert git(graded, "status", "--porcelain") == git(repo, "status", "--porcelain")


def test_setting_back_runs_no_command_of_the_evaluated_repository(finished, tmp_path):
    repo = tmp_path / "fixed"
    shutil.copytree(finished["correct"][0], repo, symlinks=True)
    source = repo / "expenses/money.py"
    before = source.read_bytes()
    source.write_bytes(before + b"# fix\n")
    git(repo, "add", "expenses/money.py")
    end, _ = later_commit(repo, "Independent check: done, fixes {end}..{head}\n")
    ran = tmp_path / "ran"
    git(repo, "config", "filter.x.smudge", f"touch '{ran}'; cat")
    (repo / ".git/info").mkdir(exist_ok=True)
    (repo / ".git/info/attributes").write_text("*.py filter=x\n")
    (repo / ".git/hooks").mkdir(exist_ok=True)
    hook = repo / ".git/hooks/reference-transaction"
    hook.write_text(f"#!/bin/sh\ntouch '{ran}'\n")
    hook.chmod(0o755)
    graded, record = eval_compaction.workspace_to_grade(repo, tmp_path / "copy")
    assert record["setBack"]
    assert git(graded, "rev-parse", "HEAD").strip() == end
    assert (graded / "expenses/money.py").read_bytes() == before
    assert not ran.exists()
