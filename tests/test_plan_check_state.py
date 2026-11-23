from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest


PACK = Path(__file__).resolve().parents[1]
STATE = PACK / "scripts/sdd-plan-check-state"
CHECK = PACK / "scripts/sdd-plan-check"
ENTRY = ".opencode/plugins/sdd-plan-check/index.ts"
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


def test_prepare_existing_and_later_worktrees_preserves_git_and_other_plugins(repo):
    linked = repo.parent / "linked space"
    later = repo.parent / "later"
    git(repo, "worktree", "add", "-q", "--detach", str(linked))
    hook = write(repo, ".git/custom-hooks/pre-commit", b"#!/bin/sh\nexit 0\n")
    hook.chmod(0o755)
    git(repo, "config", "core.hooksPath", str(hook.parent))
    config = repo / ".git/config"
    other = write(linked, ".opencode/plugins/other/index.ts", b"// unrelated\n")
    ignore = repo / ".git/info/exclude"
    ignore.write_bytes(b"# existing exclude without newline")
    before = config.read_bytes(), sha256(hook.read_bytes()).hexdigest()
    assert "unselected" in state(repo, "status")
    assert "pending" in state(linked, "select", "enable")
    for checkout in (repo, linked):
        assert (checkout / ENTRY).is_file()
        assert "pending" in state(checkout, "status")
        git(checkout, "add", "-A")
        assert ENTRY not in git(checkout, "ls-files")
    assert git(repo, "diff", "--cached") == ""
    git(linked, "reset", "--quiet", "HEAD", "--", str(other.relative_to(linked)))
    assert git(linked, "diff", "--cached") == ""
    first = ignore.read_bytes(), (linked / ENTRY).stat().st_ino
    assert first[0].startswith(b"# existing exclude without newline\n")
    state(repo, "select", "enable")
    git(repo, "worktree", "add", "-q", "--detach", str(later))
    assert "missing" in state(later, "status")
    assert not (later / ENTRY).exists()
    state(later, "prepare")
    assert (later / ENTRY).is_file()
    local = json.loads(state(later, "status", "--json"))
    assert local["selection"] is True and local["status"] == "pending" and local["prepared"] is True
    assert first == (ignore.read_bytes(), (linked / ENTRY).stat().st_ino)
    assert other.read_bytes() == b"// unrelated\n"
    state(repo, "select", "disable")
    assert "disabled" in state(linked, "status")
    assert before == (config.read_bytes(), sha256(hook.read_bytes()).hexdigest())
    assert git(repo, "config", "core.hooksPath").strip() == str(hook.parent)
    unrelated = repo.parent / "unrelated"
    unrelated.mkdir()
    git(unrelated, "init", "-q")
    assert "unselected" in state(unrelated, "prepare")
    assert not (unrelated / ENTRY).exists()


def test_collisions_do_not_overwrite_and_safe_worktrees_are_still_prepared(repo):
    linked = repo.parent / "linked"
    git(repo, "worktree", "add", "-q", "--detach", str(linked))
    collision = write(linked, ENTRY, b"// existing plugin\n")
    config = write(linked, "opencode.json", b"{}")
    assert "collision" in state(repo, "select", "enable", code=1)
    assert (repo / ENTRY).is_file()
    assert "collision" in state(linked, "status")
    assert "collision" in state(linked, "prepare", code=1)
    assert collision.read_bytes() == b"// existing plugin\n" and config.read_bytes() == b"{}"


@pytest.mark.parametrize("conflict", ["tracked", "negation", "symlink", "exclude symlink", "package", "direct plugin"])
def test_refuses_unsafe_local_preparation(repo, conflict):
    if conflict == "tracked":
        write(repo, ENTRY, b"// tracked")
        git(repo, "add", ENTRY)
    elif conflict == "negation":
        write(repo, ".gitignore", ("!/" + ENTRY + "\n").encode())
    elif conflict == "symlink":
        (repo / ".opencode").symlink_to(repo.parent, target_is_directory=True)
    elif conflict == "exclude symlink":
        outside = write(repo.parent, "outside", b"unchanged")
        (repo / ".git/info/exclude").unlink(missing_ok=True)
        (repo / ".git/info/exclude").symlink_to(outside)
    elif conflict == "package":
        write(repo, str(Path(ENTRY).parent / "package.json"), b"{}")
    else:
        write(repo, ".opencode/plugins/sdd-plan-check.ts", b"// preexisting plugin\n")
    assert "pending" in state(repo, "select", "enable", code=1)
    assert "pending" in state(repo, "status")
    if conflict == "tracked":
        assert (repo / ENTRY).read_bytes() == b"// tracked"
    else:
        assert not (repo / ENTRY).exists()
    if conflict == "exclude symlink":
        assert outside.read_bytes() == b"unchanged"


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
    assert lock.is_dir() and not (repo / ENTRY).exists()
