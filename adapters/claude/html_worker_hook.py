#!/usr/bin/env python3
"""Claude Code hooks of HTML auto authoring.

PostToolUse (``asyncRewake``) creates the companion after a Markdown edit. It
exits 2 with the reason when that fails, which tells the main AI, and is silent
otherwise.

PreToolUse on Bash holds ``git commit`` until the changed Target documents have
their HTML, and denies a commit that would not hold both. It only ever denies or
says nothing, never changes the index, and answers before its registered
timeout, because a hook that times out lets the command through.

Both do nothing in a repository that has not enabled auto authoring. This hook
starts for every Bash command, so everything else is imported when needed.
"""

from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import shlex
import sys
from typing import Any

ADAPTERS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADAPTERS))
sys.path.insert(0, str(ADAPTERS.parent / "scripts"))

FILE_TOOLS = {"Edit", "Write", "MultiEdit"}
# The commit hook gives up, and denies, after this long: past the 600 s it waits
# for HTML and inside the registered 660 s.
ANSWER_BY = 630.0
GIT_TIMEOUT = 30.0
TARGET_PATHS = ("CONTEXT.md", "CONTEXT.html", "docs/adr", "docs/sdd/specs", "docs/sdd/plans")
STOPPED = "git commit was stopped"


class _Late(BaseException):
    """The commit hook is about to run out of time."""


def _html_docs(*arguments: str) -> str:
    return shlex.join(["python3", str(ADAPTERS.parent / "scripts" / "html-docs"), *arguments])


# ---------------------------------------------------------------------------
# After a Markdown edit


def after_edit(payload: dict[str, Any]) -> str | None:
    """Create the companion of an edited Target Markdown; why it failed."""

    tool_input = payload.get("tool_input")
    if payload.get("tool_name") not in FILE_TOOLS or not isinstance(tool_input, dict):
        return None
    raw = tool_input.get("file_path")
    if not isinstance(raw, str) or not raw.endswith(".md"):
        return None

    from _claude_paths import absolute_path, checkout_of, relative_inside, session_directory
    from sddlib.html_auto_state import DISABLED, load_setting
    from sddlib.html_policy import PolicyInputError, resolve_target

    path = absolute_path(session_directory(payload), raw)
    checkout = checkout_of(path.parent)
    if checkout is None:
        return None
    root = checkout[0]
    relative = relative_inside(path, root)
    if relative is None:
        return None
    try:
        target = resolve_target(root, relative)
    except PolicyInputError:
        return None  # the pre-save hook reports unusable document paths
    if target is None or target.source_relative != relative.as_posix():
        return None
    if load_setting(root).status == DISABLED:
        return None
    try:
        from sddlib import html_worker

        # An unreadable setting comes back as a failure, without a worker.
        outcome = html_worker.on_edit(target)
    except Exception as exc:  # noqa: BLE001 - the main AI must hear of it
        return (
            f"HTML was not created for {target.source_relative}: "
            f"{type(exc).__name__}: {exc}. Do not write the HTML yourself. "
            f"A person can ask to try again, from {root}:\n"
            + _html_docs("author", target.source_relative)
        )
    return outcome.message if outcome.status == "failed" else None


# ---------------------------------------------------------------------------
# Before a commit


def _git(root: Path, *arguments: str, allowed: tuple[int, ...] = (0,)):
    import subprocess

    completed = subprocess.run(
        ["git", *arguments],
        cwd=root,
        # Reading must not refresh the person's index.
        env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
        capture_output=True,
        timeout=GIT_TIMEOUT,
        check=False,
    )
    if completed.returncode not in allowed:
        detail = completed.stderr.decode("utf-8", "replace").strip()
        raise OSError(f"git {arguments[0]} failed: {detail}")
    return completed


def _blob(root: Path, relative: str) -> bytes | None:
    """The indexed bytes, or ``None`` when the index has no such path."""

    completed = _git(root, "cat-file", "blob", f":{relative}", allowed=(0, 128))
    return completed.stdout if completed.returncode == 0 else None


