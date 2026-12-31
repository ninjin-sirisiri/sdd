from __future__ import annotations

from collections.abc import Iterable
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import NoReturn

from sddlib.claude_registration import claude_registration
from sddlib import html_auto_state, html_finish
from sddlib.html_policy import (
    RECEIPT_DIRECTORY,
    SHARED_CSS,
    GitChange,
    PolicyInputError,
    _slugify,
    _source_headings,
    bootstrap_documents,
    check_edit,
    check_freshness,
    check_registrations,
    resolve_target,
    validate_html,
)
from sddlib.pack import pack_root


class CLIInputError(ValueError):
    """Invalid command-line or stdin input."""


def _result_error(message: str) -> dict[str, object]:
    return {
        "decision": "deny",
        "message": message,
        "paths": [],
        "expected_digests": {},
    }


def _write_result(result: dict[str, object], exit_code: int) -> int:
    sys.stdout.write(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n")
    return exit_code


def _fail(message: str, exit_code: int = 2) -> NoReturn:
    raise CLIInputError(message)


def _normalize_edit_paths(root: Path, value: object, label: str) -> object:
    if not isinstance(value, list):
        raise CLIInputError(f"{label} must be a JSON array of paths")
    for path in value:
        # The policy resolver is deliberately called before the policy action so
        # every host sees the same repository-relative path validation.
        resolve_target(root, path)  # type: ignore[arg-type]
    return value


def _edit_check(root: Path) -> tuple[dict[str, object], int]:
    try:
        raw = sys.stdin.read()
    except OSError as exc:
        return _result_error(f"cannot read edit-check input: {exc}"), 2
    try:
        payload = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        return _result_error(f"edit-check input must be valid JSON: {exc}"), 2
    if not isinstance(payload, dict):
        return _result_error("edit-check input must be a JSON object"), 2

    allowed = {"operation", "paths", "bootstrap_paths", "new_source_paths"}
    unknown = sorted(set(payload) - allowed)
    if unknown:
        return _result_error(
            "edit-check input contains unknown field(s): " + ", ".join(unknown)
        ), 2
    if payload.get("operation") != "edit":
        return _result_error("edit-check operation must be 'edit'"), 2
    if "paths" not in payload:
        return _result_error("edit-check input requires paths"), 2

    try:
        paths = _normalize_edit_paths(root, payload["paths"], "paths")
        bootstrap_paths = _normalize_edit_paths(
            root, payload.get("bootstrap_paths", []), "bootstrap_paths"
        )
        new_source_paths = _normalize_edit_paths(
            root, payload.get("new_source_paths", []), "new_source_paths"
        )
        policy_result = check_edit(
            root,
            paths,  # type: ignore[arg-type]
            bootstrap_paths,  # type: ignore[arg-type]
            new_source_paths,  # type: ignore[arg-type]
        )
    except PolicyInputError as exc:
        return exc.result, exc.exit_code
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        return _result_error(f"edit-check failed: {exc}"), 2
    return policy_result, 0 if policy_result["decision"] == "allow" else 1


def _parse_check_args(
    args: list[str],
) -> tuple[str, str | None, list[str], list[str]]:
    if not args:
        _fail("check requires exactly one of --staged, --base REF, or explicit paths")

    mode: str | None = None
    reference: str | None = None
    explicit: list[str] = []
    bootstrap: list[str] = []
    index = 0
    while index < len(args):
        argument = args[index]
        if argument == "--staged":
            if mode is not None or explicit:
                _fail("check accepts exactly one source mode")
            mode = "staged"
        elif argument == "--base":
            if mode is not None or explicit:
                _fail("check accepts exactly one source mode")
            if index + 1 >= len(args) or not args[index + 1]:
                _fail("--base requires REF")
            mode = "base"
            reference = args[index + 1]
            index += 1
        elif argument == "--paths":
            if mode is not None or explicit:
                _fail("check accepts exactly one source mode")
            if index + 1 >= len(args):
                _fail("--paths requires at least one path")
            mode = "paths"
            tail = args[index + 1 :]
            if any(item.startswith("-") for item in tail):
                _fail("check accepts exactly one source mode")
            explicit.extend(tail)
            break
        elif argument == "--bootstrap":
            if mode not in {"staged", "base"}:
                _fail("--bootstrap requires --staged or --base REF")
            tail = args[index + 1 :]
            if not tail or any(item.startswith("-") for item in tail):
                _fail("--bootstrap requires at least one Target Markdown path")
            bootstrap.extend(tail)
            index = len(args)
            break
        elif argument.startswith("-"):
            _fail(f"unknown check option: {argument}")
        else:
            if mode is not None:
                _fail("check accepts exactly one source mode")
            explicit.append(argument)
        index += 1

    if mode is None:
        if not explicit:
            _fail("check requires at least one explicit path")
        mode = "paths"
    if mode in {"staged", "base"} and index + 1 < len(args):
        _fail("check accepts exactly one source mode")
    return mode, reference, explicit, bootstrap


def _parse_git_changes(output: bytes) -> list[GitChange]:
    fields = output.split(b"\0")
    if fields and fields[-1] == b"":
        fields.pop()
    changes: list[GitChange] = []
    index = 0
    while index < len(fields):
        try:
            status = fields[index].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise CLIInputError("git status contains a non-UTF-8 status") from exc
        index += 1
        count = 2 if status[:1] in {"R", "C"} else 1
        if index + count > len(fields):
            raise CLIInputError("git status output is truncated")
        try:
            paths = tuple(fields[index + offset].decode("utf-8") for offset in range(count))
        except UnicodeDecodeError as exc:
            raise CLIInputError("git status contains a non-UTF-8 path") from exc
        index += count
        changes.append(GitChange(status, paths))
    return changes


def _git_changes(root: Path, mode: str, reference: str | None, paths: list[str]) -> list[GitChange]:
    if mode == "paths":
        return [GitChange("M", (path,)) for path in paths]
    if mode == "staged":
        command = ["git", "diff", "--cached", "--name-status", "--find-renames", "-z"]
    else:
        if reference is None:
            raise CLIInputError("check base reference is missing")
        command = [
            "git",
            "diff",
            "--name-status",
            "--find-renames",
            f"{reference}...HEAD",
            "-z",
        ]
    try:
        completed = subprocess.run(
            command,
            cwd=root,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as exc:
        raise CLIInputError(f"cannot execute git diff: {exc}") from exc
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", errors="replace").strip()
        raise CLIInputError(f"git diff failed: {detail or 'unknown error'}")
    return _parse_git_changes(completed.stdout)


def _git_show(root: Path, spec: str) -> bytes | None:
    """Read one Git object, returning ``None`` when the path is not present."""

    completed = subprocess.run(
        ["git", "show", spec],
        cwd=root,
        # The markers below are English, so keep git from translating its messages.
        # LC_ALL=C also makes gettext ignore LANGUAGE; paths stay raw bytes.
        env={**os.environ, "LC_ALL": "C"},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if completed.returncode == 0:
        return completed.stdout
    detail = completed.stderr.decode("utf-8", errors="replace").strip()
    if any(
        marker in detail
        for marker in (
            "does not exist",
            "not in the index",
            "exists on disk",
            "invalid object name",
            "unknown revision",
        )
    ):
        return None
    raise CLIInputError(f"cannot read Git object {spec}: {detail or 'unknown error'}")


class _GitBlobReader:
    """Authoritative staged-tree reader that never falls back to the worktree."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.cache: dict[str, bytes | None] = {}

    def read(self, relative: str) -> bytes | None:
        if relative not in self.cache:
            self.cache[relative] = _git_show(self.root, f":{relative}")
        return self.cache[relative]


def _git_paths(root: Path, spec: str) -> list[str]:
    completed = subprocess.run(
        ["git", "ls-files", "-z"] if spec == "index" else ["git", "ls-tree", "-r", "-z", "--name-only", spec],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", errors="replace").strip()
        raise CLIInputError(
            f"git cannot list {spec} paths: {detail or 'unknown error'}"
        )
    return [
        value.decode("utf-8")
        for value in completed.stdout.split(b"\0")
        if value
    ]


def _target_companions(root: Path, paths: Iterable[str]) -> list[str]:
    companions: set[str] = set()
    for path in paths:
        if not isinstance(path, str) or not path.endswith(".html"):
            continue
        try:
            target = resolve_target(root, path)
        except (PolicyInputError, OSError, RuntimeError):
            continue
        if target is not None and target.companion_relative == path:
            companions.add(path)
    return sorted(companions)


def _git_index_companions(root: Path) -> list[str]:
    return _target_companions(root, _git_paths(root, "index"))


def _worktree_companions(root: Path) -> list[str]:
    paths: list[str] = []
    candidates = ["CONTEXT.html"]
    for directory in ("docs/adr", "docs/sdd/specs", "docs/sdd/plans"):
        folder = root / directory
        if folder.is_dir():
            candidates.extend(
                path.relative_to(root).as_posix()
                for path in sorted(folder.glob("*.html"))
                if path.is_file()
            )
    return _target_companions(root, candidates)


def _baseline_revision(root: Path, mode: str, reference: str | None) -> str | None:
    if mode == "staged":
        command = ["git", "rev-parse", "--verify", "HEAD"]
    elif mode == "base" and reference is not None:
        command = ["git", "merge-base", reference, "HEAD"]
    else:
        return None
    completed = subprocess.run(
        command,
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if completed.returncode != 0:
        return None
    value = completed.stdout.decode("utf-8", errors="replace").strip()
    return value.splitlines()[0] if value else None


def _git_receipts(root: Path, revision: str | None) -> dict[str, bytes]:
    if revision is None:
        return {}
    receipts: dict[str, bytes] = {}
    paths = _git_paths(root, revision)
    for path in paths:
        if not path.startswith(RECEIPT_DIRECTORY + "/") or not path.endswith(".json"):
            continue
        data = _git_show(root, f"{revision}:{path}")
        if data is not None:
            receipts[path] = data
    return receipts


def under_claude_code() -> bool:
    """Whether Claude Code runs this command: it sets ``CLAUDECODE=1``.

    HTML auto authoring changes nothing for a terminal or CI.
    """

    return os.environ.get("CLAUDECODE") == "1"


def _await_html(root: Path, paths: list[str]) -> list[str]:
    """Wait for, or create, stale companions of an enabled repository.

    Returns why each one that is still stale could not be created.  Only
    explicit paths wait: ``--staged`` and ``--base`` never call a model.  Outside
    Claude Code nothing is waited for, read or reported.
    """

    if not under_claude_code():
        return []
    targets = {}
    for path in paths:
        target = resolve_target(root, path)
        if target is not None:
            targets[target.source_relative] = target
    if not targets:
        return []
    setting = html_auto_state.load_setting(root)
    if setting.status == html_auto_state.UNREADABLE:
        raise CLIInputError(
            "HTML auto authoring setting is unreadable: "
            f"{setting.path or root}: {setting.reason}"
        )
    if setting.status != html_auto_state.ENABLED:
        return []

    # Imported late: repositories that never enable it need none of it.
    from sddlib import html_worker

    deadline = time.monotonic() + html_worker.LIMITS.wait
    failures = []
    for target in targets.values():
        outcome = html_worker.ensure(target, deadline)
        if not outcome.ok:
            failures.append(outcome.message)
        if outcome.status == "interrupted":
            break  # do not start another creation after being told to stop
    return failures


def _check(root: Path, args: list[str]) -> tuple[dict[str, object], int]:
    mode, reference, paths, bootstrap = _parse_check_args(args)
    failures = _await_html(root, paths) if mode == "paths" else []
    changes = _git_changes(root, mode, reference, paths)
    read_blob = None
    companions: list[str] | None = None
    if mode == "staged":
        read_blob = _GitBlobReader(root).read
        companions = _git_index_companions(root)
    elif mode == "base":
        companions = _worktree_companions(root)
    revision = _baseline_revision(root, mode, reference)
    baseline = _git_receipts(root, revision)
    policy_result = check_freshness(
        root,
        changes,
        bootstrap,
        read_blob=read_blob,
        companions=companions,
        baseline_receipts=baseline,
        require_embedded=mode != "paths",
        read_base=(
            None
            if revision is None
            else lambda relative: _git_show(root, f"{revision}:{relative}")
        ),
    )
    if failures:
        policy_result = {
            **policy_result,
            "decision": "deny",
            "message": "\n\n".join([*failures, str(policy_result["message"])]),
        }
    return policy_result, 0 if policy_result["decision"] == "allow" else 1


def _validate(root: Path, args: list[str]) -> tuple[dict[str, object], int]:
    if not args or any(argument.startswith("-") for argument in args):
        raise CLIInputError("validate requires explicit Target paths")

    targets = {}
    for path in args:
        target = resolve_target(root, path)
        if target is not None:
            targets[target.source_relative] = target

    if not targets:
        return {
            "decision": "allow",
            "message": "No synchronized target documents are affected.",
            "paths": [],
            "expected_digests": {},
            "violations": [],
            "warnings": [],
        }, 0

    paths: list[str] = []
    expected_digests: dict[str, str] = {}
    violations: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    for target in targets.values():
        result = validate_html(root, target.source_path, target.companion_path)
        paths.extend(result["paths"])  # type: ignore[arg-type]
        expected_digests.update(result["expected_digests"])  # type: ignore[arg-type]
        violations.extend(result["violations"])  # type: ignore[arg-type]
        warnings.extend(result["warnings"])  # type: ignore[arg-type]

    unique_paths = list(dict.fromkeys(paths))
    if violations:
        message = "HTML validation failed: " + " ".join(
            item["message"] for item in violations
        )
        decision = "deny"
    else:
        message = "All requested HTML companions are valid."
        decision = "allow"
    return {
        "decision": decision,
        "message": message,
        "paths": unique_paths,
        "expected_digests": expected_digests,
        "violations": violations,
        "warnings": warnings,
    }, 0 if decision == "allow" else 1


def _bootstrap(root: Path, args: list[str]) -> tuple[dict[str, object], int]:
    if not args or any(argument.startswith("-") for argument in args):
        raise CLIInputError("bootstrap requires explicit Target Markdown paths")
    policy_result = bootstrap_documents(root, args)
    return policy_result, 0 if policy_result["decision"] == "allow" else 1


def expected_headings(markdown: str) -> list[dict[str, object]]:
    """List the headings a companion must carry, in document order.

    The parsing and id numbering are the ones ``validate_html`` uses.
    """

    used: dict[str, int] = {}
    return [
        {"level": level, "text": text, "id": _slugify(text, used)}
        for level, text in _source_headings(markdown)
    ]


def _prepare(root: Path, args: list[str]) -> tuple[dict[str, object], int]:
    if len(args) != 1:
        raise CLIInputError("prepare requires exactly one Target Markdown path")
    target = resolve_target(root, args[0])
    if target is None or Path(args[0]).suffix != ".md":
        raise CLIInputError(f"not a Target Markdown document: {args[0]}")
    if not target.source_path.is_file():
        raise CLIInputError(f"Markdown source {target.source_relative} is unavailable")
    source = target.source_path.read_bytes()
    try:
        markdown = source.decode("utf-8")
    except UnicodeDecodeError:
        raise CLIInputError(
            f"Markdown source {target.source_relative} is not UTF-8"
        ) from None

    digest = f"sha256:{hashlib.sha256(source).hexdigest()}"
    headings = expected_headings(markdown)
    placed = html_finish.place_stylesheet(target.repository_root)
    companion = target.companion_relative
    return {
        "decision": "allow",
        "message": (
            f"Author only the content of body in {companion}; do not copy the meta "
            "element or the heading ids. Then run this to check it and add them, the "
            f"CSS and the outline: {html_finish.finish_command(target.source_relative)}"
        ),
        "paths": [target.source_relative, companion],
        "expected_digests": {companion: digest},
        "companion": companion,
        "meta": f'<meta name="sdd-source-digest" content="{digest}">',
        "headings": headings,
        "stylesheet": {"path": SHARED_CSS, "placed": placed},
    }, 0


def _author(root: Path, args: list[str]) -> tuple[dict[str, object], int]:
    if len(args) != 1:
        raise CLIInputError("author requires exactly one Target Markdown path")
    target = resolve_target(root, args[0])
    if target is None or Path(args[0]).suffix != ".md":
        raise CLIInputError(f"not a Target Markdown document: {args[0]}")
    if not target.source_path.is_file():
        raise CLIInputError(f"Markdown source {target.source_relative} is unavailable")

    from sddlib import html_worker

    outcome = html_worker.author(target)
    saved = outcome.status == "saved"
    return {
        "decision": "allow" if saved else "deny",
        "message": f"Created {target.companion_relative}. {html_finish.AUTOMATIC}" if saved else outcome.message,
        "paths": [target.source_relative, target.companion_relative],
        "expected_digests": {},
        "worker": {"status": outcome.status, "reason": outcome.reason},
    }, 0 if saved else 2 if outcome.reason == "setting" else 1


def _restyle(root: Path, args: list[str]) -> tuple[dict[str, object], int]:
    if not args or (args != ["--all"] and any(path.startswith("-") for path in args)):
        raise CLIInputError("usage: html-docs restyle {--all | <target>.md ...}")
    if args == ["--all"]:
        paths = [path for path in _worktree_companions(root) if (root / path).is_file()]
    else:
        paths = args
    targets = {}
    for path in paths:
        target = resolve_target(root, path)
        if target is None:
            raise CLIInputError(f"not a Target document: {path}")
        targets[target.companion_relative] = target

    changed: list[str] = []
    unchanged: list[str] = []
    excluded: list[dict[str, str]] = []
    failed: list[dict[str, str]] = []
    if targets:
        # One stylesheet for all of them, so a bad one stops before the first.
        css = html_finish.load_css(root)
        html_finish.place_stylesheet(root)
    for companion, target in targets.items():
        if os.path.lexists(target.receipt_path):
            reason = f"{target.receipt_relative} records the verification of its exact bytes"
            excluded.append({"path": companion, "reason": reason})
            continue
        try:
            (changed if html_finish.restyle(target, css) else unchanged).append(companion)
        except html_finish.PageError as exc:
            failed.append({"path": companion, "reason": str(exc)})

    message = [
        f"Updated the CSS and the security policy of {len(changed)} HTML file(s) from "
        f"{SHARED_CSS}; {len(unchanged)} already had them. Text and source digests were "
        "not changed."
    ]
    if changed:
        message.append(html_finish.AUTOMATIC)
    for label, entries in (("Left as they were", excluded), ("Not updated", failed)):
        if entries:
            details = "; ".join(f"{item['path']}: {item['reason']}" for item in entries)
            message.append(f"{label}: {details}.")
    return {
        "decision": "deny" if failed else "allow",
        "message": " ".join(message),
        "paths": list(targets),
        "expected_digests": {},
        "changed": changed,
        "unchanged": unchanged,
        "excluded": excluded,
        "failed": failed,
    }, 1 if failed else 0


def _finish(root: Path, args: list[str]) -> tuple[dict[str, object], int]:
    if len(args) != 1:
        raise CLIInputError("finish requires exactly one Target Markdown path")
    target = resolve_target(root, args[0])
    if target is None or Path(args[0]).suffix != ".md":
        raise CLIInputError(f"not a Target Markdown document: {args[0]}")
    companion = target.companion_relative

    def refused(message: str, code: int, problems: tuple[str, ...] = ()):
        return {
            "decision": "deny",
            "message": message,
            "paths": [target.source_relative, companion],
            "expected_digests": {},
            "problems": list(problems),
        }, code

    setting = html_auto_state.load_setting(root)
    if setting.status == html_auto_state.UNREADABLE:
        return refused(
            f"{companion} was not changed: the HTML auto authoring setting cannot be read "
            f"({setting.path or root}: {setting.reason}). A person has to repair it.", 2
        )
    if setting.status != html_auto_state.DISABLED:
        return refused(
            f"{companion} was not changed: it is created automatically from "
            f"{target.source_relative} in this repository. Edit the Markdown instead.", 2
        )
    try:
        result = html_finish.finish(target, html_finish.load_css(root))
    except html_finish.PageError as exc:
        return refused(f"{companion} was not changed: {exc}.", 1, (str(exc),))
    if result.problems:
        return refused(
            f"{companion} was not changed and has no new source digest, because its body "
            f"does not pass the check against {target.source_relative}. Correct the body, "
            "save it, and run this command again:\n"
            + "\n".join(f"- {problem}" for problem in result.problems),
            1,
            result.problems,
        )
    state = "Finished" if result.changed else "Nothing to change in"
    return {
        "decision": "allow",
        "message": (
            f"{state} {companion}. sdd adds these to the HTML automatically: "
            f"{', '.join(result.added)}. This is expected; do not edit or remove them."
        ),
        "paths": [target.source_relative, companion],
        "expected_digests": {},
        "changed": result.changed,
        "problems": [],
    }, 0


_AUTO_USAGE = (
    "usage: html-docs auto {status|disable|enable "
    "[--author-model NAME] [--checker-model NAME]}"
)
_AUTO_NOTICE = (
    "HTML auto authoring is enabled for this repository and its worktrees. "
    "Target document contents are sent to a separate Claude, "
    "which uses your plan's usage allowance."
)


def _auto_models(args: list[str]) -> dict[str, str]:
    options = {"--author-model": "author_model", "--checker-model": "checker_model"}
    models: dict[str, str] = {}
    for index in range(0, len(args), 2):
        name = options.get(args[index])
        if name is None or name in models or index + 1 >= len(args):
            raise CLIInputError(_AUTO_USAGE)
        models[name] = args[index + 1]
    return models


def _stylesheet_warnings(cwd: Path) -> list[dict[str, str]]:
    """Report, without changing it, a stylesheet that is not the pack's."""

    completed = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True
    )
    if completed.returncode != 0:  # A bare repository has no stylesheet.
        return []
    stylesheet = Path(os.fsdecode(completed.stdout.removesuffix(b"\n"))) / SHARED_CSS
    try:
        if stylesheet.read_bytes() == (pack_root() / "assets" / "sdd.css").read_bytes():
            return []
    except FileNotFoundError:
        return []
    except OSError:
        pass  # Present but unreadable: it cannot be the pack's stylesheet.
    return [
        {
            "code": "stylesheet-differs",
            "path": SHARED_CSS,
            "message": f"{SHARED_CSS} differs from the pack's stylesheet; it was left unchanged.",
        }
    ]


def _auto(cwd: Path, args: list[str]) -> tuple[dict[str, object], int]:
    action, rest = (args[0], args[1:]) if args else (None, [])
    warnings: list[dict[str, str]] = []
    if action == "enable":
        setting = html_auto_state.enable(cwd, **_auto_models(rest))
        warnings = _stylesheet_warnings(cwd)
        message = " ".join([_AUTO_NOTICE, *(item["message"] for item in warnings)])
    elif action == "disable" and not rest:
        setting = html_auto_state.disable(cwd)
        message = "HTML auto authoring is disabled for this repository and its worktrees."
    elif action == "status" and not rest:
        setting = html_auto_state.load_setting(cwd)
        message = f"HTML auto authoring is {setting.status}."
    else:
        raise CLIInputError(_AUTO_USAGE)

    readable = setting.status != html_auto_state.UNREADABLE
    state: dict[str, object] = {
        "status": setting.status,
        "settingPath": None if setting.path is None else str(setting.path),
    }
    if readable:
        state["authorModel"] = setting.author_model
        state["checkerModel"] = setting.checker_model
    else:
        state["reason"] = setting.reason
        message = (
            f"HTML auto authoring setting is unreadable: {setting.path or cwd}: {setting.reason}"
        )
    return {
        "decision": "allow" if readable else "deny",
        "message": message,
        "paths": [],
        "expected_digests": {},
        "auto": state,
        "warnings": warnings,
    }, 0 if readable else 2


def _doctor(root: Path) -> dict[str, object]:
    result = check_registrations(root)
    claude = claude_registration(root)
    if claude is None:
        return result
    registrations = [
        claude if item["host"] == "claude" else item
        for item in result["registrations"]  # type: ignore[attr-defined]
    ]
    failed = [item["message"] for item in registrations if item["status"] != "enabled"]
    return {
        **result,
        "decision": "deny" if failed else "allow",
        "message": (
            "Host registration check failed: " + " ".join(failed)
            if failed
            else "The Claude Code registration is enabled."
        ),
        "paths": [item["path"] for item in registrations],
        "registrations": registrations,
    }


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments or arguments[0] not in {
        "edit-check",
        "check",
        "validate",
        "bootstrap",
        "prepare",
        "doctor",
        "host-api",
        "auto",
        "author",
        "restyle",
        "finish",
    }:
        return _write_result(
            _result_error(
                "usage: html-docs "
                "{edit-check|check|validate|bootstrap|prepare|doctor|host-api|auto|author|restyle|finish}"
            ),
            2,
        )

    if arguments[0] == "host-api":
        from sddlib.html_host_api import cli_main as host_api_main

        return host_api_main(arguments[1:], root=Path.cwd())

    command, command_args = arguments[0], arguments[1:]
    root = Path.cwd()
    try:
        if command == "edit-check":
            if command_args:
                raise CLIInputError("edit-check does not accept command-line arguments")
            policy_result, code = _edit_check(root)
        elif command == "check":
            policy_result, code = _check(root, command_args)
        elif command == "validate":
            policy_result, code = _validate(root, command_args)
        elif command == "bootstrap":
            policy_result, code = _bootstrap(root, command_args)
        elif command == "prepare":
            policy_result, code = _prepare(root, command_args)
        elif command == "auto":
            policy_result, code = _auto(root, command_args)
        elif command == "author":
            policy_result, code = _author(root, command_args)
        elif command == "restyle":
            policy_result, code = _restyle(root, command_args)
        elif command == "finish":
            policy_result, code = _finish(root, command_args)
        else:
            if command_args:
                raise CLIInputError("doctor does not accept command-line arguments")
            policy_result = _doctor(root)
            code = 0 if policy_result["decision"] == "allow" else 1
    except PolicyInputError as exc:
        policy_result, code = exc.result, exc.exit_code
    except (CLIInputError, OSError, RuntimeError, TypeError, ValueError) as exc:
        policy_result, code = _result_error(str(exc)), 2
    except Exception as exc:  # noqa: BLE001 - CLI execution boundary
        policy_result, code = _result_error(f"html-docs failed: {exc}"), 2
    return _write_result(policy_result, code)
