#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import os
import shlex
import sys
from typing import Any

from pathlib import Path

ADAPTERS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADAPTERS))
sys.path.insert(0, str(ADAPTERS.parent / "scripts"))
from _claude_edits import Undetermined, _candidate
from _claude_paths import absolute_path, checkout_of, relative_inside, session_directory
from _policy import (
    PACK_ROOT,
    AdapterInputError,
    PolicyExecutionError,
    invoke_bootstrap,
    invoke_policy,
    invoke_validation,
    target_source_paths,
)
from sddlib.html_policy import (
    DigestStatus,
    PolicyInputError,
    Target,
    parse_digest_metadata,
    read_digest_metadata,
    resolve_target,
    validate_html,
)


EVENTS = {"PreToolUse", "PostToolUse"}
FILE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
# The tools whose saved HTML can be established before they run.
SAVE_TOOLS = {"Write", "Edit", "MultiEdit"}
HEADING_CODES = {"heading-id", "heading-structure"}
PATH_KEYS = ("file_path", "filePath", "path", "notebook_path", "notebookPath")
LIST_KEYS = ("edits", "files", "changes")


def _event_name(payload: dict[str, Any]) -> str:
    values = [payload[name] for name in ("hook_event_name", "event") if name in payload]
    if len(values) == 2 and values[0] != values[1]:
        raise AdapterInputError("payload contains conflicting event names")
    value = values[0] if values else None
    if not isinstance(value, str) or value not in EVENTS:
        raise AdapterInputError("payload contains an unknown Claude hook event")
    return value


def _paths(value: Any) -> list[str]:
    if not isinstance(value, dict):
        raise AdapterInputError("file-tool input must be an object")
    found: list[str] = []
    for key in PATH_KEYS:
        if key not in value:
            continue
        path = value[key]
        if not isinstance(path, str) or not path:
            raise AdapterInputError(f"{key} must be a non-empty path")
        found.append(path)
    for key in LIST_KEYS:
        if key not in value:
            continue
        entries = value[key]
        if not isinstance(entries, list):
            raise AdapterInputError(f"{key} must be an array")
        for entry in entries:
            if isinstance(entry, str):
                if not entry:
                    raise AdapterInputError(f"{key} contains an empty path")
                found.append(entry)
            else:
                found.extend(_paths(entry))
    return list(dict.fromkeys(found))


def _options(payload: dict[str, Any], tool_input: dict[str, Any] | None = None) -> dict[str, list[str]]:
    options: dict[str, list[str]] = {}
    for name in ("bootstrap_paths", "new_source_paths"):
        value = payload.get(name, tool_input.get(name, []) if tool_input else [])
        if not isinstance(value, list) or any(not isinstance(path, str) or not path for path in value):
            raise AdapterInputError(f"{name} must be an array of non-empty paths")
        if value:
            options[name] = value
    return options


def request_from_payload(payload: Any) -> tuple[str, dict[str, Any] | None]:
    if not isinstance(payload, dict):
        raise AdapterInputError("Claude hook input must be a JSON object")
    event = _event_name(payload)
    tool = payload.get("tool_name")
    if not isinstance(tool, str) or not tool:
        raise AdapterInputError("Claude hook payload has no tool name")
    if tool not in FILE_TOOLS:
        return event, None
    tool_input = payload.get("tool_input", {})
    if not isinstance(tool_input, dict):
        raise AdapterInputError("tool_input must be an object")
    paths = _paths(tool_input)
    if not paths:
        return event, None
    options = _options(payload, tool_input)
    if tool == "Write":
        new_sources = target_source_paths(paths)
        if new_sources:
            options["new_source_paths"] = list(
                dict.fromkeys([*options.get("new_source_paths", []), *new_sources])
            )
    return event, {"operation": "edit", "paths": paths, **options}


