"""quint-spec export and replay with stand-ins for every tool (no network, no AI).

Contract: docs/sdd/specs/2026-12-31-quint-replay-design.md.
"""

import hashlib
import json
from pathlib import Path
import signal
import subprocess
import sys
import time

import pytest

from gitutil import git, init_repo
from test_quint_spec import BROKEN, SCRIPT, World, alive, files, program

from sddlib import quint_spec

# A project's replay: calls quint as told, records what it was given, and ends as told.
REPLAY = f"""#!{sys.executable}
import json, os, pathlib, subprocess, sys, time
here = pathlib.Path(os.environ["FAKE_DIR"])
code, *calls = sys.argv[1:]
names = ("QUINT", "QUINT_BIN", "QUINT_BACKEND", "QUINT_HOME", "PATH")
(here / "started").write_text(json.dumps({{n: os.environ.get(n) for n in names}} | {{"args": sys.argv[1:]}}))
print("output of the replay")
for call in calls:
    subprocess.run(["quint", *call.split()], check=True)
if code == "hang":
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    (here / "pids").write_text(f"{{os.getpid()}} {{child.pid}}")
    time.sleep(60)
sys.exit(int(code) if code.isdigit() else 0)
"""


@pytest.fixture
def world(tmp_path, monkeypatch):
    world = World(tmp_path, monkeypatch)
    program(world.bin / "replay-tests", REPLAY)
    return world


@pytest.fixture
def ready(world):
    world.installed()
    return world


def run_replay(world, *command):
    done = world.run("replay", "--", *command)
    document = json.loads(done.stdout)
    assert done.returncode == quint_spec.REPLAY_EXIT_CODES[document["result"]]
    assert document["version"] == "0.35.1" and document["command"] == list(command)
    return document, done


def started(world):
    path = world.root / "started"
    return json.loads(path.read_text()) if path.exists() else None


def contents(directory):
    return {
        str(path.relative_to(directory)): path.read_bytes()
        for path in directory.rglob("*") if path.is_file()
    }


# --- AC-02: the copy


def test_export_writes_the_quint_and_names_its_spec(world):
    (world.repo / "docs").mkdir()
    spec = world.repo / "docs" / "spec.md"
    world.spec.rename(spec)
    before = hashlib.sha256(spec.read_bytes()).hexdigest()
    copy = world.repo / "tests" / "replay" / "gate.qnt"
    assert world.run("export", "docs/spec.md", "tests/replay/gate.qnt").returncode == 0
    first, rest = copy.read_text().split("\n", 1)
    assert first == "// Generated from ../../docs/spec.md by quint-spec. Do not edit."
    assert rest == world.run("extract", str(spec)).stdout == "module gate {\n}\n"
    assert hashlib.sha256(spec.read_bytes()).hexdigest() == before
    # The same from another folder, with other ways to write the paths.
    text = copy.read_bytes()
    done = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), "export", "../docs/spec.md", str(copy)],
        cwd=world.repo / "tests", capture_output=True,
    )
    assert done.returncode == 0 and copy.read_bytes() == text
    assert files(copy.parent) == ["gate.qnt"]


@pytest.mark.parametrize("text", [
    "module mine { }\n", "", "// Generated from a.md\n", "\n// Generated from a.md by quint-spec. Do not edit.\n",
])
def test_export_leaves_a_file_it_did_not_make(world, text):
    copy = world.repo / "mine.qnt"
    copy.write_text(text)
    before = contents(world.repo)
    done = world.run("export", "spec.md", "mine.qnt")
    assert done.returncode == 2 and "was not made by quint-spec export" in done.stderr
    assert contents(world.repo) == before


def test_export_replaces_the_copy_of_an_earlier_spec(world):
    (world.repo / "old.md").write_text("```quint\nmodule old { }\n```\n")
    assert world.run("export", "old.md", "gate.qnt").returncode == 0
    assert world.run("export", "spec.md", "gate.qnt").returncode == 0
    text = (world.repo / "gate.qnt").read_text()
    assert "old" not in text and "from spec.md by" in text and "module gate" in text


@pytest.mark.parametrize("check", [[], ["--check"]])
def test_a_spec_that_cannot_be_read_changes_nothing(world, check):
    assert world.run("export", "spec.md", "gate.qnt").returncode == 0
    world.spec.write_text("```quint\nnever closed\n")
    before = contents(world.repo)
    for spec in ("spec.md", "missing.md"):
        assert world.run("export", *check, spec, "gate.qnt").returncode == 2
    assert contents(world.repo) == before


@pytest.mark.parametrize("change, code", [
    (lambda copy: None, 0),
    (lambda copy: copy.write_text(copy.read_text().replace("gate", "gatf")), 1),
    (lambda copy: copy.write_text(copy.read_text().replace("spec.md", "spek.md")), 1),
    (lambda copy: copy.unlink(), 1),
])
def test_check_compares_and_writes_nothing(world, change, code):
    assert world.run("export", "spec.md", "gate.qnt").returncode == 0
    change(world.repo / "gate.qnt")
    before = contents(world.repo)
    done = world.run("export", "--check", "spec.md", "gate.qnt")
    assert done.returncode == code
    assert json.loads(done.stdout)["result"] == ("same" if code == 0 else "different")
    assert contents(world.repo) == before


