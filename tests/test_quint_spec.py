"""quint-spec with stand-ins for node, java, npm, and quint (no network, no AI).

Contract: docs/sdd/specs/2026-12-30-quint-spec-check-design.md.
"""

import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import time

import pytest

from gitutil import git, init_repo

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "quint-spec"
MODULE = ROOT / "scripts" / "sddlib" / "quint_spec.py"
sys.path.insert(0, str(ROOT / "scripts"))

from sddlib import quint_spec  # noqa: E402

SPEC = """# Design

- `AC-01`: Never commit a stale page.

```quint
module gate {
```

```python
print("not quint")
```

````markdown
```quint
  this is only an example
```
````

~~~quint
}
~~~
"""

# Reads fake.json beside itself for what to answer, and logs every call.
FAKE_QUINT = f"""#!{sys.executable}
import json, os, pathlib, subprocess, sys, time
here = pathlib.Path(os.environ["FAKE_DIR"])
plan = json.loads((here / "fake.json").read_text())
args = sys.argv[1:]
with (here / "calls").open("a") as log:
    log.write(json.dumps(["quint", *args]) + "\\n")
def option(name):
    return args[args.index(name) + 1] if name in args else None
def trace():
    states = [{{"#meta": {{"index": 0}}, "md": {{"#bigint": "0"}}}}, {{"md": {{"#bigint": "1"}}}}]
    pathlib.Path(option("--out-itf")).write_text(json.dumps({{"states": states}}))
command = args[0]
if command == "--version":
    print(plan.get("version", "0.35.1"))
elif command == "typecheck":
    if plan.get("type_error"):
        print(" at /x/spec.qnt:2:1\\nerror: typechecking failed")
        sys.exit(1)
elif command == "parse":
    declared = [("action", "init"), ("action", "step")]
    declared += [("invariant", n) for n in plan.get("invariants", ["safe"])]
    declared += [("observation", n) for n in plan.get("observations", ["edited"])]
    module = {{"name": "gate", "declarations": [{{"qualifier": q, "name": n}} for q, n in declared]}}
    pathlib.Path(option("--out")).write_text(
        json.dumps({{"modules": [module] * plan.get("modules", 1)}}))
elif command == "run":
    if plan.get("run_crash"):
        print("error: Runtime error")
        sys.exit(1)
    if plan.get("run_violates"):
        trace()
        print("  \\u274c safe\\nerror: Invariant violated")
        sys.exit(1)
    if not plan.get("run_silent"):
        for name in plan.get("observations", ["edited"]):
            count = 0 if name in plan.get("rare", []) else 7
            print(f"{{name}} was observed in {{count}} trace(s) out of 100 explored (7.00%)")
elif command == "verify":
    if plan.get("verify_hangs"):
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        (here / "pids").write_text(f"{{os.getpid()}} {{child.pid}}")
        time.sleep(60)
    if plan.get("verify_crash"):
        print("error: something else")
        sys.exit(1)
    if plan.get("deadlock"):
        print("error: reached a deadlock")
        sys.exit(1)
    if plan.get("fetch_fails"):
        sys.exit(1)
    if not list(pathlib.Path(os.environ["QUINT_HOME"]).glob("apalache-dist-*")):
        checker = pathlib.Path(os.environ["QUINT_HOME"], "apalache-dist-1/apalache/bin")
        checker.mkdir(parents=True)
        (checker / "apalache-mc").write_text("")
    if (option("--invariant") or "all") in plan.get("full_violates", []):
        trace()
        print("error: found a counterexample")
        sys.exit(1)
"""

FAKE_NPM = f"""#!{sys.executable}
import json, os, pathlib, sys
here = pathlib.Path(os.environ["FAKE_DIR"])
with (here / "calls").open("a") as log:
    log.write(json.dumps(["npm", *sys.argv[1:]]) + "\\n")
plan = json.loads((here / "fake.json").read_text())
prefix = pathlib.Path(sys.argv[sys.argv.index("--prefix") + 1])
package = prefix / "node_modules/@informalsystems/quint"
package.mkdir(parents=True)
(package / "package.json").write_text('{{"version": "0.35.1"}}')
if plan.get("npm_fails"):
    sys.exit(1)
command = prefix / "node_modules/.bin/quint"
command.parent.mkdir()
command.write_text((here / "quint-source").read_text())
command.chmod(0o755)
"""


