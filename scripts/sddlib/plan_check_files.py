from __future__ import annotations

import os
from pathlib import Path
import stat


def read_regular(root: Path, path: str) -> bytes | None:
    """Read a checked relative path without following symlinks."""
    if os.open not in os.supports_dir_fd:
        # Windows does not provide openat through Python.
        candidate = root / path
        if candidate.resolve() != candidate:
            raise OSError("symlink in path; expected a regular file")
        try:
            info = candidate.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise OSError("expected an independent regular file")
            return candidate.read_bytes()
        except FileNotFoundError:
            return None

    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        *parents, name = path.split("/")
        for parent in parents:
            child = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        file_fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(file_fd, "rb") as handle:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise OSError("expected an independent regular file")
            return handle.read()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise OSError(f"cannot open regular file without following symlinks ({exc})") from exc
    finally:
        os.close(fd)
