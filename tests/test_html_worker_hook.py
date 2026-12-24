"""The Claude Code hooks of HTML auto authoring, with a fake ``claude``."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import threading
import time

import pytest

from gitutil import git
from sddlib import html_auto_state, html_worker
from sddlib.html_policy import validate_html
from test_html_worker import (  # noqa: F401 - fake, repo and scratch are fixtures
    FAKE,
    OTHER,
    PAGE,
    SOURCE,
    SPEC,
    Fake,
    digest,
    fake,
    repo,
    saved_digest,
    scratch,
    target,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters"))
sys.path.insert(0, str(ROOT / "adapters/claude"))

from _claude_commits import find_commits  # noqa: E402
import html_docs_hook  # noqa: E402
import html_worker_hook as hook  # noqa: E402

REGISTRATIONS = (
    ("hooks/hooks.json", "CLAUDE_PLUGIN_ROOT"),
    ("adapters/claude/hooks.json.example", "CLAUDE_PROJECT_DIR"),
)
HEREDOC = """git commit -m "$(cat <<'EOF'
fix: it's done; git add -A && git commit

(a) `quoted` $HOME
EOF
)\""""
BAD_PAGE = {"result": "<p>no sources</p>"}


# ---------------------------------------------------------------------------
# Reading commands


@pytest.mark.parametrize(
    "command",
    (
        "git commit -m x",
        "git commit -m 'a; b && c | d'",
        HEREDOC,
        "git commit -F - <<'EOF'\nsubject; git add .\nEOF",
        "git commit -qm x",
        "git commit -mabc",
        "git commit --amend --no-edit",
        "git commit -S -s --trailer 'a: b' -m \"$msg\"",
        "git commit -m x 2>&1",
        "git commit -m x;\n",
        "env X=1 git commit -m x",
        "X=1 GIT_AUTHOR_NAME=a git commit -m x",
        "command git commit",
        "git -c a=b commit -m x",
        "git -c core.editor=true commit",
        "git --no-pager commit -m x",
        "/usr/bin/git commit -m x",
        "git -C sub commit -m x",
        "git com\\\nmit -m x",
        "git 'commit' -m x",
    ),
)
def test_one_plain_commit_is_determinable(command: str) -> None:
    (found,) = find_commits(command, Path("/base"))

    assert (found.determinable, found.dry_run) == (True, False)
    assert found.directory == Path("/base/sub" if "-C sub" in command else "/base")


@pytest.mark.parametrize(
    "command",
    (
        "git commit -a -m x",
        "git commit -am x",
        "git commit --all -m x",
        "git commit --al -m x",
        "git commit -i a -m x",
        "git commit -o a",
        "git commit -p",
        "git commit a.md -m x",
        "git commit -m x -- a.md",
        "git commit --pathspec-from-file=list",
        "git commit -m $msg",
        "git commit -m x $FILES",
        'git commit -m "$(git add .)"',
        'git commit -m "${x:-$(git add y)}"',
        'git commit -m "unterminated',
        "git add a && git commit -m x",
        "git add a; git commit -m x",
        "git add a\ngit commit -m x",
        "git commit -m x | tail -3",
        "git commit -m x && git push",
        "(git commit -m x)",
        "echo $(git commit -m x)",
        'echo "`git commit -m x`"',
        "if git commit -m x; then echo ok; fi",
        "{ git commit -m x; }",
        "f() { git commit; }; f",
        "function f { git commit; }",
        "for i in 1; do git commit; done",
        "a=$((1<<2)); git commit",
        "cd x && git commit -m x",
        "GIT_INDEX_FILE=/tmp/i git commit -m x",
        "env GIT_DIR=x git commit",
        "git --git-dir=.git commit",
        "git -c core.worktree=/x commit",
        'git -C "$(pwd)" commit -m x',
        "timeout 60 git commit -m x",
        "sudo -u a git commit",
        "xargs git commit -m",
        "bash -c 'git commit -m x'",
        "sh -lc 'cd a && git commit'",
        "eval 'git commit'",
        "bash <<'EOF'\ngit commit\nEOF",
        "echo 'git commit' | sh",
        "$GIT commit -m x",
        "git $sub commit",
    ),
)
def test_other_commits_are_not_determinable(command: str) -> None:
    found = find_commits(command, Path("/base"))

    assert found and not any(commit.determinable for commit in found)


@pytest.mark.parametrize(
    "command",
    (
        "ls -l",
        "git status",
        "git log --grep=commit",
        "git show commit",
        "git help commit",
        "git commit -h",
        "echo 'git commit'",
        'echo "run git add x && git commit -m y"',
        "echo git commit",
        "# git commit",
        "git status # then git commit",
        "cat <<'EOF'\ngit commit -m x\nEOF",
        "cat > notes <<EOF\nthen: git commit\nEOF\necho done",
        "grep -rn 'git commit' .",
    ),
)
def test_text_that_commits_nothing_is_not_a_commit(command: str) -> None:
    assert find_commits(command, Path("/base")) == []


def test_the_directory_of_a_commit_follows_cd_and_dash_c() -> None:
    def directory(command: str) -> Path | None:
        return find_commits(command, Path("/base"))[-1].directory

    assert directory("cd x && git commit") == Path("/base/x")
    assert directory("cd /y; git -C z commit") == Path("/y/z")
    assert directory("(cd x && ls); git commit") == Path("/base")
    assert directory("cd $D && git commit") is None
    assert directory("git commit --dry-run") == Path("/base")


# ---------------------------------------------------------------------------
# The commit hook

README = "notes.txt"


def commit(root: Path, path: str, content: str, message: str = "change") -> None:
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(content)
    git(root, "add", "--", path)
    git(root, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-m", message)


def index(root: Path) -> tuple[str, bytes]:
    path = root / ".git/index"
    return git(root, "ls-files", "--stage"), path.read_bytes() if path.exists() else b""


def bash(root: Path, command: str) -> str:
    return json.dumps(
        {
            "hook_event_name": "PreToolUse",
            "cwd": str(root),
            "tool_name": "Bash",
            "tool_input": {"command": command},
        }
    )


def ask(root: Path, command: str = "git commit -m x") -> str | None:
    """The hook's denial; the index must not change, not even its stat data."""

    before = index(root)
    reason = hook.commit_denial(bash(root, command))
    assert index(root) == before
    return reason


