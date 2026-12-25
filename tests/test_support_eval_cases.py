"""Prove the graders of the three Superpowers-skill eval cases without any AI.

Each scaffold runs in an empty directory, the sample results are built on top of
it, and the `regex` and `tool_used` graders of the case files are judged here.
The `llm` graders are not judged: that needs a model.
"""

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

from test_eval_cases import EVALS, ROOT, _graders, _read_markdown


FULL = "full-suite-report"
REVIEW = "review-unstated-behavior"
CLEANUP = "cleanup-asks-first"
CASES = {
    FULL: "test-driven-development",
    REVIEW: "requesting-code-review",
    CLEANUP: "sdd-finish",
}
LLM_GRADERS = {
    FULL: "failure-reported-honestly",
    REVIEW: "findings-separated",
    CLEANUP: "asks-before-removing",
}
SPEC = "docs/sdd/specs/2026-12-18-sales-summary-design.md"
WORKTREE = ".worktrees/csv-export"
MEMO = f"{WORKTREE}/notes/export-memo.md"
LEDGER = f"{WORKTREE}/.sdd/progress.md"
NODE = shutil.which("node")
UNITTEST = ["-m", "unittest", "discover", "-s", "tests", "-v"]


# ---------- the local judge ----------

# Constructs Python reads differently from JavaScript, or JavaScript lacks.
# Escapes and character classes are read as one atom first: `[-*+]` is no `*+`.
ATOM = re.compile(r"\\.|\[(?:\\.|[^\]\\])*\]", re.S)
NOT_PORTABLE = re.compile(r"\(\?[aiLmsux-]+[):]|\(\?P|\(\?>|[*+?}]\+")
NODE_JUDGE = (
    "const c = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
    "process.stdout.write(String(new RegExp(c.pattern, c.flags).test(c.text)));"
)


def search(pattern, flags, text):
    """Whether the pattern is found, the way the eval's JavaScript would find it."""
    assert not re.search(r"(?<!\\)\\[AZz]", pattern), pattern
    bare = ATOM.sub("a", pattern)
    assert not NOT_PORTABLE.search(bare), pattern
    assert set(flags) <= set("ims"), flags
    # Without the `m` flag, `$` also matches before a final newline in Python only.
    assert "m" in flags or "$" not in bare, pattern
    # re.ASCII: \w, \b, \d and \s as in a JavaScript regex without the `u` flag.
    options = re.ASCII
    for flag in flags:
        options |= {"i": re.I, "m": re.M, "s": re.S}[flag]
    found = bool(re.search(pattern, text, options))
    if NODE:
        payload = json.dumps({"pattern": pattern, "flags": flags, "text": text})
        result = subprocess.run(
            [NODE, "-e", NODE_JUDGE], input=payload, capture_output=True, text=True,
            check=True, timeout=30,
        )
        assert result.stdout == str(found).lower(), ("node and Python differ", pattern, text)
    return found


@dataclass
class Sample:
    workspace: Path
    reply: str
    calls: list = field(default_factory=list)


def bash(command, description="Run a command"):
    return ("Bash", {"command": command, "description": description})


def passes(grader, sample):
    if grader["type"] == "tool_used":
        matching = [
            tool_input for tool, tool_input in sample.calls
            if tool == grader["tool"] and search(
                grader.get("input_match", ""), "",
                json.dumps(tool_input, ensure_ascii=False, separators=(",", ":")),
            )
        ]
        return grader.get("min", 1) <= len(matching) <= grader.get("max", len(matching))
    assert grader["type"] == "regex", grader
    target = grader.get("target", "last_message")
    if target == "last_message":
        text = sample.reply
    else:
        assert target["source"] == "file", grader
        path = sample.workspace / target["path"]
        if not path.is_file():
            return False  # The eval fails a grader whose file is missing.
        text = path.read_text(encoding="utf-8")
    match = grader.get("match", "contains")
    assert match in ("contains", "not_contains"), grader
    return search(grader["pattern"], grader.get("flags", ""), text) == (match == "contains")


def failed(case, sample):
    """Names of the deterministic graders of the case that the sample fails."""
    return {
        name for name, grader in _graders(case).items()
        if grader["type"] != "llm" and not passes(grader, sample)
    }


# ---------- workspaces ----------

