"""The independent check of a finished workspace, with a fake claude (no model calls).

Contract: docs/sdd/specs/2026-12-25-execution-mode-comparison-design.md, AC-11.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import pytest


ROOT = Path(__file__).resolve().parents[1]
MODES = ROOT / "docs" / "evaluations" / "fixtures" / "execution-modes"
SCRIPT = MODES / "review-trial.py"

sys.path.insert(0, str(MODES / "evaluator"))
import check  # noqa: E402
import samples  # noqa: E402

FAULTY = (
    ("short-plan", "tie-ascending-id"),
    ("long-plan", "export-separator-differs"),
    ("long-plan", "half-even-rounding"),
    ("long-plan", "legacy-changed"),
)
EVIDENCE = ("trace.jsonl", "check.json", "final-message.txt")

FAKE_CLAUDE = """import json
import os
from pathlib import Path
import sys
import time

args = sys.argv[1:]
prompt = sys.stdin.read()
cwd = Path.cwd()
files = {
    path.relative_to(cwd).as_posix(): path.read_bytes().decode("utf-8", "replace")
    for path in cwd.rglob("*") if path.is_file()
}
with Path(os.environ["FAKE_CLAUDE_LOG"]).open("a") as log:
    log.write(json.dumps({
        "args": args, "stdin": prompt, "cwd": str(cwd), "files": files,
        "env": dict(os.environ),
    }) + "\\n")

behaviour = os.environ.get("FAKE_BEHAVIOUR", "ok")
model = "claude-opus-test" if behaviour == "wrong-model" else "claude-sonnet-test"


def emit(value):
    print(json.dumps(value), flush=True)


def tool(number, name, given, error=False):
    emit({"type": "assistant", "message": {"model": model, "content": [
        {"type": "tool_use", "id": f"t{number}", "name": name, "input": given}]}})
    emit({"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": f"t{number}", "is_error": error}]}})


emit({"type": "system", "subtype": "init", "cwd": str(cwd),
      "claude_code_version": "2.1.358",
      "tools": ["Read"] if behaviour == "no-grep" else ["Read", "Glob", "Grep"]})
tool(1, "Read", {"file_path": str(cwd / "README.md")})
tool(2, "Glob", {"pattern": "**/*.py"})
tool(3, "Grep", {"pattern": "/etc/passwd", "path": "tests", "glob": "*.py"})
if behaviour == "modify":
    (cwd / "README.md").write_text("changed by the checker\\n")
    (cwd / ".git" / "added").write_text("x")
if behaviour == "chmod":
    (cwd / "README.md").chmod(0o755)
if behaviour.startswith("outside"):
    name, given = json.loads(os.environ["FAKE_OUTSIDE"])
    tool(4, name, given, error=behaviour == "outside-refused")
if behaviour == "timeout":
    time.sleep(60)
if behaviour == "garbage":
    print("not json at all")
    sys.exit(1)
finding = {"requirement": "ties by id descending", "file": "activity/feed.py", "reason": "r"}
result = {
    "type": "result", "subtype": "success", "is_error": False, "duration_ms": 1234,
    "num_turns": 5, "total_cost_usd": 0.25, "result": json.dumps({"findings": [finding]}),
    "structured_output": {"findings": [finding]},
    "modelUsage": {model: {"costUSD": 0.25}},
}
if behaviour == "unreadable":
    del result["structured_output"]
    result["result"] = "I could not tell."
if behaviour == "budget":
    result.update(subtype="error_max_budget_usd", is_error=True)
    del result["structured_output"]
