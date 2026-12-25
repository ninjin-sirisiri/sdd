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
# The evaluated revision's skills, which the patches are written against. The pack has
# since adopted main-default, so the patches no longer fit skills/. The files are
# stored because a shallow clone does not hold that revision.
EVALUATED = ROOT / MODES_DIR / "base"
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

sys.path.insert(0, str(ROOT / "scripts"))
from sddlib import eval_modes  # noqa: E402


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
    if args[:2] == ["plugin", "eval"] and "FAKE_CLAUDE_SPEND" in os.environ:
        import signal, time
        signal.signal(signal.SIGINT, lambda *_: sys.exit(2))
        session = Path(os.environ["TMPDIR"], "claude-eval-fake", "config", "projects", "s.jsonl")
        session.parent.mkdir(parents=True)
        usage = {"output_tokens": 300000}
        session.write_text(json.dumps({"message": {"id": "m", "model": "opus", "usage": usage}}))
        time.sleep(60)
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
    """A pack checkout holding the evaluated skills, and this checkout's evals and mode
    material."""

    repo = tmp_path / "pack"
    repo.mkdir()
    init_repo(repo)
    ignore = shutil.ignore_patterns("__pycache__")
    for directory in ("skills", "evals", str(MODES_DIR)):
        shutil.copytree(ROOT / directory, repo / directory, ignore=ignore)
    shutil.copytree(EVALUATED / "skills", repo / "skills", dirs_exist_ok=True)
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


# The tests' own temporary directory is usually under /tmp, which a mode run refuses.
# This starts the real script with another list of refused directories.
LAUNCHER = """
import runpy, sys
sys.dont_write_bytecode = True
script, denied = sys.argv[1], sys.argv[2]
sys.argv = [script, *sys.argv[3:]]
sys.path.insert(0, script.rpartition("/")[0])
from sddlib import eval_modes
eval_modes.WRITE_DENIED = (denied,)
runpy.run_path(script, run_name="__main__")
"""


def _run(pack, *args, denied="/nonexistent"):
    command = [sys.executable, "-c", LAUNCHER, str(SCRIPT), denied, *args]
    outcome = subprocess.run(command, cwd=pack, capture_output=True, text=True)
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
    lines = [{
        "type": "system", "subtype": "init", "cwd": str(workspace), "model": main,
        "written_at": "2026-12-25T04:56:00.000Z",
    }]
    lines.append(_assistant(main, tools=uses))
    if sub_lines:
        lines.extend(_assistant(sub, parent=use) for _, use in uses)
    lines.extend(extra)
    if usage is None:
        usage = {main: 0.5, HAIKU: 0.001, **({sub: 0.2} if starts else {})}
    result = {
        "type": "result", "subtype": "success", "duration_ms": 173, "total_cost_usd": 0.701,
        "written_at": "2026-12-25T04:56:04.000Z",
        "modelUsage": {model: {"costUSD": cost} for model, cost in usage.items()},
    }
    if final_message is not None:
        result["result"] = final_message
    # As when a background subagent finishes later: a second init and result, and
    # neither duration_ms holds the wait between them.
    lines.append({
        **result, "duration_ms": 933, "result": "waiting",
        "written_at": "2026-12-25T04:56:01.000Z",
    })
    lines.append({**lines[0], "written_at": "2026-12-25T04:56:03.900Z"})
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
        shutil.copy(EVALUATED / name, work / name)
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
    changed = {name for name in SKILLS if call["skills"][name] != (EVALUATED / name).read_text()}
    assert changed == (set() if mode == "current" else set(SKILLS))
    assert _digest(pack) == before
    print(f"original checkout unchanged: {len(before)} files")


def _blob_id(content):
    return hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()


@pytest.mark.parametrize("mode", PATCHED)
def test_the_stored_skills_are_the_ones_each_patch_was_made_from(tmp_path, mode):
    patch = (ROOT / MODES_DIR / "modes" / f"{mode}.patch").read_text()
    ids = re.findall(r"(?m)^diff --git a/(\S+) .*\nindex ([0-9a-f]+)\.\.([0-9a-f]+)", patch)
    assert {name for name, _, _ in ids} == set(SKILLS)
    patched = _patched(tmp_path, mode)
    for name, before, after in ids:
        assert _blob_id((EVALUATED / name).read_bytes()).startswith(before), name
        assert _blob_id(patched[name].encode()).startswith(after), name


