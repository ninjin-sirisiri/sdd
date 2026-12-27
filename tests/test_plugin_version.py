import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "plugin-version"


def _write(repo: Path, claude: str, cursor: str | None = None) -> None:
    for folder, version in ((".claude-plugin", claude), (".cursor-plugin", cursor or claude)):
        (repo / folder).mkdir(exist_ok=True)
        (repo / folder / "plugin.json").write_text(json.dumps({"version": version}))


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=repo, text=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    _write(tmp_path, "0.9.0")
    for args in (
        ["init", "-q"],
        ["add", "."],
        ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
         "commit", "-qm", "base"],
    ):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    return tmp_path


@pytest.mark.parametrize("version", ["0.9.1", "0.10.0", "1.0.0"])
def test_raised_version_passes(repo: Path, version: str) -> None:
    _write(repo, version)
    result = _run(repo, "--base", "HEAD")
    assert (result.returncode, result.stdout) == (0, version + "\n"), result.stderr


@pytest.mark.parametrize("version", ["0.9.0", "0.8.9"])
def test_version_not_raised_fails(repo: Path, version: str) -> None:
    _write(repo, version)
    result = _run(repo, "--base", "HEAD")
    assert result.returncode == 1
    assert "上がっていません" in result.stderr


def test_mismatched_manifests_fail(repo: Path) -> None:
    _write(repo, "0.10.0", "0.9.0")
    result = _run(repo)
    assert result.returncode == 1
    assert "一致していません" in result.stderr


@pytest.mark.parametrize("version", ["1.0", "v1.0.0", "1.0.0-rc.1", "01.0.0"])
def test_malformed_version_fails(repo: Path, version: str) -> None:
    _write(repo, version)
    assert _run(repo).returncode == 1


def test_unknown_base_fails(repo: Path) -> None:
    assert _run(repo, "--base", "no-such-ref").returncode == 1
