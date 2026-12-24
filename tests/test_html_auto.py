"""`html-docs auto`: the per-repository opt-in for HTML auto authoring (AC-01)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

from gitutil import git, init_repo
from sddlib import html_auto_state


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "html-docs"
CSS_PATH = "docs/sdd/assets/sdd.css"
GOOD = {"version": 1, "enabled": True, "authorModel": "sonnet", "checkerModel": "haiku"}


def auto(cwd: Path, *args: str, code: int = 0) -> dict:
    process = subprocess.run([str(CLI), "auto", *args], cwd=cwd, capture_output=True, text=True)
    print(f"$ html-docs auto {' '.join(args)}  (cwd={cwd.name}) exit={process.returncode}")
    print(process.stdout.rstrip())
    assert process.stderr == ""
    assert process.returncode == code, process.stdout
    assert process.stdout.count("\n") == 1
    return json.loads(process.stdout)


def state_file(repo: Path) -> Path:
    return repo / ".git" / "sdd-html-auto.json"


@pytest.fixture(autouse=True)
def isolated_git(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.delenv("GIT_CONFIG_GLOBAL", raising=False)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    init_repo(root)
    return root


def test_disabled_by_default_and_shared_only_with_worktrees(repo, tmp_path):
    worktree = tmp_path / "worktree"
    git(repo, "worktree", "add", "-q", str(worktree))
    clone = tmp_path / "clone"

    assert auto(repo, "status")["auto"]["status"] == "disabled"
    assert not state_file(repo).exists()

    enabled = auto(repo, "enable")
    assert enabled["decision"] == "allow"
    assert enabled["auto"] == {
        "status": "enabled", "authorModel": "sonnet", "checkerModel": "haiku",
        "settingPath": str(state_file(repo).resolve()),
    }
    # Turning it on says where the contents go and what it costs.
    assert "sent to a separate Claude" in enabled["message"]
    assert "usage allowance" in enabled["message"]

    git(tmp_path, "clone", "-q", str(repo), str(clone))
    assert auto(repo, "status")["auto"]["status"] == "enabled"
    assert auto(worktree, "status")["auto"]["status"] == "enabled"
    assert auto(clone, "status")["auto"]["status"] == "disabled"
    assert git(repo, "status", "--porcelain") == git(worktree, "status", "--porcelain") == ""

    # Disabling from the linked worktree turns both off.
    assert auto(worktree, "disable")["auto"]["status"] == "disabled"
    assert auto(repo, "status")["auto"]["status"] == "disabled"
    assert auto(worktree, "status")["auto"]["status"] == "disabled"
    assert git(repo, "status", "--porcelain") == git(worktree, "status", "--porcelain") == ""
    assert sorted(path.name for path in (repo / ".git").glob("sdd-*")) == ["sdd-html-auto.json"]


def test_models_are_stored_and_default_when_omitted(repo):
    chosen = auto(repo, "enable", "--author-model", "claude-opus-5-5", "--checker-model", "sonnet")
    assert (chosen["auto"]["authorModel"], chosen["auto"]["checkerModel"]) == ("claude-opus-5-5", "sonnet")
    assert auto(repo, "status")["auto"]["authorModel"] == "claude-opus-5-5"
    assert json.loads(state_file(repo).read_text()) == {
        **GOOD, "authorModel": "claude-opus-5-5", "checkerModel": "sonnet",
    }
    assert auto(repo, "disable")["auto"]["authorModel"] == "claude-opus-5-5"
    again = auto(repo, "enable")
    assert (again["auto"]["authorModel"], again["auto"]["checkerModel"]) == ("sonnet", "haiku")


def test_disable_without_a_setting_writes_nothing(repo):
    assert auto(repo, "disable")["auto"]["status"] == "disabled"
    assert not state_file(repo).exists()


def test_outside_git_is_disabled_and_cannot_be_enabled(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    assert auto(plain, "status")["auto"] == {
        "status": "disabled", "settingPath": None, "authorModel": "sonnet", "checkerModel": "haiku",
    }
    assert "not inside a Git repository" in auto(plain, "enable", code=2)["message"]
    assert list(plain.iterdir()) == []


def test_a_broken_repository_is_unreadable_not_disabled(tmp_path):
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / ".git").write_text(f"gitdir: {tmp_path / 'gone'}\n")
    status = auto(broken, "status", code=2)
    assert status["auto"]["status"] == "unreadable"
    assert "not a git repository" in status["auto"]["reason"]


@pytest.mark.parametrize(
    "content",
    [
        b"{",
        b"\xff\xfe\xfd",
        b"[]",
        json.dumps({**GOOD, "version": 2}).encode(),
        json.dumps({**GOOD, "version": True}).encode(),
        json.dumps({**GOOD, "extra": 1}).encode(),
        json.dumps({key: value for key, value in GOOD.items() if key != "checkerModel"}).encode(),
        json.dumps({**GOOD, "enabled": "yes"}).encode(),
        json.dumps({**GOOD, "authorModel": ""}).encode(),
        json.dumps({**GOOD, "checkerModel": "--dangerously-skip-permissions"}).encode(),
        b'{"version":1,"enabled":false,"enabled":true,"authorModel":"sonnet","checkerModel":"haiku"}',
    ],
)
def test_broken_setting_is_neither_enabled_nor_disabled_and_is_kept(repo, content):
    state_file(repo).write_bytes(content)
    status = auto(repo, "status", code=2)
    assert status["decision"] == "deny"
    assert status["auto"]["status"] == "unreadable"
    assert set(status["auto"]) == {"status", "settingPath", "reason"}
    assert html_auto_state.load_setting(repo).status == "unreadable"
    for action in ("enable", "disable"):
        refused = auto(repo, action, code=2)
        assert str(state_file(repo).resolve()) in refused["message"]
        assert status["auto"]["reason"] in refused["message"]
    assert state_file(repo).read_bytes() == content
    assert not (repo / ".git" / "sdd-html-auto.json.lock").exists()


@pytest.mark.parametrize("kind", ["symlink", "directory"])
def test_setting_that_is_not_a_plain_file_is_unreadable(repo, tmp_path, kind):
    if kind == "symlink":
        target = tmp_path / "elsewhere.json"
        target.write_text(json.dumps(GOOD))
        state_file(repo).symlink_to(target)
    else:
        state_file(repo).mkdir()
    assert auto(repo, "status", code=2)["auto"]["status"] == "unreadable"
    auto(repo, "disable", code=2)


def test_concurrent_change_is_refused_while_locked(repo):
    (repo / ".git" / "sdd-html-auto.json.lock").mkdir()
    assert "locked" in auto(repo, "enable", code=2)["message"]
    assert not state_file(repo).exists()


@pytest.mark.parametrize(
    "args",
    [
        (),
        ("toggle",),
        ("status", "--json"),
        ("disable", "now"),
        ("enable", "--author-model"),
        ("enable", "--model", "sonnet"),
        ("enable", "--author-model", "sonnet", "--author-model", "haiku"),
        ("enable", "--author-model", "--checker-model"),
        ("enable", "--checker-model", "two words"),
    ],
)
def test_refuses_other_arguments_without_writing(repo, args):
    assert auto(repo, *args, code=2)["decision"] == "deny"
    assert not state_file(repo).exists()


@pytest.mark.parametrize("content, warned", [(None, False), ("pack", False), (b"/* mine */\n", True)])
def test_enable_reports_a_different_stylesheet_without_changing_it(repo, content, warned):
    stylesheet = repo / CSS_PATH
    if content is not None:
        stylesheet.parent.mkdir(parents=True)
        stylesheet.write_bytes((ROOT / "assets/sdd.css").read_bytes() if content == "pack" else content)
    before = stylesheet.read_bytes() if content is not None else None

    enabled = auto(repo, "enable")

    assert [item["path"] for item in enabled["warnings"]] == ([CSS_PATH] if warned else [])
    assert (CSS_PATH in enabled["message"]) is warned
    assert (stylesheet.read_bytes() if stylesheet.exists() else None) == before