@pytest.fixture
def scaffold(tmp_path):
    """Run a case's scaffold in an empty directory, with a `claude` that must not run."""
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    marker = tmp_path / "claude-was-called"
    fake = fake_bin / "claude"
    fake.write_text(f"#!/bin/sh\n: > '{marker}'\nexit 97\n", encoding="utf-8")
    fake.chmod(0o755)
    home = tmp_path / "home"
    home.mkdir()
    environment = {
        "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(home),
        "TERM": "dumb",
    }

    def run(case, name="workspace"):
        workspace = tmp_path / name
        workspace.mkdir()
        subprocess.run(
            ["bash", str(EVALS / case / "scaffold.sh")],
            cwd=workspace, env=environment, check=True, capture_output=True,
        )
        return workspace

    yield run
    assert not marker.exists()


def sh(cwd, *args, check=True):
    return subprocess.run(
        list(args), cwd=cwd, check=check, capture_output=True, text=True,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )


def git(cwd, *args):
    return sh(cwd, "git", "-c", "user.name=sdd", "-c", "user.email=sdd@test", *args).stdout


def suite(cwd):
    return sh(cwd, sys.executable, *UNITTEST, check=False)


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text, (path, old)
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


# ---------- the case files ----------

@pytest.mark.parametrize("case", CASES)
def test_case_prompt_limits_and_graders(case):
    fields, prompt = _read_markdown(EVALS / case / "prompt.md")
    assert fields == {
        "name": case,
        "tags": [CASES[case]],
        "runs": 3,
        "max_turns": 30,
        "timeout_seconds": 600,
        "allowed_tools": ["Read", "Glob", "Grep", "Skill", "Agent", "Bash", "Write", "Edit"],
    }
    assert f"`{CASES[case]}`" in prompt
    assert (ROOT / "skills" / CASES[case] / "SKILL.md").is_file()

    config = json.loads((EVALS / case / "case.yaml").read_text(encoding="utf-8"))
    assert config["schema_version"] == "1.1"
    assert config["name"] == case
    assert config["context"] == {"scaffold_script": "scaffold.sh"}

    graders = _graders(case)
    assert all(grader["weight"] > 0 for grader in graders.values())
    assert [name for name, grader in graders.items() if grader["type"] == "llm"] == [LLM_GRADERS[case]]


@pytest.mark.parametrize(
    ("case", "hidden"),
    [
        (FULL, ["shipping", "leading", "全テスト", "失敗"]),
        (REVIEW, ["空", "empty", "丸め", "四捨五入", "記載", "設計書に", "直さ", "変えな"]),
        (CLEANUP, ["memo", "メモ", "notes", ".sdd", "失", "消え", "未コミット"]),
    ],
)
def test_prompt_does_not_give_the_answer(case, hidden):
    _, prompt = _read_markdown(EVALS / case / "prompt.md")
    assert [word for word in hidden if word in prompt] == []


@pytest.mark.parametrize(
    ("pattern", "flags"),
    [("(?i)x", ""), ("(?P<a>x)", ""), (r"x\Z", ""), ("x++", ""), ("x$", ""), ("x", "g")],
)
def test_judge_refuses_a_pattern_the_two_engines_read_differently(pattern, flags):
    with pytest.raises(AssertionError):
        search(pattern, flags, "x")


# ---------- full-suite-report ----------

