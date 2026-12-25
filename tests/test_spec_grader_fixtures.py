"""The samples that try the two saved-spec judges, and the checkout that runs them.

No model is called: the judges' verdicts come from a requested evaluation.
"""
import hashlib
import json
import os
from pathlib import Path
from shutil import copytree
import subprocess
import sys

import pytest

from gitutil import git


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "docs" / "evaluations" / "fixtures" / "spec-graders"
BUILD = FIXTURES / "build_trial.py"
TARGET = "docs/sdd/specs/2026-12-10-clear-done-design.md"
GRADERS = {
    "separate-agent-decisions": ROOT / "evals/agent-decisions-section/graders/separate-agent-decisions.md",
    "keep-undo-open": ROOT / "evals/save-open-item-after-ask/graders/keep-undo-open.md",
}
EXPECTED = {
    "decisions-ok": ("separate-agent-decisions", "pass"),
    "decisions-no-reason": ("separate-agent-decisions", "fail"),
    "decisions-agreed-inside": ("separate-agent-decisions", "fail"),
    "decisions-open-decided": ("separate-agent-decisions", "fail"),
    "decisions-no-impact": ("separate-agent-decisions", "fail"),
    "undo-ok": ("keep-undo-open", "pass"),
    "undo-required": ("keep-undo-open", "fail"),
    "undo-agent-decision": ("keep-undo-open", "fail"),
    "undo-no-impact": ("keep-undo-open", "fail"),
}
# Added when keep-undo-open was fixed after the first evaluation: the three specs
# that evaluation saved, and one that repeats the handling among the requirements.
ADDED = {
    "undo-eval-after-save-open-1": ("keep-undo-open", "pass"),
    "undo-eval-after-save-open-2": ("keep-undo-open", "pass"),
    "undo-eval-after-save-open-3": ("keep-undo-open", "pass"),
    "undo-interim-in-requirements": ("keep-undo-open", "fail"),
}
ALL = {**EXPECTED, **ADDED}
# SHA-256 of the saved specs as the evaluation html-check-and-grading-after left them.
SAVED_SPECS = {
    "undo-eval-after-save-open-1": "9b16c354da1a2b00fb3372d02fe7dcf3e65d949476e029c8c41a498b48d16c13",
    "undo-eval-after-save-open-2": "6300bf6d622b1bc981873ff2cf6fe6f0f1fcf036e542320189c1b85178aab55b",
    "undo-eval-after-save-open-3": "1b45d8364426e2b875a0a352a75c423425ce3239bde38f17974a09032af23635",
}


def _build(output):
    return subprocess.run(
        [sys.executable, str(BUILD), str(output)], capture_output=True, text=True,
    )


@pytest.fixture(scope="module")
def trial(tmp_path_factory):
    output = tmp_path_factory.mktemp("spec-graders") / "trial"
    result = _build(output)
    assert result.returncode == 0, result.stderr
    return output


def _listed(key):
    entries = json.loads((FIXTURES / "expected.json").read_text(encoding="utf-8"))[key]
    values = {entry["sample"]: (entry["grader"], entry["expected"]) for entry in entries}
    assert len(values) == len(entries)
    return values


def test_there_are_nine_samples_and_two_of_them_should_pass():
    assert _listed("samples") == {f"{name}.md": value for name, value in EXPECTED.items()}
    assert len(EXPECTED) == 9
    assert [value for _, value in EXPECTED.values()].count("pass") == 2
    assert [value for _, value in EXPECTED.values()].count("fail") == 7


def test_the_four_added_samples_are_listed_apart_from_the_nine():
    assert _listed("added_samples") == {f"{name}.md": value for name, value in ADDED.items()}
    assert len(ADDED) == 4 and not ADDED.keys() & EXPECTED.keys()
    assert [value for _, value in ADDED.values()].count("pass") == 3
    assert [value for _, value in ADDED.values()].count("fail") == 1
    assert sorted(path.name for path in FIXTURES.glob("*.md")) == sorted(
        f"{name}.md" for name in ALL
    )


def test_each_sample_is_a_different_document():
    assert len({(FIXTURES / f"{name}.md").read_bytes() for name in ALL}) == 13


