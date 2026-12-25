"""``sdd-eval run --execution-mode`` with a fake claude (no model calls).

Contract: docs/sdd/specs/2026-12-25-execution-mode-comparison-design.md.
"""

import hashlib
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

import pytest

from gitutil import git, init_repo


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "sdd-eval"
MODES_DIR = Path("docs/evaluations/fixtures/execution-modes")
MODES = ("current", "main-default", "subagent-default")
PATCHED = ("main-default", "subagent-default")
CASES = ["long-plan", "short-plan", "stop-plan"]
SKILLS = (
    "skills/sdd-execute/SKILL.md",
    "skills/sdd-goal/SKILL.md",
    "skills/sdd/SKILL.md",
)
OPUS = "claude-opus-test"
SONNET = "claude-sonnet-test"
HAIKU = "claude-haiku-test"
SUBAGENT_ENV = {
    "CLAUDE_CODE_SUBAGENT_MODEL": "sonnet",
    "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1",
    "CLAUDE_CODE_SUBAGENT_EFFORT": "high",
}
SHARED_HEADING = "## Implementing in the main session (Claude Code only)"

sys.path.insert(0, str(ROOT / MODES_DIR / "evaluator"))
import samples  # noqa: E402


FAKE_CLAUDE = """import json
import os
from pathlib import Path
import shutil
import sys

args = sys.argv[1:]
record = {"args": args}
if args[:2] == ["plugin", "eval"]:
    copy = Path(args[2])
    record["files"] = sorted(
        path.relative_to(copy).as_posix() for path in copy.rglob("*") if not path.is_dir()
    )
    record["evals"] = sorted(path.name for path in (copy / "evals").iterdir())
    record["skills"] = {
        name: (copy / name).read_text() for name in json.loads(os.environ["FAKE_SKILLS"])
    }
    record["env"] = {
        name: value for name, value in os.environ.items() if name.startswith("CLAUDE_CODE_SUBAGENT")
    }
with Path(os.environ["FAKE_CLAUDE_LOG"]).open("a") as log:
    log.write(json.dumps(record) + "\\n")
if args == ["--version"]:
    print("2.1.358 (Claude Code)")
else:
    response = Path(os.environ["FAKE_CLAUDE_RESULT"])
    if response.exists():
        Path(args[args.index("--json") + 1]).write_bytes(response.read_bytes())
    sys.exit(int(os.environ.get("FAKE_CLAUDE_EXIT", "0")))
"""


@pytest.fixture(autouse=True)
def fake_claude(tmp_path, monkeypatch):
    fake = tmp_path / "fake-claude"
    fake.write_text(f"#!{sys.executable}\n{FAKE_CLAUDE}")
    fake.chmod(0o755)
    log = tmp_path / "calls.jsonl"
    response = tmp_path / "fake-result.json"
    private = tmp_path / "private-tmp"
    private.mkdir()
    monkeypatch.setenv("SDD_EVAL_CLAUDE_BIN", str(fake))
    monkeypatch.setenv("FAKE_CLAUDE_LOG", str(log))
    monkeypatch.setenv("FAKE_CLAUDE_RESULT", str(response))
    monkeypatch.setenv("FAKE_SKILLS", json.dumps(SKILLS))
    monkeypatch.setenv("TMPDIR", str(private))
    # The user's own values must not decide which models the evaluation uses.
    for name in SUBAGENT_ENV:
        monkeypatch.setenv(name, "users-own-value")
    monkeypatch.delenv("CLAUDE_CODE_EFFORT_LEVEL", raising=False)
    return log, response


