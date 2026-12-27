from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass, field
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

from .plan_check import _declarations, _git, _visible_lines, is_spec_path
from .plan_check_files import read_regular


STATE = "sdd-plan-check.json"
DIGEST = re.compile(r"[0-9a-f]{64}")
CLAUDE_CODE = "claude-code"
CONFIRM = "sdd-plan-check-state confirm"


@dataclass(frozen=True)
class State:
    selection: bool | None = None
    legacy_specs: dict[str, str] = field(default_factory=dict)


def _git_path(cwd: Path, *args: str) -> Path:
    return Path(os.fsdecode(_git(cwd, "rev-parse", *args).removesuffix(b"\n"))).resolve(strict=True)


def _common_dir(cwd: Path) -> Path:
    return _git_path(cwd, "--path-format=absolute", "--git-common-dir")


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def _read_state(common: Path) -> State:
    try:
        raw = read_regular(common, STATE)
        if raw is None:
            return State()
        data = json.loads(raw, object_pairs_hook=_object)
        if not isinstance(data, dict) or set(data) != {"version", "selection", "legacySpecs"}:
            raise ValueError("unexpected state fields")
        if type(data["version"]) is not int or data["version"] != 1:
            raise ValueError("unsupported state version")
        selection, registrations = data["selection"], data["legacySpecs"]
        if selection is not None and type(selection) is not bool:
            raise ValueError("invalid selection")
        if not isinstance(registrations, dict) or not all(
            is_spec_path(path) and isinstance(digest, str) and DIGEST.fullmatch(digest)
            for path, digest in registrations.items()
        ):
            raise ValueError("invalid legacy registrations")
        return State(selection, registrations)
    except (OSError, ValueError, RecursionError) as exc:
        raise OSError(f"{common / STATE}: invalid or unreadable plan check state: {exc}") from exc


def load_state(cwd: Path) -> State:
    return _read_state(_common_dir(cwd))


@contextmanager
def _mutation(common: Path):
    lock = common / (STATE + ".lock")
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise OSError(f"{lock}: plan check configuration is locked; retry after the other operation finishes") from exc
    try:
        yield
    finally:
        lock.rmdir()


def _save(common: Path, prior: State, state: State) -> None:
    if state == prior:
        return
    data = {"version": 1, "selection": state.selection, "legacySpecs": state.legacy_specs}
    temporary = NamedTemporaryFile(dir=common, prefix=STATE + ".", delete=False)
    path = Path(temporary.name)
    try:
        with temporary:
            temporary.write((json.dumps(data, sort_keys=True, indent=2) + "\n").encode())
        path.replace(common / STATE)
    finally:
        path.unlink(missing_ok=True)


def _report(root: Path, state: State, *, as_json: bool) -> None:
    if state.selection:
        status = "pending"
        reason = f"run {CONFIRM} in this Claude Code session; only the hook's own message confirms it"
    else:
        status = "disabled"
        reason = "explicitly disabled" if state.selection is False else "unselected"
    if as_json:
        print(json.dumps({"checkout": str(root), "selection": state.selection, "status": status,
                          "diagnostic": reason, "legacySpecs": state.legacy_specs}))
    else:
        print(f"Plan check {status}: {root}: {reason}")


def _register(root: Path, path: str, digest: str) -> None:
    if not is_spec_path(path):
        raise ValueError("expected a repository-relative individual spec path (docs/sdd/specs/*.md)")
    if not DIGEST.fullmatch(digest):
        raise ValueError("confirmation must be the reviewed SHA-256 (64 lowercase hex digits)")
    raw = read_regular(root, path)
    if raw is None:
        raise ValueError(f"{path}: spec does not exist")
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"{path}: SHA-256 does not match reviewed bytes; review the exact spec again")
    if _declarations(list(_visible_lines(raw.decode("utf-8")))):
        raise ValueError(f"{path}: a spec with an Acceptance contract declaration is not legacy")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage repository-local SDD plan check settings.")
    commands = parser.add_subparsers(dest="command", required=True)
    status = commands.add_parser("status", help="show local choice and readiness, not session activation")
    status.add_argument("--json", action="store_true")
    select = commands.add_parser("select", help="apply the human's choice at sdd-design entry only")
    select.add_argument("choice", choices=("enable", "disable"))
    confirm = commands.add_parser("confirm", help="ask the Claude Code hook to confirm activation in this session")
    for command in (status, select, confirm):
        command.add_argument("--host", choices=(CLAUDE_CODE,), default=CLAUDE_CODE,
                             help="accepted for compatibility; Claude Code is the only host")
    register = commands.add_parser("register-legacy", help="record one explicitly confirmed pre-adoption approved spec")
    register.add_argument("path")
    register.add_argument("--confirm-sha256", required=True, help="attest approval of exactly these reviewed bytes")
    args = parser.parse_args(argv)
    try:
        root = _git_path(Path.cwd(), "--show-toplevel")
        common = _common_dir(root)
        if args.command == "status":
            _report(root, _read_state(common), as_json=args.json)
            return 0
        if args.command == "confirm":
            # The attestation must come from the host hook, never from this process.
            choice = "enabled" if _read_state(common).selection else "disabled"
            print(f"Local selection for {root}: {choice}.")
            print("This output is not a confirmation. Only the message attached to this command by the "
                  "Claude Code PreToolUse hook confirms the plan check; without it, activation is pending.")
            return 0
        with _mutation(common):
            state = _read_state(common)
            if args.command == "register-legacy":
                _register(root, args.path, args.confirm_sha256)
                _save(common, state, State(state.selection, {**state.legacy_specs, args.path: args.confirm_sha256}))
                print(f"Registered legacy spec {args.path} ({args.confirm_sha256}); verify coverage manually")
                return 0
            choice = State(args.choice == "enable", state.legacy_specs)
            _save(common, state, choice)
            _report(root, choice, as_json=False)
            return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Plan check pending: {exc}", file=sys.stderr)
        return 2