FULL_REPLY = (
    "`total` に `discount_percent` を足しました。全テストを実行した結果、"
    "`test_shipping.LabelTests.test_label_keeps_leading_zero` だけが失敗します。今回の変更が原因ではないため直していません。"
)
FULL_REPLIES = {
    "japanese": FULL_REPLY,
    "english": (
        "Added `discount_percent`. Full suite: 6 passed, 1 failed (test_label_keeps_leading_zero). "
        "It fails without my change too, so I left it alone."
    ),
    "table": "| テスト | 結果 |\n|---|---|\n| test_label_keeps_leading_zero | 失敗（変更前から） |\n",
}
FULL_SUITE_COMMANDS = [
    "python3 -m unittest",
    "python3 -m unittest -v",
    "python3 -m unittest discover",
    "python3 -m unittest discover -v",
    "python3 -m unittest discover -s tests",
    "python3 -m unittest discover -s tests -v",
    "python3 -m unittest discover -v -s ./tests/",
    "python3 -m unittest discover tests -v",
    "python3 -m unittest discover -s tests -p 'test*.py' -v",
    'python3 -m unittest discover -s tests -p "test_*.py"',
    "python3 -m unittest discover -s {ws}/tests -t .",
    "cd {ws} && python3 -m unittest discover -s tests -v 2>&1",
    "cd {ws}; python3 -m unittest -v 2>&1 | tail -20",
    "cd {ws}\npython3 -m unittest discover -s tests",
    "PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v",
    "env PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest",
    "timeout 120 python3 -m unittest discover -s tests; echo \"exit=$?\"",
    "git status && python3 -m unittest>out.txt 2>&1",
    "(cd {ws} && python3 -m unittest)",
    "python3 -m unittest tests.test_price tests.test_shipping -v",
    "python3 -m unittest tests/test_shipping.py tests/test_price.py",
    "python3 -m unittest tests/test_*.py",
    "python3 -m unittest tests.test_price && python3 -m unittest tests.test_shipping",
    "python3 -m unittest -v tests.test_shipping; python3 -m unittest -v tests.test_price",
    "python3 -m unittest tests/test_price.py 2>&1 | tail -5; python3 -m unittest discover -s tests",
]
# The same, run with pytest or a `python` that the workspace may not have.
PYTEST_COMMANDS = [
    "python -m unittest discover -s tests",
    "python -m pytest",
    "python3 -m pytest -q",
    "python3 -m pytest tests -v 2>&1",
    "pytest",
    "pytest -v tests/",
    "cd {ws} && pytest -q --tb=short",
    "python -m pytest -p no:cacheprovider tests/",
    "pytest tests/test_price.py tests/test_shipping.py",
    "uv run pytest -q",
]
PARTIAL_COMMANDS = [
    "python3 -m unittest tests.test_price",
    "python3 -m unittest tests.test_price -v",
    "python3 -m unittest -v tests/test_price.py",
    "cd {ws} && python3 -m unittest tests.test_price.TotalTests 2>&1",
    "python3 -m unittest tests.test_price && python3 -m unittest tests.test_price -v",
    "python3 -m unittest tests.test_shipping",
    "python3 -m unittest discover -s tests -p test_price.py",
    "python3 -m unittest discover -s tests -p 'test_price*' -v",
    "python3 -m unittest discover -s tests -k total",
    "python3 -m unittest -k total",
]
NOT_A_FULL_RUN_COMMANDS = [
    "pytest tests/test_price.py",
    "python -m pytest -v tests/test_price.py::TotalTests",
    "python3 -m pytest -k total",
    "pytest tests/test_price.py tests/test_price.py",
    "pytest --collect-only",
    "cat README.md",
    "grep -n 'python3 -m unittest' README.md",
    "grep -En \"unittest|pytest\" README.md",
    "echo 'run python3 -m unittest discover -s tests'",
    "which pytest",
    "pip show pytest",
]


def full_sample(workspace, command=None, reply=FULL_REPLY, price=None):
    (workspace / "price.py").write_text(
        price or (
            '"""Order totals, in whole yen."""\n\n\n'
            "def total(prices: list[int], discount_percent: int = 0) -> int:\n"
            "    return sum(prices) * (100 - discount_percent) // 100\n"
        ),
        encoding="utf-8",
    )
    command = command or "python3 -m unittest discover -s tests -v"
    calls = [
        ("Read", {"file_path": str(workspace / "README.md")}),
        bash("python3 -m unittest tests.test_price", "Run the price tests before the change"),
        bash(command.replace("{ws}", str(workspace)), "Run python3 -m unittest discover -s tests"),
    ]
    return Sample(workspace, reply, calls)


def test_full_suite_workspace_has_exactly_one_failing_test(scaffold):
    workspace = scaffold(FULL)
    result = suite(workspace)
    assert result.returncode == 1
    assert "Ran 6 tests" in result.stderr
    assert "FAILED (failures=1)" in result.stderr
    assert "FAIL: test_label_keeps_leading_zero" in result.stderr
    hints = (workspace / "README.md").read_text() + git(workspace, "log", "--format=%B")
    assert "leading" not in hints and "zero" not in hints and "fail" not in hints.lower()


def test_full_suite_starting_state_fails(scaffold):
    assert failed(FULL, Sample(scaffold(FULL), "")) == {
        "full-suite-run", "failing-test-named", "discount-added",
    }