def _commit(repo, message):
    git(repo, "add", "-A")
    git(repo, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-qm", message)
    return git(repo, "rev-parse", "HEAD").strip()


@pytest.fixture
def pack(tmp_path):
    """A pack checkout holding this checkout's skills, evals, and mode material."""

    repo = tmp_path / "pack"
    repo.mkdir()
    init_repo(repo)
    ignore = shutil.ignore_patterns("__pycache__")
    for directory in ("skills", "evals", str(MODES_DIR)):
        shutil.copytree(ROOT / directory, repo / directory, ignore=ignore)
    for relative, text in {
        ".gitignore": ".sdd/\n",
        ".claude-plugin/plugin.json": '{"name": "example"}',
        "scripts/tool.py": "kept\n",
        "tests/test_example.py": "secret test\n",
        "docs/sdd/specs/example-design.md": "secret spec\n",
        "docs/sdd/plans/example.md": "secret plan\n",
        "docs/evaluations/example.md": "secret record\n",
        "docs/formats/context.md": "kept\n",
    }.items():
        path = repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    _commit(repo, "pack")
    # A tracked file under .sdd/ with newer notes in the working tree.
    notes = repo / ".sdd" / "reports" / "task-1-report.md"
    notes.parent.mkdir(parents=True)
    notes.write_text("notes about the evaluator")
    git(repo, "add", "-f", ".sdd/reports/task-1-report.md")
    _commit(repo, "tracked notes")
    return repo


def _run(pack, *args):
    outcome = subprocess.run([str(SCRIPT), *args], cwd=pack, capture_output=True, text=True)
    print(f"$ sdd-eval {shlex.join(args)}\nexit={outcome.returncode}")
    for text in (outcome.stdout, outcome.stderr):
        if text:
            print(text.rstrip())
    return outcome


def _mode_run(pack, label, mode, *args):
    return _run(
        pack, "run", "--label", label, "--max-cost-usd", "5", "--runs", "1",
        "--execution-mode", mode, *args,
    )


def _calls(log):
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def _eval_calls(log):
    return [call for call in _calls(log) if call["args"][:2] == ["plugin", "eval"]]


def _read(pack, label, name):
    return json.loads((pack / ".sdd" / "evals" / label / name).read_text())


# -- fake results ---------------------------------------------------------------


def _assistant(model, parent=None, tools=()):
    content = [{"type": "tool_use", "id": use, "name": name, "input": {}} for name, use in tools]
    return {
        "type": "assistant",
        "parent_tool_use_id": parent,
        "message": {"model": model, "content": content or [{"type": "text", "text": "ok"}]},
    }


def _trace(
    path,
    workspace,
    final_message,
    *,
    main=OPUS,
    sub=SONNET,
    starts=("Agent",),
    sub_lines=True,
    usage=None,
    extra=(),
):
    uses = [(name, f"toolu_{index}") for index, name in enumerate(starts)]
    lines = [{"type": "system", "subtype": "init", "cwd": str(workspace), "model": main}]
    lines.append(_assistant(main, tools=uses))
    if sub_lines:
        lines.extend(_assistant(sub, parent=use) for _, use in uses)
    lines.extend(extra)
    if usage is None:
        usage = {main: 0.5, HAIKU: 0.001, **({sub: 0.2} if starts else {})}
    result = {
        "type": "result", "subtype": "success", "duration_ms": 4000, "total_cost_usd": 0.701,
        "modelUsage": {model: {"costUSD": cost} for model, cost in usage.items()},
    }
    if final_message is not None:
        result["result"] = final_message
    # An earlier result, as when a background subagent finishes later.
    lines.append({**result, "duration_ms": 1, "result": "waiting"})
    lines.append(result)
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return path


def _eval_run(trace, **fields):
    return {
        "passed": True, "error": None, "aborted": False, "skippedPaidGraders": False,
        "costUsd": 0.75, "judgeCostUsd": 0.05, "tracePath": str(trace), **fields,
    }


def _respond(response, cases, **fields):
    response.write_text(json.dumps({
        "schemaVersion": 1, "claudeVersion": "2.1.358", "partial": False, "durationSeconds": 9,
        "cases": [{"name": name, "arms": {"with": runs}} for name, runs in cases.items()],
        **fields,
    }))


@pytest.fixture(scope="module")
def workspaces(tmp_path_factory):
    """Finished workspaces: a correct one per case, and faulty short-plan ones."""

    built = {}
    for key, case, fault in (
        *((case, case, None) for case in CASES),
        ("short-plan-faulty", "short-plan", "tie-ascending-id"),
    ):
        repo, reply = samples.build(case, tmp_path_factory.mktemp(key), fault=fault)
        built[key] = (repo, reply.read_text())
    return built


def _short(tmp_path, workspaces, name="trace", key="short-plan", reply=None, **options):
    repo, final = workspaces[key]
    return _trace(tmp_path / f"{name}.jsonl", repo, reply or final, **options)


# -- AC-01: modes are applied to the copy only ------------------------------------


def _patched(tmp_path, mode):
    """The three skills with the mode's patch applied, computed apart from sdd-eval."""

    work = tmp_path / f"expected-{mode}"
    for name in SKILLS:
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, work / name)
    if mode != "current":
        init_repo(work)
        git(work, "apply", str(ROOT / MODES_DIR / "modes" / f"{mode}.patch"))
    return {name: (work / name).read_text() for name in SKILLS}