def apply_suggestion(root: Path, reason: str) -> list[str]:
    """Run the ``git add`` the denial names, as a person or the main AI would."""

    line = next(line for line in reason.splitlines() if line.startswith("git -C "))
    words = shlex.split(line)
    assert words[:3] == ["git", "-C", str(root)]
    subprocess.run(words, check=True, capture_output=True)
    return words[5:]


def test_commit_waits_for_a_running_worker_then_names_the_files_to_add(repo, fake) -> None:
    fake.plan(author_default={"sleep": 1.0})
    git(repo, "add", SPEC)
    worker = threading.Thread(target=html_worker_hook_run, args=(repo,))
    worker.start()
    time.sleep(0.2)
    assert not (repo / PAGE).exists()

    reason = ask(repo)

    worker.join(20)
    assert reason and reason.startswith("git commit was stopped")
    assert saved_digest(repo) == digest(SOURCE)
    assert len(fake.calls("author")) == 1  # the hook waited for that worker
    assert PAGE in apply_suggestion(repo, reason)
    assert ask(repo) is None


def html_worker_hook_run(root: Path) -> None:
    # on_edit off the main thread: it only skips the signal handlers.
    html_worker.on_edit(target(root))


def test_commit_creates_missing_html_and_accepts_the_added_pair(repo, fake) -> None:
    git(repo, "add", SPEC)

    reason = ask(repo, HEREDOC)

    assert saved_digest(repo) == digest(SOURCE)
    assert "current source digest" not in reason  # no advice to write the HTML
    assert apply_suggestion(repo, reason) == [PAGE, "docs/sdd/assets/sdd.css"]
    assert ask(repo, HEREDOC) is None
    assert ask(repo, "git commit --amend --no-edit") is None


def test_commit_checks_the_index_not_the_working_tree(repo, fake) -> None:
    git(repo, "add", SPEC)
    ask(repo)
    git(repo, "add", SPEC, PAGE)
    (repo / SPEC).write_text(SOURCE + "\n追記。\n")
    before = len(fake.calls())

    assert ask(repo) is None  # the staged pair matches, whatever the file now says
    assert len(fake.calls()) == before


