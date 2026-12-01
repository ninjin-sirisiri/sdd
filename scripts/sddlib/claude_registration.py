"""``html-docs doctor`` support for the places Claude Code registers hooks.

Claude Code loads hooks from a project's settings files and from enabled
plugins. This lives outside ``html_policy`` so that setup diagnosis does not
change the policy fingerprint that semantic receipts record.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re

ADAPTER = "adapters/claude/html_docs_hook.py"
EVENTS = ("PreToolUse", "PostToolUse")
PLUGIN = "sdd@"
PROJECT_FILES = (".claude/settings.local.json", ".claude/settings.json")
PACK_HOOKS = "hooks/hooks.json"
_PLACEHOLDER = re.compile(r"\$\{?CLAUDE_(?:PROJECT_DIR|PLUGIN_ROOT)\}?")


def _item(status: str, path: str, message: str) -> dict[str, str]:
    return {"host": "claude", "status": status, "path": path, "message": message}


def _settings(path: Path) -> dict[str, object] | None:
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    if not isinstance(parsed, dict):
        raise ValueError("expected a JSON object")
    return parsed


def _adapter_commands(handlers: object) -> list[tuple[str, bool]]:
    """``(adapter path, is executed directly)`` for one event's handlers."""

    found: list[tuple[str, bool]] = []
    for group in handlers if isinstance(handlers, list) else []:
        inner = group.get("hooks") if isinstance(group, dict) else None
        for handler in inner if isinstance(inner, list) else []:
            if not isinstance(handler, dict):
                continue
            command, arguments = handler.get("command"), handler.get("args")
            direct = not isinstance(arguments, list)
            for value in [command] if direct else [command, *arguments]:
                if isinstance(value, str) and ADAPTER in value:
                    found.append((value.replace('"', "").replace("'", ""), direct and value == command))
    return found


def _registration(root: Path, relative: str, hooks: object) -> dict[str, str] | None:
    if not isinstance(hooks, dict):
        return None
    registered = [_adapter_commands(hooks.get(event)) for event in EVENTS]
    if not any(registered):
        return None
    if not all(registered):
        return _item("incompatible", relative, f"claude registration is incompatible: {relative}.")
    for value, direct in (entry for entries in registered for entry in entries):
        adapter = root / _PLACEHOLDER.sub(lambda _: str(root), value)
        if not adapter.is_file() or (direct and not os.access(adapter, os.X_OK)):
            return _item(
                "incompatible", relative,
                f"claude registration names a missing or non-executable adapter: {relative}.",
            )
    return _item("enabled", relative, "claude registration is enabled.")


def claude_registration(root: Path) -> dict[str, str] | None:
    """The effective Claude Code registration, or ``None`` when none is found."""

    user = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json"
    sources = [(str(user), user), *((name, root / name) for name in reversed(PROJECT_FILES))]
    settings: list[tuple[str, dict[str, object]]] = []
    # Lowest precedence first, so later files override earlier ones.
    for name, path in sources:
        try:
            parsed = _settings(path)
        except (OSError, UnicodeError, ValueError):
            return _item("unreadable", name, f"claude registration cannot be read: {name}.")
        if parsed is not None:
            settings.append((name, parsed))

    disabled = [(name, value["disableAllHooks"]) for name, value in settings if "disableAllHooks" in value]
    if disabled and disabled[-1][1] is True:
        name = disabled[-1][0]
        return _item("disabled", name, f"claude registration is disabled by disableAllHooks: {name}.")

    for name, value in reversed(settings):
        if name in PROJECT_FILES:
            item = _registration(root, name, value.get("hooks"))
            if item is not None:
                return item
    try:
        pack = _settings(root / PACK_HOOKS)
    except (OSError, UnicodeError, ValueError):
        return _item("unreadable", PACK_HOOKS, f"claude registration cannot be read: {PACK_HOOKS}.")
    if pack is not None:
        item = _registration(root, PACK_HOOKS, pack.get("hooks"))
        if item is not None:
            return item

    plugins: dict[str, tuple[str, object]] = {}
    for name, value in settings:
        enabled = value.get("enabledPlugins")
        if isinstance(enabled, dict):
            plugins.update(
                (plugin, (name, state)) for plugin, state in enabled.items() if plugin.startswith(PLUGIN)
            )
    for plugin, (name, state) in plugins.items():
        if state is True:
            return _item("enabled", name, f"claude registration is enabled by plugin {plugin}.")
    if plugins:
        name = next(iter(plugins.values()))[0]
        return _item("disabled", name, f"claude plugin registration is disabled: {name}.")
    return None