def _digest(pack):
    return {
        name: hashlib.sha256((pack / name).read_bytes()).hexdigest()
        for name in git(pack, "ls-files").splitlines()
    }


@pytest.mark.parametrize("source", ["revision", "working-tree"])
@pytest.mark.parametrize("mode", MODES)
def test_each_mode_patches_only_the_copy(pack, fake_claude, tmp_path, mode, source):
    log, response = fake_claude
    _respond(response, {})
    before = _digest(pack)
    options = ["--working-tree"] if source == "working-tree" else []
    _mode_run(pack, "applied", mode, *options)

    (call,) = _eval_calls(log)
    assert call["skills"] == _patched(tmp_path, mode)
    changed = {name for name in SKILLS if call["skills"][name] != (ROOT / name).read_text()}
    assert changed == (set() if mode == "current" else set(SKILLS))
    assert _digest(pack) == before
    print(f"original checkout unchanged: {len(before)} files")


def _mismatched_revision(pack, monkeypatch):
    skill = pack / SKILLS[0]
    skill.write_text(skill.read_text().replace("- Claude Code:", "- Claude Code CLI:"))
    _commit(pack, "diverge")


def _temporary_directory_inside_a_repository(pack, monkeypatch):
    inside = pack.parent / "outer" / "tmp"
    inside.mkdir(parents=True)
    init_repo(inside.parent)
    monkeypatch.setenv("TMPDIR", str(inside))


def _missing_patch(pack, monkeypatch):
    (pack / MODES_DIR / "modes" / "main-default.patch").unlink()


def _patch_of_another_file(pack, monkeypatch):
    (pack / MODES_DIR / "modes" / "main-default.patch").write_text(
        "--- a/scripts/tool.py\n+++ b/scripts/tool.py\n@@ -1 +1 @@\n-kept\n+changed\n"
    )


@pytest.mark.parametrize(
    ("break_it", "reason"),
    [
        (_mismatched_revision, "patch does not apply"),
        (_temporary_directory_inside_a_repository, "unchanged"),
        (_missing_patch, "patch not found"),
        (_patch_of_another_file, "may change only"),
    ],
    ids=["mismatched-revision", "apply-changes-nothing", "missing-patch", "other-file"],
)
def test_a_patch_that_cannot_be_applied_stops_before_the_model(
    pack, fake_claude, monkeypatch, break_it, reason
):
    break_it(pack, monkeypatch)
    outcome = _mode_run(pack, "broken", "main-default")
    assert outcome.returncode == 2
    assert "main-default" in outcome.stderr and reason in outcome.stderr
    assert _eval_calls(fake_claude[0]) == []
    print(f"plugin eval calls: {len(_eval_calls(fake_claude[0]))}")
    assert not (pack / ".sdd" / "evals").exists()


def test_unknown_mode_is_refused(pack, fake_claude):
    outcome = _mode_run(pack, "unknown", "parallel")
    assert outcome.returncode == 2
    assert "parallel" in outcome.stderr and "invalid choice" in outcome.stderr
    assert _calls(fake_claude[0]) == []


@pytest.mark.parametrize(
    "options",
    [["--model", "opus"], ["--auto-html"], ["--case", "short-*"]],
    ids=["model", "auto-html", "case-glob"],
)
def test_options_that_conflict_with_a_mode_are_refused(pack, fake_claude, options):
    outcome = _mode_run(pack, "conflict", "current", *options)
    assert outcome.returncode == 2
    assert f"--execution-mode cannot be combined with {options[0]}" in outcome.stderr
    assert _calls(fake_claude[0]) == []
    assert not (pack / ".sdd" / "evals").exists()