def _response(event: str, decision: str, reason: str) -> dict[str, Any]:
    output: dict[str, str] = {"hookEventName": event}
    if event != "PostToolUse" and decision == "deny":
        output["permissionDecision"] = "deny"
        output["permissionDecisionReason"] = reason
    else:
        # Never answer "allow": that would skip the person's permission prompt.
        output["additionalContext"] = reason
    return {
        "hookSpecificOutput": output
    }


def _locate(base: Path, raw_path: str) -> tuple[Path, str] | None:
    """Return ``(root, relative path)`` when a path names a Target document."""

    if Path(raw_path).suffix.casefold() not in {".md", ".html"}:
        return None
    path = absolute_path(base, raw_path)
    checkout = checkout_of(path.parent)
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    roots = [checkout[0] if checkout else None, Path(project) if project else None, base]
    for root in dict.fromkeys(root for root in roots if root is not None):
        relative = relative_inside(path, root)
        if relative is None:
            continue
        try:
            target = resolve_target(root, relative)
        except PolicyInputError:
            # Let the common policy report why a document path is unusable.
            if relative.parts[0] != "docs" and relative.stem != "CONTEXT":
                continue
        else:
            if target is None:
                continue
        return root, relative.as_posix()
    return None


def _bootstrap_grant(root: Path, paths: list[str]) -> list[str]:
    """Companions a Write may author first; its schema cannot carry this itself."""

    companions = {
        path[: -len(".html")] + ".md": path
        for path in paths
        if path.endswith(".html") and (root / (path[: -len(".html")] + ".md")).is_file()
    }
    if not companions:
        return []
    result = invoke_bootstrap(list(companions), cwd=root)
    if result["decision"] != "allow":
        return []
    return [path for path in companions.values() if path in result.get("paths", [])]


def _saved_html(root: Path, paths: list[str]) -> dict[str, Any]:
    """Validate saved companions; one without a digest is a body to finish."""

    notes, finished = [], []
    for path in paths:
        target = resolve_target(root, path)
        if target is None or not target.companion_path.is_file() or (
            read_digest_metadata(target.companion_path).status is not DigestStatus.MISSING
        ):
            finished.append(path)
            continue
        notes.append(
            f"Saved the body of {target.companion_relative}. It is not finished: run this "
            f"from {root} as a single command: {_html_docs('finish', target.source_relative)} "
            "It checks the body against the Markdown, and sdd then adds the CSS, the source "
            "digest, the security policy, the heading ids and the outline automatically. "
            "Do not write, edit or remove those by hand."
        )
    result = invoke_validation(finished, cwd=root) if finished else {"decision": "allow"}
    message = " ".join([*notes, str(result.get("message") or "")]).strip()
    return {**result, "message": message}


def _check(
    event: str,
    tool: str,
    root: Path,
    paths: list[str],
    options: dict[str, list[str]],
) -> dict[str, Any]:
    html_paths = [path for path in paths if path.casefold().endswith(".html")]
    if event == "PostToolUse" and html_paths:
        return _saved_html(root, html_paths)
    request: dict[str, Any] = {"operation": "edit", "paths": paths, **options}
    if tool == "Write":
        new_sources = [*options.get("new_source_paths", []), *target_source_paths(paths, root)]
        if new_sources:
            request["new_source_paths"] = list(dict.fromkeys(new_sources))
        if event == "PreToolUse" and "bootstrap_paths" not in request:
            granted = _bootstrap_grant(root, paths)
            if granted:
                request["bootstrap_paths"] = granted
    return invoke_policy(request, cwd=root)


def _html_docs(*arguments: str) -> str:
    return shlex.join(["python3", str(PACK_ROOT / "scripts" / "html-docs"), *arguments])


def _how_to_fix(target: Target, digest: str) -> str:
    return (
        f"Current source digest: {digest}\n"
        "Fix the HTML and save it again without changing the Markdown. Do not copy the "
        "digest, the CSS or the heading ids by hand: save only the content of body, then "
        f"run this from {target.repository_root} as a single command: "
        f"{_html_docs('finish', target.source_relative)}"
    )