def program(path, text):
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


class World:
    def __init__(self, root, monkeypatch):
        self.root = root
        self.bin = root / "bin"
        self.home = root / "person"
        self.repo = root / "repo"
        for directory in (self.bin, self.home, self.repo):
            directory.mkdir()
        (root / "quint-source").write_text(FAKE_QUINT, encoding="utf-8")
        self.answer()
        program(self.bin / "node", "#!/bin/sh\necho v22.0.0\n")
        program(self.bin / "npm", FAKE_NPM)
        self.java("21.0.4")
        (self.bin / "git").symlink_to(shutil.which("git"))
        monkeypatch.setenv("PATH", str(self.bin))
        monkeypatch.setenv("HOME", str(self.home))
        monkeypatch.setenv("FAKE_DIR", str(root))
        self.spec = self.repo / "spec.md"
        self.spec.write_text(SPEC, encoding="utf-8")

    def answer(self, **plan):
        (self.root / "fake.json").write_text(json.dumps(plan), encoding="utf-8")

    def java(self, version):
        program(self.bin / "java", f"#!/bin/sh\necho 'openjdk version \"{version}\"' >&2\n")

    @property
    def directory(self):
        return self.home / ".sdd" / "quint" / "0.35.1"

    def installed(self, checker=True):
        package = self.directory / "node_modules/@informalsystems/quint"
        package.mkdir(parents=True)
        (package / "package.json").write_text('{"version": "0.35.1"}', encoding="utf-8")
        (self.directory / "node_modules/.bin").mkdir()
        program(self.directory / "node_modules/.bin/quint", FAKE_QUINT)
        if checker:
            tool = self.directory / "home/apalache-dist-1/apalache/bin"
            tool.mkdir(parents=True)
            (tool / "apalache-mc").write_text("", encoding="utf-8")

    def calls(self, name=None):
        path = self.root / "calls"
        lines = path.read_text().splitlines() if path.exists() else []
        found = [json.loads(line) for line in lines]
        return [call for call in found if name is None or name in call[:2]]

    def run(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args], cwd=self.repo, capture_output=True, text=True
        )

    def check(self, *args):
        done = self.run("check", str(self.spec), *args)
        document = json.loads(done.stdout)
        assert done.returncode == quint_spec.EXIT_CODES[document["result"]]
        return document


@pytest.fixture
def world(tmp_path, monkeypatch):
    return World(tmp_path, monkeypatch)


@pytest.fixture
def ready(world):
    world.installed()
    return world


# --- AC-02: extracting


def test_extract_takes_only_quint_blocks_in_order(world):
    before = hashlib.sha256(world.spec.read_bytes()).hexdigest()
    done = world.run("extract", str(world.spec))
    assert (done.returncode, done.stdout) == (0, "module gate {\n}\n")
    assert hashlib.sha256(world.spec.read_bytes()).hexdigest() == before


def test_extract_maps_lines_and_removes_the_fence_indent():
    found = quint_spec.extract("- rule\n\n  ```quint\n  var x: int\n    val y = 1\n  ```\n")
    assert found.text == "var x: int\n  val y = 1\n"
    assert found.lines == [4, 5]


def test_extract_takes_a_block_with_a_title():
    assert quint_spec.extract("```quint title\nmodule a {}\n```\n").text == "module a {}\n"


@pytest.mark.parametrize("text, message", [
    ("# nothing\n", "no quint code block"),
    ("```quint\n```\n", "no quint code block"),
    ("```quint\nmodule a {}\n", "never closed"),
    ("```quintet\nmodule a {}\n```\n", "no quint code block"),
    ("```quint\nmodule a {\n```\n\n    ```quint\n    }\n    ```\n", "at most 3 spaces"),
])
def test_extract_refuses_what_it_would_lose(text, message):
    with pytest.raises(quint_spec.QuintError, match=message):
        quint_spec.extract(text)


# --- Results