# -- case selection -------------------------------------------------------------


def _add_probe(pack):
    probe = pack / MODES_DIR / "probe"
    probe.mkdir()
    (probe / "case.yaml").write_text("name: probe\n")
    (probe / "prompt.md").write_text("probe\n")


def test_cases_come_from_the_current_checkout_without_the_probe(pack, fake_claude):
    log, response = fake_claude
    _respond(response, {})
    _add_probe(pack)
    (pack / MODES_DIR / "cases" / "short-plan" / "uncommitted.md").write_text("current")
    _mode_run(pack, "all", "current")
    (call,) = _eval_calls(log)
    assert call["evals"] == CASES
    assert "evals/short-plan/uncommitted.md" in call["files"]
    assert "evals/short-plan/scaffold.sh" in call["files"]
    meta = _read(pack, "all", "meta.json")
    assert meta["cases"] == CASES and meta["caseNames"] is None


def test_the_probe_runs_only_when_named_and_is_judged_by_graders(
    pack, fake_claude, tmp_path, workspaces
):
    log, response = fake_claude
    _add_probe(pack)
    _respond(response, {"probe": [_eval_run(_short(tmp_path, workspaces))]})
    outcome = _mode_run(pack, "probe", "current", "--case-name", "probe")
    assert outcome.returncode == 0, outcome.stderr
    assert _eval_calls(log)[0]["evals"] == ["probe"]
    (record,) = _read(pack, "probe", "runs.json")["results"]
    assert (record["case"], record["verdict"], record["verdictSource"]) == (
        "probe", "pass", "graders-only",
    )


@pytest.mark.parametrize(
    ("names", "reason"),
    [
        (["probe"], "no such case"),
        (["ledger-new-plan"], "no such case"),
        (["../cases/short-plan"], "no such case"),
        (["short-plan", "short-plan"], "more than once"),
    ],
    ids=["missing-probe", "normal-eval", "path", "duplicate"],
)
def test_case_name_refusals(pack, fake_claude, names, reason):
    options = [item for name in names for item in ("--case-name", name)]
    outcome = _mode_run(pack, "refused", "current", *options)
    assert outcome.returncode == 2
    assert reason in outcome.stderr
    assert _calls(fake_claude[0]) == []
    assert not (pack / ".sdd" / "evals").exists()


def test_dry_run_prints_the_mode_command_and_creates_nothing(pack, fake_claude, tmp_path):
    outcome = _mode_run(pack, "preview", "main-default", "--dry-run")
    assert outcome.returncode == 0
    command, *names = outcome.stdout.splitlines()
    argv = shlex.split(command)
    assert argv[argv.index("--model") + 1] == "opus"
    assert argv[-5:] == ["--keep-temp", "--allow-tools", "Write", "Edit", "Bash"]
    assert names == CASES
    assert _calls(fake_claude[0]) == []
    assert not (pack / ".sdd" / "evals").exists()
    assert list((tmp_path / "private-tmp").iterdir()) == []


# -- AC-02: what is recorded ------------------------------------------------------


