from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest


PACK = Path(__file__).resolve().parents[1]
STATE = PACK / "scripts/sdd-plan-check-state"
CHECK = PACK / "scripts/sdd-plan-check"
SPEC = "docs/sdd/specs/old spec.md"
PLAN = "docs/sdd/plans/trial.md"
LEGACY = b"# Previously approved\r\n"
PLAN_BYTES = f"# Trial\n\n**Spec:** `{SPEC}`\n".encode()


def call(repo, *command):
    return subprocess.run(command, cwd=repo, capture_output=True, text=True)


def git(repo, *args):
    result = call(repo, "git", *args)
    assert result.returncode == 0, result.stderr
    return result.stdout


def state(repo, *args, code=0):
    result = call(repo, sys.executable, "-B", STATE, *args)
    assert result.returncode == code, (result.stdout, result.stderr)
    return result.stdout + result.stderr


def write(repo, path, content):
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return target


@pytest.fixture
def repo(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.delenv("GIT_CONFIG_GLOBAL", raising=False)
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "config", "user.email", "trial@example.invalid")
    git(root, "config", "user.name", "Trial")
    write(root, SPEC, LEGACY)
    git(root, "add", ".")
    git(root, "commit", "-qm", "fixture")
    return root


def staged(repo, code, diagnostic):
    result = call(repo, sys.executable, "-B", CHECK, "--staged")
    assert result.returncode == code and diagnostic in result.stdout + result.stderr, result


def test_explicit_legacy_hash_shared_but_not_cloned_and_survives_disable(repo):
    linked = repo.parent / "linked"
    git(repo, "worktree", "add", "-q", "--detach", str(linked))
    for checkout in (repo, linked):
        write(checkout, PLAN, PLAN_BYTES)
        git(checkout, "add", PLAN)
        staged(checkout, 1, "missing **Acceptance contract:**")
    digest = sha256(LEGACY).hexdigest()
    assert "SHA-256 does not match" in state(repo, "register-legacy", SPEC, "--confirm-sha256", "0" * 64, code=2)
    state(linked, "register-legacy", SPEC, "--confirm-sha256", digest)
    assert json.loads(state(repo, "status", "--json"))["legacySpecs"] == {SPEC: digest}
    state(repo, "select", "enable")
    state(linked, "select", "disable")
    for checkout in (repo, linked):
        staged(checkout, 0, "verify coverage manually")
        assert sha256((checkout / SPEC).read_bytes()).hexdigest() == digest
    clone = repo.parent / "clone"
    git(repo.parent, "clone", "-q", str(repo), str(clone))
    write(clone, PLAN, PLAN_BYTES)
    git(clone, "add", PLAN)
    staged(clone, 1, "missing **Acceptance contract:**")
    write(linked, SPEC, LEGACY + b"\n")
    staged(linked, 0, "verify coverage manually")
    git(linked, "add", SPEC)
    staged(linked, 1, "missing **Acceptance contract:**")


def test_selection_is_shared_by_worktrees_but_not_by_other_repositories(repo):
    linked = repo.parent / "linked space"
    git(repo, "worktree", "add", "-q", "--detach", str(linked))
    assert "unselected" in state(repo, "status")
    assert "pending" in state(linked, "select", "enable")
    assert json.loads(state(repo, "status", "--json"))["selection"] is True
    for checkout in (repo, linked):
        assert git(checkout, "status", "--porcelain") == ""
    state(repo, "select", "disable")
    assert "explicitly disabled" in state(linked, "status")
    unrelated = repo.parent / "unrelated"
    unrelated.mkdir()
    git(unrelated, "init", "-q")
    assert "unselected" in state(unrelated, "status")


def test_corrupt_state_is_not_overwritten_and_only_blocks_selected_staged_checks(repo):
    state(repo, "select", "disable")
    path = repo / ".git/sdd-plan-check.json"
    corrupt = b'{"enabled": false, "enabled": true}'
    path.write_bytes(corrupt)
    assert "state" in state(repo, "select", "enable", code=2)
    assert path.read_bytes() == corrupt
    staged(repo, 0, "no changed staged plans")
    write(repo, PLAN, PLAN_BYTES)
    git(repo, "add", PLAN)
    staged(repo, 2, "cannot read plan check state")


def test_legacy_registration_refuses_symlinks_and_malformed_paths(repo):
    (repo / SPEC).unlink()
    outside = write(repo.parent, "outside.md", LEGACY)
    (repo / SPEC).symlink_to(outside)
    args = ("--confirm-sha256", sha256(LEGACY).hexdigest())
    assert "regular" in state(repo, "register-legacy", SPEC, *args, code=2)
    assert "individual spec" in state(repo, "register-legacy", "docs/sdd/specs/../outside.md", *args, code=2)
    assert not (repo / ".git/sdd-plan-check.json").exists()


@pytest.mark.parametrize("raw", [b"**Acceptance contract:** `unknown`\n", b"\xff\n"])
def test_legacy_registration_refuses_declared_or_non_markdown_bytes(repo, raw):
    write(repo, SPEC, raw)
    state(repo, "register-legacy", SPEC, "--confirm-sha256", sha256(raw).hexdigest(), code=2)
    assert not (repo / ".git/sdd-plan-check.json").exists()


def test_locked_mutation_is_non_destructive(repo):
    lock = repo / ".git/sdd-plan-check.json.lock"
    lock.mkdir()
    assert "locked" in state(repo, "select", "enable", code=2)
    assert lock.is_dir()
    assert not (repo / ".git/sdd-plan-check.json").exists()