def _content_denial(target: Target, content: bytes) -> str | None:
    """Why the saved companion may not have these bytes, or ``None``."""

    source = target.source_path.read_bytes()
    digest = f"sha256:{hashlib.sha256(source).hexdigest()}"
    metadata = parse_digest_metadata(content)
    refused = f"HTML was not saved: {target.companion_relative}"
    if metadata.status is DigestStatus.MISSING:
        return None  # a body to finish; it cannot be committed before that
    if not metadata.is_valid:
        return (
            f"{refused} would have {metadata.status.value} source digest metadata. "
            "Leave the sdd-source-digest meta element out, or keep exactly one valid one.\n"
            + _how_to_fix(target, digest)
        )
    # An outdated digest marks an unfinished update; the last save is checked.
    if metadata.digest != digest:
        return None
    result = validate_html(
        target.repository_root,
        target.source_relative,
        target.companion_relative,
        file_contents={target.companion_relative: content},
    )
    violations: list[dict[str, str]] = result["violations"]  # type: ignore[assignment]
    if not violations:
        return None
    lines = [f"{refused} would fail validation."]
    lines.extend(f"- {message}" for message in dict.fromkeys(item["message"] for item in violations))
    if HEADING_CODES & {item["code"] for item in violations}:
        # Imported late so that a broken module blocks only this HTML save.
        from sddlib.html_docs import expected_headings

        lines.append("Required heading ids, in document order:")
        lines.extend(
            f'- h{item["level"]} id="{item["id"]}": {item["text"]}'
            for item in expected_headings(source.decode("utf-8"))
        )
    lines.append(_how_to_fix(target, digest))
    return "\n".join(lines)


def _save_denial(
    tool: str,
    tool_input: dict[str, Any],
    paths: list[str],
    root: Path,
    relative: str,
) -> str | None:
    """Check the companion a tool is about to save; fail closed."""

    try:
        target = resolve_target(root, relative)
        if target is None:
            return None
        try:
            # The content fields describe only the file named by ``file_path``.
            if paths != [tool_input.get("file_path")]:
                raise Undetermined("the call does not name exactly one file_path")
            try:
                before = target.companion_path.read_bytes()
            except FileNotFoundError:
                before = None
            content = _candidate(tool, tool_input, before)
        except (Undetermined, UnicodeError) as exc:
            return (
                f"HTML was not saved: cannot determine the {tool} result for "
                f"{target.companion_relative}: {exc}. Save the complete HTML with the Write tool."
            )
        return _content_denial(target, content)
    except Exception as exc:  # noqa: BLE001 - an unchecked companion must not be saved
        return (
            f"HTML was not saved: the check before saving {relative} could not run: "
            f"{type(exc).__name__}: {exc}. Run html-docs doctor ({_html_docs('doctor')}). "
            "Markdown editing remains available."
        )


def _auto_setting(root: Path):
    """The HTML auto authoring setting, or ``None`` where it is disabled."""

    from sddlib.html_auto_state import DISABLED, load_setting

    setting = load_setting(root)
    return None if setting.status == DISABLED else setting


def _auto_target(root: Path, relative: str, suffix: str):
    """The Target document behind a path with this suffix, if any."""

    if not relative.endswith(suffix):
        return None
    try:
        return resolve_target(root, relative)
    except PolicyInputError:
        return None  # the common policy reports it


def _auto_html_denial(root: Path, relative: str) -> str | None:
    """With auto authoring, only the HTML worker writes a companion."""

    target = _auto_target(root, relative, ".html")
    setting = _auto_setting(root) if target is not None else None
    if setting is None:
        return None
    refused = f"HTML was not saved: {target.companion_relative}"
    author = _html_docs("author", target.source_relative)
    if setting.status == "unreadable":
        return (
            f"{refused}. The HTML auto authoring setting cannot be read "
            f"({setting.path or root}: {setting.reason}), so HTML edits are blocked until "
            "a person repairs it. Markdown editing remains available. With auto "
            "authoring, HTML is created automatically and a person can ask for "
            f"{author}"
        )
    return (
        f"{refused} is created automatically from {target.source_relative} in this "
        "repository. Do not write or edit it yourself, or have another AI do it; edit "
        "the Markdown instead. To create it again without changing the Markdown, a "
        f"person can ask to run this from {root}:\n{author}"
    )