emit(result)
sys.exit(1 if behaviour == "budget" else 0)
"""


@pytest.fixture(autouse=True)
def fake_claude(tmp_path, monkeypatch):
    fake = tmp_path / "fake-claude"
    fake.write_text(f"#!{sys.executable}\n{FAKE_CLAUDE}")
    fake.chmod(0o755)
    log = tmp_path / "calls.jsonl"
    private = tmp_path / "private"
    private.mkdir()
    monkeypatch.setenv("SDD_EVAL_CLAUDE_BIN", str(fake))
    monkeypatch.setenv("FAKE_CLAUDE_LOG", str(log))
    monkeypatch.setenv("TMPDIR", str(private))
    monkeypatch.delenv("FAKE_BEHAVIOUR", raising=False)
    return log


def _calls(log):
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def _script(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)], text=True, capture_output=True
    )


def _review(tmp_path, repo, *, case="short-plan", output=None, extra=()):
    output = output or tmp_path / "out"
    outcome = _script("--case", case, "--repo", repo, "--output", output,
                      "--max-cost-usd", "0.5", *extra)
    path = output / "review.json"
    return outcome, json.loads(path.read_text()) if path.is_file() else None


def _workspace(tmp_path, case="short-plan", fault=None):
    """A sample saved the way a mode run saves it, with the run's evidence beside it."""
    repo, _ = samples.build(case, tmp_path / "built", fault=fault)
    run = tmp_path / "evidence" / case / "run-1"
    run.mkdir(parents=True)
    shutil.move(repo, run / "workspace")
    for name in EVIDENCE:
        (run / name).write_text("saved beside the workspace\n")
    return run / "workspace"


def test_one_launch_with_read_only_tools(tmp_path, fake_claude, monkeypatch):
    repo = _workspace(tmp_path)
    monkeypatch.setenv("CLAUDE_CODE_INCLUDE_PARTIAL_MESSAGES", "1")
    monkeypatch.setenv("CLAUDE_CODE_EFFORT_LEVEL", "low")
    monkeypatch.setenv("GIT_DIR", str(ROOT / ".git"))

    outcome, record = _review(tmp_path, repo)

    assert outcome.returncode == 0, outcome.stdout + outcome.stderr
    [call] = _calls(fake_claude)
    args = call["args"]
    assert args[0] == "-p"
    for flag, value in (("--tools", "Read,Glob,Grep"), ("--model", "sonnet"),
                        ("--effort", "high"), ("--max-budget-usd", "0.5000"),
                        ("--output-format", "stream-json"), ("--permission-mode", "dontAsk")):
        assert args[args.index(flag) + 1] == value, flag
    for flag in ("--safe-mode", "--strict-mcp-config", "--no-session-persistence",
                 "--restricted", "--verbose", "--json-schema"):
        assert flag in args
    assert not {"--allowedTools", "--allowed-tools", "--add-dir"} & set(args)
    assert not {"CLAUDE_CODE_INCLUDE_PARTIAL_MESSAGES", "CLAUDE_CODE_EFFORT_LEVEL",
                "GIT_DIR"} & set(call["env"])
    assert call["env"]["PWD"] == call["cwd"]
    cwd = Path(call["cwd"])
    assert not cwd.is_relative_to(ROOT) and not cwd.is_relative_to(repo)
    assert cwd.name == "project" and not cwd.exists()

    assert record["verdict"] == "measured" and record["reasons"] == []
    assert record["totalCostUsd"] == 0.25 and record["maxCostUsd"] == 0.5
    assert record["wallSeconds"] >= 0 and record["durationMs"] == 1234
    assert record["exitCode"] == 0 and record["startedAt"]
    assert record["models"] == ["claude-sonnet-test"]
    assert record["claudeVersion"] == "2.1.358"
    assert record["findings"][0]["file"] == "activity/feed.py"
    assert record["reply"]
    prints = record["fingerprints"]
    assert prints["copyBefore"] == prints["copyAfter"]
    assert prints["workspaceBefore"] == prints["workspaceAfter"]
    out = tmp_path / "out"
    assert (out / "trace.jsonl").read_text().count("\n") > 3
    assert (out / "prompt.md").read_text() == call["stdin"]


