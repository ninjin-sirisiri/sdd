"""Claude Code adapters, driven with payloads shaped like Claude Code 2.1.326."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
HTML_HOOK = ROOT / "adapters/claude/html_docs_hook.py"
PLAN_HOOK = ROOT / "adapters/claude/plan_check_hook.py"
HISTORY_HOOK = ROOT / "adapters/claude/design_history_hook.py"
STATE = ROOT / "scripts/sdd-plan-check-state"
HISTORY = ROOT / "scripts/design-history"
DOCS = ROOT / "scripts/html-docs"

SPEC = "docs/sdd/specs/trial-design.md"
PLAN = "docs/sdd/plans/trial.md"
SPEC_TEXT = (
    "# Trial\n\n**Acceptance contract:** `sdd-ac-v1`\n\n## Acceptance Criteria\n\n"
    "- `AC-01`: First.\n- `AC-02`: Second.\n"
)
PLAN_TEXT = (
    f"# Trial plan\n\n**Spec:** `{SPEC}`\n\n## Task 1: Do it\n\n### Verification\n\n"
    "- `AC-01`: Check first.\n- `AC-02`: Check second.\n"
)
BROKEN = PLAN_TEXT.replace("- `AC-02`: Check second.\n", "")


def call(cwd: Path, *command: object, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(part) for part in command], cwd=cwd, input=stdin, text=True, capture_output=True, check=False,
    )


def git(cwd: Path, *args: str) -> str:
    result = call(cwd, "git", *args)
    assert result.returncode == 0, result.stderr
    return result.stdout


def write(root: Path, path: str, content: str | bytes) -> Path:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content.encode() if isinstance(content, str) else content)
    return target


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home / ".claude"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.delenv("GIT_CONFIG_GLOBAL", raising=False)
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    root = (tmp_path / "repo").resolve()
    root.mkdir()
    git(root, "init", "-q")
    git(root, "config", "user.email", "trial@example.invalid")
    git(root, "config", "user.name", "Trial")
    write(root, ".gitignore", ".sdd/\n.worktrees/\n")
    write(root, SPEC, SPEC_TEXT)
    git(root, "add", ".")
    git(root, "commit", "-qm", "fixture")
    return root


def payload(cwd: Path, event: str, tool: str | None = None, tool_input: dict | None = None, **extra: Any) -> dict:
    body: dict[str, Any] = {
        "session_id": "session-1",
        "transcript_path": str(cwd / "transcript.jsonl"),
        "cwd": str(cwd),
        "scratchpad_dir": str(cwd / "scratch"),
        "prompt_id": "prompt-1",
        "permission_mode": "default",
        "effort": {"level": "medium"},
        "hook_event_name": event,
    }
    if tool:
        body.update(tool_name=tool, tool_input=tool_input or {}, tool_use_id="toolu_1")
    return {**body, **extra}


def hook(script: Path, cwd: Path, body: dict) -> dict:
    result = call(cwd, script, stdin=json.dumps(body))
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert result.stderr == ""
    return json.loads(result.stdout) if result.stdout else {}


def denial(result: dict) -> str:
    output = result.get("hookSpecificOutput", {})
    assert output.get("permissionDecision") == "deny", result
    return output["permissionDecisionReason"]


def context(result: dict) -> str:
    output = result["hookSpecificOutput"]
    assert "permissionDecision" not in output, result
    return output["additionalContext"]


# HTML synchronization guard


def html(repo: Path, event: str, tool: str, path: Path | str, cwd: Path | None = None) -> dict:
    return hook(HTML_HOOK, cwd or repo, payload(cwd or repo, event, tool, {"file_path": str(path)}))


def companion(digest: str) -> str:
    return f'<html><head><meta name="sdd-source-digest" content="sha256:{digest}"></head></html>'


@pytest.mark.parametrize("event", ("PreToolUse", "PostToolUse"))
def test_html_guard_ignores_files_that_are_not_documents(repo: Path, tmp_path: Path, event: str) -> None:
    for path in (repo / "notes.txt", repo / "README.md", repo / "index.html", tmp_path / "outside.md",
                 tmp_path / "home/.claude/memory/MEMORY.md"):
        assert html(repo, event, "Write", path) == {}


def test_html_guard_tolerates_new_payload_fields(repo: Path) -> None:
    body = payload(repo, "PreToolUse", "Write", {"file_path": str(repo / PLAN)}, a_future_field=1)

    assert "permissionDecision" not in hook(HTML_HOOK, repo, body).get("hookSpecificOutput", {})


def test_html_guard_allows_first_companion_write_without_approving_it(repo: Path) -> None:
    result = html(repo, "PreToolUse", "Write", repo / SPEC.replace(".md", ".html"))

    assert "Bootstrap authoring allowed" in context(result)


def test_html_guard_denies_edit_of_companion_without_digest(repo: Path) -> None:
    path = write(repo, SPEC.replace(".md", ".html"), "<html></html>")

    assert "no source digest" in denial(html(repo, "PreToolUse", "Edit", path))


def test_html_guard_denies_html_only_write(repo: Path) -> None:
    digest = sha256((repo / SPEC).read_bytes()).hexdigest()
    path = write(repo, SPEC.replace(".md", ".html"), companion(digest))

    assert "HTML-only edit denied" in denial(html(repo, "PreToolUse", "Write", path))


def test_html_guard_checks_documents_in_the_checkout_that_owns_them(repo: Path) -> None:
    linked = repo / ".worktrees/linked"
    git(repo, "worktree", "add", "-q", "--detach", str(linked))
    digest = sha256((linked / SPEC).read_bytes()).hexdigest()
    path = write(linked, SPEC.replace(".md", ".html"), companion(digest))
    (repo / "nested").mkdir()

    for cwd in (repo, repo / "nested"):
        assert "HTML-only edit denied" in denial(html(repo, "PreToolUse", "Edit", path, cwd=cwd))


def test_html_guard_checks_a_document_reached_through_an_alias(repo: Path, tmp_path: Path) -> None:
    alias = tmp_path / "alias"
    alias.symlink_to(repo, target_is_directory=True)
    path = write(repo, SPEC.replace(".md", ".html"), "<html></html>")

    assert denial(html(repo, "PreToolUse", "Edit", alias / path.relative_to(repo)))


# Plan check


def select(repo: Path, choice: str = "enable") -> None:
    result = call(repo, sys.executable, "-B", STATE, "select", choice, "--host", "claude-code")
    assert result.returncode == 0, (result.stdout, result.stderr)


def plan(repo: Path, tool: str, tool_input: dict, event: str = "PreToolUse", path: Path | None = None) -> dict:
    tool_input = {"file_path": str(path or repo / PLAN), **tool_input}
    return hook(PLAN_HOOK, repo, payload(repo, event, tool, tool_input))


def test_claude_selection_writes_no_checkout_files(repo: Path) -> None:
    select(repo)

    status = json.loads(call(repo, sys.executable, STATE, "status", "--json", "--host", "claude-code").stdout)
    assert (status["selection"], status["prepared"], status["status"]) == (True, True, "pending")
    assert not (repo / ".opencode").exists()
    opencode = json.loads(call(repo, sys.executable, STATE, "status", "--json").stdout)
    assert (opencode["selection"], opencode["prepared"]) == (True, False)


@pytest.mark.parametrize("choice", (None, "disable"))
def test_plan_check_is_silent_unless_enabled(repo: Path, choice: str | None) -> None:
    if choice:
        select(repo, choice)

    assert plan(repo, "Write", {"content": BROKEN}) == {}


def test_plan_write_is_checked_without_writing_or_approving(repo: Path) -> None:
    select(repo)

    assert plan(repo, "Write", {"content": PLAN_TEXT}) == {}
    assert "missing Verification coverage for AC-02" in denial(plan(repo, "Write", {"content": BROKEN}))
    assert not (repo / PLAN).exists()


def test_unchanged_plan_is_not_rechecked(repo: Path) -> None:
    select(repo)
    write(repo, PLAN, BROKEN)

    assert plan(repo, "Write", {"content": BROKEN}) == {}


@pytest.mark.parametrize("ending", ("\n", "\r\n"))
def test_plan_edit_is_checked_against_its_result(repo: Path, ending: str) -> None:
    select(repo)
    write(repo, PLAN, PLAN_TEXT.replace("\n", ending))

    assert plan(repo, "Edit", {"old_string": "Check second.", "new_string": "Verify second."}) == {}
    # Deleting a line without its newline still removes the whole line.
    removed = plan(repo, "Edit", {"old_string": "- `AC-02`: Check second.", "new_string": ""})
    assert "AC-02" in denial(removed)


@pytest.mark.parametrize(
    "tool_input",
    (
        {"old_string": "not present", "new_string": "x"},
        {"old_string": "Check", "new_string": "Verify"},
        {"old_string": "", "new_string": "x"},
    ),
)
def test_plan_edit_with_unknown_result_asks_for_write(repo: Path, tool_input: dict) -> None:
    select(repo)
    write(repo, PLAN, PLAN_TEXT)

    assert "with the Write tool" in denial(plan(repo, "Edit", tool_input))


def test_plan_multiedit_applies_edits_in_order(repo: Path) -> None:
    select(repo)
    write(repo, PLAN, PLAN_TEXT)
    edits = [
        {"old_string": "Check", "new_string": "Verify", "replace_all": True},
        {"old_string": "- `AC-01`: Verify first.\n", "new_string": ""},
    ]

    assert "AC-01" in denial(plan(repo, "MultiEdit", {"edits": edits}))


def test_registered_legacy_plan_reports_the_skip(repo: Path) -> None:
    legacy = "# Approved earlier\n"
    write(repo, SPEC, legacy)
    digest = sha256(legacy.encode()).hexdigest()
    assert call(repo, sys.executable, STATE, "register-legacy", SPEC, "--confirm-sha256", digest).returncode == 0
    select(repo)

    assert "verify coverage manually" in context(plan(repo, "Write", {"content": BROKEN}))


def test_plan_with_unknown_spec_is_denied(repo: Path) -> None:
    select(repo)
    (repo / SPEC).unlink()

    assert "unknown spec" in denial(plan(repo, "Write", {"content": PLAN_TEXT}))


def test_plan_through_symlink_is_denied(repo: Path) -> None:
    select(repo)
    write(repo, "elsewhere.md", PLAN_TEXT)
    (repo / "docs/sdd/plans").mkdir(parents=True)
    (repo / PLAN).symlink_to(repo / "elsewhere.md")

    assert "symlink" in denial(plan(repo, "Write", {"content": BROKEN}))
    alias = repo / "alias.md"
    alias.symlink_to(repo / PLAN)
    (repo / PLAN).unlink()
    write(repo, PLAN, PLAN_TEXT)
    assert "symlink" in denial(plan(repo, "Write", {"content": BROKEN}, path=alias))


def test_plan_in_linked_worktree_uses_its_spec(repo: Path) -> None:
    select(repo)
    linked = repo / ".worktrees/linked"
    git(repo, "worktree", "add", "-q", "--detach", str(linked))
    write(linked, SPEC, SPEC_TEXT.replace("- `AC-02`: Second.\n", ""))

    assert plan(repo, "Write", {"content": BROKEN}, path=linked / PLAN) == {}
    assert "AC-02" in denial(plan(repo, "Write", {"content": BROKEN}))


def test_plan_path_in_other_letter_case_is_checked(repo: Path) -> None:
    select(repo)
    (repo / "docs/sdd/plans").mkdir(parents=True)
    other = repo / "Docs/SDD/Plans/trial.md"
    if not other.parent.is_dir():
        pytest.skip("case-sensitive filesystem")

    assert "AC-02" in denial(plan(repo, "Write", {"content": BROKEN}, path=other))


def test_unreadable_state_blocks_only_plans(repo: Path) -> None:
    (repo / ".git/sdd-plan-check.json").write_text("{", encoding="utf-8")

    assert "cannot read plan check state" in denial(plan(repo, "Write", {"content": PLAN_TEXT}))
    assert plan(repo, "Write", {"content": "x"}, path=repo / "notes.md") == {}
    assert plan(repo, "Write", {"content": "x"}, path=repo / SPEC) == {}


def test_saved_plan_is_checked_again(repo: Path) -> None:
    select(repo)
    write(repo, PLAN, BROKEN)

    result = plan(repo, "Write", {"content": PLAN_TEXT}, event="PostToolUse")

    assert result["decision"] == "block" and "AC-02" in result["reason"]
    write(repo, PLAN, PLAN_TEXT)
    assert plan(repo, "Write", {"content": PLAN_TEXT}, event="PostToolUse") == {}


def confirm(repo: Path, command: str) -> dict:
    return hook(PLAN_HOOK, repo, payload(repo, "PreToolUse", "Bash", {"command": command}))


def test_only_the_hook_confirms_activation(repo: Path) -> None:
    command = f'python3 -B "{STATE}" confirm'
    verified = f"Plan check enabled: {repo} (current hook and validator verified)"

    assert context(confirm(repo, command)) == f"Plan check disabled: {repo}"
    select(repo)
    assert context(confirm(repo, command)) == verified
    assert confirm(repo, "git status") == {}
    for extra in ((), ("--host", "claude-code")):
        own = call(repo, sys.executable, "-B", STATE, "confirm", *extra)
        assert own.returncode == 0 and "current hook and validator verified" not in own.stdout
        assert own.stdout.startswith(f"Local selection for {repo}: enabled.")
    (repo / ".git/sdd-plan-check.json").write_text("{", encoding="utf-8")
    assert context(confirm(repo, command)).startswith(f"Plan check pending: {repo}:")


# Design history

QUESTIONS = [
    {"question": "Can a deletion be undone?", "header": "Delete",
     "options": [{"label": "Yes", "description": "undo"}, {"label": "No", "description": "final"}],
     "multiSelect": False},
    {"question": "Which lists page?", "header": "Lists",
     "options": [{"label": "Orders", "description": "o"}, {"label": "Users", "description": "u"}],
     "multiSelect": True},
]
DELETE, LISTS = (item["question"] for item in QUESTIONS)


def history(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return call(repo, sys.executable, HISTORY, *args)


def enable(repo: Path) -> None:
    result = history(repo, "enable", "--host", "claude-code")
    assert result.returncode == 0, result.stdout


def asked(repo: Path, event: str, response: dict | None = None, *, source: str | None = "sdd-design:checkout",
          questions: list = QUESTIONS, form: str = "toolu_1", extra: dict | None = None) -> dict:
    tool_input: dict[str, Any] = {"questions": questions, **(extra or {})}
    if source:
        tool_input["metadata"] = {"source": source}
    body = payload(repo, event, "AskUserQuestion", tool_input)
    body["tool_use_id"] = form
    if response is not None:
        body["tool_response"] = {"questions": questions, **response}
    return hook(HISTORY_HOOK, repo, body)


def pairs(repo: Path) -> list[tuple[str, str, Any]]:
    result = json.loads(history(repo, "search", "--case", "checkout").stdout)
    return [
        (pair["question"]["text"], answer["state"], answer["value"])
        for pair in result["results"]
        for answer in pair["answers"]
    ]


def test_recording_needs_an_opt_in_that_is_never_committed(repo: Path) -> None:
    assert "not enabled" in context(asked(repo, "PreToolUse"))
    assert not (repo / ".sdd").exists()

    enable(repo)

    assert git(repo, "status", "--porcelain") == ""
    assert json.loads(history(repo, "status").stdout)["claudeCode"] == {"enabled": True}
    linked = repo / ".worktrees/linked"
    git(repo, "worktree", "add", "-q", "--detach", str(linked))
    assert json.loads(history(linked, "status").stdout)["claudeCode"] == {"enabled": False}


def test_enable_from_a_subdirectory_covers_the_checkout_root(repo: Path) -> None:
    nested = repo / "nested"
    nested.mkdir()

    result = history(nested, "enable", "--host", "claude-code")

    assert json.loads(result.stdout)["checkout"] == str(repo)
    assert asked(repo, "PreToolUse") == {}
    write(repo, ".gitignore", "")
    assert history(nested, "disable", "--host", "claude-code").returncode == 0
    assert json.loads(history(repo, "status").stdout)["claudeCode"] == {"enabled": False}


def test_enable_refuses_a_database_git_would_track(repo: Path) -> None:
    write(repo, ".gitignore", "")

    assert history(repo, "enable", "--host", "claude-code").returncode == 6
    assert json.loads(history(repo, "status").stdout)["claudeCode"] == {"enabled": False}


def test_answers_are_recorded_from_the_host_result(repo: Path) -> None:
    enable(repo)

    assert asked(repo, "PreToolUse") == {}
    result = asked(repo, "PostToolUse", {"answers": {DELETE: "No", LISTS: "Orders, Users"}})

    assert "recorded 2 of 2 answers" in context(result)
    assert "Orders" not in context(result)
    assert pairs(repo) == [(DELETE, "answered", "No"), (LISTS, "answered", "Orders, Users")]
    found = json.loads(history(repo, "search", "--source", "claude.question.asked").stdout)
    first = found["results"][0]
    assert first["host"] == "claude-code"
    assert first["question"]["questionID"] == "checkout.q1-can-a-deletion-be-undone"
    assert [option["label"] for option in first["question"]["options"]] == ["Yes", "No"]


@pytest.mark.parametrize(
    ("response", "expected"),
    (
        ({"answers": {DELETE: "No"}, "afkTimeoutMs": 60000},
         [(DELETE, "unanswered", None), (LISTS, "unanswered", None)]),
        ({"answers": {DELETE: "No"}, "followUp": True},
         [(DELETE, "held", "No"), (LISTS, "unanswered", None)]),
        ({"answers": {DELETE: "(notes only)"}, "annotations": {DELETE: {"notes": "ask legal"}}},
         [(DELETE, "held", {"notes": "ask legal"}), (LISTS, "unanswered", None)]),
        ({"answers": {}, "response": "not sure yet"},
         [(DELETE, "held", {"response": "not sure yet"}), (LISTS, "held", {"response": "not sure yet"})]),
        ({"answers": {DELETE: "No", LISTS: ["Users"]}, "annotations": {DELETE: {"notes": "for now"}}},
         [(DELETE, "answered", {"answer": "No", "notes": "for now"}), (LISTS, "answered", ["Users"])]),
    ),
)
def test_replies_that_are_not_plain_agreement_keep_their_state(repo: Path, response: dict, expected: list) -> None:
    enable(repo)
    asked(repo, "PreToolUse")
    asked(repo, "PostToolUse", response)

    assert pairs(repo) == expected


def test_declined_question_is_cancelled_when_the_turn_ends(repo: Path) -> None:
    enable(repo)
    asked(repo, "PreToolUse")
    other = payload(repo, "Stop", session_id="session-2")
    assert hook(HISTORY_HOOK, repo, other) == {}
    assert pairs(repo) == []

    for event in ("Stop", "UserPromptSubmit", "SessionEnd"):
        assert hook(HISTORY_HOOK, repo, payload(repo, event)) == {}

    assert pairs(repo) == [(DELETE, "cancelled", None), (LISTS, "cancelled", None)]


def test_answered_question_is_not_cancelled_later(repo: Path) -> None:
    enable(repo)
    asked(repo, "PreToolUse")
    asked(repo, "PostToolUse", {"answers": {DELETE: "No"}})

    hook(HISTORY_HOOK, repo, payload(repo, "Stop"))

    assert [state for _, state, _ in pairs(repo)] == ["answered", "unanswered"]


def test_unmarked_questions_are_never_recorded(repo: Path) -> None:
    enable(repo)

    for source in (None, "something-else"):
        assert asked(repo, "PreToolUse", source=source) == {}
        assert asked(repo, "PostToolUse", {"answers": {DELETE: "No"}}, source=source) == {}
    assert not (repo / ".sdd").exists()


def test_prefilled_answers_are_denied(repo: Path) -> None:
    enable(repo)

    assert "let the person answer" in denial(asked(repo, "PreToolUse", extra={"answers": {DELETE: "No"}}))


def test_reply_to_an_unregistered_question_is_reported(repo: Path) -> None:
    enable(repo)

    result = asked(repo, "PostToolUse", {"answers": {DELETE: "No"}})

    assert "NOT recorded" in context(result)


def test_credentials_are_not_stored(repo: Path) -> None:
    enable(repo)
    secret = "ghp_" + "a1" * 15
    questions = [
        {**QUESTIONS[0], "question": f"Use token {secret}?"},
        QUESTIONS[1],
    ]
    asked(repo, "PreToolUse", questions=questions)
    result = asked(
        repo, "PostToolUse", {"answers": {questions[0]["question"]: "Yes", LISTS: f"password: {secret}"}},
        questions=questions,
    )

    assert "credential" in context(result)
    assert all(secret.encode() not in path.read_bytes() for path in (repo / ".sdd").iterdir())


def test_store_failure_is_reported_without_blocking_the_question(repo: Path) -> None:
    enable(repo)
    write(repo, ".gitignore", "")

    result = asked(repo, "PreToolUse")

    assert "NOT recorded" in context(result)


def test_session_start_and_disable_report_recorder_state(repo: Path) -> None:
    assert hook(HISTORY_HOOK, repo, payload(repo, "SessionStart", source="startup")) == {}
    enable(repo)
    assert "sdd-design:<case>" in context(hook(HISTORY_HOOK, repo, payload(repo, "SessionStart", source="startup")))
    assert history(repo, "search", "--case", "none").returncode == 3

    assert history(repo, "disable", "--host", "claude-code").returncode == 0

    assert history(repo, "search", "--case", "none").returncode == 5


# Doctor


def doctor(repo: Path) -> dict:
    result = json.loads(call(repo, sys.executable, DOCS, "doctor").stdout)
    return next(item for item in result["registrations"] if item["host"] == "claude")


def adapters(repo: Path) -> None:
    shutil.copytree(ROOT / "adapters", repo / "adapters", ignore=shutil.ignore_patterns("__pycache__"))


def test_doctor_accepts_the_settings_registration_example(repo: Path) -> None:
    adapters(repo)
    write(repo, ".claude/settings.json", (ROOT / "adapters/claude/hooks.json.example").read_bytes())

    assert doctor(repo) == {
        "host": "claude", "status": "enabled", "path": ".claude/settings.json",
        "message": "claude registration is enabled.",
    }
    (repo / "adapters/claude/html_docs_hook.py").chmod(0o644)
    assert doctor(repo)["status"] == "incompatible"


def test_doctor_reads_plugin_enablement_by_precedence(repo: Path, tmp_path: Path) -> None:
    assert doctor(repo)["status"] == "missing"
    write(tmp_path, "home/.claude/settings.json", json.dumps({"enabledPlugins": {"sdd@sdd": True}}))
    assert doctor(repo)["status"] == "enabled"
    write(repo, ".claude/settings.local.json", json.dumps({"enabledPlugins": {"sdd@sdd": False}}))
    assert doctor(repo)["status"] == "disabled"
    write(repo, ".claude/settings.local.json", json.dumps({"disableAllHooks": True}))
    assert doctor(repo)["status"] == "disabled"
    write(repo, ".claude/settings.local.json", "{")
    assert doctor(repo)["status"] == "unreadable"


def test_marketplace_installs_this_plugin() -> None:
    market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))

    assert [(entry["name"], entry["source"]) for entry in market["plugins"]] == [(plugin["name"], "./")]