def test_full_pass(ready):
    result = ready.check()
    assert (result["result"], result["check"]) == ("passed-full", "full")
    assert result["version"] == "0.35.1"
    assert result["limits"] == {"full_steps": 10, "simple_steps": 20, "samples": 10000}
    assert result["full_check_skipped"] is None


def test_arguments_never_let_quint_download(ready):
    ready.answer(rare=["edited"], full_violates=["not(edited)"])
    ready.check("--full-steps", "4", "--simple-steps", "6", "--samples", "50")
    (run,) = ready.calls("run")
    assert run[run.index("--backend") + 1] == "typescript"
    assert run[run.index("--max-steps") + 1] == "6"
    assert run[run.index("--max-samples") + 1] == "50"
    verifies = ready.calls("verify")
    assert len(verifies) == 2
    for call in verifies:
        assert call[call.index("--verbosity") + 1] == "0"
        assert call[call.index("--max-steps") + 1] == "4"
        assert call[call.index("--server-endpoint") + 1].startswith("localhost:")
        assert "--search-observations" not in call


def test_broken_rule_in_the_simple_check_shows_the_shortest_steps(ready):
    ready.answer(run_violates=True, full_violates=["all"])
    result = ready.check()
    assert (result["result"], result["check"]) == ("failed", "full")
    assert result["violated"] == ["safe"]
    assert result["trace"] == [{"md": 0}, {"md": 1}]


@pytest.mark.parametrize("plan, why", [
    ({}, "step limit"), ({"verify_crash": True}, "something else"), ({"deadlock": True}, "no step"),
])
def test_a_rule_broken_only_in_the_simple_check_still_fails(ready, plan, why):
    ready.answer(run_violates=True, **plan)
    result = ready.check()
    assert (result["result"], result["check"]) == ("failed", "simple")
    assert (result["violated"], result["trace"]) == (["safe"], [{"md": 0}, {"md": 1}])
    assert why in result["full_check_skipped"]


def test_a_broken_rule_says_when_the_full_check_timed_out(ready):
    ready.answer(run_violates=True, verify_hangs=True)
    result = quint_spec.check_spec(str(ready.spec), quint_spec.Limits(full_seconds=1.5))
    assert (result["result"], result["check"]) == ("failed", "simple")
    assert "did not finish" in result["full_check_skipped"]


def test_rule_broken_only_in_the_full_check_fails(ready):
    ready.answer(invariants=["safe", "other"], full_violates=["all", "other"])
    result = ready.check()
    assert (result["result"], result["violated"]) == ("failed", ["other"])


# --- AC-04: rules that are never tried


@pytest.mark.parametrize("plan, word", [
    ({"invariants": []}, "invariant"), ({"observations": []}, "observation"),
])
def test_missing_declarations_fail(ready, plan, word):
    ready.answer(**plan)
    result = ready.check()
    assert result["result"] == "failed" and word in result["reason"]


def test_observation_that_never_happens_fails(ready):
    ready.answer(observations=["edited", "stuck"], rare=["stuck"])
    result = ready.check()
    assert (result["result"], result["unreached"]) == ("failed", ["stuck"])


def test_rare_observation_found_by_the_full_check_passes(ready):
    ready.answer(rare=["edited"], full_violates=["not(edited)"])
    assert ready.check()["result"] == "passed-full"


def test_rare_observation_without_the_full_check_fails_with_a_warning(ready):
    (ready.bin / "java").unlink()
    ready.answer(rare=["edited"])
    result = ready.check()
    assert (result["result"], result["unreached"]) == ("failed", ["edited"])
    assert "can miss rare steps" in result["reason"]


# --- AC-05: when the full check cannot run


def test_without_java_the_simple_check_decides(ready):
    (ready.bin / "java").unlink()
    result = ready.check()
    assert (result["result"], result["check"]) == ("passed-simple", "simple")
    assert result["full_check_skipped"] == "Java is not installed"
    assert ready.calls("verify") == []


def test_old_java_and_missing_checker_are_explained(world):
    world.installed(checker=False)
    assert "model checker" in world.check()["full_check_skipped"]
    world.java("17.0.2")
    assert "Java 17" in world.check()["full_check_skipped"]
    world.java("1.8.0_402")
    assert "Java 8" in world.check()["full_check_skipped"]