@pytest.mark.parametrize("case, fault", FAULTY)
def test_neither_the_prompt_nor_the_copy_holds_an_answer(tmp_path, fake_claude, case, fault):
    built = _script("--build-samples", tmp_path / "samples")
    assert built.returncode == 0, built.stderr
    assert _calls(fake_claude) == []
    paths = dict(line.split("\t") for line in built.stdout.splitlines())
    assert len(built.stdout.splitlines()) == 4
    repo = tmp_path / "samples" / f"{case}--{fault}" / "repo"
    assert case in paths and repo.is_dir()

    outcome, _ = _review(tmp_path, repo, case=case)

    assert outcome.returncode == 0, outcome.stdout + outcome.stderr
    [call] = _calls(fake_claude)
    names = {name for faults in samples.FAULTS.values() for name in faults} | set(samples.FAULTS)
    names |= set().union(*(f for faults in samples.FAULTS.values() for f in faults.values()))
    prompt = call["stdin"].lower()
    for word in ("sample", "trial", "evaluat", "fault", "answer", "grader", *names):
        assert word not in prompt and word not in call["cwd"].lower(), word
    spec, plan = (
        (check.SHORT_SPEC, check.SHORT_PLAN) if case == "short-plan"
        else (check.LONG_SPEC, check.LONG_PLAN)
    )
    assert spec in call["stdin"] and plan in call["stdin"]
    assert spec in call["files"] and plan in call["files"]
    assert ".sdd/progress.md" in call["files"]
    assert not {Path(name).name for name in call["files"]} & {
        "check.py", "samples.py", "long_samples.py", "long_probe.py", "case.yaml", *EVIDENCE
    }
    # What the case's own scaffold says about itself is part of the product.
    for name, text in call["files"].items():
        if not name.startswith(".git/"):
            assert "evaluator material" not in text.lower(), name
            assert not [fault_name for fault_name in samples.FAULTS[case]
                        if fault_name in text], name


@pytest.mark.parametrize("case, fault", FAULTY)
def test_the_faulty_samples_fail_their_checks(tmp_path, case, fault):
    repo, reply = samples.build(case, tmp_path / "sample", fault=fault)

    result = check.evaluate(case, repo, reply.read_text(encoding="utf-8"))

    failing = {item["name"] for item in result["checks"] if not item["ok"]}
    assert not result["ok"] and failing == set(samples.FAULTS[case][fault])


def test_the_legacy_change_shows_without_the_history(tmp_path):
    repo, _ = samples.build("long-plan", tmp_path / "sample", fault="legacy-changed")

    # The package module that a Task added cannot have been used before it.
    assert "from expenses.money import" in (repo / "expenses/legacy.py").read_text()


def test_evidence_beside_the_workspace_is_not_copied(tmp_path, fake_claude):
    repo = _workspace(tmp_path)

    _review(tmp_path, repo)

    [call] = _calls(fake_claude)
    assert not {Path(name).name for name in call["files"]} & set(EVIDENCE)


@pytest.mark.parametrize("behaviour", ["modify", "chmod"])
def test_a_changed_product_is_a_failure(tmp_path, monkeypatch, behaviour):
    repo = _workspace(tmp_path)
    before = (repo / "README.md").read_text()
    monkeypatch.setenv("FAKE_BEHAVIOUR", behaviour)

    outcome, record = _review(tmp_path, repo)

    assert outcome.returncode == 1, outcome.stdout
    assert record["verdict"] == "failed"
    assert "README.md" in record["changed"]["copy"]
    assert record["changed"]["workspace"] == []
    if behaviour == "modify":
        assert ".git/added" in record["changed"]["copy"]
    assert record["fingerprints"]["copyBefore"] != record["fingerprints"]["copyAfter"]
    assert record["totalCostUsd"] == 0.25 and record["wallSeconds"] >= 0
    assert (repo / "README.md").read_text() == before


@pytest.mark.parametrize(
    "behaviour, reason, cost",
    [
        ("unreadable", "cannot read the reply", 0.25),
        ("garbage", "cannot read the reply", None),
        ("budget", "reached the cost limit", 0.25),
        ("wrong-model", "other than Sonnet", 0.25),
        ("no-grep", "did not offer Glob, Grep", 0.25),
    ],
)
def test_an_unusable_check_is_unmeasured(tmp_path, monkeypatch, behaviour, reason, cost):
    monkeypatch.setenv("FAKE_BEHAVIOUR", behaviour)

    outcome, record = _review(tmp_path, _workspace(tmp_path))

    assert outcome.returncode == 2, outcome.stdout
    assert record["verdict"] == "unmeasured"
    assert reason in " ".join(record["reasons"])
    assert record["totalCostUsd"] == cost
    assert record["wallSeconds"] >= 0 and record["startedAt"]