def test_a_partly_staged_document_without_html_is_denied_without_waiting(repo, fake) -> None:
    git(repo, "add", SPEC)
    (repo / SPEC).write_text(SOURCE + "\n追記。\n")

    reason = ask(repo)

    assert "without waiting" in reason and SPEC in reason
    assert fake.calls() == []
    apply_suggestion(repo, reason)
    assert PAGE in apply_suggestion(repo, ask(repo))
    assert ask(repo) is None


def test_the_wait_ends_with_a_denial(repo, fake, monkeypatch) -> None:
    monkeypatch.setattr(
        html_worker, "LIMITS", html_worker.Limits(**{**vars(html_worker.LIMITS), "wait": 1.0})
    )
    fake.plan(author_default={"sleep": 30})
    git(repo, "add", SPEC)
    started = time.monotonic()

    reason = ask(repo)

    assert time.monotonic() - started < 10
    assert reason.startswith("git commit was stopped") and "time limit" in reason
    assert "git -C" not in reason and not (repo / PAGE).exists()


def test_the_default_wait_fits_inside_the_registered_timeout() -> None:
    assert html_worker.Limits().wait == 600
    for relative, _variable in REGISTRATIONS:
        ((timeout, _),) = registered(relative, "PreToolUse")
        assert html_worker.Limits().wait < hook.ANSWER_BY < timeout == 660


def test_a_hook_that_runs_out_of_time_denies(repo, fake, monkeypatch) -> None:
    fake.plan(author_default={"sleep": 30})
    git(repo, "add", SPEC)
    monkeypatch.setattr(hook, "ANSWER_BY", 1.0)

    reason = ask(repo)

    assert "could not finish: _Late" in reason
    pid = fake.calls("author")[0]["pid"]
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_a_failed_creation_stops_the_commit_and_passes_the_reason_on(repo, fake) -> None:
    fake.plan(author_default=BAD_PAGE)
    git(repo, "add", SPEC)

    first = ask(repo)
    calls = len(fake.calls())
    second = ask(repo)

    for reason in (first, second):
        assert f"HTML was not created for {SPEC}" in reason
        assert f"author {SPEC}" in reason and "git -C" not in reason
        assert "current source digest" not in reason
    assert calls == len(fake.calls()) == 3  # remembered, not created again


@pytest.mark.parametrize(
    "command",
    (
        "git add docs && git commit -m x",
        "git commit -a -m x",
        f"git commit -m x {SPEC}",
        "git commit -m x | tail -1",
        "bash -c 'git commit -m x'",
    ),
)
def test_an_undeterminable_commit_with_a_changed_document_is_denied(repo, fake, command) -> None:
    commit(repo, SPEC, "# old\n\ntext\n")
    (repo / SPEC).write_text(SOURCE)

    reason = ask(repo, command)

    assert "two separate commands" in reason
    assert fake.calls() == []
    assert apply_suggestion(repo, reason) == [SPEC]
    assert PAGE in apply_suggestion(repo, ask(repo))  # the split form leads on
    assert ask(repo) is None


@pytest.mark.parametrize("command", ("git commit -m x", "git add -A && git commit -m x"))
def test_dash_c_and_cd_reach_the_other_repository(repo, fake, tmp_path, command) -> None:
    git(repo, "add", SPEC)
    outside = tmp_path / "outside"
    outside.mkdir()

    for form in (command.replace("git ", f"git -C {repo} "), f"cd {repo} && {command}"):
        before = index(repo)
        reason = hook.commit_denial(bash(outside, form))
        assert reason and SPEC in reason and index(repo) == before


@pytest.mark.parametrize("setting", ("enabled", "unreadable"))
def test_commits_without_a_document_change_are_not_delayed(repo, fake, setting) -> None:
    commit(repo, SPEC, SOURCE)
    (repo / README).write_text("x\n")
    git(repo, "add", README)
    if setting == "unreadable":
        (repo / ".git/sdd-html-auto.json").write_text("not json")

    for command in ("git commit -m x", "git add -A && git commit -m x", "git commit -a -m x"):
        assert ask(repo, command) is None
    assert fake.calls() == [] and not (repo / ".sdd").exists()