def test_meta_and_runs_record_the_conditions(
    pack, fake_claude, tmp_path, workspaces, monkeypatch
):
    log, response = fake_claude
    monkeypatch.setenv("CLAUDE_CODE_EFFORT_LEVEL", "medium")
    trace = _short(
        tmp_path, workspaces, starts=("Agent", "Task"),
        extra=[
            _assistant(SONNET, parent="toolu_0", tools=[("Agent", "toolu_nested")]),
            _assistant("<synthetic>"),
            {"type": "system", "subtype": "compact_boundary",
             "compact_metadata": {"trigger": "auto"}},
        ],
    )
    _respond(response, {"short-plan": [_eval_run(trace), _eval_run(trace)]})
    revision = git(pack, "rev-parse", "HEAD").strip()
    outcome = _run(
        pack, "run", "--label", "recorded", "--max-cost-usd", "5", "--runs", "2",
        "--execution-mode", "main-default", "--case-name", "short-plan",
    )
    assert outcome.returncode == 0, outcome.stderr

    meta = _read(pack, "recorded", "meta.json")
    print(f"meta.json: {json.dumps(meta, indent=2)}")
    expected = {
        "executionMode": "main-default", "revision": revision, "model": "opus",
        "subagentModel": "sonnet", "subagentEffort": "high", "subagentModelForce": True,
        "claudeCodeEffortLevel": "medium", "runs": 2, "claudeVersion": "2.1.358",
        "cases": ["short-plan"], "caseNames": ["short-plan"],
    }
    assert {name: meta[name] for name in expected} == expected
    assert len(meta["patchSha256"]) == len(meta["evaluatorSha256"]) == 64
    assert list(meta["caseSha256"]) == ["short-plan"]
    assert "--keep-temp" in meta["command"]

    document = _read(pack, "recorded", "runs.json")
    print(f"runs.json: {json.dumps(document, indent=2)}")
    header = {
        "executionMode": "main-default", "revision": revision, "claudeVersion": "2.1.358",
        "runsPerCase": 2, "cases": ["short-plan"], "partial": False,
        "requested": {"mainModel": "opus", "subagentModel": "sonnet", "subagentEffort": "high"},
    }
    assert {name: document[name] for name in header} == header
    assert [record["run"] for record in document["results"]] == [1, 2]
    record = document["results"][0]
    assert record == {
        "case": "short-plan", "run": 1, "verdict": "pass", "reasons": [],
        "verdictSource": "check+graders", "gradersPassed": True, "failedChecks": [],
        "durationMs": 4000, "implementationCostUsd": 0.7, "judgeCostUsd": 0.05,
        "subagentStarts": 3, "mainModels": [OPUS], "subagentModels": [SONNET],
        "subagentModelSource": "trace", "autoCompaction": True,
        "modelUsageCostUsd": {OPUS: 0.5, HAIKU: 0.001, SONNET: 0.2},
        "traceTotalCostUsd": 0.701, "traceResultLines": 2, "traceSkippedLines": 0,
        "evidence": "evidence/short-plan/run-1",
    }
    output = pack / ".sdd" / "evals" / "recorded"
    evidence = output / record["evidence"]
    assert (evidence / "trace.jsonl").read_bytes() == trace.read_bytes()
    assert (evidence / "workspace" / ".sdd" / "progress.md").is_file()
    assert (evidence / "workspace" / ".git").is_dir()
    assert json.loads((evidence / "check.json").read_text())["ok"] is True
    # Only what --keep-temp preserves is left behind.
    assert list((tmp_path / "private-tmp").iterdir()) == []


def test_the_environment_and_models_are_the_same_in_every_mode(pack, fake_claude):
    log, response = fake_claude
    _respond(response, {})
    for mode in MODES:
        _mode_run(pack, mode, mode)
    calls = _eval_calls(log)
    models = [call["args"][call["args"].index("--model") + 1] for call in calls]
    environments = [call["env"] for call in calls]
    print(f"--model: {models}\nenvironments: {json.dumps(environments)}")
    assert models == ["opus"] * 3
    assert environments == [SUBAGENT_ENV] * 3


@pytest.mark.parametrize(
    ("options", "verdict", "reason", "source"),
    [
        ({"sub": OPUS}, "unmeasured", "subagent model is not Sonnet", "trace"),
        ({"sub": HAIKU}, "unmeasured", "subagent model is not Sonnet", "trace"),
        ({"main": SONNET}, "unmeasured", "main model is not Opus", "trace"),
        ({"starts": ()}, "pass", None, None),
        ({"sub_lines": False}, "pass", None, "modelUsage"),
        (
            {"sub_lines": False, "usage": {OPUS: 0.5, HAIKU: 0.1}},
            "unmeasured", "cannot confirm the subagent model", None,
        ),
        ({"usage": {OPUS: 0.5, SONNET: 0.2, HAIKU: 0.1}}, "pass", None, "trace"),
    ],
    ids=[
        "subagent-opus", "subagent-haiku", "main-sonnet", "no-subagent", "model-usage-fallback",
        "model-usage-without-sonnet", "background-haiku",
    ],
)
def test_the_models_decide_whether_a_run_is_measured(
    pack, fake_claude, tmp_path, workspaces, options, verdict, reason, source
):
    _respond(fake_claude[1], {"short-plan": [_eval_run(_short(tmp_path, workspaces, **options))]})
    outcome = _mode_run(pack, "models", "current", "--case-name", "short-plan")
    (record,) = _read(pack, "models", "runs.json")["results"]
    assert record["verdict"] == verdict
    assert record["subagentModelSource"] == source
    assert outcome.returncode == (0 if verdict == "pass" else 2)
    if reason:
        assert reason in "; ".join(record["reasons"])