# --- AC-03: replaying


TOOLS = ("works", "no node", "broken node", "no quint")
ENDS = ("0", "3", "cannot start")
CALLS = {"nothing": [], "version": ["--version"], "typecheck": ["typecheck x"], "run": ["run x"], "test": ["test x"]}


@pytest.mark.parametrize("tools", TOOLS)
@pytest.mark.parametrize("end", ENDS)
@pytest.mark.parametrize("calls", CALLS)
def test_every_combination_of_tools_end_and_calls(world, tools, end, calls):
    init_repo(world.repo)
    git(world.repo, "add", ".")
    git(world.repo, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-qm", "spec")
    if tools != "no quint":
        world.installed()
    if tools == "no node":
        (world.bin / "node").unlink()
    elif tools == "broken node":
        program(world.bin / "node", BROKEN)
    command = ["no-such-program"] if end == "cannot start" else ["replay-tests", end, *CALLS[calls]]
    result, _ = run_replay(world, *command)

    if tools in ("no node", "no quint"):
        expected = "not-run"
    elif tools == "broken node" or end == "cannot start":
        expected = "error"
    elif end != "0":
        expected = "failed"
    else:
        expected = "passed" if calls in ("run", "test") else "error"
    assert result["result"] == expected
    assert bool(result["reason"]) == (expected != "passed")
    begun = tools == "works" and end != "cannot start"
    assert (started(world) is not None) == begun
    assert result["exit_code"] == (int(end) if begun else None)
    assert result["quint_calls"] == (1 if begun and calls in ("run", "test") else 0)
    assert world.calls("npm") == []
    assert git(world.repo, "status", "--porcelain") == ""


def test_only_the_result_is_on_standard_output(ready):
    _, done = run_replay(ready, "replay-tests", "0", "run x")
    assert "output of the replay" in done.stderr and "output of the replay" not in done.stdout


@pytest.mark.parametrize("call, given", [
    ("run x --main m", ["run", "x", "--main", "m", "--backend", "typescript"]),
    ("test x", ["test", "x", "--backend", "typescript"]),
    ("run x --backend rust", ["run", "x", "--backend", "rust"]),
    ("run --backend=rust x", ["run", "--backend=rust", "x"]),
    ("typecheck x", ["typecheck", "x"]),
    ("--version", ["--version"]),
])
def test_the_relay_adds_only_a_missing_backend(ready, call, given):
    run_replay(ready, "replay-tests", "0", call)
    assert ready.calls("quint") == [["quint", *given]]


def test_the_libraries_find_the_pinned_quint(ready, monkeypatch):
    for name in ("QUINT", "QUINT_BIN", "QUINT_HOME"):
        monkeypatch.setenv(name, "/elsewhere")
    monkeypatch.setenv("QUINT_BACKEND", "rust")
    program(ready.bin / "quint", BROKEN)
    assert run_replay(ready, "replay-tests", "0", "run x")[0]["result"] == "passed"
    seen = started(ready)
    assert seen["QUINT"] == seen["QUINT_BIN"] and Path(seen["QUINT"]).is_absolute()
    assert seen["PATH"].split(":")[0] == str(Path(seen["QUINT"]).parent)
    assert seen["QUINT_BACKEND"] == "typescript"
    assert seen["QUINT_HOME"] == str(ready.directory / "home")
    assert not Path(seen["QUINT"]).exists()


def test_the_exit_code_of_quint_reaches_the_replay(ready):
    ready.answer(run_crash=True)
    result, _ = run_replay(ready, "replay-tests", "0", "run x")
    assert result["result"] == "failed" and result["quint_calls"] == 1


def test_arguments_after_a_second_separator_are_kept(ready):
    run_replay(ready, "replay-tests", "0", "run x", "--", "--help")
    # The stand-in calls quint with each argument, so only what it was given matters.
    assert started(ready)["args"] == ["0", "run x", "--", "--help"]


@pytest.mark.parametrize("number", [signal.SIGTERM, signal.SIGINT])
def test_stopping_the_replay_leaves_no_process(ready, number):
    process = subprocess.Popen(
        [sys.executable, "-B", str(SCRIPT), "replay", "--", "replay-tests", "hang"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=ready.repo,
    )
    pids = ready.root / "pids"
    try:
        deadline = time.monotonic() + 20
        while not pids.exists() or len(pids.read_text().split()) < 2:
            assert time.monotonic() < deadline
            time.sleep(0.05)
        process.send_signal(number)
        process.wait(timeout=20)
    finally:
        process.kill()
    assert not any(alive(int(pid)) for pid in pids.read_text().split())


def test_replay_needs_a_command(world):
    assert world.run("replay").returncode == 2
    assert world.run("replay", "--").returncode == 2
