"""Check the Quint written inside a Markdown spec, and replay it on real code.

Contracts: docs/sdd/specs/2026-12-30-quint-spec-check-design.md and, for
``export`` and ``replay``, docs/sdd/specs/2026-12-31-quint-replay-design.md.
No command changes the spec, and only ``install`` downloads anything, after a
person has agreed to it.

Exit codes of ``check``: 0 passed, 1 failed, 2 error, 3 not checked.
Exit codes of ``replay``: 0 passed, 1 failed, 2 error, 3 not run.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time

from sddlib.cli import system_exit_code
from sddlib.md import FenceTracker

VERSION = "0.35.1"
PACKAGE = "@informalsystems/quint"
DOWNLOAD_SIZE = "about 260 MB"
# The model checker of this Quint version does not start on an older Java.
JAVA_MINIMUM = 21

FULL_STEPS = 10
SIMPLE_STEPS = 20
SAMPLES = 10_000
FULL_SECONDS = 300
COMMAND_SECONDS = 300
INSTALL_SECONDS = 900

NODE_BROKEN = "Node.js is installed, but node --version did not work"

EXIT_CODES = {
    "passed-full": 0, "passed-simple": 0, "failed": 1, "error": 2, "not-checked": 3,
}

REPLAY_EXIT_CODES = {"passed": 0, "failed": 1, "error": 2, "not-run": 3}

_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_OBSERVED = re.compile(r"^(\S+) was observed in (\d+) trace\(s\) out of \d+ explored", re.M)
_VIOLATED = re.compile(r"^\s*❌\s*(\S+)\s*$", re.M)
_LOCATION = re.compile(r"\S*spec\.qnt:(\d+)")
_DEEP_FENCE = re.compile(r"^(?: {4,}|[ ]*\t\s*)(?:`{3,}|~{3,})[ \t]*quint(?:[ \t].*)?$")
_JAVA_VERSION = re.compile(r'version "(?:1\.)?(\d+)')

_COPY_HEADER = re.compile(r"// Generated from .+ by quint-spec\. Do not edit\.")

# Used once by ``install`` to make Quint fetch its model checker and to prove it runs.
_PROBE = """module probe {
  var x: int
  action init = x' = 0
  action step = x' = x
  invariant zero = x == 0
}
"""


class QuintError(Exception):
    """The Quint could not be extracted or a command did not work."""


class TimedOut(Exception):
    pass


# --- Extracting -------------------------------------------------------------


@dataclass
class Extracted:
    text: str
    # lines[i] is the 1-based Markdown line that Quint line i + 1 came from.
    lines: list[int]


def extract(markdown: str) -> Extracted:
    """Join every ``quint`` code block of *markdown* in the order written."""

    tracker = FenceTracker()
    code: list[str] = []
    lines: list[int] = []
    in_quint = False
    indent = 0
    for number, line in enumerate(markdown.splitlines(), start=1):
        was_open = tracker.open_line is not None
        fenced = tracker.consume(line)
        is_open = tracker.open_line is not None
        if not was_open and is_open:
            # The language name is the first word; a title may follow it.
            in_quint = line.strip().lstrip("`~").split()[:1] == ["quint"]
            indent = len(line) - len(line.lstrip(" "))
        elif was_open and is_open and in_quint:
            leading = len(line) - len(line.lstrip(" "))
            code.append(line[min(indent, leading):])
            lines.append(number)
        elif not fenced and _DEEP_FENCE.match(line):
            # Markdown does not read this as a code block, so it would be lost.
            raise QuintError(f"line {number}: indent a quint block by at most 3 spaces")
    if tracker.open_line is not None:
        raise QuintError(f"line {tracker.open_line}: this code block is never closed")
    if not any(line.strip() for line in code):
        raise QuintError("the spec has no quint code block")
    return Extracted("\n".join(code) + "\n", lines)


def _read_spec(path: str) -> Extracted:
    try:
        return extract(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as error:
        raise QuintError(f"cannot read {path}: {error}") from error


# --- Running commands -------------------------------------------------------


@dataclass
class Finished:
    code: int
    output: str


def _stop_group(process: subprocess.Popen) -> None:
    """Stop the command and everything it started, such as the Java server."""

    for number in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, number)
        except (ProcessLookupError, PermissionError):
            break
        if process.poll() is None:
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
        else:
            time.sleep(0.1)
    process.wait()


def _run(command: list[str], cwd: Path, seconds: float, home: Path | None = None) -> Finished:
    env = {**os.environ, "NO_COLOR": "1"}
    if home is not None:
        env["QUINT_HOME"] = str(home)
    if seconds <= 0:
        raise TimedOut
    # A file, not a pipe: a server the command leaves behind would hold a pipe open.
    with tempfile.TemporaryFile() as output:
        try:
            process = subprocess.Popen(
                command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                stdout=output, stderr=subprocess.STDOUT, start_new_session=True,
            )
        except OSError as error:
            raise QuintError(f"cannot run {command[0]}: {error}") from error
        try:
            process.wait(timeout=seconds)
        except subprocess.TimeoutExpired as error:
            raise TimedOut from error
        finally:
            _stop_group(process)
        output.seek(0)
        text = output.read().decode("utf-8", "replace")
    return Finished(process.returncode, _ANSI.sub("", text))


# --- What is installed ------------------------------------------------------


def install_directory() -> Path:
    return Path.home() / ".sdd" / "quint" / VERSION


def _tool(name: str) -> str | None:
    # A relative PATH entry could name a program inside the repository.
    entries = [
        entry for entry in os.environ.get("PATH", os.defpath).split(os.pathsep)
        if os.path.isabs(entry)
    ]
    return shutil.which(name, path=os.pathsep.join(entries))


def _version_output(name: str, flag: str) -> str | None:
    tool = _tool(name)
    if tool is None:
        return None
    try:
        finished = _run([tool, flag], Path(tempfile.gettempdir()), 30)
    except (QuintError, TimedOut):
        return None
    return finished.output if finished.code == 0 else None


def _java_problem() -> str | None:
    """Return why the full check cannot use Java, or None when it can."""

    output = _version_output("java", "-version")
    if output is None:
        return "Java is not installed" if _tool("java") is None else "java -version did not work"
    match = _JAVA_VERSION.search(output)
    if match is None:
        return "the version of Java could not be read"
    if int(match.group(1)) < JAVA_MINIMUM:
        return f"Java {match.group(1)} is installed, but Java {JAVA_MINIMUM} or later is needed"
    return None


def _quint(directory: Path) -> Path | None:
    """Return the Quint command in *directory* if it is the pinned version."""

    manifest = directory / "node_modules" / PACKAGE / "package.json"
    command = directory / "node_modules" / ".bin" / "quint"
    try:
        version = json.loads(manifest.read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return command if version == VERSION and command.is_file() else None


def _checker_home(directory: Path) -> Path:
    return directory / "home"


def _has_checker(home: Path) -> bool:
    return any(home.glob("apalache-dist-*/apalache/bin/apalache-mc"))


@dataclass
class Tools:
    node: bool
    quint: Path | None
    home: Path
    # Why the full check cannot run; None when it can.
    full_problem: str | None

    @property
    def not_checked_reason(self) -> str | None:
        if not self.node:
            if _tool("node") is not None:
                return NODE_BROKEN
            return "Node.js is not installed"
        if self.quint is None:
            return f"Quint {VERSION} is not installed"
        return None


def find_tools() -> Tools:
    directory = install_directory()
    home = _checker_home(directory)
    problem = _java_problem()
    if problem is None and not _has_checker(home):
        problem = "the model checker for the full check is not installed"
    return Tools(_version_output("node", "--version") is not None, _quint(directory), home, problem)


def status() -> dict:
    tools = find_tools()
    usable = tools.not_checked_reason is None
    return {
        "version": VERSION,
        "directory": str(install_directory()),
        "node": tools.node,
        "java": _java_problem() is None,
        "quint": tools.quint is not None,
        "model_checker": _has_checker(tools.home),
        "checks": ["simple", *(["full"] if tools.full_problem is None else [])] if usable else [],
        "reason": tools.not_checked_reason or tools.full_problem,
    }


# --- Installing -------------------------------------------------------------


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _fetch_checker(quint: Path, home: Path, work: Path) -> None:
    home.mkdir()
    (work / "probe.qnt").write_text(_PROBE, encoding="utf-8")
    finished = _run(
        [str(quint), "verify", "probe.qnt", "--max-steps", "1", "--verbosity", "0",
         "--server-endpoint", f"localhost:{_free_port()}"],
        work, INSTALL_SECONDS, home,
    )
    if finished.code != 0 or not _has_checker(home):
        raise QuintError(f"the model checker did not work: {finished.output.strip()[-1000:]}")


def install() -> dict:
    """Install the pinned Quint. Nothing half-done is left in the final place."""

    directory = install_directory()
    npm = _tool("npm")
    if _version_output("node", "--version") is None or npm is None:
        raise QuintError("Node.js with npm is needed; install it yourself, then run this again")
    print(f"Installing Quint {VERSION} ({DOWNLOAD_SIZE}) in {directory}", file=sys.stderr)
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".staging-", dir=directory.parent) as staging_name:
        staging = Path(staging_name)
        work = staging / "work"
        work.mkdir()
        if _quint(directory) is None:
            fresh = staging / "quint"
            fresh.mkdir()
            finished = _run(
                [npm, "install", "--prefix", str(fresh), "--save-exact", "--ignore-scripts",
                 "--no-audit", "--no-fund", f"{PACKAGE}@{VERSION}"],
                work, INSTALL_SECONDS,
            )
            command = _quint(fresh)
            if finished.code != 0 or command is None:
                raise QuintError(f"npm could not install Quint: {finished.output.strip()[-1000:]}")
            answer = _run([str(command), "--version"], work, COMMAND_SECONDS)
            if answer.code != 0 or VERSION not in answer.output.split():
                raise QuintError(f"the installed Quint did not start: {answer.output.strip()[-1000:]}")
            if directory.exists():
                shutil.rmtree(directory)
            fresh.rename(directory)
        problem = _java_problem()
        home = _checker_home(directory)
        if problem is None and not _has_checker(home):
            quint = _quint(directory)
            assert quint is not None
            staged_home = staging / "home"
            try:
                _fetch_checker(quint, staged_home, work)
            except (QuintError, TimedOut) as error:
                print(
                    "Only the simple check is available: "
                    f"{str(error) or 'fetching the model checker took too long'}",
                    file=sys.stderr,
                )
            else:
                if home.exists():
                    shutil.rmtree(home)
                staged_home.rename(home)
    return status()


# --- Checking ---------------------------------------------------------------


@dataclass
class Limits:
    full_steps: int = FULL_STEPS
    simple_steps: int = SIMPLE_STEPS
    samples: int = SAMPLES
    full_seconds: float = FULL_SECONDS


@dataclass
class Outcome:
    result: str
    check: str | None = None  # the strongest check that finished: simple or full
    reason: str | None = None
    full_check_skipped: str | None = None
    violated: list[str] = field(default_factory=list)
    trace: list[dict] = field(default_factory=list)
    unreached: list[str] = field(default_factory=list)


@dataclass
class Module:
    name: str
    invariants: list[str]
    observations: list[str]


def _plain(value):
    """Turn a value of a recorded trace into ordinary JSON."""

    if isinstance(value, list):
        return [_plain(item) for item in value]
    if not isinstance(value, dict):
        return value
    if "#bigint" in value:
        return int(value["#bigint"])
    for key in ("#set", "#tup"):
        if key in value:
            return [_plain(item) for item in value[key]]
    if "#map" in value:
        return [[_plain(key), _plain(item)] for key, item in value["#map"]]
    return {key: _plain(item) for key, item in value.items() if key != "#meta"}


def _read_trace(path: Path) -> list[dict]:
    try:
        states = json.loads(path.read_text(encoding="utf-8"))["states"]
        return [_plain(state) for state in states]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise QuintError(f"the steps that break the rule could not be read: {error}") from error


class _Checker:
    def __init__(self, tools: Tools, extracted: Extracted, work: Path, limits: Limits) -> None:
        self.tools = tools
        self.extracted = extracted
        self.work = work
        self.limits = limits
        self.deadline = 0.0
        self.traces = 0
        (work / "spec.qnt").write_text(extracted.text, encoding="utf-8")

    def _quint(self, *arguments: str, seconds: float = COMMAND_SECONDS) -> Finished:
        try:
            return _run([str(self.tools.quint), *arguments], self.work, seconds, self.tools.home)
        except TimedOut:
            if arguments[0] == "verify":
                raise
            raise QuintError(
                f"quint {arguments[0]} did not finish in {seconds:g} seconds"
            ) from None

    def _problem(self, step: str, finished: Finished) -> QuintError:
        def markdown_line(match: re.Match) -> str:
            line = int(match.group(1))
            known = 1 <= line <= len(self.extracted.lines)
            return f"spec line {self.extracted.lines[line - 1]}" if known else match.group(0)

        text = _LOCATION.sub(markdown_line, finished.output).strip()
        return QuintError(f"{step} failed (exit {finished.code}): {text[-2000:]}")

    def module(self) -> Module:
        finished = self._quint("typecheck", "spec.qnt")
        if finished.code != 0:
            raise self._problem("typecheck", finished)
        finished = self._quint("parse", "spec.qnt", "--out", "parsed.json")
        if finished.code != 0:
            raise self._problem("parse", finished)
        try:
            modules = json.loads((self.work / "parsed.json").read_text(encoding="utf-8"))["modules"]
            found = [
                (module["name"], [
                    (item.get("qualifier"), item.get("name")) for item in module["declarations"]
                ])
                for module in modules
            ]
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            raise QuintError(f"the parsed Quint could not be read: {error}") from error
        if len(found) != 1:
            raise QuintError(f"the quint blocks must form one module, not {len(found)}")
        name, declarations = found[0]
        for action in ("init", "step"):
            if ("action", action) not in declarations:
                raise QuintError(f"the module has no action named {action}")
        return Module(
            name,
            [item for kind, item in declarations if kind == "invariant"],
            [item for kind, item in declarations if kind == "observation"],
        )

    def simple(self, module: Module) -> tuple[list[str], list[dict], list[str]]:
        """Return the broken invariants, the steps, and the observations not seen."""

        # The default backend would download another program.
        finished = self._quint(
            "run", "spec.qnt", "--main", module.name, "--backend", "typescript",
            "--max-steps", str(self.limits.simple_steps),
            "--max-samples", str(self.limits.samples), "--out-itf", "simple.itf.json",
        )
        if finished.code == 1 and "Invariant violated" in finished.output:
            violated = [n for n in _VIOLATED.findall(finished.output) if n in module.invariants]
            return violated or ["unknown"], _read_trace(self.work / "simple.itf.json"), []
        if finished.code != 0:
            raise self._problem("the simple check", finished)
        # An observation that never happened is only a warning with exit code 0.
        counts = {name: int(count) for name, count in _OBSERVED.findall(finished.output)}
        unread = [name for name in module.observations if name not in counts]
        if unread:
            raise QuintError(f"the simple check did not report: {', '.join(unread)}")
        return [], [], [name for name in module.observations if counts[name] == 0]

    def _verify(self, module: Module, *selection: str) -> list[dict] | None:
        """Return the steps that break the selected rules, or None if none do."""

        self.traces += 1
        trace = f"full-{self.traces}.itf.json"
        # A higher verbosity, or --search-observations, would download another
        # program once a rule is broken.
        finished = self._quint(
            "verify", "spec.qnt", "--main", module.name,
            "--max-steps", str(self.limits.full_steps), "--verbosity", "0", "--out-itf", trace,
            "--server-endpoint", f"localhost:{_free_port()}", *selection,
            seconds=self.deadline - time.monotonic(),
        )
        if finished.code == 0:
            return None
        if finished.code == 1 and "found a counterexample" in finished.output:
            return _read_trace(self.work / trace)
        if finished.code == 1 and "reached a deadlock" in finished.output:
            raise QuintError(
                "the full check reached a state where no step is possible; if the work may "
                "end there, add an action to step that leaves every variable as it is"
            )
        raise self._problem("the full check", finished)

    def full(self, module: Module, unseen: list[str]) -> Outcome:
        self.deadline = time.monotonic() + self.limits.full_seconds
        trace = self._verify(module)
        if trace is not None:
            return Outcome("failed", "full", violated=self._broken(module), trace=trace)
        never = [
            name for name in unseen
            if self._verify(module, "--invariant", f"not({name})") is None
        ]
        if never:
            return Outcome(
                "failed", "full", unreached=never,
                reason=f"never happens within {self.limits.full_steps} steps",
            )
        return Outcome("passed-full", "full")

    def _broken(self, module: Module) -> list[str]:
        """Name the broken invariants; the full check itself does not."""

        if len(module.invariants) == 1:
            return list(module.invariants)
        try:
            return [
                name for name in module.invariants
                if self._verify(module, "--invariant", name) is not None
            ] or ["unknown"]
        except TimedOut:
            return ["unknown"]


def _too_slow(checker: _Checker) -> str:
    return f"the full check did not finish in {checker.limits.full_seconds:g} seconds"


def _check(checker: _Checker) -> Outcome:
    module = checker.module()
    missing = [
        kind for kind, names in
        (("invariant", module.invariants), ("observation", module.observations)) if not names
    ]
    if missing:
        return Outcome("failed", reason=f"the module declares no {' and no '.join(missing)}")
    violated, trace, unseen = checker.simple(module)
    skipped = checker.tools.full_problem
    if violated:
        if skipped is None:
            # Random steps wander; the full check finds the shortest way to break a rule.
            try:
                shortest = checker.full(module, [])
            except TimedOut:
                skipped = _too_slow(checker)
            except QuintError as error:
                skipped = str(error)
            else:
                if shortest.violated:
                    return shortest
                skipped = "the full check did not reach the broken rule within its step limit"
        return Outcome(
            "failed", "simple", full_check_skipped=skipped, violated=violated, trace=trace
        )
    if skipped is None:
        try:
            return checker.full(module, unseen)
        except TimedOut:
            skipped = _too_slow(checker)
    if unseen:
        return Outcome(
            "failed", "simple", full_check_skipped=skipped, unreached=unseen,
            reason="did not happen in the simple check, which can miss rare steps",
        )
    return Outcome("passed-simple", "simple", full_check_skipped=skipped)


def check_spec(path: str, limits: Limits) -> dict:
    try:
        extracted = _read_spec(path)
        tools = find_tools()
        if tools.not_checked_reason == NODE_BROKEN:
            raise QuintError(NODE_BROKEN)
        if tools.not_checked_reason is not None:
            outcome = Outcome("not-checked", reason=tools.not_checked_reason)
        else:
            with tempfile.TemporaryDirectory(prefix="quint-spec-") as work:
                outcome = _check(_Checker(tools, extracted, Path(work), limits))
    except QuintError as error:
        outcome = Outcome("error", reason=str(error))
    return {
        "result": outcome.result,
        "version": VERSION,
        "check": outcome.check,
        "limits": {
            "full_steps": limits.full_steps,
            "simple_steps": limits.simple_steps,
            "samples": limits.samples,
        },
        "full_check_skipped": outcome.full_check_skipped,
        "violated": outcome.violated,
        "trace": outcome.trace,
        "unreached": outcome.unreached,
        "reason": outcome.reason,
    }


# --- The copy of a spec's Quint in a project --------------------------------


def _copy_text(spec: Path, copy: Path) -> bytes:
    # Relative to the copy, so the result does not depend on where this runs.
    source = Path(os.path.relpath(spec.resolve(), copy.parent.resolve())).as_posix()
    header = f"// Generated from {source} by quint-spec. Do not edit.\n"
    return (header + _read_spec(str(spec)).text).encode("utf-8")


def _is_copy(content: bytes) -> bool:
    first = content.split(b"\n", 1)[0].decode("utf-8", "replace")
    return _COPY_HEADER.fullmatch(first) is not None


def export(spec: Path, copy: Path) -> None:
    """Write the Quint of *spec* to *copy*, replacing only an earlier copy."""

    content = _copy_text(spec, copy)
    if copy.exists() and not _is_copy(copy.read_bytes()):
        raise QuintError(f"{copy} was not made by quint-spec export; it was left as it is")
    copy.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".quint-spec-", dir=copy.parent) as staging:
        fresh = Path(staging) / "copy"
        fresh.write_bytes(content)
        fresh.replace(copy)


def copy_is_current(spec: Path, copy: Path) -> bool:
    content = _copy_text(spec, copy)
    return copy.exists() and copy.read_bytes() == content


# --- Replaying --------------------------------------------------------------

# Stands in for ``quint`` while a project's replay runs. The default backend
# would download another program, and not every library can choose it.
_RELAY = """#!/bin/sh
printf '%s\\n' "${{1-}}" >> {log}
case "${{1-}}" in
  run|test)
    chosen=
    for argument in "$@"; do
      case "$argument" in --backend|--backend=*) chosen=1 ;; esac
    done
    [ -n "$chosen" ] || set -- "$@" --backend typescript
    ;;