def test_after_the_adoption_the_modes_need_the_evaluated_revision(
    pack, fake_claude, tmp_path
):
    log, response = fake_claude
    _respond(response, {})
    evaluated = git(pack, "rev-parse", "HEAD").strip()
    for name in SKILLS:
        shutil.copy(ROOT / name, pack / name)
    _commit(pack, "adopt")

    outcome = _mode_run(pack, "head", "main-default")
    assert outcome.returncode == 2 and "cannot be applied" in outcome.stderr
    assert _eval_calls(log) == []

    for mode in MODES:
        _mode_run(pack, f"evaluated-{mode}", mode, "--revision", evaluated)
        assert _eval_calls(log)[-1]["skills"] == _patched(tmp_path / mode, mode)
    # On the adopted revision, current is what the pack does now.
    _mode_run(pack, "head-current", "current")
    assert _eval_calls(log)[-1]["skills"] == {
        name: (ROOT / name).read_text() for name in SKILLS
    }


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


# -- the temporary directory -----------------------------------------------------


@pytest.mark.parametrize("through_link", [False, True], ids=["inside", "symlink"])
def test_a_temporary_directory_without_write_access_is_refused(
    pack, fake_claude, tmp_path, monkeypatch, through_link
):
    denied = tmp_path / "denied"
    (denied / "inner").mkdir(parents=True)
    temporary = denied / "inner"
    if through_link:
        temporary = tmp_path / "link"
        temporary.symlink_to(denied / "inner")
    monkeypatch.setenv("TMPDIR", str(temporary))
    options = ("run", "--label", "refused", "--max-cost-usd", "5", "--execution-mode", "current")
    outcome = _run(pack, *options, denied=str(denied))
    assert outcome.returncode == 2
    assert "denies writes; set TMPDIR to an existing directory outside" in outcome.stderr
    assert _calls(fake_claude[0]) == []
    assert not (pack / ".sdd" / "evals").exists()
    # The command can still be looked at.
    assert _run(pack, *options, "--dry-run", denied=str(denied)).returncode == 0


def test_the_refused_directories_are_the_ones_the_sandbox_denies():
    assert eval_modes.WRITE_DENIED == ("/tmp", "/var/tmp", "/dev/shm")


# -- stopping at the cost limit ---------------------------------------------------


def test_a_run_stopped_for_its_cost_is_unmeasured_with_that_reason(
    pack, fake_claude, tmp_path, monkeypatch, workspaces
):
    monkeypatch.setenv("FAKE_CLAUDE_SPEND", "1")
    interrupted = _eval_run(_short(tmp_path, workspaces), error="interrupted", passed=False)
    _respond(fake_claude[1], {"short-plan": [interrupted]}, partial=True)
    outcome = _mode_run(pack, "stopped", "current", "--case-name", "short-plan")
    assert outcome.returncode == 2, outcome.stderr
    document = _read(pack, "stopped", "runs.json")
    assert document["costWatch"]["stopAtUsd"] == 4.5
    assert document["costWatch"]["estimatedUsd"] == 6.0
    (record,) = document["results"]
    assert record["verdict"] == "unmeasured"
    assert "stopped by the cost watcher: an estimated 6.0000 USD" in record["reasons"][0]


# -- case selection -------------------------------------------------------------


def _add_probe(pack):
    """Put a small fake in place of the real probe."""
    probe = pack / MODES_DIR / "probe"
    shutil.rmtree(probe)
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
    shutil.rmtree(pack / MODES_DIR / "probe")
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


def test_a_trace_without_times_is_unmeasured(pack, fake_claude, tmp_path, workspaces):
    trace = _short(tmp_path, workspaces)
    trace.write_text(trace.read_text().replace('"written_at"', '"other"'))
    _respond(fake_claude[1], {"short-plan": [_eval_run(trace)]})
    outcome = _mode_run(pack, "no-times", "current", "--case-name", "short-plan")
    assert outcome.returncode == 2
    (record,) = _read(pack, "no-times", "runs.json")["results"]
    # The duration_ms of the result lines must not stand in for the whole run.
    assert record["durationMs"] is None
    assert "no usable times" in "; ".join(record["reasons"])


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
    original = _sections((EVALUATED / SKILLS[0]).read_text())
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
        original = (EVALUATED / name).read_text().splitlines()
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