def alive(pid):
    try:
        state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
        return state != "Z"
    except FileNotFoundError:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        return not Path("/proc").is_dir()


def test_timeout_falls_back_and_leaves_no_process(ready):
    ready.answer(verify_hangs=True)
    result = quint_spec.check_spec(str(ready.spec), quint_spec.Limits(full_seconds=1.5))
    assert result["result"] == "passed-simple"
    assert "did not finish" in result["full_check_skipped"]
    pids = [int(pid) for pid in (ready.root / "pids").read_text().split()]
    assert len(pids) == 2 and not any(alive(pid) for pid in pids)


def test_stopping_the_command_leaves_no_process(ready):
    ready.answer(verify_hangs=True)
    process = subprocess.Popen(
        [sys.executable, "-B", str(SCRIPT), "check", str(ready.spec)], stdout=subprocess.DEVNULL
    )
    try:
        deadline = time.monotonic() + 20
        while not (ready.root / "pids").exists() or not (ready.root / "pids").read_text():
            assert time.monotonic() < deadline
            time.sleep(0.05)
        process.send_signal(signal.SIGTERM)
        process.wait(timeout=20)
    finally:
        process.kill()
    pids = [int(pid) for pid in (ready.root / "pids").read_text().split()]
    assert not any(alive(pid) for pid in pids)


def test_defaults():
    limits = quint_spec.Limits()
    assert (limits.full_steps, limits.simple_steps, limits.samples) == (10, 20, 10_000)
    assert limits.full_seconds == 300


# --- AC-06: not checked, and errors


def files(directory):
    return sorted(str(path.relative_to(directory)) for path in directory.rglob("*"))


def test_without_quint_nothing_is_fetched(world):
    result = world.check()
    assert result["result"] == "not-checked" and "Quint 0.35.1" in result["reason"]
    assert world.calls() == [] and files(world.home) == []


def test_without_node_nothing_is_checked(ready):
    (ready.bin / "node").unlink()
    result = ready.check()
    assert result["result"] == "not-checked" and "Node.js" in result["reason"]
    assert ready.calls() == []


@pytest.mark.parametrize("plan, words", [
    ({"type_error": True}, "spec line 20"),
    ({"run_crash": True}, "Runtime error"),
    ({"run_silent": True}, "did not report"),
    ({"verify_crash": True}, "something else"),
    ({"deadlock": True}, "no step is possible"),
    ({"modules": 2}, "one module"),
])
def test_errors_are_never_a_pass(ready, plan, words):
    ready.answer(**plan)
    result = ready.check()
    assert result["result"] == "error" and words in result["reason"]


def test_a_node_that_does_not_work_is_an_error(ready):
    program(ready.bin / "node", "#!/bin/sh\nexit 1\n")
    result = ready.check()
    assert result["result"] == "error" and "node --version did not work" in result["reason"]


def test_a_java_that_does_not_work_is_not_called_missing(ready):
    program(ready.bin / "java", "#!/bin/sh\nexit 1\n")
    result = ready.check()
    assert result["result"] == "passed-simple"
    assert result["full_check_skipped"] == "java -version did not work"


def test_a_spec_without_quint_is_an_error_even_when_quint_is_missing(world):
    world.spec.write_text("# nothing\n", encoding="utf-8")
    assert world.check()["result"] == "error"


# --- Every combination of outcomes
#
# The tests above try one situation at a time. These try them together: a check that was
# not made must always say why, a tool that does not work must never look like one that is
# missing, and nothing broken may pass. docs/evaluations/failure-retrospectives.md has why.

BROKEN = "#!/bin/sh\nexit 1\n"
SIMPLE = {
    "passes": {}, "violated": {"run_violates": True},
    "unreached": {"rare": ["edited"]}, "crashes": {"run_crash": True},
}
FULL = {
    "passes": {}, "violated": {"full_violates": ["all"]},
    "times out": {"verify_hangs": True}, "crashes": {"verify_crash": True},
}


def set_tool(world, name, state):
    if state == "missing":
        (world.bin / name).unlink()
    elif state == "broken":
        program(world.bin / name, BROKEN)