esac
exec {quint} "$@"
"""


def _run_replay(command: list[str], tools: Tools, work: Path) -> tuple[int, int]:
    """Return the exit code of *command* and how often it had Quint make steps."""

    log = work / "calls"
    log.touch()
    relay = work / "bin" / "quint"
    relay.parent.mkdir()
    relay.write_text(
        _RELAY.format(log=shlex.quote(str(log)), quint=shlex.quote(str(tools.quint))),
        encoding="utf-8",
    )
    relay.chmod(0o755)
    env = {
        **os.environ,
        "PATH": os.pathsep.join([str(relay.parent), os.environ.get("PATH", os.defpath)]),
        "QUINT": str(relay),  # pytest-quint-connect
        "QUINT_BIN": str(relay),  # @firfi/quint-connect
        "QUINT_BACKEND": "typescript",
        "QUINT_HOME": str(tools.home),
    }
    try:
        # Standard output is kept for the result.
        process = subprocess.Popen(command, env=env, stdout=sys.stderr, start_new_session=True)
    except OSError as error:
        raise QuintError(f"cannot run {command[0]}: {error}") from error
    try:
        process.wait()
    finally:
        _stop_group(process)
    # Asking only for the version, or for a check of types, replays nothing.
    calls = [line for line in log.read_text(encoding="utf-8").splitlines() if line in ("run", "test")]
    return process.returncode, len(calls)


def replay(command: list[str]) -> dict:
    code: int | None = None
    calls = 0
    reason: str | None = None
    tools = find_tools()
    if tools.not_checked_reason == NODE_BROKEN:
        result, reason = "error", NODE_BROKEN
    elif tools.not_checked_reason is not None:
        result, reason = "not-run", tools.not_checked_reason
    else:
        try:
            with tempfile.TemporaryDirectory(prefix="quint-spec-") as work:
                code, calls = _run_replay(command, tools, Path(work))
        except QuintError as error:
            result, reason = "error", str(error)
        else:
            if code != 0:
                result = "failed"
                reason = (
                    "the command failed; read its output to tell a difference between the "
                    "spec and the code from another failure"
                )
            elif calls == 0:
                result = "error"
                reason = (
                    "the command succeeded, but Quint made no steps, so nothing shows that "
                    "anything was replayed"
                )
            else:
                result = "passed"
    return {
        "result": result,
        "version": VERSION,
        "command": command,
        "exit_code": code,
        "quint_calls": calls,
        "reason": reason,
    }


# --- Command line -----------------------------------------------------------


def _positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quint-spec",
        description="Check the Quint written inside a Markdown spec, and replay it on real code.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="show what is installed; changes nothing")
    commands.add_parser(
        "install", help=f"install Quint {VERSION}; run only after a person agreed to it"
    )
    commands.add_parser("extract", help="print the Quint of a spec").add_argument("spec")
    check = commands.add_parser("check", help="check the Quint of a spec; downloads nothing")
    check.add_argument("spec")
    check.add_argument("--full-steps", type=_positive, default=FULL_STEPS)
    check.add_argument("--simple-steps", type=_positive, default=SIMPLE_STEPS)
    check.add_argument("--samples", type=_positive, default=SAMPLES)
    copy = commands.add_parser("export", help="write the Quint of a spec to a file in the project")
    copy.add_argument("--check", action="store_true", help="only compare; writes nothing")
    copy.add_argument("spec", type=Path)
    copy.add_argument("copy", type=Path)
    again = commands.add_parser(
        "replay", help="run a project's replay with the pinned Quint; downloads nothing",
        usage="quint-spec replay -- command [argument ...]",
    )
    again.add_argument("arguments", nargs="+", metavar="command")
    return parser


def _interrupt(number: int, _frame) -> None:
    raise SystemExit(128 + number)


def _show(document: dict) -> None:
    print(json.dumps(document, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    try:
        args = _parser().parse_args(argv)
    except SystemExit as error:
        return system_exit_code(error)
    # Without this, stopping the command would leave the Java server running.
    previous: Callable | int | None = signal.signal(signal.SIGTERM, _interrupt)
    try:
        if args.command == "check":
            limits = Limits(args.full_steps, args.simple_steps, args.samples)
            document = check_spec(args.spec, limits)
            _show(document)
            return EXIT_CODES[document["result"]]
        if args.command == "replay":
            document = replay(args.arguments)
            _show(document)
            return REPLAY_EXIT_CODES[document["result"]]
        if args.command == "export" and args.check:
            current = copy_is_current(args.spec, args.copy)
            _show({"result": "same" if current else "different", "copy": str(args.copy)})
            return 0 if current else 1
        if args.command == "export":
            export(args.spec, args.copy)
        elif args.command == "extract":
            sys.stdout.write(_read_spec(args.spec).text)
        elif args.command == "install":
            _show(install())
        else:
            _show(status())
        return 0
    except (QuintError, OSError) as error:
        print(f"quint-spec: {error}", file=sys.stderr)
        return 2
    except TimedOut:
        print("quint-spec: the command took too long", file=sys.stderr)
        return 2
    finally:
        signal.signal(signal.SIGTERM, previous)