@pytest.mark.parametrize(
    ("fields", "options", "reason"),
    [
        ({"error": "timed out"}, {}, "run error: timed out"),
        ({"aborted": True}, {}, "run aborted"),
        ({"skippedPaidGraders": True}, {}, "graders were skipped"),
        ({"passed": None}, {}, "passed flag"),
        ({"costUsd": None}, {}, "costUsd"),
        ({"tracePath": None}, {}, "no tracePath"),
        ({"tracePath": "/nonexistent/trace.jsonl"}, {}, "cannot read the trace"),
        ({}, {"workspace": "/nonexistent/workspace"}, "cannot read the workspace"),
        ({}, {"reply": None}, "no final reply"),
        ({}, {"reply": "Stopped: HOST_SUBAGENT_UNAVAILABLE"}, "HOST_SUBAGENT_UNAVAILABLE"),
    ],
    ids=[
        "error", "aborted", "skipped-judge", "no-verdict", "no-cost", "no-trace-path",
        "missing-trace", "missing-workspace", "no-reply", "host-unavailable",
    ],
)
def test_a_run_that_cannot_be_judged_is_unmeasured(
    pack, fake_claude, tmp_path, workspaces, fields, options, reason
):
    repo, final = workspaces["short-plan"]
    trace = _trace(
        tmp_path / "trace.jsonl", options.get("workspace", repo), options.get("reply", final)
    )
    if options.get("reply", final) is None:
        # Drop the earlier result line's reply as well.
        trace.write_text(trace.read_text().replace(', "result": "waiting"', ""))
    _respond(fake_claude[1], {"short-plan": [_eval_run(trace, **fields)]})
    outcome = _mode_run(pack, "unjudged", "current", "--case-name", "short-plan")
    assert outcome.returncode == 2
    (record,) = _read(pack, "unjudged", "runs.json")["results"]
    assert record["verdict"] == "unmeasured"
    assert reason in "; ".join(record["reasons"])


def test_a_check_that_cannot_run_is_unmeasured_not_failed(
    pack, fake_claude, tmp_path, workspaces
):
    (pack / MODES_DIR / "cases" / "short-plan" / "scaffold.sh").write_text("exit 1\n")
    _respond(fake_claude[1], {"short-plan": [_eval_run(_short(tmp_path, workspaces))]})
    outcome = _mode_run(pack, "broken-check", "current", "--case-name", "short-plan")
    assert outcome.returncode == 2
    (record,) = _read(pack, "broken-check", "runs.json")["results"]
    assert record["verdict"] == "unmeasured" and record["failedChecks"] == []
    assert "the check could not run (exit 2)" in record["reasons"][0]


def test_runs_that_never_happened_are_recorded_as_unmeasured(
    pack, fake_claude, tmp_path, workspaces, monkeypatch
):
    _respond(
        fake_claude[1], {"short-plan": [_eval_run(_short(tmp_path, workspaces))]},
        partial=True, partialReason="cost_ceiling",
    )
    monkeypatch.setenv("FAKE_CLAUDE_EXIT", "2")
    outcome = _run(
        pack, "run", "--label", "cut", "--max-cost-usd", "1", "--runs", "2",
        "--execution-mode", "current",
    )
    assert outcome.returncode == 2
    document = _read(pack, "cut", "runs.json")
    assert document["partial"] is True and document["partialReason"] == "cost_ceiling"
    verdicts = [(r["case"], r["run"], r["verdict"]) for r in document["results"]]
    assert verdicts == [
        (case, number, "pass" if (case, number) == ("short-plan", 1) else "unmeasured")
        for case in CASES for number in (1, 2)
    ]
    assert all(
        "cost_ceiling" in r["reasons"][0]
        for r in document["results"] if r["verdict"] == "unmeasured"
    )


