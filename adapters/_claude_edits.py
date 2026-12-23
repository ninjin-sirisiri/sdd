"""The bytes a Claude Code ``Write``, ``Edit``, or ``MultiEdit`` call would save."""

from __future__ import annotations

from typing import Any


class Undetermined(ValueError):
    """The bytes a tool would save cannot be established."""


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