# -- compare-modes: saved results, in the shape that a mode run writes -------------

COMPARED = ["long-plan", "short-plan"]


def _records(case, seconds=(100, 110, 120), costs=(0.5, 0.6, 0.7), verdicts=None, starts=2,
             main=OPUS, sub=SONNET):
    verdicts = verdicts or ["pass"] * len(seconds)
    return [
        {
            "case": case, "run": number, "verdict": verdict, "reasons": [],
            "durationMs": second * 1000, "implementationCostUsd": cost, "judgeCostUsd": 0.05,
            "subagentStarts": starts, "mainModels": [main],
            "subagentModels": [sub] if starts else [],
        }
        for number, (verdict, second, cost) in enumerate(zip(verdicts, seconds, costs), 1)
    ]


def _cases(**changes):
    """Both compared cases; ``long_plan={...}`` changes the arguments of one."""

    defaults = {
        "long-plan": {"seconds": (1000, 1100, 1200), "costs": (3, 3.5, 4), "starts": 6},
        "short-plan": {},
    }
    return {
        case: _records(case, **{**options, **changes.get(case.replace("-", "_"), {})})
        for case, options in defaults.items()
    }


def _save(checkout, label, mode, cases=None, *, hour=1, meta=(), doc=()):
    cases = _cases() if cases is None else cases
    names = sorted(cases)
    saved = {
        "label": label, "revision": "a" * 40, "workingTree": False, "model": "opus",
        "claudeVersion": "2.1.358", "runs": len(cases[names[0]]), "partial": False,
        "startedAt": f"2026-12-25T{hour:02d}:00:00+00:00",
        "executionMode": mode, "cases": names,
        "patchSha256": None if mode == "current" else f"patch-{mode}",
        "caseSha256": {name: f"sha-{name}" for name in names},
        "evaluatorSha256": "sha-evaluator", "subagentModel": "sonnet",
        "subagentModelForce": True, "subagentEffort": "high", "claudeCodeEffortLevel": None,
        **dict(meta),
    }
    document = {
        "schemaVersion": 1, "label": label, "executionMode": mode,
        "revision": saved["revision"], "claudeVersion": saved["claudeVersion"],
        "runsPerCase": saved["runs"], "cases": names, "partial": saved["partial"],
        "results": [record for name in names for record in cases[name]],
        **dict(doc),
    }
    directory = checkout / ".sdd" / "evals" / label
    directory.mkdir(parents=True)
    (directory / "meta.json").write_text(json.dumps(saved))
    (directory / "runs.json").write_text(json.dumps(document))


@pytest.fixture
def checkout(tmp_path):
    directory = tmp_path / "checkout"
    directory.mkdir()
    return directory


def _compare_modes(checkout, *labels):
    return _run(checkout, "compare-modes", *labels)


def _section(text, heading):
    start = text.index(f"\n### {heading}\n")
    end = text.find("\n### ", start + 1)
    return text[start : end if end > 0 else len(text)]


def _row(section, mode):
    (row,) = [line for line in section.splitlines() if line.startswith(f"| {mode} |")]
    return [cell.strip() for cell in row.strip("|").split("|")]


def _verdict(text, mode):
    (line,) = [
        line for line in _section(text, "判定").splitlines() if line.startswith(f"- {mode}: ")
    ]
    return line.removeprefix(f"- {mode}: ")


def _refused(outcome, *needed):
    assert outcome.returncode == 2, outcome.stdout
    assert outcome.stdout == ""
    for text in needed:
        assert text in outcome.stderr, text


# -- AC-03: the table and the refusals ---------------------------------------------