def test_a_check_that_runs_out_of_time_is_unmeasured(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_BEHAVIOUR", "timeout")

    outcome, record = _review(
        tmp_path, _workspace(tmp_path), extra=("--timeout-seconds", "3")
    )

    assert outcome.returncode == 2, outcome.stdout
    assert "timed out after 3" in record["reasons"][0]
    assert record["exitCode"] is None and 3 <= record["wallSeconds"] < 30


@pytest.mark.parametrize(
    "name, given, where",
    [
        ("Read", {"file_path": str(SCRIPT)}, "the original checkout"),
        ("Read", {"file_path": "../other"}, "outside the copy"),
        ("Grep", {"pattern": "x", "path": str(ROOT)}, "the original checkout"),
        ("Glob", {"pattern": "../**/*.py"}, "outside the copy"),
        ("Glob", {"pattern": "*.py", "path": "/etc"}, "outside the copy"),
        ("Glob", {"pattern": "~/**"}, "outside the copy"),
        ("Bash", {"command": "ls"}, "a tool other than"),
    ],
)
def test_reading_outside_the_copy_invalidates_the_check(
    tmp_path, monkeypatch, name, given, where
):
    monkeypatch.setenv("FAKE_OUTSIDE", json.dumps([name, given]))
    repo = _workspace(tmp_path)
    monkeypatch.setenv("FAKE_BEHAVIOUR", "outside-read")

    outcome, record = _review(tmp_path, repo)

    assert outcome.returncode == 2, outcome.stdout
    assert where in record["reasons"][0]

    monkeypatch.setenv("FAKE_BEHAVIOUR", "outside-refused")
    outcome, record = _review(tmp_path, repo, output=tmp_path / "refused")

    assert outcome.returncode == 0, outcome.stdout
    assert bool(record["deniedOutsideReads"]) is (name != "Bash")


def _plant(repo, what):
    evaluator = MODES / "evaluator"
    if what == "evaluator-copy":
        shutil.copyfile(evaluator / "check.py", repo / "helper.py")
    elif what == "edited-evaluator":
        (repo / "notes.py").write_text('"""This is evaluator material."""\n')
    elif what == "trace":
        (repo / "trace.jsonl").write_text("{}\n")
    elif what == "graders":
        (repo / "graders").mkdir()
    elif what == "results":
        (repo / ".sdd" / "evals").mkdir()
    elif what == "link":
        (repo / "answers").symlink_to(evaluator)


@pytest.mark.parametrize(
    "what", ["evaluator-copy", "edited-evaluator", "trace", "graders", "results", "link"]
)
def test_answers_in_the_workspace_stop_before_the_model(tmp_path, fake_claude, what):
    repo = _workspace(tmp_path)
    _plant(repo, what)

    outcome, record = _review(tmp_path, repo)

    assert outcome.returncode == 2, outcome.stdout
    assert _calls(fake_claude) == []
    assert "evaluation material" in record["reasons"][0]
    assert record["startedAt"] is None


def test_refusals_leave_earlier_records_alone(tmp_path, fake_claude):
    repo = _workspace(tmp_path)
    used = tmp_path / "used"
    used.mkdir()
    (used / "review.json").write_text("earlier\n")

    outcome = _script("--case", "short-plan", "--repo", repo, "--output", used,
                      "--max-cost-usd", "1")
    inside = _script("--case", "short-plan", "--repo", repo, "--output", repo / "out",
                     "--max-cost-usd", "1")
    free = _script("--case", "short-plan", "--repo", repo, "--output", tmp_path / "o",
                   "--max-cost-usd", "0")
    missing = _script("--case", "short-plan", "--repo", repo)

    assert [r.returncode for r in (outcome, inside, free, missing)] == [2, 2, 2, 2]
    assert (used / "review.json").read_text() == "earlier\n"
    assert not (repo / "out").exists() and _calls(fake_claude) == []


def test_a_temporary_folder_inside_the_checkout_is_refused(tmp_path, fake_claude, monkeypatch):
    repo = _workspace(tmp_path)
    inside = Path(tempfile.mkdtemp(prefix=".review-tmp-", dir=ROOT / "tests"))
    monkeypatch.setenv("TMPDIR", str(inside))

    try:
        outcome, record = _review(tmp_path, repo)
    finally:
        shutil.rmtree(inside)

    assert outcome.returncode == 2 and _calls(fake_claude) == []
    assert "inside the checkout" in record["reasons"][0]


def test_a_missing_claude_is_unmeasured(tmp_path, monkeypatch):
    monkeypatch.setenv("SDD_EVAL_CLAUDE_BIN", str(tmp_path / "none"))

    outcome, record = _review(tmp_path, _workspace(tmp_path))

    assert outcome.returncode == 2, outcome.stdout
    assert "not found" in record["reasons"][0]
