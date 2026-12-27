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
    _touch(repo, "scripts/x")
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


def _touch(repo: Path, *paths: str) -> None:
    for path in paths:
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text("changed\n")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)


def test_documents_only_may_keep_version(repo: Path) -> None:
    _touch(repo, "README.md", "CONTEXT.html", "LICENSE", "docs/adr/日本語.md", "adapters/herness/README.md")
    result = _run(repo, "--base", "HEAD")
    assert (result.returncode, result.stdout) == (0, "0.9.0\n"), result.stderr


@pytest.mark.parametrize(
    "path", ["skills/x/SKILL.md", "skills/x/README.md", "docs/formats/adr.md", "scripts/x", "hooks/hooks.json"]
)
def test_pack_change_beside_documents_needs_new_version(repo: Path, path: str) -> None:
    _touch(repo, "README.md", path)
    result = _run(repo, "--base", "HEAD")
    assert result.returncode == 1
    assert path in result.stderr
    assert "README.md," not in result.stderr


def test_moving_pack_file_into_docs_needs_new_version(repo: Path) -> None:
    _touch(repo, "skills/x/SKILL.md")
    commit = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    subprocess.run([*commit, "commit", "-qm", "skill"], cwd=repo, check=True)
    (repo / "docs").mkdir()
    subprocess.run(["git", "mv", "skills/x/SKILL.md", "docs/x.md"], cwd=repo, check=True)
    result = _run(repo, "--base", "HEAD")
    assert result.returncode == 1
    assert "skills/x/SKILL.md" in result.stderr


def test_lowered_version_fails_with_documents_only(repo: Path) -> None:
    _write(repo, "0.8.0")
    _touch(repo, "README.md")
    assert _run(repo, "--base", "HEAD").returncode == 1
