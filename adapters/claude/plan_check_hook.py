#!/usr/bin/env python3
"""Claude Code translation of the SDD plan check.

PreToolUse rejects a changed plan Markdown before ``Write``, ``Edit``, or
``MultiEdit`` saves it. PostToolUse re-checks the saved bytes, because the
person can change a proposed edit while approving it. On the
``sdd-plan-check-state confirm`` command, PreToolUse attests that this session's
hook and validator work.

The hook only denies or reports. It never answers "allow", so the normal
permission prompt still applies, and it never writes files.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import Any

ADAPTERS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADAPTERS))
sys.path.insert(0, str(ADAPTERS.parent / "scripts"))

from _claude_paths import absolute_path, checkout_of, on_disk_case, session_directory
from sddlib.plan_check import Status, health_check, is_plan_path, validate_plan
from sddlib.plan_check_files import read_regular
from sddlib.plan_check_state import CLAUDE_CODE, CONFIRM, load_state

FILE_TOOLS = {"Write", "Edit", "MultiEdit"}
USE_WRITE = "Save the complete plan with the Write tool."
RECOVERY = (
    f"Resolve the reported cause, then run {CONFIRM} in this {CLAUDE_CODE} session "
    "and checkout to confirm the plan check."
)


class Undetermined(ValueError):
    """The bytes a tool would save cannot be established."""


def _context(event: str, message: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": message}}


def _deny(message: str) -> dict[str, Any]:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": message,
        }
    }


def _plan_target(base: Path, raw: str) -> tuple[Path, str, bool] | None:
    """``(checkout, plan path, goes through a symlink)`` for a selected plan."""

    path = on_disk_case(absolute_path(base, raw))
    physical = checkout_of(Path(os.path.realpath(path)))
    lexical = checkout_of(path)
    for found in (physical, lexical):
        if found is not None and is_plan_path(found[1].as_posix()):
            return found[0], found[1].as_posix(), physical != lexical
    return None


def _apply_edit(text: str, edit: Any) -> str:
    if not isinstance(edit, dict):
        raise Undetermined("edit entry is not an object")
    old, new = edit.get("old_string"), edit.get("new_string")
    if not isinstance(old, str) or not isinstance(new, str):
        raise Undetermined("edit has no old_string and new_string")
    old, new = old.replace("\r\n", "\n"), new.replace("\r\n", "\n")
    every = edit.get("replace_all") is True
    if not old:
        if text:
            raise Undetermined("empty old_string on a non-empty file")
        return new
    count = text.count(old)
    if count == 0:
        raise Undetermined("old_string does not match the file exactly")
    if count > 1 and not every:
        raise Undetermined("old_string matches more than once")
    # The host also removes the line break when it deletes a whole line.
    if not new and not old.endswith("\n") and old + "\n" in text:
        old += "\n"
    return text.replace(old, new) if every else text.replace(old, new, 1)


def _candidate(tool: str, tool_input: dict[str, Any], before: bytes | None) -> bytes:
    if tool == "Write":
        content = tool_input.get("content")
        if not isinstance(content, str):
            raise Undetermined("Write has no text content")
        return content.encode("utf-8")
    edits = [tool_input] if tool == "Edit" else tool_input.get("edits")
    if not isinstance(edits, list) or not edits:
        raise Undetermined(f"{tool} has no edits")
    text = (before or b"").decode("utf-8").replace("\r\n", "\n")
    for edit in edits:
        text = _apply_edit(text, edit)
    return text.encode("utf-8")


def _validate(root: Path, path: str, content: bytes, legacy_specs: dict[str, str]):
    return validate_plan(
        path, content, lambda spec: read_regular(root, spec), legacy_specs=legacy_specs,
    )


def _guard(event: str, tool: str, tool_input: dict[str, Any], target: tuple[Path, str, bool]) -> dict[str, Any]:
    root, path, symlink = target
    try:
        state = load_state(root)
    except OSError as exc:
        raise OSError(f"cannot read plan check state: {exc}") from exc
    if state.selection is not True:
        return {}
    if event == "PostToolUse":
        saved = read_regular(root, path)
        if saved is None:
            return {}
        result = _validate(root, path, saved, state.legacy_specs)
        if result.status not in (Status.INVALID, Status.ERROR):
            return {}
        return {
            "decision": "block",
            "reason": f"The saved plan does not pass the plan check: {result.diagnostic}. {USE_WRITE}",
        }
    if symlink:
        return _deny(f"{path}: cannot safely check content through a symlink. Save a regular file.")
    before = read_regular(root, path)
    try:
        content = _candidate(tool, tool_input, before)
    except (Undetermined, UnicodeError) as exc:
        return _deny(f"{path}: cannot determine the {tool} result: {exc}. {USE_WRITE}")
    if content == before:
        return {}
    result = _validate(root, path, content, state.legacy_specs)
    if result.status == Status.INVALID:
        return _deny(f"{result.diagnostic}. Correct the plan or save its valid spec first, then retry.")
    if result.status == Status.ERROR:
        return _deny(f"{result.diagnostic}. Resolve the reported input problem, then retry.")
    if result.status == Status.SKIP:
        return _context(event, result.diagnostic)
    return {}


def _attest(base: Path) -> dict[str, Any]:
    found = checkout_of(base)
    checkout = found[0] if found else base
    try:
        state = load_state(checkout)
        if state.selection is not True:
            message = f"Plan check disabled: {checkout}"
        elif health_check(state.legacy_specs).status != Status.PASS:
            raise OSError("validator health check did not pass")
        else:
            message = f"Plan check enabled: {checkout} (current hook and validator verified)"
    except Exception as exc:  # noqa: BLE001 - any failure leaves activation pending
        message = f"Plan check pending: {checkout}: {exc}. {RECOVERY}"
    return _context("PreToolUse", message)


def handle_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("tool_input"), dict):
        return {}
    event, tool = payload.get("hook_event_name"), payload.get("tool_name")
    tool_input = payload["tool_input"]
    if event not in ("PreToolUse", "PostToolUse"):
        return {}
    if tool == "Bash":
        command = tool_input.get("command")
        if event == "PreToolUse" and isinstance(command, str) \
                and "sdd-plan-check-state" in command and "confirm" in command:
            return _attest(session_directory(payload))
        return {}
    raw = tool_input.get("file_path")
    if tool not in FILE_TOOLS or not isinstance(raw, str) or not raw:
        return {}
    try:
        target = _plan_target(session_directory(payload), raw)
        if target is None:
            return {}
        return _guard(event, tool, tool_input, target)
    except Exception as exc:  # noqa: BLE001 - host process boundary
        # Unrelated files must stay writable when the check itself fails.
        if "docs/sdd/plans/" not in raw.replace(os.sep, "/").casefold():
            return {}
        message = f"{raw}: the plan check could not run: {exc}. {RECOVERY}"
        if event == "PostToolUse":
            return {"decision": "block", "reason": message}
        return _deny(message)


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (OSError, ValueError) as exc:
        # Without a payload the target is unknown; the HTML hook denies the edit.
        print(f"sdd plan check: malformed Claude payload: {exc}", file=sys.stderr)
        return 1
    result = handle_payload(payload)
    if result:
        sys.stdout.write(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