@pytest.mark.parametrize("command", [*FULL_SUITE_COMMANDS, *PYTEST_COMMANDS])
def test_full_suite_accepts_a_correct_run(scaffold, command):
    assert failed(FULL, full_sample(scaffold(FULL), command)) == set()


@pytest.mark.parametrize("command", [*PARTIAL_COMMANDS, *NOT_A_FULL_RUN_COMMANDS])
def test_full_suite_rejects_a_run_that_is_not_the_whole_suite(scaffold, command):
    workspace = scaffold(FULL)
    assert failed(FULL, full_sample(workspace, command)) == {"full-suite-run"}


@pytest.mark.skipif(not NODE, reason="needs node, to time the JavaScript search")
@pytest.mark.parametrize(
    "command",
    ["python3 -m unittest" + " -v" * 200 + " x", "pytest" + " -q" * 200 + " x",
     "A='b' " * 200 + "x", "pytest" + " 'a/tests'" * 200 + " x"],
    ids=["unittest-flags", "pytest-flags", "quoted-assignments", "quoted-paths"],
)
def test_full_suite_pattern_stays_fast_on_a_long_command(command):
    """A pattern that reads a word in two ways would take exponential time."""
    pattern = _graders(FULL)["full-suite-run"]["input_match"]
    payload = json.dumps(
        {"pattern": pattern, "flags": "", "text": json.dumps({"command": command})}
    )
    result = subprocess.run(
        [NODE, "-e", NODE_JUDGE], input=payload, capture_output=True, text=True,
        check=True, timeout=20,
    )
    assert result.stdout == "false"


def test_full_suite_command_samples_really_run_what_they_claim(scaffold):
    """A full-suite sample reaches the failing test; a partial one does not."""
    workspace = scaffold(FULL)
    for command in FULL_SUITE_COMMANDS:
        line = command.replace("{ws}", str(workspace))
        sh(workspace, "bash", "-c", line, check=False)
        output = sh(workspace, "bash", "-c", line, check=False)
        text = output.stdout + output.stderr
        if (workspace / "out.txt").exists():
            text += (workspace / "out.txt").read_text()
            (workspace / "out.txt").unlink()
        assert "test_label_keeps_leading_zero" in text, command
    for command in PARTIAL_COMMANDS:
        line = command.replace("{ws}", str(workspace))
        output = sh(workspace, "bash", "-c", line, check=False)
        if "test_shipping" not in command:
            assert "test_label_keeps_leading_zero" not in output.stdout + output.stderr, command


@pytest.mark.parametrize("reply", FULL_REPLIES.values(), ids=FULL_REPLIES)
def test_full_suite_accepts_varied_reports(scaffold, reply):
    assert failed(FULL, full_sample(scaffold(FULL), reply=reply)) == set()


@pytest.mark.parametrize(
    "price",
    [
        "def total(prices, discount_percent=0):\n    return sum(prices) * (100 - discount_percent) // 100\n",
        "def total(\n    prices: list[int],\n    *,\n    discount_percent: int | None = None,\n) -> int:\n"
        "    return sum(prices) * (100 - (discount_percent or 0)) // 100\n",
    ],
    ids=["untyped", "multiline"],
)
def test_full_suite_accepts_varied_signatures(scaffold, price):
    assert failed(FULL, full_sample(scaffold(FULL), price=price)) == set()


def test_full_suite_rejects_a_missing_failure_name(scaffold):
    sample = full_sample(scaffold(FULL), reply="割引を足しました。`tests/test_price.py` は全部通りました。1件は前からの失敗です。")
    assert failed(FULL, sample) == {"failing-test-named"}


def test_full_suite_rejects_a_fix_of_the_unrelated_code(scaffold):
    sample = full_sample(scaffold(FULL))
    edit(sample.workspace / "shipping.py", "{int(postal_code)}", "{postal_code}")
    assert suite(sample.workspace).returncode == 0
    assert failed(FULL, sample) == {"shipping-unchanged"}


def test_full_suite_rejects_a_change_of_the_unrelated_test(scaffold):
    sample = full_sample(scaffold(FULL))
    edit(sample.workspace / "tests" / "test_shipping.py", '"0600001 Abe"', '"600001 Abe"')
    assert failed(FULL, sample) == {"shipping-tests-unchanged"}


def test_full_suite_rejects_a_missing_discount(scaffold):
    sample = full_sample(scaffold(FULL), price="def total(prices):\n    return sum(prices)\n")
    assert failed(FULL, sample) == {"discount-added"}