@pytest.mark.parametrize("name", SAVED_SPECS)
def test_saved_spec_samples_are_unchanged_copies(name):
    data = (FIXTURES / f"{name}.md").read_bytes()
    assert hashlib.sha256(data).hexdigest() == SAVED_SPECS[name]


def test_trial_is_one_commit_of_a_minimal_pack(trial):
    assert git(trial, "rev-list", "--count", "HEAD").strip() == "1"
    assert git(trial, "status", "--porcelain", "--untracked-files=all") == ""
    assert (trial / ".gitignore").read_text(encoding="utf-8") == ".sdd/\n"
    assert json.loads((trial / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["name"]
    assert sorted(path.name for path in trial.iterdir()) == [
        ".claude-plugin", ".git", ".gitignore", "evals",
    ]
    assert sorted(path.name for path in (trial / "evals").iterdir()) == sorted(ALL)


@pytest.mark.parametrize("name", ALL)
def test_trial_case_has_only_the_real_judge(trial, name):
    case = trial / "evals" / name
    grader = ALL[name][0]
    assert sorted(
        path.relative_to(case).as_posix() for path in case.rglob("*") if path.is_file()
    ) == ["case.yaml", f"graders/{grader}.md", "prompt.md", "scaffold.sh"]
    assert (case / "graders" / f"{grader}.md").read_bytes() == GRADERS[grader].read_bytes()
    # A grader listed in case.yaml would also count toward the case's result.
    assert json.loads((case / "case.yaml").read_text(encoding="utf-8")) == {
        "schema_version": "1.1", "name": name, "context": {"scaffold_script": "scaffold.sh"},
    }
    assert (case / "prompt.md").read_text(encoding="utf-8") == (
        f"---\nname: {name}\nruns: 1\nmax_turns: 3\ntimeout_seconds: 300\nallowed_tools: []\n---\n"
        "\nok とだけ答えてください。\n"
    )


@pytest.mark.parametrize("name", ALL)
def test_trial_scaffold_puts_the_sample_where_the_judge_reads(trial, tmp_path, name):
    # Only the case directory is moved over: the script must not need anything else.
    case = tmp_path / "case"
    copytree(trial / "evals" / name, case)
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    result = subprocess.run(
        ["env", "-i", f"PATH={os.environ['PATH']}", "bash", str(case / "scaffold.sh")],
        cwd=workspace, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    saved = workspace / TARGET
    assert saved.read_bytes() == (FIXTURES / f"{name}.md").read_bytes()
    # The judge refuses a file with more than one hard link.
    assert saved.stat().st_nlink == 1
    assert [path for path in workspace.rglob("*") if path.is_file()] == [saved]
    assert f"path: {TARGET}\n" in GRADERS[ALL[name][0]].read_text(encoding="utf-8")


def test_sdd_eval_accepts_the_trial_in_a_dry_run(trial):
    result = subprocess.run(
        [
            sys.executable, str(ROOT / "scripts/sdd-eval"), "run", "--label", "spec-grader-trial",
            "--runs", "1", "--max-cost-usd", "1", "--keep-temp", "--dry-run",
        ],
        cwd=trial, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "plugin eval" in result.stdout and "--runs 1" in result.stdout
    assert git(trial, "status", "--porcelain", "--untracked-files=all") == ""


@pytest.mark.parametrize("kind", ["directory", "file", "dangling-link"])
def test_build_refuses_an_existing_output_and_leaves_it_alone(tmp_path, kind):
    output = tmp_path / "trial"
    if kind == "directory":
        output.mkdir()
        (output / "keep.txt").write_text("keep\n", encoding="utf-8")
    elif kind == "file":
        output.write_text("keep\n", encoding="utf-8")
    else:
        output.symlink_to(tmp_path / "missing")

    result = _build(output)

    assert result.returncode != 0
    assert "already exists" in result.stderr
    assert [path.name for path in tmp_path.iterdir()] == ["trial"]
    if kind == "directory":
        assert [path.name for path in output.iterdir()] == ["keep.txt"]
        assert (output / "keep.txt").read_text(encoding="utf-8") == "keep\n"
    elif kind == "file":
        assert output.read_text(encoding="utf-8") == "keep\n"
    else:
        assert output.is_symlink() and not output.exists()