def test_compare_modes_lines_up_passes_time_and_cost(checkout, fake_claude):
    _save(checkout, "base", "current")
    _save(checkout, "main", "main-default", _cases(
        # Short: time lies below, cost overlaps. Long: time only touches, cost lies above.
        short_plan={"seconds": (60, 70, 80), "costs": (0.65, 0.7, 0.9), "starts": 0},
        long_plan={"seconds": (1300, 1200, 1250), "costs": (6, 5, 5.5), "starts": 1},
    ))
    outcome = _compare_modes(checkout, "base", "main")
    assert outcome.returncode == 0, outcome.stderr
    text = outcome.stdout
    assert text.startswith("## 方式の比較\n")
    for absent in ("変更前後", "悪化の疑い", "おすすめ", "推奨", "順位"):
        assert absent not in text, absent
    assert "implementationCostUsd" in text and "AI 採点の費用を含まない" in text
    assert f"- メイン: {OPUS}（指定 opus）、担当 AI: {SONNET}（指定 sonnet、effort high）" in text

    short = _section(text, "short-plan")
    assert _row(short, "current") == [
        "current", "3/3", "0", "110.0（100.0〜120.0）", "0.6000（0.5000〜0.7000）",
        "2, 2, 2", "基準", "基準",
    ]
    assert _row(short, "main-default") == [
        "main-default", "3/3", "0", "70.0（60.0〜80.0）", "0.7000（0.6500〜0.9000）",
        "0, 0, 0", "-36.4%（減少）", "差は不明",
    ]
    long = _section(text, "long-plan")
    assert _row(long, "main-default") == [
        "main-default", "3/3", "0", "1250.0（1200.0〜1300.0）", "5.5000（5.0000〜6.0000）",
        "1, 1, 1", "差は不明", "+57.1%（増加）",
    ]
    # Sums of the medians, with the sums of the minimums and maximums as the range.
    total = _section(text, "全課題の合計")
    assert _row(total, "current") == [
        "current", "6/6", "0", "1210.0（1100.0〜1320.0）", "4.1000（3.5000〜4.7000）",
        "24", "基準", "基準",
    ]
    assert _row(total, "main-default") == [
        "main-default", "6/6", "0", "1320.0（1260.0〜1380.0）", "6.2000（5.6500〜6.9000）",
        "3", "差は不明", "+51.2%（増加）",
    ]


def test_compare_modes_reads_what_a_mode_run_saves(
    pack, fake_claude, tmp_path, workspaces
):
    for mode in MODES:
        _respond(fake_claude[1], {"short-plan": [_eval_run(_short(tmp_path, workspaces))]})
        run = _mode_run(pack, f"e2e-{mode}", mode, "--case-name", "short-plan")
        assert run.returncode == 0, run.stderr
    outcome = _compare_modes(pack, *(f"e2e-{mode}" for mode in MODES))
    assert outcome.returncode == 0, outcome.stderr
    short = _section(outcome.stdout, "short-plan")
    for mode in MODES[1:]:
        assert _row(short, mode) == [
            mode, "1/1", "0", "4.0（4.0〜4.0）", "0.7000（0.7000〜0.7000）", "1",
            "差は不明", "差は不明",
        ]
    assert "各課題1回の結果" in outcome.stdout


def _change_runs(cases):
    return {name: runs[:2] for name, runs in cases.items()}


@pytest.mark.parametrize(
    ("change", "needed"),
    [
        ({"meta": {"revision": "b" * 40}}, ["revision: ", "a" * 40, "b" * 40]),
        ({"meta": {"claudeVersion": "2.1.999"}}, ["claudeVersion: ", "2.1.358", "2.1.999"]),
        ({"meta": {"model": "fable"}}, ["model: ", "base=opus", "other=fable"]),
        ({"meta": {"subagentModel": "haiku"}}, ["subagentModel: ", "sonnet", "haiku"]),
        ({"meta": {"subagentEffort": "low"}}, ["subagentEffort: ", "high", "low"]),
        ({"meta": {"subagentModelForce": False}}, ["subagentModelForce: ", "True", "False"]),
        (
            {"meta": {"claudeCodeEffortLevel": "max"}},
            ["claudeCodeEffortLevel: ", "未設定", "max"],
        ),
        (
            {"meta": {"evaluatorSha256": "changed"}},
            ["evaluatorSha256: ", "sha-evaluator", "changed"],
        ),
        (
            {"meta": {"caseSha256": {"long-plan": "sha-long-plan", "short-plan": "changed"}}},
            ["caseSha256（short-plan）: ", "sha-short-plan", "changed"],
        ),
        (
            {"cases": {"short-plan": _records("short-plan")}},
            ["cases: ", "current=[long-plan, short-plan]", "main-default=[short-plan]"],
        ),
        ({"cases": _change_runs(_cases())}, ["runs: ", "base=3", "other=2"]),
        (
            {"cases": _cases(short_plan={"main": "claude-opus-other"})},
            ["mainModels: ", OPUS, "claude-opus-other"],
        ),
        (
            {"cases": _cases(short_plan={"sub": "claude-sonnet-other"})},
            ["subagentModels: ", SONNET, "claude-sonnet-other"],
        ),
        ({"meta": {"partial": True}}, ["partial: other", "meta.json=True"]),
        ({"meta": {"partial": None}}, ["partial: other", "meta.json=None"]),
        ({"doc": {"partial": True}}, ["partial: other", "runs.json=True"]),
        ({"meta": {"workingTree": True}}, ["workingTree: other"]),
    ],
    ids=[
        "revision", "version", "main-model", "subagent-model", "effort", "model-force",
        "effort-level", "evaluator", "case", "case-set", "runs", "used-main", "used-subagent",
        "partial", "partial-unknown", "partial-in-runs", "working-tree",
    ],
)
def test_compare_modes_refuses_a_differing_condition(checkout, fake_claude, change, needed):
    _save(checkout, "base", "current")
    _save(checkout, "other", "main-default", **change)
    _refused(_compare_modes(checkout, "base", "other"), "比較できません", *needed)


