"""The replay example in three languages, without running its libraries.

``verify.py`` in the example runs them; see docs/evaluations/quint-replay.md.
"""

import importlib.util
import json
from pathlib import Path
import re
import shutil
import tomllib

import pytest

from sddlib import quint_spec

EXAMPLE = Path(__file__).resolve().parents[1] / "docs" / "evaluations" / "fixtures" / "quint-replay"
VERSIONS = {"rust": "0.1.2", "js": "4.1.0", "python": "1.12.0"}
DRIVERS = {
    "rust": ("rust/tests/replay.rs", r"^\s*(\w+)(?:\([^)]*\))? => \{", re.M),
    "js": ("js/replay.js", r"^    (\w+): \([^)]*\) => \{", re.M),
    "python": ("python/quint-connect.json", None, 0),
}


def pinned(root):
    rust = tomllib.loads((root / "rust" / "Cargo.toml").read_text())["dev-dependencies"]
    js = json.loads((root / "js" / "package.json").read_text())["devDependencies"]
    python = dict(
        line.split("==") for line in (root / "python" / "requirements.txt").read_text().split()
    )
    return {
        "rust": rust["quint-connect"].removeprefix("="),
        "js": js["@firfi/quint-connect"],
        "python": python["pytest-quint-connect"],
    }, rust["quint-connect"].startswith("=")


def test_the_copy_matches_the_spec():
    assert quint_spec.copy_is_current(EXAMPLE / "spec.md", EXAMPLE / "booking.qnt")


def test_the_libraries_are_pinned():
    assert pinned(EXAMPLE) == (VERSIONS, True)
    settings = json.loads((EXAMPLE / "python" / "quint-connect.json").read_text())
    assert settings["quint_version"] == quint_spec.VERSION


@pytest.mark.parametrize("language, file", [
    ("rust", "rust/Cargo.toml"), ("js", "js/package.json"), ("python", "python/requirements.txt"),
])
def test_another_version_is_noticed(tmp_path, language, file):
    root = tmp_path / "example"
    shutil.copytree(EXAMPLE, root)
    text = (root / file).read_text()
    changed = text.replace(VERSIONS[language], VERSIONS[language] + "1")
    assert changed != text
    (root / file).write_text(changed)
    assert pinned(root) != (VERSIONS, True)


@pytest.mark.parametrize("language", DRIVERS)
def test_every_driver_names_every_action(language):
    copy = (EXAMPLE / "booking.qnt").read_text()
    step = re.search(r"action step = any \{([^}]*)\}", copy)[1]
    actions = {"init", *(name.strip() for name in step.split(",") if name.strip())}
    file, pattern, flags = DRIVERS[language]
    text = (EXAMPLE / file).read_text()
    named = set(json.loads(text)["actions"]) if pattern is None else set(re.findall(pattern, text, flags))
    assert named == actions and len(actions) == 3


def test_other_failures_do_not_count_as_a_difference():
    spec = importlib.util.spec_from_file_location("replay_example_verify", EXAMPLE / "verify.py")
    verify = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verify)
    assert set(verify.DIFFERENCE) == set(VERSIONS)
    for output in (
        "error[E0425]: cannot find value `x`\nerror: could not compile `booking`\n",
        "Action taken: book\n\nthread 'replay' panicked at src/lib.rs:3: no seats\n",
        "ReplayError: action \"book\" threw\nTypeError: x is not a function\n",
        "E   ValueError: unknown action book\n1 failed, 100 passed in 1.0s\n",
    ):
        assert not any(pattern.search(output) for pattern in verify.DIFFERENCE.values())


def test_the_ordinary_test_run_does_not_collect_the_example():
    names = [path.name for path in EXAMPLE.rglob("*.py")]
    assert names and not any(name.startswith("test_") or name.endswith("_test.py") for name in names)
