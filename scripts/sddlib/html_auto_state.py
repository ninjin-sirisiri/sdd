"""Repository-local opt-in for HTML auto authoring.

The setting lives in the Git common directory, so every worktree of one
repository shares it and it is never committed. A setting that cannot be read
is its own state: callers must not treat it as enabled or as disabled.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile

from .plan_check_files import read_regular


STATE = "sdd-html-auto.json"
ENABLED = "enabled"
DISABLED = "disabled"
UNREADABLE = "unreadable"
AUTHOR_MODEL = "sonnet"
CHECKER_MODEL = "haiku"
# A model name is passed to `claude --model`: never empty and never an option.
MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@\[\]-]*")
FIELDS = {"version", "enabled", "authorModel", "checkerModel"}


@dataclass(frozen=True)
class Setting:
    """What one repository chose. Both models are ``None`` when unreadable."""

    status: str
    author_model: str | None = AUTHOR_MODEL
    checker_model: str | None = CHECKER_MODEL
    path: Path | None = None
    reason: str | None = None


def _common_dir(cwd: Path) -> Path | None:
    """Return the Git common directory, or ``None`` outside any repository."""

    try:
        result = subprocess.run(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
            cwd=cwd,
            # The message below is English, so keep git from translating it.
            env={**os.environ, "LC_ALL": "C"},
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise OSError(f"cannot run git: {exc}") from exc
    if result.returncode == 0:
        return Path(os.fsdecode(result.stdout.removesuffix(b"\n"))).resolve(strict=True)
    # Only the "no repository anywhere above" message means outside Git. A broken
    # or refused repository may hold a setting that we cannot see.
    if result.stderr.startswith(b"fatal: not a git repository (or any"):
        return None
    detail = result.stderr.decode("utf-8", errors="replace").strip()
    raise OSError(f"{cwd}: git rev-parse failed (exit {result.returncode}): {detail}")


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def _model(value: object, label: str) -> str:
    if not isinstance(value, str) or not MODEL.fullmatch(value):
        raise ValueError(f"invalid {label}: {value!r}")
    return value


def _read(common: Path) -> Setting:
    path = common / STATE
    try:
        raw = read_regular(common, STATE)
        if raw is None:
            return Setting(DISABLED, path=path)
        data = json.loads(raw, object_pairs_hook=_object)
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        if type(data.get("version")) is not int or data["version"] != 1:
            raise ValueError("unsupported setting version")
        if set(data) != FIELDS:
            raise ValueError("unexpected setting fields")
        if type(data["enabled"]) is not bool:
            raise ValueError("enabled must be true or false")
        return Setting(
            ENABLED if data["enabled"] else DISABLED,
            _model(data["authorModel"], "authorModel"),
            _model(data["checkerModel"], "checkerModel"),
            path,
        )
    except (OSError, ValueError, RecursionError) as exc:
        return Setting(UNREADABLE, None, None, path, str(exc))


def load_setting(cwd: Path) -> Setting:
    """Read the setting for the repository holding ``cwd``; never raises OSError."""

    try:
        common = _common_dir(cwd)
    except OSError as exc:
        return Setting(UNREADABLE, None, None, None, str(exc))
    if common is None:
        return Setting(DISABLED)
    return _read(common)


@contextmanager
def _mutation(common: Path):
    lock = common / (STATE + ".lock")
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise OSError(
            f"{lock}: HTML auto setting is locked; retry after the other operation finishes"
        ) from exc
    try:
        yield
    finally:
        lock.rmdir()


def _save(common: Path, setting: Setting) -> None:
    data = {
        "version": 1,
        "enabled": setting.status == ENABLED,
        "authorModel": setting.author_model,
        "checkerModel": setting.checker_model,
    }
    temporary = NamedTemporaryFile(dir=common, prefix=STATE + ".", delete=False)
    path = Path(temporary.name)
    try:
        with temporary:
            temporary.write((json.dumps(data, sort_keys=True, indent=2) + "\n").encode())
        path.replace(common / STATE)
    finally:
        path.unlink(missing_ok=True)


def _update(cwd: Path, change) -> Setting:
    common = _common_dir(cwd)
    if common is None:
        raise OSError(f"{cwd}: not inside a Git repository")
    with _mutation(common):
        prior = _read(common)
        if prior.status == UNREADABLE:
            # Never replace a setting we could not understand.
            raise OSError(
                f"{prior.path}: unreadable HTML auto setting left unchanged: {prior.reason}"
            )
        setting = change(prior)
        if setting != prior:
            _save(common, setting)
        return setting


def enable(cwd: Path, author_model: str = AUTHOR_MODEL, checker_model: str = CHECKER_MODEL) -> Setting:
    author = _model(author_model, "author model")
    checker = _model(checker_model, "checker model")
    return _update(cwd, lambda prior: Setting(ENABLED, author, checker, prior.path))


def disable(cwd: Path) -> Setting:
    return _update(
        cwd,
        lambda prior: Setting(DISABLED, prior.author_model, prior.checker_model, prior.path),
    )