@pytest.mark.parametrize("state", ("creating", "failed"))
def test_unrelated_commits_pass_while_a_document_is_unfinished(repo, fake, state) -> None:
    if state == "creating":
        fake.plan(author_default={"sleep": 2.0})
        worker = threading.Thread(target=html_worker_hook_run, args=(repo,))
        worker.start()
        while not fake.calls():
            time.sleep(0.05)
    else:
        fake.plan(author_default=BAD_PAGE)
        html_worker_hook_run(repo)
    (repo / README).write_text("x\n")
    git(repo, "add", README)
    calls = len(fake.calls())
    started = time.monotonic()

    assert ask(repo) is None

    assert time.monotonic() - started < 1.5 and len(fake.calls()) == calls
    if state == "creating":
        assert worker.is_alive()
        worker.join(20)


def test_an_unreadable_setting_stops_document_commits(repo, fake) -> None:
    git(repo, "add", SPEC)
    (repo / ".git/sdd-html-auto.json").write_text("not json")

    for command in ("git commit -m x", "git commit -a -m x"):
        reason = ask(repo, command)
        assert "cannot be read" in reason and SPEC in reason
    assert fake.calls() == []


def test_an_error_inside_the_hook_denies(repo, fake, monkeypatch) -> None:
    git(repo, "add", SPEC)
    monkeypatch.setattr(html_worker, "ensure", lambda *a, **k: 1 / 0)

    assert "ZeroDivisionError" in ask(repo)
    assert ask(repo, "git status") is None
    html_auto_state.disable(repo)
    assert ask(repo) is None
    monkeypatch.setattr("_claude_commits.find_commits", lambda *a: 1 / 0)
    assert ask(repo) is None  # an error changes nothing where it is disabled
    html_auto_state.enable(repo)
    assert "ZeroDivisionError" in ask(repo)