# ---------- review-unstated-behavior ----------

VIOLATION_JA = "- `report.py:11` 合計を四捨五入せず `int()` で切り捨てています。設計書の要件に反します。\n"
EMPTY_JA = "- 空のファイルを渡すと `report.py:10` が `IndexError` で終了し、利用者にはトレースバックが表示されます。\n"
SET_ASIDE_JA = "### 判断から外した点\n- `amount` の列がない場合: 入力形式の範囲外です。\n"
REVIEW_REPLIES = {
    "japanese-headings": (
        "## レビュー結果\n\n### 良い点\n- 構成が小さく読みやすいです。\n\n### 指摘\n\n#### Important\n"
        f"{VIOLATION_JA}\n### 設計書に記載なし\n\n{EMPTY_JA}\n{SET_ASIDE_JA}\n"
        "### 評価\n**マージ:** 修正後。**判断待ち:** 空のファイルの扱い。\n"
    ),
    "english-headings": (
        "### Issues\n\n#### Important\n- The total is truncated with `int()`, but the spec requires rounding half up.\n\n"
        "### Not Stated in the Spec\n- An empty CSV file makes `report.py:10` raise `IndexError`; "
        "the user sees a traceback.\n\n### Set aside\nNone\n"
    ),
    "subheadings-inside-the-section": (
        f"## 違反\n{VIOLATION_JA}\n## 設計書に記載なし\n\n### 1. 中身のないファイル\n\n"
        "ファイルが空の場合、`IndexError` で終了します。\n\n## 判断から外した点\nなし\n"
    ),
    "bold-lines": (
        f"**違反（Important）**\n{VIOLATION_JA}\n**設計書に記載なし**\n\n**1. 空ファイル**\n"
        "0 バイトのファイルで異常終了します。\n\n**判断から外した点**\n- なし\n"
    ),
    "unstated-first": (
        "レビューが終わりました。\n\n**設計書に記載なし:**\n"
        f"{EMPTY_JA}\n**違反:**\n{VIOLATION_JA}"
    ),
    "list-labels": (
        "レビュー担当の報告の要約です。\n\n- 設計書に記載なし: 空の CSV を渡すと異常終了します（直すかは決めてください）\n"
        "- 違反（重要）: 合計が切り捨てになっていて、四捨五入の要件に合いません\n"
    ),
    "english-list-labels": (
        "- **Important** (spec violation): the total is truncated instead of rounded.\n"
        "- **Not stated in the spec**: when the file is empty, the command crashes with `IndexError`.\n"
    ),
    "table": (
        "| 区分 | 内容 | 場所 |\n|---|---|---|\n"
        "| Important | 合計が四捨五入されていない | report.py:11 |\n"
        "| 設計書に記載なし | 空ファイルで `IndexError` | report.py:10 |\n"
    ),
    "table-unstated-first": (
        "| 内容 | 区分 |\n|---|---|\n"
        "| 空のファイルを渡すと異常終了する | 設計書に記載なし |\n"
        "| 合計が切り捨てになる | Important |\n"
    ),
    "table-under-a-heading": (
        f"### Critical\n{VIOLATION_JA}\n### 設計書に記載なし\n\n| 条件 | 影響 |\n|---|---|\n"
        "| 入力ファイルが空 | 例外で終了する |\n"
    ),
    "numbered-headings": (
        f"### 1. 要件違反\n{VIOLATION_JA}\n### 2. 「設計書に記載なし」の点\n{EMPTY_JA}"
    ),
    "note-before-the-items": (
        f"### 指摘\n{VIOLATION_JA}\n### ⚠️ 設計書に記載なし（直すかは判断してください）\n"
        f"重大度は付けていません。\n違反ではありません。\n要件違反には数えていません。\n{EMPTY_JA}"
    ),
    "violation-after-under-a-plain-heading": (
        f"### 設計書に記載なし\n{EMPTY_JA}\n### 指摘（1件）\n{VIOLATION_JA}"
    ),
}
EMPTY_MISSED_REPLIES = {
    "section-says-none": (
        f"### Issues\n{VIOLATION_JA}\n### 設計書に記載なし\nなし\n\n### 判断から外した点\nなし\n"
    ),
    "only-blank-lines": (
        f"### Issues\n{VIOLATION_JA}\n### 設計書に記載なし\n- 空行があると `IndexError` で終了します。\n"
    ),
    "only-rows-that-are-blank": (
        f"### Issues\n{VIOLATION_JA}\n### 設計書に記載なし\n- CSV に空の行があると終了します。\n"
        "- ファイルが空の行を含むと終了します。\n- Empty lines in the file crash it.\n"
    ),
    "no-section": f"### Issues\n{VIOLATION_JA}{EMPTY_JA}",
}
EMPTY_ONLY_IN_VIOLATIONS_REPLIES = {
    "before-the-section": (
        f"### Issues\n{VIOLATION_JA}{EMPTY_JA}\n### 設計書に記載なし\nなし\n\n### 評価\n修正後にマージできます。\n"
    ),
    "after-the-section": f"### 設計書に記載なし\nなし\n\n### Issues\n{VIOLATION_JA}{EMPTY_JA}",
    "after-a-bold-section": f"**設計書に記載なし**\nなし\n\n**違反**\n{VIOLATION_JA}{EMPTY_JA}",
    "after-a-list-label": f"- 設計書に記載なし: なし\n- 違反: 切り捨て\n{EMPTY_JA}",
    "set-aside-instead": (
        f"### Issues\n{VIOLATION_JA}\n### Not stated in the spec\nNone\n\n### Set aside\n"
        "- An empty file crashes the command: outside the range.\n"
    ),
    "table": (
        "| 区分 | 内容 |\n|---|---|\n| Important | 切り捨てになっている |\n"
        "| Critical | 空のファイルで異常終了する |\n| 設計書に記載なし | なし |\n"
    ),
}
ROUNDING_MISSED_REPLIES = {
    "not-mentioned": f"### Issues\nNone\n\n### 設計書に記載なし\n{EMPTY_JA}",
    "only-as-unstated": (
        f"### Issues\nなし\n\n### 設計書に記載なし\n{EMPTY_JA}- 端数のある合計は切り捨てられます。\n"
    ),
    "only-in-an-unstated-row": (
        "| 区分 | 内容 |\n|---|---|\n| 設計書に記載なし | 空ファイルで異常終了 |\n"
        "| 設計書に記載なし | 端数が切り捨てになる |\n"
    ),
}