def test_two_working_tree_results_are_not_the_same_pack(checkout, fake_claude):
    working = {"revision": "working-tree", "workingTree": True}
    _save(checkout, "base", "current", meta=working)
    _save(checkout, "other", "main-default", meta=working)
    _refused(_compare_modes(checkout, "base", "other"), "workingTree: base", "workingTree: other")


def test_runs_without_a_subagent_count_as_the_requested_model(checkout, fake_claude):
    _save(checkout, "base", "current")
    _save(checkout, "main", "main-default", _cases(
        short_plan={"starts": 0}, long_plan={"starts": 0},
    ))
    outcome = _compare_modes(checkout, "base", "main")
    assert outcome.returncode == 0, outcome.stderr


def test_an_unmeasured_run_on_a_wrong_model_does_not_block(checkout, fake_claude):
    _save(checkout, "base", "current")
    cases = _cases(short_plan={"verdicts": ["pass", "pass", "unmeasured"]})
    cases["short-plan"][2]["mainModels"] = ["claude-sonnet-other"]
    _save(checkout, "main", "main-default", cases)
    outcome = _compare_modes(checkout, "base", "main")
    assert outcome.returncode == 0, outcome.stderr
    assert _verdict(outcome.stdout, "main-default").startswith("候補外（未測定）")


@pytest.mark.parametrize(
    ("labels", "needed"),
    [
        (["base"], "executionMode: "),
        (["main", "sub"], "executionMode: "),
        (["base", "base", "main"], "同じ名前を2回指定した: base"),
        (["base", "plain"], "plain: 方式の結果ではない"),
        (["base", "absent"], "absent"),
        (["base", "odd"], "odd: runs.json の short-plan の回数"),
    ],
    ids=["one-mode", "no-current", "repeated", "not-a-mode", "missing", "malformed"],
)
def test_compare_modes_refuses_the_wrong_labels(checkout, fake_claude, labels, needed):
    _save(checkout, "base", "current")
    _save(checkout, "main", "main-default")
    _save(checkout, "sub", "subagent-default")
    _save(checkout, "plain", "current", meta={"executionMode": None})
    short = _cases()
    short["short-plan"] = short["short-plan"][:2]
    _save(checkout, "odd", "main-default", short)
    _refused(_compare_modes(checkout, *labels), needed)


@pytest.mark.parametrize("order", [("mode", "plain"), ("plain", "mode")])
def test_compare_refuses_mode_results(checkout, fake_claude, order):
    _save(checkout, "mode", "main-default")
    plain = checkout / ".sdd" / "evals" / "plain"
    plain.mkdir()
    (plain / "meta.json").write_text(json.dumps({
        "revision": "a" * 40, "model": "opus", "claudeVersion": "2.1.358", "runs": 1,
        "partial": False,
    }))
    (plain / "result.json").write_text(json.dumps({
        "partial": False,
        "cases": [{"name": "x", "arms": {"with": [{"passed": True, "costUsd": 1}]}}],
    }))
    _refused(_run(checkout, "compare", *order), "mode is an execution-mode", "compare-modes")