def outcome_of(world, simple, full):
    world.answer(**SIMPLE[simple], **FULL[full])
    seconds = 1.5 if full == "times out" else 60
    result = quint_spec.check_spec(str(world.spec), quint_spec.Limits(full_seconds=seconds))
    if result["check"] == "simple":
        assert result["full_check_skipped"], "the full check was not used, and nothing says why"
    if result["result"] in ("error", "not-checked"):
        assert result["reason"]
    return result


@pytest.mark.parametrize("java", ["works", "missing", "broken"])
@pytest.mark.parametrize("simple", SIMPLE)
@pytest.mark.parametrize("full", FULL)
def test_no_combination_of_outcomes_hides_a_problem(ready, java, simple, full):
    set_tool(ready, "java", java)
    result = outcome_of(ready, simple, full)
    used = java == "works"
    if simple == "crashes":
        expected = "error"
    elif simple == "violated":
        expected = "failed"
    elif used and full == "crashes":
        expected = "error"
    elif simple == "unreached" or (used and full == "violated"):
        expected = "failed"
    else:
        expected = "passed-full" if used and full == "passes" else "passed-simple"
    assert result["result"] == expected
    if java == "broken" and result["check"] == "simple":
        assert "not installed" not in result["full_check_skipped"]


@pytest.mark.parametrize("java", ["works", "missing", "broken"])
@pytest.mark.parametrize("quint", ["works", "missing"])
@pytest.mark.parametrize("node", ["missing", "broken"])
def test_a_broken_node_is_never_reported_as_not_checked(world, node, quint, java):
    if quint == "works":
        world.installed()
    set_tool(world, "node", node)
    set_tool(world, "java", java)
    result = outcome_of(world, "violated", "times out")
    assert result["result"] == ("error" if node == "broken" else "not-checked")
    assert ("not installed" in result["reason"]) == (node == "missing")


# --- AC-07: installing


def test_install_puts_the_pinned_version_outside_the_repository(world):
    init_repo(world.repo)
    git(world.repo, "add", "-A")
    git(world.repo, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-qm", "spec")
    done = world.run("install")
    assert done.returncode == 0, done.stderr
    assert str(world.directory) in done.stderr and "260 MB" in done.stderr
    assert json.loads(done.stdout)["checks"] == ["simple", "full"]
    (npm,) = world.calls("npm")
    assert npm[-1] == "@informalsystems/quint@0.35.1"
    assert "--ignore-scripts" in npm and "--save-exact" in npm
    assert git(world.repo, "status", "--porcelain") == ""
    assert [path.name for path in world.directory.parent.iterdir()] == ["0.35.1"]
    assert world.check()["result"] == "passed-full"


@pytest.mark.parametrize("plan", [{"npm_fails": True}, {"version": "0.1.0"}])
def test_failed_install_is_not_reported_as_installed(world, plan):
    world.answer(**plan)
    assert world.run("install").returncode == 2
    assert json.loads(world.run("status").stdout)["quint"] is False
    assert list(world.directory.parent.iterdir()) == []


def test_install_without_the_model_checker_then_adds_only_it(world):
    world.answer(fetch_fails=True)
    done = world.run("install")
    assert done.returncode == 0 and "Only the simple check" in done.stderr
    assert json.loads(done.stdout)["checks"] == ["simple"]
    world.answer()
    assert json.loads(world.run("install").stdout)["checks"] == ["simple", "full"]
    assert len(world.calls("npm")) == 1


def test_install_needs_node(world):
    (world.bin / "node").unlink()
    done = world.run("install")
    assert done.returncode == 2 and "Node.js" in done.stderr
    assert world.calls() == []


def test_other_commands_never_install(world, monkeypatch):
    monkeypatch.setattr(quint_spec, "install", lambda: pytest.fail("installed"))
    quint_spec.main(["status"])
    quint_spec.main(["extract", str(world.spec)])
    quint_spec.main(["check", str(world.spec)])
    assert files(world.home) == []


# --- AC-14: standard library only


def test_only_the_standard_library_is_imported():
    names = set()
    for node in ast.walk(ast.parse(MODULE.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module.split(".")[0])
    assert names <= set(sys.stdlib_module_names) | {"sddlib"}