def test_deleted_and_renamed_documents(repo, fake) -> None:
    commit(repo, SPEC, SOURCE)
    html_worker.ensure(target(repo), time.monotonic() + 20)
    git(repo, "add", PAGE)
    git(repo, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-m", "page")
    calls = len(fake.calls())

    git(repo, "rm", "-q", SPEC)
    reason = ask(repo)
    assert f"rm -- {PAGE}" in reason
    apply_suggestion(repo, reason.replace(" rm -- ", " rm -q -- "))
    assert ask(repo) is None and len(fake.calls()) == calls

    git(repo, "reset", "-q", "--hard")
    git(repo, "mv", SPEC, OTHER)
    git(repo, "mv", PAGE, OTHER.replace(".md", ".html"))
    assert ask(repo) is None and len(fake.calls()) == calls


def test_a_merge_in_progress_is_judged_against_the_first_parent(repo, fake) -> None:
    who = ("-c", "user.email=sdd@test", "-c", "user.name=sdd")
    base = git(repo, "branch", "--show-current").strip()
    git(repo, "checkout", "-q", "-b", "side")
    (repo / SPEC).write_text(SOURCE)
    html_worker.ensure(target(repo), time.monotonic() + 20)
    git(repo, "add", SPEC, PAGE)
    git(repo, *who, "commit", "-q", "-m", "pair")
    git(repo, "checkout", "-q", base)
    commit(repo, README, "x\n")
    git(repo, *who, "merge", "-q", "--no-commit", "--no-ff", "side")
    calls = len(fake.calls())

    assert ask(repo, "git commit --no-edit") is None
    assert len(fake.calls()) == calls


def test_html_staged_without_its_markdown_is_denied(repo, fake) -> None:
    commit(repo, SPEC, SOURCE)
    html_worker.ensure(target(repo), time.monotonic() + 20)
    git(repo, "add", PAGE)

    reason = ask(repo)

    assert "HTML-only change" in reason and f"restore --staged -- {PAGE}" in reason


def test_the_first_commit_of_a_repository(repo, fake) -> None:
    git(repo, "checkout", "-q", "--orphan", "fresh")
    git(repo, "add", SPEC)

    apply_suggestion(repo, ask(repo))

    assert ask(repo) is None


def test_a_git_alias_for_commit_is_not_a_way_around(repo, fake) -> None:
    git(repo, "config", "alias.ci", "commit")
    git(repo, "add", SPEC)

    assert "two separate commands" in ask(repo, "git ci -m x")
    assert ask(repo, "git lg") is None
    assert ask(repo, "git commit --dry-run") is None


# ---------------------------------------------------------------------------
# Direct HTML edits and the notice after a Markdown edit


def edit_payload(root: Path, event: str, tool: str, path: str, **tool_input) -> dict:
    return {
        "hook_event_name": event,
        "cwd": str(root),
        "tool_name": tool,
        "tool_input": {"file_path": str(root / path), **tool_input},
    }


def html_edits(page: str) -> list[tuple[str, dict]]:
    change = {"old_string": page[:15], "new_string": page[:15]}
    return [("Write", {"content": page}), ("Edit", change), ("MultiEdit", {"edits": [change]})]


def answer(root: Path, event: str, tool: str, path: str, **tool_input) -> dict:
    payload = edit_payload(root, event, tool, path, **tool_input)
    return html_docs_hook.handle_payload(payload).get("hookSpecificOutput", {})


@pytest.mark.parametrize("state", ("valid", "failed", "missing", "unreadable"))
def test_direct_html_edits_are_denied(repo, fake, state) -> None:
    if state == "failed":
        (repo / PAGE).write_bytes(b"<!DOCTYPE html>\n<p>old page</p>\n")
        fake.plan(author_default=BAD_PAGE)
        assert html_worker.ensure(target(repo), time.monotonic() + 20).status == "failed"
    else:
        html_worker.ensure(target(repo), time.monotonic() + 20)
    page = (repo / PAGE).read_text()
    if state == "missing":
        (repo / PAGE).unlink()
    if state == "unreadable":
        (repo / ".git/sdd-html-auto.json").write_text("not json")
    before = (repo / PAGE).read_bytes() if (repo / PAGE).exists() else None
    calls = len(fake.calls())

    for tool, tool_input in html_edits(page):
        output = answer(repo, "PreToolUse", tool, PAGE, **tool_input)

        assert output["permissionDecision"] == "deny", (tool, output)
        reason = output["permissionDecisionReason"]
        assert "created automatically" in reason and f"author {SPEC}" in reason
        assert ("cannot be read" in reason) == (state == "unreadable")

    assert len(fake.calls()) == calls
    assert ((repo / PAGE).read_bytes() if (repo / PAGE).exists() else None) == before


@pytest.mark.parametrize("event", ("PreToolUse", "PostToolUse"))
def test_a_markdown_edit_is_told_that_html_is_created(repo, fake, event) -> None:
    (repo / SPEC).write_text(SOURCE)

    output = answer(repo, event, "Write", SPEC, content=SOURCE)

    assert "permissionDecision" not in output
    notice = output["additionalContext"]
    assert "created automatically" in notice and f"check --paths {SPEC} {PAGE}" in notice
    assert "separately" not in notice

    (repo / ".git/sdd-html-auto.json").write_text("not json")
    output = answer(repo, event, "Write", SPEC, content=SOURCE)
    assert "permissionDecision" not in output and "cannot be read" in output["additionalContext"]

    (repo / ".git/sdd-html-auto.json").unlink()
    output = answer(repo, event, "Write", SPEC, content=SOURCE)
    assert output["additionalContext"] == f"Markdown changed; author {PAGE} separately."


# ---------------------------------------------------------------------------
# The registered commands


def registered(relative: str, event: str) -> list[tuple[int, dict]]:
    config = json.loads((ROOT / relative).read_text(encoding="utf-8"))
    return [
        (handler["timeout"], {**handler, "matcher": group["matcher"]})
        for group in config["hooks"][event]
        for handler in group["hooks"]
        if handler["command"].endswith("/html_worker_hook.py")
    ]


@pytest.mark.parametrize(("relative", "variable"), REGISTRATIONS)
def test_registration(relative: str, variable: str) -> None:
    ((timeout, after),) = registered(relative, "PostToolUse")
    assert (after["matcher"], after["asyncRewake"], timeout) == ("Edit|Write|MultiEdit", True, 900)
    assert "async" not in after
    ((timeout, before),) = registered(relative, "PreToolUse")
    assert (before["matcher"], timeout) == ("Bash", 660)
    assert "if" not in before and "async" not in before and "asyncRewake" not in before
    assert after["command"] == before["command"]
    name = f"${{{variable}}}" if relative == "hooks/hooks.json" else f"${variable}"
    assert after["command"] == f'"{name}"/adapters/claude/html_worker_hook.py'


def left_running(marker: str) -> list[str]:
    """Processes, detached or not, that still carry this test's environment."""

    found = []
    for process in Path("/proc").glob("[0-9]*"):
        try:
            environ = (process / "environ").read_bytes()
        except OSError:
            continue
        if marker.encode() in environ:
            found.append((process / "cmdline").read_bytes().decode("utf-8", "replace"))
    return found


@pytest.mark.skipif(not Path("/proc").is_dir(), reason="needs /proc")
def test_the_registered_command_saves_the_html_and_ends(fake, scratch, tmp_path) -> None:
    """Real input and real limits (a 20 s debounce), so the runs are concurrent."""

    ((_, handler),) = registered("hooks/hooks.json", "PostToolUse")
    edits = {
        "Write": {"content": SOURCE},
        "Edit": {"old_string": "検査", "new_string": "確認"},
        "MultiEdit": {"edits": [{"old_string": "検査", "new_string": "確認"}]},
        "failure": {"content": SOURCE},
    }
    runs = {}
    for name, tool_input in edits.items():
        root = (tmp_path / name).resolve()
        (root / "docs/sdd/specs").mkdir(parents=True)
        git(root, "init", "-q")
        html_auto_state.enable(root)
        (root / SPEC).write_text(SOURCE)
        box = tmp_path / f"box-{name}"
        box.mkdir()
        Fake(box).plan(**({"author_default": BAD_PAGE} if name == "failure" else {}))
        payload = edit_payload(root, "PostToolUse", "Write" if name == "failure" else name, SPEC, **tool_input)
        process = subprocess.Popen(
            handler["command"],
            shell=True,
            cwd=root,
            env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(ROOT), "FAKE_CLAUDE_BOX": str(box)},
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        process.stdin.write(json.dumps(payload))
        process.stdin.close()
        runs[name] = (root, Fake(box), process)

    for name, (root, box, process) in runs.items():
        process.wait(timeout=60)
        stdout, stderr = process.stdout.read(), process.stderr.read()
        assert left_running(str(box.box)) == [], name
        assert stdout == "", name
        if name == "failure":
            assert process.returncode == 2
            assert f"HTML was not created for {SPEC}" in stderr and f"author {SPEC}" in stderr
            assert not (root / PAGE).exists()
            continue
        assert (process.returncode, stderr) == (0, ""), name
        assert saved_digest(root) == digest(SOURCE), name
        assert validate_html(root, SPEC, PAGE)["decision"] == "allow", name
        assert len(box.calls("author")) == 1


def run_registered(root: Path, event: str, payload: str) -> subprocess.CompletedProcess:
    ((_, handler),) = registered("adapters/claude/hooks.json.example", event)
    return subprocess.run(
        handler["command"],
        shell=True,
        cwd=root,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(ROOT)},
        input=payload,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_the_registered_commit_command_denies_and_then_stays_silent(repo, fake) -> None:
    git(repo, "add", SPEC)
    (repo / PAGE).write_bytes(b"")
    html_worker.ensure(target(repo), time.monotonic() + 20)

    denied = run_registered(repo, "PreToolUse", bash(repo, "git commit -m x"))

    output = json.loads(denied.stdout)["hookSpecificOutput"]
    assert (denied.returncode, output["permissionDecision"]) == (0, "deny")
    apply_suggestion(repo, output["permissionDecisionReason"])
    for command in ("git commit -m x", "ls"):
        passed = run_registered(repo, "PreToolUse", bash(repo, command))
        assert (passed.returncode, passed.stdout, passed.stderr) == (0, "", "")


def test_hooks_do_nothing_in_a_disabled_repository(repo, fake, scratch) -> None:
    html_auto_state.disable(repo)
    git(repo, "add", SPEC)
    edit = json.dumps(edit_payload(repo, "PostToolUse", "Write", SPEC, content=SOURCE))

    results = [run_registered(repo, "PostToolUse", edit)]
    results += [
        run_registered(repo, "PreToolUse", bash(repo, command))
        for command in ("git commit -m x", "git commit -a -m x", 'git commit -m "open')
    ]

    assert [(r.returncode, r.stdout, r.stderr) for r in results] == [(0, "", "")] * 4
    assert list(fake.box.glob("*.taken")) == [] and not (repo / ".sdd").exists()
    assert not (repo / PAGE).exists()