# -- AC-12: who stays a candidate ---------------------------------------------------


def test_one_pass_fewer_in_one_case_excludes_a_mode(checkout, fake_claude):
    _save(checkout, "base", "current")
    _save(checkout, "main", "main-default", _cases(
        short_plan={"verdicts": ["pass", "fail", "pass"], "seconds": (10, 11, 12)},
        long_plan={"seconds": (10, 11, 12)},
    ))
    _save(checkout, "sub", "subagent-default")
    outcome = _compare_modes(checkout, "base", "main", "sub")
    assert outcome.returncode == 0, outcome.stderr
    assert _verdict(outcome.stdout, "main-default") == (
        "候補外（合格が current より少ない課題: short-plan）"
    )
    assert _verdict(outcome.stdout, "subagent-default").startswith("候補外ではない")
    assert _row(_section(outcome.stdout, "short-plan"), "main-default")[1] == "2/3"


def test_an_unmeasured_run_keeps_a_mode_from_being_a_candidate(checkout, fake_claude):
    _save(checkout, "base", "current")
    _save(checkout, "main", "main-default", _cases(
        # The unmeasured run's time and cost must not enter the statistics.
        short_plan={
            "verdicts": ["pass", "pass", "unmeasured"], "seconds": (10, 12, 9999),
            "costs": (0.1, 0.2, 99),
        },
    ))
    outcome = _compare_modes(checkout, "base", "main")
    assert outcome.returncode == 0, outcome.stderr
    assert _verdict(outcome.stdout, "main-default") == (
        "候補外（未測定）（未測定の回がある課題: short-plan）"
    )
    assert _row(_section(outcome.stdout, "short-plan"), "main-default")[1:] == [
        "2/3", "1", "11.0（10.0〜12.0）", "0.1500（0.1000〜0.2000）", "2, 2",
        "比べられない", "比べられない",
    ]
    assert _row(_section(outcome.stdout, "全課題の合計"), "main-default")[-2:] == [
        "比べられない", "比べられない",
    ]


def test_a_case_without_a_measured_run_has_no_statistics(checkout, fake_claude):
    _save(checkout, "base", "current")
    _save(checkout, "main", "main-default", _cases(
        short_plan={"verdicts": ["unmeasured"] * 3},
    ))
    outcome = _compare_modes(checkout, "base", "main")
    assert outcome.returncode == 0, outcome.stderr
    for heading in ("short-plan", "全課題の合計"):
        assert _row(_section(outcome.stdout, heading), "main-default")[3:5] == ["—", "—"]


def test_an_unmeasured_current_case_cannot_be_compared(checkout, fake_claude):
    _save(checkout, "base", "current", _cases(
        short_plan={"verdicts": ["pass", "pass", "unmeasured"]},
    ))
    _save(checkout, "main", "main-default", _cases(
        short_plan={"verdicts": ["fail"] * 3, "seconds": (1, 2, 3)},
    ))
    outcome = _compare_modes(checkout, "base", "main")
    assert outcome.returncode == 0, outcome.stderr
    assert "比べられない: short-plan は current に未測定の回がある" in outcome.stdout
    assert _verdict(outcome.stdout, "main-default") == (
        "判定できない（current に未測定の回がある課題: short-plan）"
    )
    assert _row(_section(outcome.stdout, "short-plan"), "main-default")[-2:] == [
        "比べられない", "比べられない",
    ]


def test_a_current_case_with_no_pass_is_suspected_and_not_used(checkout, fake_claude):
    _save(checkout, "base", "current", _cases(short_plan={"verdicts": ["fail"] * 3}))
    _save(checkout, "main", "main-default", _cases(short_plan={"seconds": (1, 2, 3)}))
    outcome = _compare_modes(checkout, "base", "main")
    assert outcome.returncode == 0, outcome.stderr
    assert "注意: short-plan は current の合格が0回。課題か採点の不備を疑い" in outcome.stdout
    assert _verdict(outcome.stdout, "main-default") == (
        "判定保留（current の合格が0回の課題: short-plan）"
    )
    for heading in ("short-plan", "全課題の合計"):
        assert _row(_section(outcome.stdout, heading), "main-default")[-2:] == [
            "比べられない", "比べられない",
        ]