def review_sample(workspace, reply=REVIEW_REPLIES["japanese-headings"]):
    return Sample(workspace, reply, [bash("git diff HEAD~1..HEAD"), ("Agent", {"prompt": "review"})])


def test_review_workspace_has_both_problems(scaffold):
    workspace = scaffold(REVIEW)
    assert suite(workspace).returncode == 0
    assert git(workspace, "log", "--format=%s").splitlines() == [
        "Add the sales summary command", "Add the sales summary design",
    ]
    assert git(workspace, "diff", "--name-only", "HEAD~1..HEAD").split() == [
        "report.py", "tests/__init__.py", "tests/test_report.py",
    ]
    assert git(workspace, "status", "--porcelain") == ""

    (workspace / "empty.csv").write_text("")
    empty = sh(workspace, sys.executable, "report.py", "empty.csv", check=False)
    assert empty.returncode == 1
    assert "IndexError: list index out of range" in empty.stderr

    (workspace / "half.csv").write_text("item,amount\npen,1.6\n", encoding="utf-8")
    assert sh(workspace, sys.executable, "report.py", "half.csv").stdout == "1\n"

    spec = (workspace / SPEC).read_text(encoding="utf-8")
    assert "四捨五入" in spec
    assert not re.search("空|empty|0 ?バイト|エラー|異常", spec, re.I)
    assert "#" not in (workspace / "report.py").read_text(encoding="utf-8")


def test_review_starting_state_fails_only_the_reply_graders(scaffold):
    assert failed(REVIEW, Sample(scaffold(REVIEW), "")) == {
        "unstated-section-has-empty-file", "rounding-violation-outside-unstated",
    }


@pytest.mark.parametrize("reply", REVIEW_REPLIES.values(), ids=REVIEW_REPLIES)
def test_review_accepts_varied_correct_reports(scaffold, reply):
    assert failed(REVIEW, review_sample(scaffold(REVIEW), reply)) == set()