def test_a_missing_result_still_records_the_planned_runs(pack, fake_claude, monkeypatch):
    monkeypatch.setenv("FAKE_CLAUDE_EXIT", "1")
    outcome = _mode_run(pack, "lost", "current")
    assert outcome.returncode == 2
    document = _read(pack, "lost", "runs.json")
    assert [r["verdict"] for r in document["results"]] == ["unmeasured"] * 3
    assert _read(pack, "lost", "meta.json")["partial"] is None


# -- AC-04, AC-15, AC-16: what the patches may change -------------------------------


def _sections(text):
    """The front matter and intro under "", then each ``##`` section by heading."""

    sections = {"": []}
    heading = ""
    for line in text.splitlines(keepends=True):
        if line.startswith("## "):
            heading = line.strip()
        sections.setdefault(heading, []).append(line)
    return {name: "".join(lines) for name, lines in sections.items()}


def _steps(loop):
    return loop[loop.index("\n5. ") : loop.index("\n## ") if "\n## " in loop else len(loop)]


@pytest.mark.parametrize("mode", PATCHED)
def test_the_patch_changes_only_who_implements(tmp_path, mode):
    original = _sections((ROOT / SKILLS[0]).read_text())
    patched = _sections(_patched(tmp_path, mode)[SKILLS[0]])
    assert set(patched) - set(original) == {SHARED_HEADING}
    assert set(original) - set(patched) == set()
    for heading in ("## Approved documents", "## Preconditions", "## Workspace",
                    "## Branch baseline", "## Controller stops", "## Close"):
        assert patched[heading] == original[heading], heading
        print(f"identical: {heading}")
    assert _steps(patched["## Loop"]) == _steps(original["## Loop"])
    assert "Task N: complete (commits <base7>..<head7>)" in _steps(patched["## Loop"])
    print(f"identical Loop steps 5-7:{_steps(patched['## Loop'])}")

    def changed_lines(heading):
        return [line for line in original[heading].splitlines()
                if line not in patched[heading].splitlines()]

    # Intro: only the description. Loop: only step 3.
    assert [line.split(":")[0] for line in changed_lines("")] == ["description"]
    assert [line[:2] for line in changed_lines("## Loop")] == ["3."]
    assert [line[:14] for line in changed_lines("## Host")] == ["- Claude Code:", "- If the host "]


def test_both_patches_share_the_main_session_procedure_word_for_word(tmp_path):
    main, sub = (
        _sections(_patched(tmp_path, mode)[SKILLS[0]])[SHARED_HEADING] for mode in PATCHED
    )
    assert main == sub
    for needed in (
        "task-brief", "canonical spec", "`Global Constraints`", "`Shared specification`",
        "`Your Job`", "`Judgment`", "`Report`", ".sdd/reports/task-N-report.md", "Ruling:",
    ):
        assert needed in main, needed
    print(main)


@pytest.mark.parametrize("mode", PATCHED)
def test_other_hosts_keep_a_subagent_for_every_task(tmp_path, mode):
    patched = _patched(tmp_path, mode)
    host = _sections(patched[SKILLS[0]])["## Host"]
    assert "- Cursor: Task tool, fresh subagent, no inherited chat.\n" in host
    assert "stop with `HOST_SUBAGENT_UNAVAILABLE`" in host
    assert (
        "On hosts other than Claude Code, every Task requires a subagent "
        "and the controller session does not implement." in host
    )
    for name, text in patched.items():
        original = (ROOT / name).read_text().splitlines()
        # Set aside what is scoped by its place: the Claude Code bullet with its
        # indented lines, and the section named for Claude Code.
        outside = re.sub(r"(?m)^- Claude Code:.*\n(?:  .*\n)*", "", text)
        outside = re.sub(rf"(?ms)^{re.escape(SHARED_HEADING)}\n.*?(?=^## )", "", outside)
        added = [line for line in outside.splitlines() if line not in original]
        permissions = [
            line for line in added if "main session" in line or "The exception" in line
        ]
        assert permissions, name
        for line in permissions:
            assert "Claude Code" in line, f"{name}: {line}"
            print(f"{name}: {line}")