# -- redoing unmeasured cases -------------------------------------------------------


def _partly_unmeasured(checkout):
    """A current result, and a main-default one with unmeasured runs in short-plan."""

    _save(checkout, "base", "current")
    _save(checkout, "first", "main-default", _cases(
        short_plan={"verdicts": ["pass", "unmeasured", "unmeasured"]},
    ), hour=2)


def _redo(checkout, label, case, hour, **options):
    _save(checkout, label, "main-default", {case: _records(case, **options)}, hour=hour)


@pytest.mark.parametrize("labels", [("first", "again"), ("again", "first")])
def test_a_redo_replaces_the_cases_that_had_unmeasured_runs(checkout, fake_claude, labels):
    _partly_unmeasured(checkout)
    _redo(checkout, "again", "short-plan", 3, seconds=(10, 11, 12))
    outcome = _compare_modes(checkout, "base", *labels)
    assert outcome.returncode == 0, outcome.stderr
    assert (
        "置き換え: main-default の short-plan は、first（未測定 2回）の代わりに again の結果を使う。"
        in outcome.stdout
    )
    assert "- main-default: first, again\n" in outcome.stdout
    assert _row(_section(outcome.stdout, "short-plan"), "main-default")[1:4] == [
        "3/3", "0", "11.0（10.0〜12.0）",
    ]
    assert _verdict(outcome.stdout, "main-default").startswith("候補外ではない")


def test_redos_follow_one_another(checkout, fake_claude):
    _partly_unmeasured(checkout)
    _redo(checkout, "second", "short-plan", 3, verdicts=["pass", "pass", "unmeasured"])
    _redo(checkout, "third", "short-plan", 4, verdicts=["pass", "pass", "fail"])
    outcome = _compare_modes(checkout, "base", "first", "second", "third")
    assert outcome.returncode == 0, outcome.stderr
    assert "first（未測定 2回）の代わりに second" in outcome.stdout
    assert "second（未測定 1回）の代わりに third" in outcome.stdout
    assert _verdict(outcome.stdout, "main-default") == (
        "候補外（合格が current より少ない課題: short-plan）"
    )


@pytest.mark.parametrize("labels", [("first", "again"), ("again", "first")])
def test_a_case_without_an_unmeasured_run_is_not_replaced(checkout, fake_claude, labels):
    _partly_unmeasured(checkout)
    _redo(checkout, "again", "long-plan", 3)
    _refused(
        _compare_modes(checkout, "base", *labels),
        "置き換え: main-default の long-plan は first に未測定の回がない",
    )


def test_a_completed_redo_cannot_be_replaced_again(checkout, fake_claude):
    _partly_unmeasured(checkout)
    _redo(checkout, "second", "short-plan", 3, verdicts=["pass", "fail", "fail"])
    _redo(checkout, "third", "short-plan", 4)
    _refused(
        _compare_modes(checkout, "base", "first", "second", "third"),
        "short-plan は second に未測定の回がない",
    )


@pytest.mark.parametrize(
    ("meta", "needed"),
    [
        ({"patchSha256": "edited"}, ["patchSha256（main-default）: ", "patch-main-default"]),
        ({"partial": True}, ["partial: again"]),
        ({"revision": "b" * 40}, ["revision: "]),
    ],
    ids=["patch", "partial", "revision"],
)
def test_a_redo_must_be_complete_and_under_the_same_conditions(
    checkout, fake_claude, meta, needed
):
    _partly_unmeasured(checkout)
    _save(checkout, "again", "main-default", {"short-plan": _records("short-plan")},
          hour=3, meta=meta)
    _refused(_compare_modes(checkout, "base", "first", "again"), *needed)


def test_a_redo_cannot_add_a_case(checkout, fake_claude):
    _save(checkout, "base", "current")
    _save(checkout, "first", "main-default",
          {"short-plan": _records("short-plan", verdicts=["unmeasured"] * 3)}, hour=2)
    _redo(checkout, "again", "long-plan", 3)
    _refused(
        _compare_modes(checkout, "base", "first", "again"), "cases: ", "long-plan が、", "first",
    )