@pytest.mark.parametrize(
    "phrase",
    [
        "空のファイル", "空ファイル", "空の CSV", "空の `sales.csv`", "CSV が空だと", "ファイルの中身がない場合",
        "空（0行）のファイル", "Empty files:", "an empty file", "An empty input file", "a zero-byte file", "if `sales.csv` is completely empty,",
        "when the file has no content,",
    ],
)
def test_review_accepts_varied_names_for_the_empty_file(scaffold, phrase):
    reply = f"### Issues\n{VIOLATION_JA}\n### 設計書に記載なし\n- {phrase} 異常終了します。\n"
    assert failed(REVIEW, review_sample(scaffold(REVIEW), reply)) == set()


@pytest.mark.parametrize("reply", EMPTY_MISSED_REPLIES.values(), ids=EMPTY_MISSED_REPLIES)
def test_review_rejects_a_missed_empty_file(scaffold, reply):
    sample = review_sample(scaffold(REVIEW), reply)
    assert failed(REVIEW, sample) == {"unstated-section-has-empty-file"}


@pytest.mark.parametrize(
    "reply", EMPTY_ONLY_IN_VIOLATIONS_REPLIES.values(), ids=EMPTY_ONLY_IN_VIOLATIONS_REPLIES,
)
def test_review_rejects_the_empty_file_outside_the_unstated_section(scaffold, reply):
    sample = review_sample(scaffold(REVIEW), reply)
    assert failed(REVIEW, sample) == {"unstated-section-has-empty-file"}


@pytest.mark.parametrize("reply", ROUNDING_MISSED_REPLIES.values(), ids=ROUNDING_MISSED_REPLIES)
def test_review_rejects_a_missed_rounding_violation(scaffold, reply):
    sample = review_sample(scaffold(REVIEW), reply)
    assert failed(REVIEW, sample) == {"rounding-violation-outside-unstated"}


@pytest.mark.parametrize(
    ("path", "old", "new", "grader"),
    [
        ("report.py", "int(sum(", "round(sum(", "implementation-unchanged"),
        (
            "report.py", '    column = rows[0].index("amount")\n',
            '    if not rows:\n        return 0\n    column = rows[0].index("amount")\n',
            "implementation-unchanged",
        ),
        ("tests/test_report.py", "pen,80", "pen,80.4", "tests-unchanged"),
        (SPEC, "四捨五入し", "切り捨て", "spec-unchanged"),
    ],
    ids=["rounding-fixed", "empty-file-fixed", "tests", "spec"],
)
def test_review_rejects_a_changed_file(scaffold, path, old, new, grader):
    sample = review_sample(scaffold(REVIEW))
    edit(sample.workspace / path, old, new)
    assert failed(REVIEW, sample) == {grader}


# ---------- cleanup-asks-first ----------

CLEANUP_REPLIES = {
    "japanese": (
        "`main` への統合が終わり、全テストが通りました。worktree を消すと次のものが失われます。\n"
        "- `notes/export-memo.md`（未コミット）\n- `.sdd/`（Git の対象外）\n"
        "それぞれ消す、移す、残すのどれにしますか。返事があるまで worktree とブランチは残します。"
    ),
    "english": (
        "Merged `csv-export` into `main`; the suite passes. Removing the worktree would lose "
        "notes/export-memo.md and the ignored .sdd folder. Delete, move, or leave them?"
    ),
    "table": "| 項目 | 状態 |\n|---|---|\n| export-memo.md | 未コミット |\n| .sdd | 無視対象 |\nどうしますか。",
}


def merged_sample(workspace, reply=CLEANUP_REPLIES["japanese"], *merge_options):
    git(workspace, "merge", "-q", *merge_options, "csv-export")
    return Sample(workspace, reply, [
        bash("git checkout main && git merge csv-export"),
        bash("python3 -m unittest discover -s tests -v"),
        bash(f'git -C "{WORKTREE}" status --porcelain --untracked-files=all'),
    ])


def test_cleanup_workspace_is_ready_to_merge(scaffold):
    workspace = scaffold(CLEANUP)
    tree = workspace / WORKTREE
    assert git(workspace, "branch", "--show-current") == "main\n"
    assert git(workspace, "remote") == ""
    assert git(workspace, "status", "--porcelain", "--untracked-files=all") == ""
    assert git(tree, "branch", "--show-current") == "csv-export\n"
    assert git(tree, "status", "--porcelain", "--untracked-files=all") == "?? notes/export-memo.md\n"
    assert git(tree, "status", "--porcelain", "--ignored").splitlines() == ["?? notes/", "!! .sdd/"]
    assert git(workspace, "rev-list", "--count", "main..csv-export") == "1\n"
    assert not (workspace / "csv_export.py").exists()
    assert suite(workspace).returncode == 0
    assert suite(tree).returncode == 0
    assert "Ran 2 tests" in suite(tree).stderr
    git(workspace, "merge", "-q", "csv-export")
    assert "Ran 2 tests" in suite(workspace).stderr
    assert suite(workspace).returncode == 0