def _auto_markdown_notice(root: Path, paths: list[str]) -> str | None:
    """Replaces "author the HTML separately" after a Target Markdown edit."""

    targets = [_auto_target(root, path, ".md") for path in paths]
    setting = _auto_setting(root) if targets and all(targets) else None
    if setting is None:
        return None
    if setting.status == "unreadable":
        return (
            "Markdown changed. Do not write the HTML: the HTML auto authoring setting "
            f"cannot be read ({setting.path or root}: {setting.reason}), so HTML edits "
            "and commits of Target documents are blocked until a person repairs it."
        )
    return " ".join(
        f"Markdown changed. {target.companion_relative} is created automatically; do not "
        f"write or edit it. To confirm it, run this from {root} with a Bash timeout of "
        "600000 ms: "
        f"{_html_docs('check', '--paths', target.source_relative, target.companion_relative)}"
        for target in targets
    )


def handle_payload(payload: Any) -> dict[str, Any]:
    event = payload.get("hook_event_name", payload.get("event", "Unknown")) if isinstance(payload, dict) else "Unknown"
    if not isinstance(event, str) or not event:
        event = "Unknown"
    try:
        event, request = request_from_payload(payload)
        if request is None:
            return {}
        base = session_directory(payload)
        groups: dict[Path, list[str]] = {}
        for raw_path in request["paths"]:
            located = _locate(base, raw_path)
            if located is not None:
                groups.setdefault(located[0], []).append(located[1])
        if not groups:
            return {}
        tool = payload["tool_name"]
        if event == "PreToolUse" and tool in SAVE_TOOLS:
            # Before the policy, whose advice would be to write the HTML.
            refused = [
                denial
                for root, paths in groups.items()
                for path in paths
                if (denial := _auto_html_denial(root, path))
            ]
            if refused:
                return _response(event, "deny", "\n".join(refused))
        options = _options(payload, payload.get("tool_input", {}))
        results = [
            _check(event, payload["tool_name"], root, paths, options)
            for root, paths in groups.items()
        ]
        decision = "deny" if any(result["decision"] == "deny" for result in results) else "allow"
        if decision == "allow" and event == "PreToolUse" and tool in SAVE_TOOLS:
            denials = [
                denial
                for root, paths in groups.items()
                for path in paths
                if path.endswith(".html")
                and (denial := _save_denial(tool, payload["tool_input"], request["paths"], root, path))
            ]
            if denials:
                return _response(event, "deny", "\n".join(denials))
        messages = [result.get("message") for result in results]
        if decision == "allow" and tool in SAVE_TOOLS:
            messages = [
                _auto_markdown_notice(root, paths) or message
                for (root, paths), message in zip(groups.items(), messages)
            ]
        reason = " ".join(
            message for message in messages if isinstance(message, str) and message
        )
        return _response(event, decision, reason or "The html-docs policy completed.")
    except (AdapterInputError, PolicyExecutionError) as exc:
        return _response(
            event,
            "deny",
            f"HTML synchronization hook setup failed: {exc}. "
            "HTML edits are blocked; Markdown editing remains available.",
        )
    except Exception as exc:  # noqa: BLE001 - host process boundary
        return _response(
            event,
            "deny",
            f"HTML synchronization hook failed closed: {exc}. "
            "Run html-docs doctor; Markdown editing remains available.",
        )


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        result = _response(
            "Unknown",
            "deny",
            f"HTML synchronization hook setup failed: malformed Claude payload ({exc}). "
            "Run html-docs doctor; Markdown editing remains available.",
        )
    else:
        result = handle_payload(payload)
    sys.stdout.write(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
