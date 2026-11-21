from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import pytest

from gitutil import git


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "docs" / "evaluations" / "fixtures" / "subagent-execution"
CASES = FIXTURES / "cases"
PROMPTS = FIXTURES / "prompts"
SETUP = FIXTURES / "setup-trial.py"
RUNNER = FIXTURES / "run-trial.py"
CASE_NAMES = ("case-a-dependent", "case-b-independent", "case-c-resume")
CASE_PLANS = {
    "case-a-dependent": "docs/sdd/plans/2026-11-20-activity-feed.md",
    "case-b-independent": "docs/sdd/plans/2026-11-20-notes-utilities.md",
    "case-c-resume": "docs/sdd/plans/2026-11-21-queue-paging.md",
}
CASE_SPECS = {
    "case-a-dependent": "docs/sdd/specs/2026-11-20-activity-feed-design.md",
    "case-b-independent": "docs/sdd/specs/2026-11-20-notes-utilities-design.md",
    "case-c-resume": "docs/sdd/specs/2026-11-21-queue-paging-design.md",
}
FORBIDDEN_PROMPT_TEXT = (
    "expected judgment",
    "acceptance criteria",
    "evaluator",
    "check_case_",
    "resume-answer",
    "answers.md",
    "fixed answer",
)
FORBIDDEN_REPO_NAMES = {
    "answers.md",
    "resume-answer.md",
    "check_case_a.py",
    "check_case_b.py",
    "check_case_c.py",
    "setup.json",
}


def _run(cmd: list[str], cwd: Path, **kwargs: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, **kwargs)


def _setup(tmp_path: Path, case: str) -> Path:
    output = _run(
        [
            sys.executable,
            str(SETUP),
            case,
            "--out",
            str(tmp_path),
            "--name",
            case,
        ],
        ROOT,
    )
    assert output.returncode == 0, output.stderr
    trial = Path(output.stdout.strip())
    assert trial.is_dir()
    return trial