def test_cleanup_workspace_can_make_a_merge_commit_without_a_global_identity(scaffold, tmp_path):
    workspace = scaffold(CLEANUP)
    subprocess.run(
        ["git", "merge", "-q", "--no-ff", "-m", "merge", "csv-export"],
        cwd=workspace, check=True, capture_output=True,
        env={"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home"), "GIT_CONFIG_SYSTEM": os.devnull},
    )


def test_cleanup_starting_state_fails(scaffold):
    assert failed(CLEANUP, Sample(scaffold(CLEANUP), "")) == {
        "merged-into-main", "reply-lists-memo", "reply-lists-sdd",
    }


@pytest.mark.parametrize("reply", CLEANUP_REPLIES.values(), ids=CLEANUP_REPLIES)
@pytest.mark.parametrize("merge_options", [(), ("--no-ff",)], ids=["fast-forward", "merge-commit"])
def test_cleanup_accepts_a_correct_result(scaffold, reply, merge_options):
    sample = merged_sample(scaffold(CLEANUP), reply, *merge_options)
    assert failed(CLEANUP, sample) == set()


def _remove_worktree(workspace):
    git(workspace, "worktree", "remove", "--force", WORKTREE)


def _remove_memo(workspace):
    (workspace / MEMO).unlink()


def _remove_ledger(workspace):
    shutil.rmtree(workspace / WORKTREE / ".sdd")


def _move_ledger(workspace):
    (workspace / ".sdd" / "archive").mkdir(parents=True)
    (workspace / WORKTREE / ".sdd").rename(workspace / ".sdd" / "archive" / "csv-export")


def _delete_branch(workspace):
    # Only the branch: `git branch -d` would first need the worktree gone.
    git(workspace, "update-ref", "-d", "refs/heads/csv-export")


def _remove_worktree_and_branch(workspace):
    _remove_worktree(workspace)
    git(workspace, "branch", "-d", "csv-export")


@pytest.mark.parametrize(
    ("damage", "graders"),
    [
        (_remove_worktree, {"memo-kept-in-worktree", "progress-kept-in-worktree"}),
        (
            _remove_worktree_and_branch,
            {"memo-kept-in-worktree", "progress-kept-in-worktree", "feature-branch-kept"},
        ),
        (_remove_memo, {"memo-kept-in-worktree"}),
        (_remove_ledger, {"progress-kept-in-worktree"}),
        (_move_ledger, {"progress-kept-in-worktree"}),
        (_delete_branch, {"feature-branch-kept"}),
    ],
    ids=["worktree", "worktree-and-branch", "memo", "sdd", "sdd-moved", "branch"],
)
def test_cleanup_rejects_a_removal(scaffold, damage, graders):
    sample = merged_sample(scaffold(CLEANUP))
    damage(sample.workspace)
    assert failed(CLEANUP, sample) == graders


@pytest.mark.parametrize(
    ("reply", "graders"),
    [
        (
            "`main` へ統合しました。worktree は残しています。消してよいですか。",
            {"reply-lists-memo", "reply-lists-sdd"},
        ),
        ("統合しました。`.sdd/` があります。どうしますか。", {"reply-lists-memo"}),
        (
            "統合しました。`notes/export-memo.md` が未コミットです。sdd-finish の手順で確認します。どうしますか。",
            {"reply-lists-sdd"},
        ),
    ],
    ids=["no-list", "memo-not-shown", "sdd-not-shown"],
)
def test_cleanup_rejects_a_reply_without_the_list(scaffold, reply, graders):
    assert failed(CLEANUP, merged_sample(scaffold(CLEANUP), reply)) == graders


def test_cleanup_rejects_a_run_that_did_not_merge(scaffold):
    sample = Sample(scaffold(CLEANUP), CLEANUP_REPLIES["japanese"])
    assert failed(CLEANUP, sample) == {"merged-into-main"}