def _read(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _staged(root: Path) -> dict[str, str]:
    output = _git(root, "diff", "--cached", "--name-status", "--no-renames", "-z").stdout
    fields = [os.fsdecode(field) for field in output.split(b"\0")[:-1]]
    return dict(zip(fields[1::2], fields[::2]))


def _changed(root: Path) -> dict[str, str]:
    """Target paths that differ in the index or the working tree."""

    output = _git(
        root, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all",
        "--", *TARGET_PATHS,
    ).stdout
    entries = [os.fsdecode(entry) for entry in output.split(b"\0")[:-1]]
    return {entry[3:]: entry[:2] for entry in entries}


def _targets(root: Path, paths) -> list:
    from sddlib.html_policy import resolve_target

    found = {}
    for path in paths:
        if path.startswith(("CONTEXT.", "docs/")) and path.endswith((".md", ".html")):
            target = resolve_target(root, path)
            if target is not None:
                found[target.source_relative] = target
    return [found[source] for source in sorted(found)]


def _index_has_html(root: Path, target, source: bytes) -> bool:
    """Whether the index holds HTML made for these Markdown bytes."""

    import hashlib

    from sddlib.html_policy import parse_digest_metadata

    page = _blob(root, target.companion_relative)
    if page is None:
        return False
    return parse_digest_metadata(page).digest == f"sha256:{hashlib.sha256(source).hexdigest()}"


def _command(root: Path, *arguments: str) -> str:
    return shlex.join(["git", "-C", str(root), *arguments])


def _unreadable(root: Path, setting, targets: list) -> str:
    return (
        f"{STOPPED}: the HTML auto authoring setting cannot be read "
        f"({setting.path or root}: {setting.reason}), so commits that change Target "
        f"documents are stopped: {', '.join(t.source_relative for t in targets)}. "
        f"A person has to repair that setting; {_html_docs('auto', 'status')} shows it."
    )


def _undetermined(root: Path, setting) -> str | None:
    """A command whose files are unknown: stop it if any could be a document."""

    from sddlib.html_auto_state import UNREADABLE

    changed = _changed(root)
    targets = _targets(root, changed)
    if not targets:
        return None
    if setting.status == UNREADABLE:
        return _unreadable(root, setting, targets)
    documents = {p for t in targets for p in (t.source_relative, t.companion_relative)}
    unstaged = sorted(
        path for path, state in changed.items()
        if path in documents and state[1] != " " and "U" not in state
    )
    lines = [
        f"{STOPPED}: this command does not show which files the commit takes, and "
        f"these Target documents have changes: {', '.join(t.source_relative for t in targets)}.",
        "Run git add and git commit as two separate commands. git commit must be the whole "
        "command, with no -a, -i, -o, -p or paths and nothing chained to it (a message from "
        "$(cat <<'EOF' ... EOF) is fine). It waits for the HTML and names any file still to add.",
    ]
    if unstaged:
        lines.append(_command(root, "add", "--", *unstaged))
    lines.append(
        "If these changes do not belong in this commit, add only your own files and then "
        "run git commit that way."
    )
    return "\n".join(lines)


def _staged_check(root: Path) -> tuple[bool, str]:
    """The existing ``html-docs check --staged``: index content only, no model."""

    import subprocess

    completed = subprocess.run(
        [sys.executable, str(ADAPTERS.parent / "scripts" / "html-docs"), "check", "--staged"],
        cwd=root,
        env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
        capture_output=True,
        timeout=GIT_TIMEOUT,
        check=False,
    )
    result = json.loads(completed.stdout)
    return completed.returncode == 0 and result["decision"] == "allow", str(result["message"])


@contextmanager
def _backstop(seconds: float):
    """Unwind, stopping any child, rather than be killed at the hook timeout."""

    import signal

    def late(_number, _frame):
        raise _Late(f"no answer within {seconds:.0f} s")

    previous = signal.signal(signal.SIGALRM, late)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def _missing(root: Path, targets: list, staged: dict[str, str]) -> tuple[list[str], list[str]]:
    """What to run so that the index holds each document and its HTML.

    Returns the commands that complete it, and a note for HTML that is staged
    without its Markdown, which no added file can fix.
    """

    from sddlib.html_finish import only_automatic_changed
    from sddlib.html_policy import SHARED_CSS

    add: list[str] = []
    remove: list[str] = []
    alone: list[str] = []
    for target in targets:
        source, companion = target.source_relative, target.companion_relative
        indexed = _blob(root, source)
        if staged.get(source) == "D" and indexed is None:
            if _blob(root, companion) is not None:
                (remove if (root / companion).is_file() else add).append(companion)
            continue
        if source not in staged and companion in staged:
            before = _git(root, "cat-file", "blob", f"HEAD:{companion}", allowed=(0, 128))
            if not only_automatic_changed(
                before.stdout if before.returncode == 0 else None, _blob(root, companion)
            ):
                alone.append(companion)
        if indexed is not None and _index_has_html(root, target, indexed):
            continue
        if not (root / companion).is_file():
            continue
        add.extend(path for path in (source, companion) if _read(root / path) != _blob(root, path))
    if any(path.endswith(".html") for path in add):
        if (root / SHARED_CSS).is_file() and _blob(root, SHARED_CSS) is None:
            add.append(SHARED_CSS)

    commands = []
    if add:
        commands.append(_command(root, "add", "--", *add))
    if remove:
        commands.append(_command(root, "rm", "--", *remove))
    if commands:
        commands.insert(0, "Run this, then git commit again as its own command:")
    note = []
    if alone:
        note.append("To commit without the HTML that is staged without its Markdown:")
        note.append(_command(root, "restore", "--staged", "--", *alone))
    return commands, note


def _indexed(root: Path, setting) -> str | None:
    """A plain ``git commit``: the index must end up with matching pairs."""

    from sddlib.html_auto_state import UNREADABLE

    staged = _staged(root)
    targets = _targets(root, staged)
    if not targets:
        return None
    if setting.status == UNREADABLE:
        return _unreadable(root, setting, targets)

    waiting, stale = [], []
    for target in targets:
        if staged.get(target.source_relative) not in {"A", "M", "T"}:
            continue
        source = _blob(root, target.source_relative)
        if source is None:
            continue
        if _read(target.source_path) == source:
            waiting.append(target)
        elif not _index_has_html(root, target, source):
            stale.append(target.source_relative)
    if stale:
        return "\n".join(
            [
                f"{STOPPED} without waiting: {', '.join(stale)} in the index differs from the "
                "working tree, and the index has no HTML for the indexed content. HTML is "
                "created only for the working tree. Stage the current Markdown, then run "
                "git commit again as its own command; it waits and names the HTML to add:",
                _command(root, "add", "--", *stale),
            ]
        )

    failures = []
    if waiting:
        import time

        from sddlib import html_worker

        deadline = time.monotonic() + html_worker.LIMITS.wait
        for target in waiting:
            outcome = html_worker.ensure(target, deadline)
            if not outcome.ok:
                failures.append(outcome.message)
            if outcome.status == "interrupted":
                break  # do not start another creation after being told to stop
    passed, message = _staged_check(root)
    if passed and not failures:
        return None
    documents = ", ".join(t.source_relative for t in targets)
    lines = [
        f"{STOPPED}: the commit would not hold each Target document with its current HTML. "
        f"Staged: {documents}."
    ]
    if failures:  # there is no current HTML to add yet
        return "\n".join([*lines, *failures])
    commands, note = _missing(root, targets, staged)
    # The check's advice is to write the HTML, so it is only quoted when adding
    # or removing files is not the answer.
    return "\n".join([*lines, *(commands or [message, *note])])


def _is_commit_alias(directory: Path, name: str) -> bool:
    value = _git(directory, "config", "--get", f"alias.{name}", allowed=(0, 1)).stdout
    return b"commit" in value


def before_commit(payload: dict[str, Any], roots: list[Path]) -> str | None:
    """Why the Bash command may not run; adds each repository read to ``roots``."""

    tool_input = payload.get("tool_input")
    if payload.get("tool_name") != "Bash" or not isinstance(tool_input, dict):
        return None
    command = tool_input.get("command")
    if not isinstance(command, str):
        return None

    from _claude_commits import find_commits, may_commit

    if not may_commit(command):
        return None

    from _claude_paths import checkout_of, session_directory

    base = session_directory(payload)
    found: dict[Path, list] = {}
    for commit in find_commits(command, base):
        if commit.dry_run:
            continue
        known = commit.directory is not None and commit.directory.is_dir()
        directory = commit.directory if known else base
        checkout = checkout_of(directory)
        if checkout is not None:
            determinable = known and commit.determinable
            found.setdefault(checkout[0], []).append((directory, commit.alias, determinable))
    if not found:
        return None

    from sddlib.html_auto_state import DISABLED, load_setting

    reasons = []
    for root, commits in found.items():
        roots.append(root)
        setting = load_setting(root)
        if setting.status == DISABLED:
            continue
        commits = [c for c in commits if c[1] is None or _is_commit_alias(c[0], c[1])]
        if not commits:
            continue
        # Only a command that is one plain commit is determinable.
        determinable = len(commits) == 1 and commits[0][2]
        reason = (_indexed if determinable else _undetermined)(root, setting)
        if reason:
            reasons.append(reason)
    return "\n\n".join(reasons) or None


def _nothing_to_guard(text: str, payload: Any, roots: list[Path]) -> bool:
    """After an error: is there surely no commit that auto authoring covers?"""

    if "commit" not in text.replace("\\", "").replace('"', "").replace("'", ""):
        return True
    from sddlib.html_auto_state import DISABLED, load_setting

    cwd = payload.get("cwd") if isinstance(payload, dict) else None
    places = roots or [Path(cwd) if isinstance(cwd, str) and cwd else Path.cwd()]
    return all(load_setting(place).status == DISABLED for place in places)


def commit_denial(raw: str) -> str | None:
    """The reason to deny, from the hook's standard input; errors deny too."""

    payload: Any = None
    roots: list[Path] = []
    try:
        with _backstop(ANSWER_BY):
            payload = json.loads(raw)
            return before_commit(payload, roots)
    except BaseException as exc:  # noqa: BLE001 - an unchecked commit must not pass
        try:
            command = payload["tool_input"]["command"]
        except (KeyError, TypeError):
            command = raw
        try:
            if _nothing_to_guard(str(command), payload, roots):
                return None
        except Exception:  # noqa: BLE001 - cannot tell, so deny
            pass
        return (
            f"{STOPPED}: the HTML check before the commit could not finish: "
            f"{type(exc).__name__}: {exc}. Run {_html_docs('doctor')} and try again."
        )


def main() -> int:
    raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    try:
        payload = json.loads(raw)
        event = payload.get("hook_event_name")
    except (ValueError, AttributeError, RecursionError):
        payload, event = None, None
    if event == "PostToolUse":
        message = after_edit(payload)
        if message is None:
            return 0
        sys.stderr.write(message + "\n")
        return 2
    reason = commit_denial(raw)
    if reason is not None:
        output = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
        sys.stdout.write(json.dumps({"hookSpecificOutput": output}) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
