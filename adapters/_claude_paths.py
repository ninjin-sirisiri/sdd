"""Resolve Claude Code hook paths to the checkout that owns them.

Claude Code sends absolute file paths, and a session can move between
directories and linked worktrees. The checkout is therefore derived from each
path instead of from the hook process directory.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any


def session_directory(payload: dict[str, Any]) -> Path:
    """The session's working directory, falling back to the hook process's."""

    cwd = payload.get("cwd")
    return Path(cwd) if isinstance(cwd, str) and cwd else Path.cwd()


def absolute_path(base: Path, raw: str) -> Path:
    return Path(os.path.abspath(base / os.path.expanduser(raw)))


def relative_inside(path: Path, root: Path) -> Path | None:
    """``path`` relative to ``root``, keeping the names below the root as given.

    The root may be reached through an alias such as macOS ``/tmp``.
    """

    real_root = os.path.realpath(root)
    for ancestor in path.parents:
        if os.path.realpath(ancestor) == real_root:
            return path.relative_to(ancestor)
    return None


def checkout_of(path: Path) -> tuple[Path, Path] | None:
    """The innermost Git checkout containing ``path`` and the path inside it."""

    for ancestor in (path, *path.parents):
        if (ancestor / ".git").exists():
            return Path(os.path.realpath(ancestor)), path.relative_to(ancestor)
    return None


def on_disk_case(path: Path) -> Path:
    """Spell existing components as stored, for case-insensitive filesystems."""

    current = Path(path.anchor)
    for part in path.parts[1:]:
        candidate = current / part
        if os.path.lexists(candidate):
            try:
                names = os.listdir(current)
                if part not in names:
                    part = next(
                        name for name in names
                        if name.casefold() == part.casefold()
                        and os.path.samestat(os.lstat(current / name), os.lstat(candidate))
                    )
            except (OSError, StopIteration):
                pass
        current /= part
    return current