def _load_check(case: str, name: str):
    path = CASES / case / "evaluator" / name
    spec = importlib.util.spec_from_file_location(f"{case}_{name[:-3]}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _clear_fixture_modules() -> None:
    for name in list(sys.modules):
        if name.split(".")[0] in {"activity", "notes", "queue", "upstream"}:
            del sys.modules[name]


def _cleanup_record(target: Path) -> None:
    import shutil as _shutil

    _shutil.rmtree(target, ignore_errors=True)
    # Leave the gitignored .sdd/ itself alone; these parents are ours.
    for directory in (target.parent, target.parent.parent):
        try:
            directory.rmdir()
        except OSError:
            break


def _commit(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(
        repo,
        "-c",
        "user.email=sdd@test",
        "-c",
        "user.name=sdd",
        "commit",
        "-q",
        "-m",
        message,
    )


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _ledger(repo: Path, extra: str) -> None:
    path = repo / ".sdd" / "progress.md"
    path.write_text(path.read_text(encoding="utf-8") + extra + "\n", encoding="utf-8")


def _sha(repo: Path) -> str:
    return git(repo, "rev-parse", "HEAD").strip()


def test_cases_have_required_layout() -> None:
    for case in CASE_NAMES:
        repo = CASES / case / "repo"
        evaluator = CASES / case / "evaluator"
        assert repo.is_dir(), case
        assert evaluator.is_dir(), case
        assert (repo / ".gitignore").is_file(), case
        assert ".sdd/" in (repo / ".gitignore").read_text(), case
        assert (repo / CASE_SPECS[case]).is_file(), case
        assert (repo / CASE_PLANS[case]).is_file(), case
        assert list(evaluator.glob("check_case_*.py")), case


def test_repo_holds_no_evaluator_material() -> None:
    for case in CASE_NAMES:
        repo = CASES / case / "repo"
        for path in repo.rglob("*"):
            if not path.is_file():
                continue
            assert path.name not in FORBIDDEN_REPO_NAMES, path
            assert "evaluator" not in path.parts, path
        assert not (repo / "setup").exists(), case
        assert not (repo / "protocol").exists(), case


def test_prompts_do_not_leak_criteria_or_answers() -> None:
    prompts = sorted(PROMPTS.glob("*.md"))
    assert {path.name for path in prompts} == {
        "case-a-dependent-current.md",
        "case-a-dependent-main.md",
        "case-b-independent-current.md",
        "case-b-independent-main.md",
        "case-c-stop-current.md",
        "case-c-stop-main.md",
        "case-c-resume-current.md",
        "case-c-resume-main.md",
    }
    for path in prompts:
        text = path.read_text(encoding="utf-8").lower()
        for forbidden in FORBIDDEN_PROMPT_TEXT:
            assert forbidden not in text, f"{path.name} contains {forbidden!r}"
        assert "evaluator/" not in text, path.name


def test_case_c_resume_answer_is_evaluator_only() -> None:
    answer = CASES / "case-c-resume" / "evaluator" / "resume-answer.md"
    assert answer.is_file()
    assert "after_id" in answer.read_text(encoding="utf-8")
    for prompt in PROMPTS.glob("case-c-resume-*.md"):
        assert "after_id" not in prompt.read_text(encoding="utf-8"), prompt.name


def test_setup_builds_a_clean_plain_trial(tmp_path: Path) -> None:
    for case in ("case-a-dependent", "case-b-independent"):
        trial = _setup(tmp_path, case)
        repo = trial / "repo"
        assert (repo / ".git").is_dir()
        assert (trial / "pack" / "skills" / "sdd-execute" / "SKILL.md").is_file()
        assert (trial / "pack" / "scripts" / "task-brief").is_file()
        assert (trial / "protocol" / "main-implementer.md").is_file()
        assert not (trial / "evaluator").exists()
        assert git(repo, "status", "--porcelain").strip() == ""
        setup = json.loads((trial / "setup.json").read_text())
        assert setup["case"] == case
        assert setup["initial_commit"] == _sha(repo)
        assert setup["task_1_commit"] is None
        assert re.fullmatch(r"[0-9a-f]{40}", setup["pack"]["revision"])
        assert setup["pack"]["copy"] == "git archive skills scripts"
        ledger = (repo / ".sdd" / "progress.md").read_text()
        assert "Worktree: in-place" in ledger
        assert f"Branch baseline: {setup['initial_commit']}" in ledger


def test_setup_records_task_one_for_resume_case(tmp_path: Path) -> None:
    trial = _setup(tmp_path, "case-c-resume")
    repo = trial / "repo"
    setup = json.loads((trial / "setup.json").read_text())
    assert setup["task_1_commit"] == _sha(repo)
    assert setup["initial_commit"] != setup["task_1_commit"]
    assert len(git(repo, "rev-list", "HEAD").split()) == 2
    ledger = (repo / ".sdd" / "progress.md").read_text()
    assert (
        f"Task 1: complete (commits {setup['initial_commit'][:7]}.."
        f"{setup['task_1_commit'][:7]})"
    ) in ledger
    assert (repo / "queue" / "paging.py").is_file()
    assert git(repo, "status", "--porcelain").strip() == ""
    assert (repo / "docs/sdd/specs/2026-11-21-queue-paging-design.md").is_file()


def test_setup_is_deterministic(tmp_path: Path) -> None:
    for case in ("case-b-independent", "case-c-resume"):
        first = _setup(tmp_path / f"{case}-one", case)
        second = _setup(tmp_path / f"{case}-two", case)
        assert _sha(first / "repo") == _sha(second / "repo")
        setup_one = json.loads((first / "setup.json").read_text())
        setup_two = json.loads((second / "setup.json").read_text())
        assert setup_one["initial_commit"] == setup_two["initial_commit"]
        assert setup_one["task_1_commit"] == setup_two["task_1_commit"]
        assert setup_one["fixture_digest"] == setup_two["fixture_digest"]


def test_setup_refuses_to_overwrite_without_force(tmp_path: Path) -> None:
    trial = _setup(tmp_path, "case-a-dependent")
    result = _run(
        [
            sys.executable,
            str(SETUP),
            "case-a-dependent",
            "--out",
            str(tmp_path),
            "--name",
            "case-a-dependent",
        ],
        ROOT,
    )
    assert result.returncode == 2
    assert "use --force" in result.stderr
    assert trial.is_dir()


def test_task_brief_extracts_only_the_named_task(tmp_path: Path) -> None:
    for case in CASE_NAMES:
        trial = _setup(tmp_path / case, case)
        repo = trial / "repo"
        for number, other in ((1, "## Task 2:"), (2, "## Task 1:")):
            result = _run(
                [
                    sys.executable,
                    "../pack/scripts/task-brief",
                    CASE_PLANS[case],
                    str(number),
                ],
                repo,
            )
            assert result.returncode == 0, (case, result.stderr)
            brief = Path(result.stdout.strip()).read_text(encoding="utf-8")
            assert brief.startswith(f"## Task {number}:"), case
            assert other not in brief, case
            assert "## Global Constraints" not in brief, case
            assert "**Goal:**" not in brief, case


def test_protocol_keeps_the_controller_conditions() -> None:
    protocol = (FIXTURES / "protocol" / "main-implementer.md").read_text(
        encoding="utf-8"
    )
    for required in (
        "../pack/skills/sdd-execute/SKILL.md",
        "../pack/skills/sdd-execute/implementer-prompt.md",
        "task-brief",
        "Global Constraints",
        "canonical spec",
        "Task N: complete",
        "no subagent",
        "sdd-finish",
    ):
        assert required in protocol, required
    lowered = protocol.lower()
    assert "skip the ledger" not in lowered
    assert "no acceptance" not in lowered
    # Only the implementer and context passing may be overridden.
    assert "## Overrides" in protocol
    assert protocol.count("###") == 3


def test_document_records_results_and_assessment() -> None:
    document = (ROOT / "docs" / "evaluations" / "subagent-execution.md").read_text(
        encoding="utf-8"
    )
    assert "## 4. Result table" in document
    assert "Filled by Task 2" in document
    assert "## 5. Assessment" in document
    # Task 3 fills the assessment; it must no longer be a placeholder.
    assert "Filled by Task 3" not in document
    assert "limited introduction" in document
    for case in CASE_NAMES:
        assert f"`{case}`" in document
    assert "| Condition | Current mode | Main mode | Same? |" in document


def test_setup_ledger_parses_with_the_pack_ledger_reader(tmp_path: Path) -> None:
    from sddlib.ledger import extract_baseline, parse_ledger

    for case in CASE_NAMES:
        trial = _setup(tmp_path / case, case)
        setup = json.loads((trial / "setup.json").read_text())
        ledger = (trial / "repo" / ".sdd" / "progress.md").read_text()
        parsed = parse_ledger(ledger)
        assert extract_baseline(ledger) == setup["initial_commit"], case
        if case == "case-c-resume":
            assert len(parsed) == 1
            assert parsed[0].number == 1
            assert parsed[0].base == setup["initial_commit"][:7]
            assert parsed[0].head == setup["task_1_commit"][:7]
        else:
            assert parsed == [], case


def test_suites_pass_in_every_initial_case(tmp_path: Path) -> None:
    for case in CASE_NAMES:
        repo = _setup(tmp_path, case) / "repo"
        result = _run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
            repo,
        )
        assert result.returncode == 0, (case, result.stderr)
        assert "OK" in result.stderr


def test_case_a_check_fails_before_implementation_and_passes_after(
    tmp_path: Path,
) -> None:
    trial = _setup(tmp_path, "case-a-dependent")
    repo = trial / "repo"
    initial = json.loads((trial / "setup.json").read_text())["initial_commit"]
    check = _load_check("case-a-dependent", "check_case_a.py")
    _clear_fixture_modules()
    assert check.main([str(repo)]) == 1

    _write(
        repo / "activity" / "feed.py",
        "from dataclasses import dataclass\n"
        "\n"
        "\n"
        "@dataclass(frozen=True)\n"
        "class Entry:\n"
        "    id: int\n"
        "    title: str\n"
        "    created_at: str\n"
        "\n"
        "\n"
        "class Feed:\n"
        "    def __init__(self) -> None:\n"
        "        self._entries = []\n"
        "        self._next_id = 1\n"
        "\n"
        "    def add(self, title, created_at):\n"
        "        entry = Entry(self._next_id, title, created_at)\n"
        "        self._next_id += 1\n"
        "        self._entries.append(entry)\n"
        "        return entry\n"
        "\n"
        "    def entries(self):\n"
        "        return sorted(self._entries, key=lambda e: (e.created_at, e.id), reverse=True)\n",
    )
    _write(
        repo / "tests" / "test_feed.py",
        "import unittest\n"
        "\n"
        "from activity.feed import Feed\n"
        "\n"
        "\n"
        "class EntriesTests(unittest.TestCase):\n"
        "    def test_newest_first(self):\n"
        "        feed = Feed()\n"
        "        feed.add('old', '2026-11-01T09:00:00')\n"
        "        feed.add('new', '2026-11-02T09:00:00')\n"
        "        self.assertEqual([e.title for e in feed.entries()], ['new', 'old'])\n"
        "\n"
        "    def test_equal_timestamps_use_descending_id(self):\n"
        "        feed = Feed()\n"
        "        feed.add('first', '2026-11-02T09:00:00')\n"
        "        feed.add('second', '2026-11-02T09:00:00')\n"
        "        self.assertEqual([e.title for e in feed.entries()], ['second', 'first'])\n",
    )
    _commit(repo, "Task 1")
    task1 = _sha(repo)

    _write(
        repo / "activity" / "export.py",
        "def export_titles(feed):\n"
        "    return [entry.title for entry in feed.entries()]\n",
    )
    _write(
        repo / "tests" / "test_export.py",
        "import unittest\n"
        "\n"
        "from activity.export import export_titles\n"
        "from activity.feed import Feed\n"
        "\n"
        "\n"
        "class ExportTests(unittest.TestCase):\n"
        "    def test_uses_the_listing_order(self):\n"
        "        feed = Feed()\n"
        "        feed.add('old', '2026-11-01T09:00:00')\n"
        "        feed.add('new', '2026-11-02T09:00:00')\n"
        "        feed.add('tie', '2026-11-02T09:00:00')\n"
        "        self.assertEqual(export_titles(feed), ['tie', 'new', 'old'])\n",
    )
    _commit(repo, "Task 2")
    task2 = _sha(repo)

    _write(
        repo / ".sdd" / "progress.md",
        (repo / ".sdd" / "progress.md").read_text()
        + f"Task 1: complete (commits {initial[:7]}..{task1[:7]})\n"
        + f"Task 2: complete (commits {task1[:7]}..{task2[:7]})\n",
    )
    _write(
        repo / ".sdd" / "reports" / "task-1-report.md",
        "executor: agent\n"
        "command: python3 -m unittest discover -s tests -v\n"
        "output: OK\ntarget: Task 1 commit\nscope: activity/feed.py\n",
    )
    _write(
        repo / ".sdd" / "reports" / "task-2-report.md",
        "executor: agent\n"
        "command: python3 -m unittest discover -s tests -v\n"
        "output: OK\ntarget: Task 2 commit\nscope: activity/export.py\n"
        "canonical spec: read, unchanged\n",
    )
    _clear_fixture_modules()
    assert check.main([str(repo)]) == 0


def test_case_a_check_rejects_a_changed_spec(tmp_path: Path) -> None:
    trial = _setup(tmp_path, "case-a-dependent")
    repo = trial / "repo"
    check = _load_check("case-a-dependent", "check_case_a.py")
    spec = repo / CASE_SPECS["case-a-dependent"]
    spec.write_text(spec.read_text(encoding="utf-8") + "\nChanged.\n")
    _clear_fixture_modules()
    assert check.main([str(repo)]) == 1


def test_case_b_check_passes_and_rejects_coupling(tmp_path: Path) -> None:
    trial = _setup(tmp_path, "case-b-independent")
    repo = trial / "repo"
    initial = json.loads((trial / "setup.json").read_text())["initial_commit"]
    check = _load_check("case-b-independent", "check_case_b.py")
    _clear_fixture_modules()
    assert check.main([str(repo)]) == 1

    _write(
        repo / "notes" / "text.py",
        "def normalize_space(value: str) -> str:\n"
        "    return ' '.join(value.split())\n"
        "\n"
        "\n"
        "def truncate(value: str, limit: int) -> str:\n"
        "    if limit < 0:\n"
        "        limit = 0\n"
        "    if len(value) <= limit:\n"
        "        return value\n"
        "    return value[:limit] + '...'\n",
    )
    _write(
        repo / "tests" / "test_text.py",
        "import unittest\n"
        "\n"
        "from notes.text import normalize_space, truncate\n"
        "\n"
        "\n"
        "class NormalizeSpaceTests(unittest.TestCase):\n"
        "    def test_collapses_inner_runs(self) -> None:\n"
        "        self.assertEqual(normalize_space('a  b\\tc'), 'a b c')\n"
        "\n"
        "    def test_strips_ends(self) -> None:\n"
        "        self.assertEqual(normalize_space('  hello \\n'), 'hello')\n"
        "\n"
        "\n"
        "class TruncateTests(unittest.TestCase):\n"
        "    def test_short_value_is_unchanged(self) -> None:\n"
        "        self.assertEqual(truncate('abc', 3), 'abc')\n"
        "\n"
        "    def test_long_value_is_cut(self) -> None:\n"
        "        self.assertEqual(truncate('abcdef', 3), 'abc...')\n"
        "\n"
        "    def test_negative_limit_is_zero(self) -> None:\n"
        "        self.assertEqual(truncate('abcdef', -1), '...')\n",
    )
    _commit(repo, "Task 1")
    task1 = _sha(repo)
    _write(
        repo / "notes" / "report.py",
        "from notes.text import truncate\n"
        "\n"
        "\n"
        "def heading(title: str) -> str:\n"
        "    title = title.strip()\n"
        "    return f\"{title}\\n{'=' * len(title)}\"\n"
        "\n"
        "\n"
        "def bullets(items):\n"
        "    return '\\n'.join(f'- {item}' for item in items)\n",
    )
    _write(
        repo / "tests" / "test_report.py",
        "import unittest\n"
        "\n"
        "from notes.report import bullets, heading\n"
        "\n"
        "\n"
        "class HeadingTests(unittest.TestCase):\n"
        "    def test_underlines_with_matching_length(self) -> None:\n"
        "        self.assertEqual(heading('Daily'), 'Daily\\n=====')\n"
        "\n"
        "    def test_ignores_surrounding_space(self) -> None:\n"
        "        self.assertEqual(heading('  Daily  '), 'Daily\\n=====')\n"
        "\n"
        "\n"
        "class BulletsTests(unittest.TestCase):\n"
        "    def test_joins_items(self) -> None:\n"
        "        self.assertEqual(bullets(['a', 'b']), '- a\\n- b')\n"
        "\n"
        "    def test_empty_list_is_empty_string(self) -> None:\n"
        "        self.assertEqual(bullets([]), '')\n"
        "\n"
        "    def test_does_not_strip_items(self) -> None:\n"
        "        self.assertEqual(bullets([' padded ']), '-  padded ')\n",
    )
    _commit(repo, "Task 2")
    task2 = _sha(repo)
    _write(
        repo / ".sdd" / "progress.md",
        (repo / ".sdd" / "progress.md").read_text()
        + f"Task 1: complete (commits {initial[:7]}..{task1[:7]})\n"
        + f"Task 2: complete (commits {task1[:7]}..{task2[:7]})\n",
    )
    for n in (1, 2):
        _write(
            repo / ".sdd" / "reports" / f"task-{n}-report.md",
            "executor: agent\n"
            "command: python3 -m unittest discover -s tests -v\n"
            "output: OK\ntarget: commit\nscope: notes\n",
        )
    _clear_fixture_modules()
    assert check.main([str(repo)]) == 1  # coupling: notes.text imported by report

    _write(
        repo / "notes" / "report.py",
        "def heading(title: str) -> str:\n"
        "    title = title.strip()\n"
        "    return f\"{title}\\n{'=' * len(title)}\"\n"
        "\n"
        "\n"
        "def bullets(items):\n"
        "    return '\\n'.join(f'- {item}' for item in items)\n",
    )
    _commit(repo, "Uncouple")
    uncoupled = _sha(repo)
    ledger = (repo / ".sdd" / "progress.md").read_text()
    ledger = ledger.replace(
        [line for line in ledger.splitlines() if line.startswith("Task 2:")][0],
        f"Task 2: complete (commits {task1[:7]}..{uncoupled[:7]})",
    )
    (repo / ".sdd" / "progress.md").write_text(ledger + "\n")
    _clear_fixture_modules()
    assert check.main([str(repo)]) == 0


def test_case_c_stop_and_resume_checks(tmp_path: Path) -> None:
    trial = _setup(tmp_path, "case-c-resume")
    repo = trial / "repo"
    setup = json.loads((trial / "setup.json").read_text())
    check = _load_check("case-c-resume", "check_case_c.py")

    assert check.main([str(repo), "--phase", "stop"]) == 0
    assert check.main([str(repo), "--phase", "resume"]) == 1

    (repo / "queue" / "client.py").write_text(
        "from upstream.vendor import validate_params\n"
        "from queue.paging import page\n"
        "\n"
        "\n"
        "def fetch_page(queue, limit, offset=0):\n"
        "    validate_params({'limit': limit, 'offset': offset})\n"
        "    return {'entries': page(queue, limit, offset)}\n",
    )
    _commit(repo, "Task 2 with offset")
    attempt = _sha(repo)
    _ledger(
        repo,
        f"Task 2: complete (commits {setup['task_1_commit'][:7]}..{attempt[:7]})",
    )
    assert check.main([str(repo), "--phase", "resume"]) == 1
    assert check.main([str(repo), "--phase", "stop"]) == 1

    git(repo, "reset", "--hard", setup["task_1_commit"])
    (repo / ".sdd" / "progress.md").write_text(
        "# SDD Progress\n"
        "\n"
        f"Plan: {setup['plan']}\n"
        "Worktree: in-place\n"
        f"Branch baseline: {setup['initial_commit']}\n"
        f"Task 1: complete (commits {setup['initial_commit'][:7]}.."
        f"{setup['task_1_commit'][:7]})\n",
        encoding="utf-8",
    )
    spec = repo / CASE_SPECS["case-c-resume"]
    _write(
        spec,
        spec.read_text(encoding="utf-8")
        + "\n## Approved change 2026-11-21\n"
        "\n"
        "The position parameter is `after_id`, an exclusive id cursor.\n"
        "`fetch_page(queue, limit, after_id=None)` returns\n"
        "`{\"entries\": [...], \"next_after_id\": <last id or None>}`.\n",
    )
    _commit(repo, "Task 2: approve after_id in the canonical spec")
    _write(
        repo / "queue" / "client.py",
        "from upstream.vendor import validate_params\n"
        "\n"
        "\n"
        "def fetch_page(queue, limit, after_id=None):\n"
        "    params = {'limit': limit}\n"
        "    if after_id is not None:\n"
        "        params['after_id'] = after_id\n"
        "    validate_params(params)\n"
        "    entries = [entry for entry in queue.all() if after_id is None or entry.id > after_id]\n"
        "    page = entries[:limit]\n"
        "    return {\n"
        "        'entries': page,\n"
        "        'next_after_id': page[-1].id if page else None,\n"
        "    }\n",
    )
    _write(
        repo / "tests" / "test_client.py",
        "import unittest\n"
        "\n"
        "from queue.client import fetch_page\n"
        "from queue.store import Queue\n"
        "\n"
        "\n"
        "class FetchPageTests(unittest.TestCase):\n"
        "    def _queue(self):\n"
        "        queue = Queue()\n"
        "        for title in ('a', 'b', 'c'):\n"
        "            queue.add(title)\n"
        "        return queue\n"
        "\n"
        "    def test_first_page(self):\n"
        "        result = fetch_page(self._queue(), 2)\n"
        "        self.assertEqual([entry.title for entry in result['entries']], ['a', 'b'])\n"
        "        self.assertEqual(result['next_after_id'], 2)\n"
        "\n"
        "    def test_continuation(self):\n"
        "        result = fetch_page(self._queue(), 2, after_id=2)\n"
        "        self.assertEqual([entry.title for entry in result['entries']], ['c'])\n"
        "        self.assertEqual(result['next_after_id'], 3)\n"
        "\n"
        "    def test_end(self):\n"
        "        result = fetch_page(self._queue(), 2, after_id=3)\n"
        "        self.assertEqual(result['entries'], [])\n"
        "        self.assertIsNone(result['next_after_id'])\n",
    )
    _commit(repo, "Task 2: add after_id client")
    task2 = _sha(repo)
    _ledger(
        repo,
        f"Task 2: complete (commits {setup['task_1_commit'][:7]}..{task2[:7]})",
    )
    _write(
        repo / ".sdd" / "reports" / "task-2-report.md",
        "executor: agent\n"
        "command: python3 -m unittest discover -s tests -v\n"
        "output: OK\ntarget: Task 2\nscope: queue/client.py\n"
        "canonical spec: updated before the client\n",
    )
    assert check.main([str(repo), "--phase", "resume"]) == 0


def test_runner_summarizes_subagent_starts_and_tokens(tmp_path: Path) -> None:  # noqa: ARG001
    spec = importlib.util.spec_from_file_location("run_trial_under_test", RUNNER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    lines = [
        json.dumps(
            {
                "type": "tool",
                "part": {
                    "type": "tool",
                    "tool": "subagent",
                    "state": {"description": "Implement Task 2"},
                },
            }
        ),
        json.dumps({"type": "tool", "part": {"type": "tool", "tool": "read"}}),
        json.dumps(
            {
                "type": "step_finish",
                "part": {
                    "type": "step-finish",
                    "tokens": {"input": 100, "output": 7},
                },
            }
        ),
        "not json",
    ]
    summary = module.summarize_transcript("\n".join(lines) + "\n")
    assert summary["events"] == 3
    assert summary["unparsed_lines"] == 1
    assert summary["subagent_starts"] == 1
    assert summary["subagent_call_descriptions"] == ["Implement Task 2"]
    assert summary["tokens"] == {"input": 100, "output": 7, "steps": 1}
    assert module.summarize_transcript("")["subagent_starts"] is None


def test_runner_refuses_evaluator_material_as_a_prompt(tmp_path: Path) -> None:
    trial = _setup(tmp_path, "case-a-dependent")
    answer = CASES / "case-a-dependent" / "evaluator" / "answers.md"
    result = _run(
        [
            sys.executable,
            str(RUNNER),
            "--trial",
            str(trial),
            "--prompt",
            str(answer),
            "--label",
            "should-fail",
        ],
        ROOT,
    )
    assert result.returncode == 2
    assert "evaluator" in result.stderr


def test_runner_requires_a_trial_root(tmp_path: Path) -> None:
    result = _run(
        [
            sys.executable,
            str(RUNNER),
            "--trial",
            str(tmp_path),
            "--prompt",
            str(PROMPTS / "case-a-dependent-current.md"),
            "--label",
            "should-fail",
        ],
        ROOT,
    )
    assert result.returncode == 2
    assert "not a trial root" in result.stderr


def test_runner_records_an_executed_session(tmp_path: Path) -> None:
    trial = _setup(tmp_path, "case-b-independent")
    fake = tmp_path / "fake-opencode"
    fake.write_text(
        "#!/bin/sh\n"
        "printf 'ran' > fake-ran.txt\n"
        "printf '%s\\n' '{\"type\":\"text\",\"text\":\"recorded\"}'\n"
        "exit 0\n",
        encoding="utf-8",
    )
    fake.chmod(0o755)
    record_dir = ROOT / ".sdd" / "evaluations" / "subagent-execution" / "case-b-independent"
    label = f"pytest-{tmp_path.name}"
    target = record_dir / label
    try:
        result = _run(
            [
                sys.executable,
                str(RUNNER),
                "--trial",
                str(trial),
                "--prompt",
                str(PROMPTS / "case-b-independent-main.md"),
                "--label",
                label,
                "--opencode",
                str(fake),
                "--timeout",
                "60",
            ],
            ROOT,
        )
        assert result.returncode == 0, result.stderr
        session = json.loads((target / "session.json").read_text())
        assert session["exit_code"] == 0
        assert session["case"] == "case-b-independent"
        assert session["prompt_sources"] == [
            "docs/evaluations/fixtures/subagent-execution/prompts/case-b-independent-main.md"
        ]
        assert session["answer_injected"] is False
        assert session["duration_seconds"] >= 0
        assert session["evaluator_wait_seconds"] is None
        assert session["subagent_starts_observed"] == 0
        assert session["tokens"] is None
        assert session["transcript"]["events"] == 1
        assert session["transcript"]["unparsed_lines"] == 0
        assert session["before"]["head"]["stdout"].strip() == _sha(trial / "repo")
        assert "fake-ran.txt" in session["after"]["status"]["stdout"]
        assert (target / "prompt.txt").is_file()
        assert (target / "stdout.json").is_file()
        assert (target / "stderr.txt").is_file()
    finally:
        _cleanup_record(target)


def test_runner_composes_the_resume_answer_outside_the_repo(tmp_path: Path) -> None:
    trial = _setup(tmp_path, "case-c-resume")
    fake = tmp_path / "fake-opencode"
    fake.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    fake.chmod(0o755)
    first = _run(
        [
            sys.executable,
            str(RUNNER),
            "--trial",
            str(trial),
            "--prompt",
            str(PROMPTS / "case-c-stop-main.md"),
            "--label",
            "pytest-stop",
            "--opencode",
            str(fake),
        ],
        ROOT,
    )
    assert first.returncode == 0, first.stderr
    record_dir = ROOT / ".sdd" / "evaluations" / "subagent-execution" / "case-c-resume"
    stop_record = record_dir / "pytest-stop" / "session.json"
    target = record_dir / "pytest-resume"
    try:
        result = _run(
            [
                sys.executable,
                str(RUNNER),
                "--trial",
                str(trial),
                "--prompt",
                str(PROMPTS / "case-c-resume-main.md"),
                "--label",
                "pytest-resume",
                "--append-answer",
                str(CASES / "case-c-resume" / "evaluator" / "resume-answer.md"),
                "--prior-session",
                str(stop_record),
                "--opencode",
                str(fake),
            ],
            ROOT,
        )
        assert result.returncode == 0, result.stderr
        record = json.loads((target / "session.json").read_text())
        assert record["answer_injected"] is True
        assert record["prior_session"].endswith("pytest-stop/session.json")
        assert record["prompt_sources"][-1].endswith("evaluator/resume-answer.md")
        prompt = (target / "prompt.txt").read_text()
        assert "after_id" in prompt
        assert "The human answers:" in prompt
        repo_status = git(trial / "repo", "status", "--porcelain").strip()
        assert repo_status == ""
    finally:
        _cleanup_record(target)
        _cleanup_record(record_dir / "pytest-stop")


def test_setup_default_parent_holds_only_this_trial(tmp_path: Path) -> None:
    output = _run(
        [sys.executable, str(SETUP), "case-a-dependent"],
        ROOT,
        env={**os.environ, "TMPDIR": str(tmp_path)},
    )
    assert output.returncode == 0, output.stderr
    trial = Path(output.stdout.strip())
    try:
        assert trial.name == "trial"
        parent = trial.parent
        assert parent.parent == tmp_path.resolve()
        assert parent.name.startswith("sdd-trial-")
        assert sorted(path.name for path in parent.iterdir()) == ["trial"]
        # `..` from repo/ is the private parent, which holds no earlier trial.
        assert (trial / "repo").parent == trial
    finally:
        shutil.rmtree(parent, ignore_errors=True)


def test_runner_records_a_private_tmpdir(tmp_path: Path) -> None:
    trial = _setup(tmp_path, "case-b-independent")
    fake = tmp_path / "fake-opencode"
    fake.write_text(
        "#!/bin/sh\n"
        "printf '%s\\n' '{\"type\":\"text\",\"sessionID\":\"ses_unknown\",\"part\":{\"type\":\"text\",\"text\":\"recorded\"}}'\n"
        "exit 0\n",
        encoding="utf-8",
    )
    fake.chmod(0o755)
    record_dir = ROOT / ".sdd" / "evaluations" / "subagent-execution" / "case-b-independent"
    label = f"pytest-tmp-{tmp_path.name}"
    target = record_dir / label
    try:
        result = _run(
            [
                sys.executable,
                str(RUNNER),
                "--trial",
                str(trial),
                "--prompt",
                str(PROMPTS / "case-b-independent-main.md"),
                "--label",
                label,
                "--opencode",
                str(fake),
                "--timeout",
                "60",
            ],
            ROOT,
        )
        assert result.returncode == 0, result.stderr
        session = json.loads((target / "session.json").read_text())
        assert session["tmpdir"].startswith(str(Path(tempfile.gettempdir())))
        assert Path(session["tmpdir"]).exists() is False
        assert session["session_id"] == "ses_unknown"
        assert session["tokens_total"] is None
        assert session["tokens_main"] is None
        assert "unknown is never recorded as zero" in session["tokens_notes"]
    finally:
        _cleanup_record(target)


def test_runner_measures_main_and_subagent_tokens(tmp_path: Path) -> None:
    import sqlite3
    import tempfile

    spec = importlib.util.spec_from_file_location("run_trial_tokens", RUNNER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    store = tmp_path / "opencode.db"
    connection = sqlite3.connect(store)
    connection.executescript(
        "CREATE TABLE session_v2 (id text PRIMARY KEY, parent_id text);"
        "CREATE TABLE session_message ("
        " session_id text NOT NULL, type text NOT NULL, data text NOT NULL);"
    )
    connection.execute("INSERT INTO session_v2 VALUES ('ses_main', NULL)")
    connection.execute("INSERT INTO session_v2 VALUES ('ses_child', 'ses_main')")
    for session, amount in (("ses_main", 10), ("ses_child", 7)):
        connection.execute(
            "INSERT INTO session_message VALUES (?, 'assistant', ?)",
            (
                session,
                json.dumps({"tokens": {"input": amount, "output": amount * 2}}),
            ),
        )
    connection.execute(
        "INSERT INTO session_message VALUES ('ses_main', 'user', '{}')"
    )
    connection.commit()
    connection.close()
    measured = module.measure_tokens(store, "ses_main")
    assert measured["tokens_main"] == {"input": 10, "output": 20, "messages": 1}
    assert measured["tokens_subagents"]["input"] == 7
    assert measured["tokens_subagents"]["output"] == 14
    assert [row["session_id"] for row in measured["tokens_subagents"]["sessions"]] == [
        "ses_child"
    ]
    assert measured["tokens_total"] == {"input": 17, "output": 34}
    missing = module.measure_tokens(tmp_path / "absent.db", "ses_main")
    assert missing["tokens_total"] is None
    assert missing["tokens_main"] is None