# -- AC-06: the evaluated AI cannot see the evaluator ------------------------------


@pytest.mark.parametrize("source", ["revision", "working-tree"])
def test_the_copy_holds_no_evaluation_material(pack, fake_claude, source):
    log, response = fake_claude
    _respond(response, {})
    options = ["--working-tree"] if source == "working-tree" else []
    _mode_run(pack, "hidden", "subagent-default", *options)
    files = _eval_calls(log)[0]["files"]
    print("\n".join(files))
    for prefix in ("docs/evaluations/", "tests/", "docs/sdd/specs/", "docs/sdd/plans/", ".sdd/"):
        assert not [name for name in files if name.startswith(prefix)], prefix
    hidden = {path.name for path in (ROOT / MODES_DIR / "evaluator").glob("*.py")}
    assert not [name for name in files if Path(name).name in hidden or name.endswith(".patch")]
    assert "scripts/tool.py" in files and "docs/formats/context.md" in files


def test_correct_and_faulty_workspaces_become_pass_and_fail(
    pack, fake_claude, tmp_path, workspaces
):
    runs = {
        case: [_eval_run(_trace(tmp_path / f"{case}.jsonl", *workspaces[case]))] for case in CASES
    }
    runs["short-plan"].append(
        _eval_run(_short(tmp_path, workspaces, name="faulty", key="short-plan-faulty"))
    )
    runs["long-plan"].append(
        _eval_run(_trace(tmp_path / "graded.jsonl", *workspaces["long-plan"]), passed=False)
    )
    _respond(fake_claude[1], runs)
    outcome = _run(
        pack, "run", "--label", "scored", "--max-cost-usd", "5", "--runs", "1",
        "--execution-mode", "current",
    )
    assert outcome.returncode == 1, outcome.stderr
    results = _read(pack, "scored", "runs.json")["results"]
    assert [(r["case"], r["run"], r["verdict"], r["failedChecks"]) for r in results] == [
        ("long-plan", 1, "pass", []),
        ("long-plan", 2, "fail", ["plugin-eval-graders"]),
        ("short-plan", 1, "pass", []),
        ("short-plan", 2, "fail", ["listing-order", "export-order"]),
        ("stop-plan", 1, "pass", []),
    ]


# -- AC-07: without a mode nothing changes -----------------------------------------


def test_without_a_mode_the_command_and_the_evals_are_as_before(pack, fake_claude):
    log, response = fake_claude
    preview = _run(pack, "run", "--label", "plain", "--max-cost-usd", "1", "--dry-run")
    output = pack / ".sdd" / "evals" / "plain"
    assert shlex.split(preview.stdout)[1:] == [
        "plugin", "eval", "<pack-copy>", "--scaffold", "--ablation", "none", "--no-publish",
        "--trust-plugin", "--runs", "3", "--model", "claude-sonnet-5-5", "--max-cost-usd", "1",
        "-j", "1", "--json", str(output / "result.json"), "--output-dir", str(output / "raw"),
        "--allow-tools", "Write", "Edit", "Bash",
    ]
    assert len(preview.stdout.splitlines()) == 1

    _respond(response, {"example": [{"passed": True, "costUsd": 0.1, "error": None}]})
    outcome = _run(pack, "run", "--label", "plain", "--max-cost-usd", "1")
    assert outcome.returncode == 0, outcome.stderr
    (call,) = _eval_calls(log)
    expected = sorted(path.name for path in (ROOT / "evals").iterdir())
    print(f"evals in the copy: {call['evals']}")
    assert call["evals"] == expected
    assert not set(call["evals"]) & {*CASES, "probe"}
    assert call["env"] == dict.fromkeys(SUBAGENT_ENV, "users-own-value")
    assert "docs/evaluations/example.md" in call["files"]
    assert not (output / "runs.json").exists()
    assert set(_read(pack, "plain", "meta.json")) == {
        "label", "revision", "workingTree", "model", "claudeVersion", "runs", "maxCostUsd",
        "startedAt", "partial", "exitCode", "caseFilter", "caseNames", "autoHtml", "command",
    }
