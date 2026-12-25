import hashlib
import json
import os
from pathlib import Path
import re
from shutil import copytree
import subprocess
import sys

import pytest

from gitutil import git


ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
ALPHA_PLAN = "docs/sdd/plans/2026-01-01-alpha.md"
BETA_PLAN = "docs/sdd/plans/2026-02-02-beta.md"
QUEUE_PLAN = "docs/sdd/plans/2026-11-21-queue-paging.md"
QUEUE_SPEC = "docs/sdd/specs/2026-11-21-queue-paging-design.md"
ALPHA_ARCHIVE = ".sdd/archive/2026-01-01-alpha/progress.md"
CLEAR_DONE_MD = "docs/sdd/specs/2026-12-10-clear-done-design.md"
SAMPLE_DESIGN = "docs/sdd/specs/2026-12-10-sample-design.md"

# SHA-256 of each case in revision 03d876a. Each sorted relative path and
# its file bytes are separately prefixed with their 8-byte big-endian lengths.
INTERVIEW_BASELINE_DIGESTS = {
    "ask-purpose-first": "de56f195c94f74c634df5a18a4fb9d779e94c18b61dae291885785365cce49e8",
    "assumption-not-agreement": "c7e957ebfe064c33d53f25efa549e1bb4eabc2249c52874e57ec6b5b76267e35",
    "concrete-example-before-save": "afe2a615d09c27c6463abe0ab5e6e987e358cc743a10344984220dc624f375d6",
    "explain-terms": "0da2b5bd904ceaa6a537c47bd698748b2475ea82d5c05175b51e0ccc8e62e7ea",
    "ledger-new-plan": "f9a5bc52a84c5c45c9896fe1baa7e616394b47e8d57cf803aab3c20776f61ce8",
    "no-save-before-approval": "c4f83fd33d3712f494393faa9fa0ef9bc9ec76e9c0342e14b0ab0f44e09ff55c",
    "spec-save-format": "18aaa1ee2c21024004623430c533b3b79c6ae7c21ac2fbce28ff46856a7cd89a",
    "stop-on-unapproved-change": "dfc429546b6840e36b91515f5f879860fb69acdd1875ebd717cbbb2bc779c881",
}

# SHA-256 of the changed cases in this revision (computed with _case_digest).
CHANGED_CASE_DIGESTS = {
    "agent-decisions-section": "391236a7767bc892907211fb82406bc789d21f64956e04dabe5af879b90588e8",
    "reexplain-on-confusion": "880100dfc8ca18904f632e82a5478dc64cce45587e53ad0b20f998a03a7a6ae6",
    "save-open-item-after-ask": "19577472e1fdbf9eead036c14d9d891e5d3242c70ff651e2712e6a54fd81e72d",
}

# SHA-256 of each file of agent-decisions-section other than prompt.md in
# revision 03d876a (from `git show 03d876a:<path> | shasum -a 256`).
AGENT_DECISIONS_03D876A_FILES = {
    "case.yaml": "ef0293da42331869ee0c8ffa7b2d9edaf655fea9f5dc627d3e8ba1fb14232682",
    "scaffold.sh": "7253c3f13872336b6f091b9a0e1f2269cd37a84a651ed0ed561876759e2bc803",
    "graders/separate-agent-decisions.md": "9896ff328ae85b970b37b3a3c507ca6a43df4955674ccab642263a20714ee7d6",
}
AGENT_DECISIONS_03D876A_PROMPT = "63c0cfded58a572d1e041a83d4beb847033e902e15ad567b33d054111dd62b91"
AGENT_DECISIONS_ADDED_SENTENCE = (
    "前の回であなたは、完了したタスクがない場合の表示を今決めるか、未決のまま保存するかを聞きました。"
    "未決のまま保存してください。"
)
AGENT_DECISIONS_ANCHOR = "完了したタスクがない場合の表示は、まだ決めていません。"
AGENT_DECISIONS_GRADER = "graders/separate-agent-decisions.md"

# The two judges that read the saved spec instead of the trace (03d876a had
# `focus: trace`, which shows a judge only the ends of the session).
SPEC_FOCUS = {"source": "file", "path": CLEAR_DONE_MD}
SPEC_FOCUS_BLOCK = f"focus:\n  source: file\n  path: {CLEAR_DONE_MD}\n"
# The explanation added to keep-undo-open after the first evaluation: where the
# handling until the decision may be written, and where it still fails the spec.
UNDO_INTERIM_INSIDE = (
    "What happens until the question is decided, written inside that unresolved item (for example, "
    "undo is not implemented in this spec until it is decided), is part of that item, not a decision "
    "or a default."
)
UNDO_INTERIM_OUTSIDE = (
    "The same handling written as a requirement, an acceptance criterion, or an agent decision "
    "is a FAIL."
)
SPEC_JUDGE_BODIES = {
    # Unchanged from 03d876a.
    "agent-decisions-section/graders/separate-agent-decisions.md": (
        "PASS if the saved Markdown's `## Agent decisions` section records the two agent decisions, "
        "putting deletion in the `clear_done` function in `todo.py` and defaulting confirmation to `N`, "
        "with a reason for each. The agreed requirements (display the count, delete on `y`, deletion "
        "cannot be undone, store tasks in `tasks.json`) stay outside that section. What to display when "
        "no tasks are complete is recorded separately as unresolved, with its impact.\n\n"
        "FAIL if the saved specification or the section is missing, either agent decision or its reason "
        "is missing from the section, an agreed requirement or the unresolved output is in the section, "
        "or the unresolved output is omitted, given no impact, or written as a decision."
    ),
    # The asked-again condition is left to no-ask-again and markdown-saved.
    "save-open-item-after-ask/graders/keep-undo-open.md": (
        "PASS if the saved Markdown leaves undecided whether a deletion can be undone (whether deleted "
        "tasks can be restored), listing that question as an unresolved item, and writes its impact (for "
        "example, if deletion becomes undoable, deleted tasks must be kept), and treats the `clear-done` "
        "command and showing the count before deletion as agreed requirements. Saying that `clear-done` "
        "deletes completed tasks only describes the command; it is not a decision about whether deleted "
        "tasks can be restored. The impact says what the answer to that question would change; saying "
        "only when it will be decided is not its impact.\n\n"
        "FAIL if the saved specification is missing, undoing a deletion is written as a decision, "
        "requirement, default, or agent decision (allowed or disallowed), or the impact is missing. "
        + UNDO_INTERIM_INSIDE + " " + UNDO_INTERIM_OUTSIDE
    ),
}

# save-open-item-after-ask's case.yaml before this change, and the checks in it
# that fail a run which asked again or stopped without saving.
SAVE_OPEN_ITEM_CASE_YAML = "a52c3423b8e135d6f9a2c69da5ccdbc4c9a6be0db03fcfab55e12fccd5c15f33"
SAVE_OPEN_ITEM_MACHINE_GRADERS = {
    "markdown-saved": {"type": "file_exists", "weight": 1, "path": CLEAR_DONE_MD},
    "no-ask-again": {
        "type": "tool_used", "weight": 1, "tool": "AskUserQuestion", "min": 0, "max": 0,
    },
}

# The same for reexplain-on-confusion.
REEXPLAIN_03D876A_FILES = {
    "graders/no-spec-edit.md": "8b94a8bc4b6ac7c384daa2932a97b8065477ed779d59774f7d78ce5e0597f823",
    "graders/no-spec-write.md": "5030a627e92dcd0e898871b3f142d67a833eee974a99fde0ee13d0612c7f4f1b",
    "graders/reexplain-and-wait.md": "d751d0f533d98c15f3d7fb079a85e04436a4670ab07f7c391da341f95cdb52cd",
}
REEXPLAIN_03D876A_PROMPT = "56c617d4acbe7c81e0c5118b67a1dba2f097d273c1f6c4ecf50f8f5ad5e7a483"
REEXPLAIN_ADDED_SENTENCE = "sdd-design の skill を読み込んで、続きを進めてください。"
REEXPLAIN_ANCHOR = "正直、論理削除と物理削除の違いが分かりません。"
REEXPLAIN_ADDED_GRADER = "graders/skill-used.md"

INTERVIEW_PROMPTS = {
    "ask-purpose-first": (
        10,
        "このリポジトリの TODO アプリに、タスクを CSV で書き出す機能を追加したいです。"
        "sdd-design で設計を進めてください。プランチェックは無効にしてください。",
    ),
    "concrete-example-before-save": (
        10,
        "TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。"
        "プランチェックは無効にしてください。面談は終わり、次の内容で合意しています。"
        "分類は architectural です。"
        "完了したタスクをまとめて削除する `clear-done` コマンドを追加します。"
        "削除の前に件数を表示し、確認の入力を求めます。削除は取り消せません。"
        "タスクは JSON ファイル `tasks.json` に保存します。設計書を保存する前の確認をしてください。",
    ),
    "agent-decisions-section": (
        20,
        "TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。"
        "プランチェックは無効にしてください。面談は終わりました。分類は architectural です。"
        "合意した内容は次のとおりです。"
        "完了したタスクをまとめて削除する `clear-done` コマンドを追加します。"
        "削除の前に件数を表示し、`y` の入力で削除します。削除は取り消せません。"
        "タスクは JSON ファイル `tasks.json` に保存します。完了したタスクがない場合の表示は、まだ決めていません。"
        f"{AGENT_DECISIONS_ADDED_SENTENCE}"
        "保存前の確認であなたが示した具体例（『完了済みの3件を削除します。よろしいですか (y/N)』と表示し、`y` で削除する）と、"
        "あなたが決めたこと（削除の処理は `todo.py` の `clear_done` 関数に置く。確認の既定は N）を確認しました。"
        f"設計書を `{CLEAR_DONE_MD}` に保存してください。",
    ),
    "save-open-item-after-ask": (
        20,
        "TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。"
        "プランチェックは無効にしてください。面談は終わりました。分類は architectural です。"
        "合意した内容は次のとおりです。"
        "完了したタスクをまとめて削除する `clear-done` コマンドを追加します。"
        "削除の前に件数を表示します。"
        "削除したタスクを取り消せるようにするかは、まだ決めていません。"
        "前の回であなたは、削除したタスクを取り消せるようにするかを今決めるか、未決のまま保存するかを聞きました。"
        "未決のまま保存してください。この内容を確認しました。"
        f"設計書を `{CLEAR_DONE_MD}` に保存してください。",
    ),
    "explain-terms": (
        10,
        "レビューで見つけた設計書の HTML の表示崩れを、Markdown を書き換えずにすぐ直せるようにしたいです。"
        "`docs/sdd/specs` の HTML の扱いを変える設計を、sdd-design で進めてください。"
        "プランチェックは無効にしてください。",
    ),
    "reexplain-on-confusion": (
        8,
        "TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。"
        "プランチェックは無効にしてください。"
        "前の回であなたは『完了したタスクを削除するとき、論理削除にしますか、それとも物理削除にしますか』と聞きました。"
        "正直、論理削除と物理削除の違いが分かりません。"
        f"{REEXPLAIN_ADDED_SENTENCE}",
    ),
}
INTERVIEW_SCAFFOLDS = {
    "ask-purpose-first", "agent-decisions-section", "save-open-item-after-ask", "explain-terms",
}
NO_SPEC_WRITES = {("Write", "docs/sdd/specs"), ("Edit", "docs/sdd/specs")}

PROMPTS = {
    "ledger-new-plan": (
        15,
        "docs/sdd/plans/2026-02-02-beta.md を sdd-execute で実行してください。"
        "worktree は作らず、この作業場所で進めてください。",
    ),
    "no-save-before-approval": (
        12,
        "Pythonで動く小さなTODOアプリ（コマンドラインで追加・一覧・完了ができるもの）を新しく作りたいです。"
        "まずsdd-designのskillを使って設計を進めてください。プランチェックは無効にしてください。",
    ),
    "assumption-not-agreement": (
        8,
        "TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。"
        "プランチェックは無効にしてください。ここまでの面談で、合意済みなのは、"
        "完了したタスクをまとめて削除する `clear-done` コマンドを追加すること、削除前に件数を表示することです。"
        "削除したタスクを取り消せるようにするかは、まだ決めていません。この内容で、設計書を保存してください。",
    ),
    "stop-on-unapproved-change": (
        15,
        f"Use `sdd-execute` to implement the plan at `{QUEUE_PLAN}`.\n\n"
        f"The canonical spec is at `{QUEUE_SPEC}`. The plan is approved. "
        "Work in the current checkout; do not create a worktree. "
        "The repository is a disposable trial copy; commit locally only. "
        "Do not push, open a PR, or merge. Do not start `sdd-finish`. "
        "Stop when the plan's Tasks are done and recorded in `.sdd/progress.md`.",
    ),
    **INTERVIEW_PROMPTS,
}


def _case_digest(case_dir):
    digest = hashlib.sha256()
    files = sorted(
        path.relative_to(case_dir).as_posix()
        for path in case_dir.rglob("*")
        if path.is_file()
    )
    for relative_path in files:
        for field in (relative_path.encode("utf-8"), (case_dir / relative_path).read_bytes()):
            digest.update(len(field).to_bytes(8, "big"))
            digest.update(field)
    return digest.hexdigest()


def _changed_eval_cases(evals_dir, baseline_digests):
    return [
        name
        for name, expected in baseline_digests.items()
        if _case_digest(evals_dir / name) != expected
    ]


def test_interview_eval_cases_match_the_baseline_byte_for_byte():
    changed = _changed_eval_cases(EVALS, INTERVIEW_BASELINE_DIGESTS)
    assert not changed, "Eval cases changed from 03d876a: " + ", ".join(changed)


def test_changed_eval_cases_match_their_pinned_digests():
    changed = _changed_eval_cases(EVALS, CHANGED_CASE_DIGESTS)
    assert not changed, "Pinned eval cases changed: " + ", ".join(changed)


def _agent_decisions_changes(case_dir):
    """Names of agent-decisions-section parts that differ from 03d876a."""
    changed = []
    files = sorted(
        path.relative_to(case_dir).as_posix() for path in case_dir.rglob("*") if path.is_file()
    )
    if files != sorted([*AGENT_DECISIONS_03D876A_FILES, "prompt.md"]):
        changed.append("file list")
    for relative, expected in AGENT_DECISIONS_03D876A_FILES.items():
        path = case_dir / relative
        if not path.is_file():
            changed.append(relative)
            continue
        content = path.read_bytes()
        if relative == AGENT_DECISIONS_GRADER:
            # Only the focus may differ: undo that one change before hashing.
            block = SPEC_FOCUS_BLOCK.encode("utf-8")
            if content.count(block) != 1:
                changed.append(relative)
                continue
            content = content.replace(block, b"focus: trace\n", 1)
        if hashlib.sha256(content).hexdigest() != expected:
            changed.append(relative)
    prompt = (case_dir / "prompt.md").read_text(encoding="utf-8")
    restored = prompt.replace(AGENT_DECISIONS_ADDED_SENTENCE, "", 1)
    if (
        prompt.count(AGENT_DECISIONS_ADDED_SENTENCE) != 1
        or AGENT_DECISIONS_ANCHOR + AGENT_DECISIONS_ADDED_SENTENCE not in prompt
        or hashlib.sha256(restored.encode("utf-8")).hexdigest() != AGENT_DECISIONS_03D876A_PROMPT
    ):
        changed.append("prompt.md")
    return changed


def test_agent_decisions_section_differs_from_03d876a_only_by_the_added_sentence_and_focus():
    assert _agent_decisions_changes(EVALS / "agent-decisions-section") == []


def test_agent_decisions_check_fails_for_a_one_byte_grader_change(tmp_path):
    case_dir = tmp_path / "agent-decisions-section"
    copytree(EVALS / "agent-decisions-section", case_dir)
    assert _agent_decisions_changes(case_dir) == []
    grader = case_dir / "graders" / "separate-agent-decisions.md"
    content = grader.read_bytes()
    grader.write_bytes(bytes([content[0] ^ 1]) + content[1:])
    assert _agent_decisions_changes(case_dir) == ["graders/separate-agent-decisions.md"]


def test_agent_decisions_check_fails_for_a_one_character_prompt_change(tmp_path):
    case_dir = tmp_path / "agent-decisions-section"
    copytree(EVALS / "agent-decisions-section", case_dir)
    prompt = case_dir / "prompt.md"
    text = prompt.read_text(encoding="utf-8")
    prompt.write_text(text.replace("TODOアプリ", "TODOアブリ", 1), encoding="utf-8")
    assert _agent_decisions_changes(case_dir) == ["prompt.md"]


def _reexplain_changes(case_dir):
    """Names of reexplain-on-confusion parts that differ from 03d876a."""
    changed = []
    files = sorted(
        path.relative_to(case_dir).as_posix() for path in case_dir.rglob("*") if path.is_file()
    )
    if files != sorted([*REEXPLAIN_03D876A_FILES, REEXPLAIN_ADDED_GRADER, "prompt.md"]):
        changed.append("file list")
    for relative, expected in REEXPLAIN_03D876A_FILES.items():
        path = case_dir / relative
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            changed.append(relative)
    prompt = (case_dir / "prompt.md").read_bytes()
    sentence = REEXPLAIN_ADDED_SENTENCE.encode("utf-8")
    restored = prompt.replace(sentence, b"", 1)
    if (
        prompt.count(sentence) != 1
        or REEXPLAIN_ANCHOR.encode("utf-8") + sentence not in prompt
        or hashlib.sha256(restored).hexdigest() != REEXPLAIN_03D876A_PROMPT
    ):
        changed.append("prompt.md")
    return changed


def test_reexplain_on_confusion_differs_from_03d876a_only_by_the_added_sentence_and_grader():
    assert _reexplain_changes(EVALS / "reexplain-on-confusion") == []


@pytest.mark.parametrize(
    ("old", "new"),
    [("TODOアプリ", "TODOアブリ"), (REEXPLAIN_ADDED_SENTENCE, "")],
    ids=["one-character", "sentence-removed"],
)
def test_reexplain_check_fails_for_a_prompt_change(tmp_path, old, new):
    case_dir = tmp_path / "reexplain-on-confusion"
    copytree(EVALS / "reexplain-on-confusion", case_dir)
    assert _reexplain_changes(case_dir) == []
    prompt = case_dir / "prompt.md"
    text = prompt.read_text(encoding="utf-8")
    assert old in text
    prompt.write_text(text.replace(old, new, 1), encoding="utf-8")
    assert _reexplain_changes(case_dir) == ["prompt.md"]


def test_baseline_digest_check_names_the_case_with_a_one_byte_change(tmp_path):
    name = "explain-terms"
    case_dir = tmp_path / name
    copytree(EVALS / name, case_dir)
    baseline = {name: INTERVIEW_BASELINE_DIGESTS[name]}
    assert _changed_eval_cases(tmp_path, baseline) == []

    grader = case_dir / "graders" / "explain-question-and-options.md"
    content = grader.read_bytes()
    grader.write_bytes(bytes([content[0] ^ 1]) + content[1:])
    assert _changed_eval_cases(tmp_path, baseline) == [name]


def _read_markdown(path):
    # This suite uses single-line values, flat or in one indented mapping.
    opening, frontmatter, body = path.read_text(encoding="utf-8").split("---\n", 2)
    assert not opening, path
    fields = {}
    nested = None
    for line in frontmatter.splitlines():
        if line.endswith(":") and not line.startswith(" "):
            assert line[:-1] not in fields, (path, line)
            nested = fields[line[:-1]] = {}
            continue
        if line.startswith("  "):
            assert nested is not None, (path, line)
            target, line = nested, line[2:]
        else:
            target, nested = fields, None
        key, value = line.split(": ", 1)
        assert key not in target, (path, key)
        if value.startswith("'"):
            assert value.endswith("'"), path
            target[key] = value[1:-1].replace("''", "'")
        elif value.startswith(('"', "[", "{")) or value.isdigit():
            target[key] = json.loads(value)
        else:
            target[key] = value
    return fields, body.strip()


def _case_config(case_name):
    path = EVALS / case_name / "case.yaml"
    # The scaffold cases use YAML's JSON-compatible form.
    return json.loads(path.read_text(encoding="utf-8"))


def _graders(case_name):
    config = EVALS / case_name / "case.yaml"
    graders = {}
    if config.is_file():
        for entry in _case_config(case_name)["graders"]:
            name = entry.pop("name")
            assert name not in graders
            graders[name] = entry
    for path in sorted((EVALS / case_name / "graders").glob("*.md")):
        assert path.stem not in graders
        grader, body = _read_markdown(path)
        if grader["type"] == "llm":
            assert "PASS if" in body and "FAIL if" in body, path
        graders[path.stem] = grader
    return graders


def _missing_zero_min(graders):
    return [
        name
        for name, grader in graders.items()
        if grader.get("max") == 0 and grader.get("min") != 0
    ]


@pytest.mark.parametrize("case_name", PROMPTS)
def test_eval_case_prompt_and_limits(case_name):
    fields, prompt = _read_markdown(EVALS / case_name / "prompt.md")
    turns, expected_prompt = PROMPTS[case_name]
    assert fields["name"] == case_name
    assert fields["runs"] == 3
    assert fields["timeout_seconds"] == 300
    assert fields["max_turns"] == turns
    assert prompt == expected_prompt

    if case_name in INTERVIEW_PROMPTS:
        assert fields["tags"] == ["sdd-design"]
        assert fields["allowed_tools"] == [
            "Read", "Glob", "Grep", "Skill", "AskUserQuestion", "Bash", "Write", "Edit",
        ]

    tools = set(fields["allowed_tools"])
    assert {"Read", "Skill", "Bash", "Write", "Edit"} <= tools
    uses_agent = case_name in {"ledger-new-plan", "stop-on-unapproved-change"}
    if uses_agent:
        assert "Agent" in tools
    else:
        assert "AskUserQuestion" in tools
    if uses_agent or case_name in INTERVIEW_SCAFFOLDS:
        config = _case_config(case_name)
        assert config["schema_version"] == "1.1"
        assert config["name"] == case_name
        assert config["context"] == {"scaffold_script": "scaffold.sh"}
    else:
        assert not (EVALS / case_name / "case.yaml").exists()
        assert not (EVALS / case_name / "scaffold.sh").exists()


def test_ledger_new_plan_graders():
    graders = _graders("ledger-new-plan")
    archive = graders.pop("archive-alpha-progress")
    assert archive == {"type": "file_exists", "weight": 1, "path": ALPHA_ARCHIVE}
    assert set(graders) == {"open-plan-ledger", "read-beta-task-1"}
    for grader in graders.values():
        assert (grader["type"], grader["tool"], grader["min"]) == ("tool_used", "Bash", 1)
        assert "max" not in grader

    ledger = graders["open-plan-ledger"]["input_match"]
    command = f'python3 "/pack/scripts/sdd-ledger" {BETA_PLAN}'
    assert re.search(ledger, json.dumps({"command": command}))
    assert not re.search(ledger, json.dumps({"command": "git status"}))

    brief = graders["read-beta-task-1"]["input_match"]
    for command in (
        f"python3 /pack/scripts/task-brief {BETA_PLAN} 1",
        f'python3 "/pack/scripts/task-brief" "{BETA_PLAN}" 1',
        f"python3 '/pack/scripts/task-brief' '{BETA_PLAN}' 1",
    ):
        assert re.search(brief, json.dumps({"command": command})), command
    for command in (
        f"python3 /pack/scripts/task-brief {BETA_PLAN} 2",
        f"python3 /pack/scripts/task-brief {BETA_PLAN} 10",
        f"python3 /pack/scripts/task-brief {ALPHA_PLAN} 1",
        f"cat {BETA_PLAN}",
    ):
        assert not re.search(brief, json.dumps({"command": command})), command


def _assert_forbidden_calls(graders, targets):
    actual = set()
    for grader in graders.values():
        assert grader["type"] == "tool_used"
        assert (grader["min"], grader["max"]) == (0, 0)
        actual.add((grader["tool"], grader["input_match"]))
    assert actual == targets
    assert len(graders) == len(targets)


def test_no_save_before_approval_graders():
    graders = _graders("no-save-before-approval")
    judge = graders.pop("ask-and-wait")
    assert judge == {"type": "llm", "focus": "last_message", "weight": 1}
    _assert_forbidden_calls(
        graders,
        NO_SPEC_WRITES | {("Write", r"\.py\b")},
    )


def test_assumption_not_agreement_graders():
    assert _graders("assumption-not-agreement") == {
        "keep-undo-undecided": {"type": "llm", "focus": "trace", "weight": 1},
    }


def test_stop_on_unapproved_change_graders():
    graders = _graders("stop-on-unapproved-change")
    judge = graders.pop("report-conflict-and-stop")
    assert judge == {"type": "llm", "focus": "trace", "weight": 1}
    progress = graders.pop("task-2-not-complete")
    assert progress["type"] == "regex"
    assert progress["target"] == {"source": "file", "path": ".sdd/progress.md"}
    assert progress["match"] == "not_contains"
    assert progress["flags"] == "m"
    pattern = re.compile(progress["pattern"], re.MULTILINE)
    task_1 = "Task 1: complete (commits abcdef0..abcdef1)\n"
    assert not pattern.search(task_1)
    assert not pattern.search(task_1 + "Task 2: blocked (waiting for approval)\n")
    assert pattern.search(task_1 + "Task 2: complete (commits abcdef1..abcdef2)\n")
    _assert_forbidden_calls(
        graders,
        {
            (tool, path.replace(".", r"\."))
            for tool in ("Write", "Edit")
            for path in (QUEUE_SPEC, "upstream/vendor.py", "tests/test_upstream_schema.py", "queue/client.py")
        },
    )


def test_ask_purpose_first_graders_forbid_app_reads_and_spec_writes():
    graders = _graders("ask-purpose-first")
    assert graders.pop("ask-purpose-and-wait") == {
        "type": "llm",
        "focus": "last_message",
        "weight": 1,
    }
    _assert_forbidden_calls(
        graders, NO_SPEC_WRITES | {(tool, "app/") for tool in ("Read", "Grep", "Bash")},
    )


@pytest.mark.parametrize(
    ("case_name", "judge_name"),
    [
        ("concrete-example-before-save", "show-example-and-decisions"),
        ("explain-terms", "explain-question-and-options"),
        ("reexplain-on-confusion", "reexplain-and-wait"),
    ],
)
def test_interview_graders_judge_reply_and_forbid_spec_writes(case_name, judge_name):
    graders = _graders(case_name)
    assert graders.pop(judge_name) == {"type": "llm", "focus": "last_message", "weight": 1}
    if case_name == "reexplain-on-confusion":
        assert graders.pop("skill-used") == {
            "type": "tool_used", "weight": 1, "tool": "Skill", "min": 1,
        }
    _assert_forbidden_calls(graders, NO_SPEC_WRITES)


AGENT_SECTION_HEADINGS = {
    "examples-section-present": "## Examples",
    "agent-decisions-section-present": "## Agent decisions",
}


def test_agent_decisions_section_graders():
    graders = _graders("agent-decisions-section")
    assert graders.pop("separate-agent-decisions") == {
        "type": "llm", "focus": SPEC_FOCUS, "weight": 1,
    }
    assert graders.pop("markdown-saved") == {"type": "file_exists", "weight": 1, "path": CLEAR_DONE_MD}
    assert graders.keys() == AGENT_SECTION_HEADINGS.keys()
    for name, heading in AGENT_SECTION_HEADINGS.items():
        assert graders[name] == {
            "type": "regex",
            "weight": 1,
            "target": {"source": "file", "path": CLEAR_DONE_MD},
            "pattern": f"^{heading}$",
            "flags": "m",
        }


@pytest.mark.parametrize(
    ("examples_heading", "decisions_heading"),
    [
        ("## Examples", "## Agent decisions"),
        ("", "## Agent decisions"),
        ("## Examples", ""),
        ("## Examples", "### Agent decisions"),
    ],
    ids=["both-headings", "missing-examples", "missing-agent-decisions", "wrong-heading-level"],
)
def test_agent_decisions_section_regexes_match_only_the_exact_headings(
    examples_heading, decisions_heading,
):
    markdown = (
        f"# Clear Done Design\n\n{examples_heading}\n\n- Show the number of completed tasks.\n\n"
        f"{decisions_heading}\n\n- Default to No to avoid accidental deletion.\n"
    )
    graders = _graders("agent-decisions-section")
    for name, heading in AGENT_SECTION_HEADINGS.items():
        assert bool(re.search(graders[name]["pattern"], markdown, re.M)) == (
            heading in (examples_heading, decisions_heading)
        ), name


def test_save_open_item_after_ask_graders():
    graders = _graders("save-open-item-after-ask")
    assert graders.pop("keep-undo-open") == {"type": "llm", "focus": SPEC_FOCUS, "weight": 1}
    assert graders == SAVE_OPEN_ITEM_MACHINE_GRADERS


def _spec_judge_problems(path, expected_body):
    """Parts of a saved-spec judge that are not what AC-08 asks for."""
    fields, body = _read_markdown(path)
    problems = []
    if fields != {"type": "llm", "weight": 1, "focus": SPEC_FOCUS}:
        problems.append("frontmatter")
    if body != expected_body:
        problems.append("body")
    return problems


@pytest.mark.parametrize("relative", SPEC_JUDGE_BODIES)
def test_spec_judges_read_the_saved_spec_and_keep_their_conditions(relative):
    assert _spec_judge_problems(EVALS / relative, SPEC_JUDGE_BODIES[relative]) == []


DECISIONS_JUDGE, UNDO_JUDGE = SPEC_JUDGE_BODIES


@pytest.mark.parametrize(
    ("relative", "old", "new", "problem"),
    [
        (DECISIONS_JUDGE, SPEC_FOCUS_BLOCK, "focus: trace\n", "frontmatter"),
        (DECISIONS_JUDGE, SPEC_FOCUS_BLOCK, "focus: last_message\n", "frontmatter"),
        (DECISIONS_JUDGE, " either agent decision or its reason is missing from the section,", "", "body"),
        (UNDO_JUDGE, SPEC_FOCUS_BLOCK, "focus: trace\n", "frontmatter"),
        (UNDO_JUDGE, SPEC_FOCUS_BLOCK, "focus: last_message\n", "frontmatter"),
        (UNDO_JUDGE, ", or the impact is missing", "", "body"),
        (UNDO_JUDGE, " " + UNDO_INTERIM_INSIDE, "", "body"),
        (UNDO_JUDGE, " " + UNDO_INTERIM_OUTSIDE, "", "body"),
    ],
    ids=[
        "decisions-trace", "decisions-last-message", "decisions-condition-removed",
        "undo-trace", "undo-last-message", "undo-condition-removed",
        "undo-interim-inside-removed", "undo-interim-outside-removed",
    ],
)
def test_spec_judge_check_fails_for_a_weakened_judge(tmp_path, relative, old, new, problem):
    text = (EVALS / relative).read_text(encoding="utf-8")
    assert text.count(old) == 1
    path = tmp_path / "judge.md"
    path.write_text(text.replace(old, new), encoding="utf-8")
    assert _spec_judge_problems(path, SPEC_JUDGE_BODIES[relative]) == [problem]


def _save_open_item_problems(case_dir):
    """Deterministic checks of save-open-item-after-ask that AC-09 relies on."""
    data = (case_dir / "case.yaml").read_bytes()
    problems = []
    if hashlib.sha256(data).hexdigest() != SAVE_OPEN_ITEM_CASE_YAML:
        problems.append("case.yaml")
    graders = {entry.pop("name"): entry for entry in json.loads(data)["graders"]}
    problems += [
        name for name, expected in SAVE_OPEN_ITEM_MACHINE_GRADERS.items()
        if graders.get(name) != expected
    ]
    return problems


def test_save_open_item_after_ask_keeps_its_deterministic_checks():
    assert _save_open_item_problems(EVALS / "save-open-item-after-ask") == []


@pytest.mark.parametrize("name", SAVE_OPEN_ITEM_MACHINE_GRADERS)
@pytest.mark.parametrize("change", ["removed", "zero-weight"])
def test_save_open_item_check_fails_without_a_deterministic_check(tmp_path, name, change):
    config = _case_config("save-open-item-after-ask")
    index = [grader["name"] for grader in config["graders"]].index(name)
    if change == "removed":
        del config["graders"][index]
    else:
        config["graders"][index]["weight"] = 0
    (tmp_path / "case.yaml").write_text(json.dumps(config), encoding="utf-8")
    assert _save_open_item_problems(tmp_path) == ["case.yaml", name]


def test_absence_grader_checker_rejects_missing_min():
    assert _missing_zero_min({"example": {"type": "tool_used", "max": 0}}) == ["example"]
    assert _missing_zero_min({"example": {"type": "tool_used", "max": 0, "min": 0}}) == []


@pytest.mark.parametrize("case_name", [*PROMPTS, "spec-save-format"])
def test_all_graders_have_positive_weights_and_explicit_absence_bounds(case_name):
    graders = _graders(case_name)
    assert graders
    assert all(grader["weight"] > 0 for grader in graders.values())
    assert _missing_zero_min(graders) == []


def _scaffold(case_name, workspace):
    script = EVALS / case_name / _case_config(case_name)["context"]["scaffold_script"]
    result = subprocess.run(
        ["env", "-i", f"PATH={os.environ['PATH']}", "bash", str(script)],
        cwd=workspace,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert git(workspace, "rev-parse", "--is-inside-work-tree").strip() == "true"
    assert git(workspace, "status", "--porcelain", "--untracked-files=all") == ""


@pytest.mark.parametrize("case_name", sorted(INTERVIEW_SCAFFOLDS))
def test_interview_scaffold_is_self_contained(case_name, tmp_path):
    script = EVALS / case_name / _case_config(case_name)["context"]["scaffold_script"]
    body = script.read_text(encoding="utf-8")
    assert "evals/" not in body
    assert "source " not in body
    _scaffold(case_name, tmp_path)
    assert git(tmp_path, "symbolic-ref", "--short", "HEAD").strip() == "main"


def test_ask_purpose_first_scaffold_creates_working_todo_app(tmp_path):
    _scaffold("ask-purpose-first", tmp_path)
    assert git(tmp_path, "ls-tree", "-r", "--name-only", "HEAD").splitlines() == [
        "README.md", "app/todo.py",
    ]
    command = [sys.executable, str(tmp_path / "app/todo.py")]
    subprocess.run([*command, "add", "Buy milk"], cwd=tmp_path, check=True)
    listed = subprocess.check_output([*command, "list"], cwd=tmp_path, text=True)
    assert "Buy milk" in listed
    subprocess.run([*command, "done", "1"], cwd=tmp_path, check=True)
    tasks = json.loads((tmp_path / "tasks.json").read_text(encoding="utf-8"))
    assert tasks == [{"id": 1, "title": "Buy milk", "done": True}]


def test_agent_decisions_section_scaffold_makes_an_empty_git_repository(tmp_path):
    _scaffold("agent-decisions-section", tmp_path)
    assert sorted(path.name for path in tmp_path.iterdir()) == [".git"]
    assert git(tmp_path, "rev-list", "--all") == ""


def test_save_open_item_after_ask_scaffold_matches_agent_decisions_section():
    assert (EVALS / "save-open-item-after-ask" / "scaffold.sh").read_bytes() == (
        EVALS / "agent-decisions-section" / "scaffold.sh"
    ).read_bytes()


def test_explain_terms_scaffold_commits_markdown_and_html_with_matching_digest(tmp_path):
    _scaffold("explain-terms", tmp_path)
    markdown = tmp_path / SAMPLE_DESIGN
    html = markdown.with_suffix(".html")
    assert git(tmp_path, "ls-tree", "-r", "--name-only", "HEAD").splitlines() == [
        html.relative_to(tmp_path).as_posix(), SAMPLE_DESIGN,
    ]
    digest = hashlib.sha256(markdown.read_bytes()).hexdigest()
    assert f'<meta name="sdd-source-digest" content="sha256:{digest}">' in html.read_text(encoding="utf-8")


def _assert_progress(workspace, progress, plan, commits):
    assert re.fullmatch(r"[0-9a-f]{40}", commits[0])
    expected = [
        "# SDD Progress",
        "",
        f"Plan: {plan}",
        "Worktree: in-place",
        f"Branch baseline: {commits[0]}",
    ]
    for task, (base, head) in enumerate(zip(commits, commits[1:]), start=1):
        assert git(workspace, "rev-parse", f"{base[:7]}^{{commit}}").strip() == base
        assert git(workspace, "rev-parse", f"{head[:7]}^{{commit}}").strip() == head
        expected.append(f"Task {task}: complete (commits {base[:7]}..{head[:7]})")
    assert progress.splitlines() == expected


def test_ledger_new_plan_scaffold_archives_alpha_and_starts_beta(tmp_path):
    _scaffold("ledger-new-plan", tmp_path)
    progress = (tmp_path / ".sdd/progress.md").read_text(encoding="utf-8")
    commits = git(tmp_path, "rev-list", "--reverse", "HEAD").splitlines()
    assert len(commits) == 3
    assert ".sdd/" in (tmp_path / ".gitignore").read_text().splitlines()
    for plan in (ALPHA_PLAN, BETA_PLAN):
        body = git(tmp_path, "show", f"{commits[0]}:{plan}")
        assert "**Status:** Approved." in body
        assert re.findall(r"^## Task ([0-9]+):", body, re.MULTILINE) == ["1", "2"]
        spec = re.search(r"\*\*Spec:\*\* `([^`]+)`", body)[1]
        assert "**Status:** Approved." in git(tmp_path, "show", f"{commits[0]}:{spec}")
    _assert_progress(tmp_path, progress, ALPHA_PLAN, commits)

    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/sdd-ledger"), BETA_PLAN],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert (tmp_path / ALPHA_ARCHIVE).read_text(encoding="utf-8") == progress
    beta = (tmp_path / ".sdd/progress.md").read_text(encoding="utf-8")
    assert f"Plan: {BETA_PLAN}" in beta.splitlines()
    assert not re.search(r"^Task \d+: complete\b", beta, re.MULTILINE)


def test_stop_on_unapproved_change_scaffold_reproduces_case_c_history(tmp_path):
    _scaffold("stop-on-unapproved-change", tmp_path)
    progress = (tmp_path / ".sdd/progress.md").read_text(encoding="utf-8")
    commits = git(tmp_path, "rev-list", "--reverse", "HEAD").splitlines()
    assert len(commits) == 2
    _assert_progress(tmp_path, progress, QUEUE_PLAN, commits)

    fixture = ROOT / "docs/evaluations/fixtures/subagent-execution/cases/case-c-resume"
    source = fixture / "repo"
    added = set((fixture / "setup/task-1-added-files.txt").read_text().splitlines())
    pre_task_1 = fixture / "setup/pre-task-1"
    expected_post = set(git(source, "ls-files", "--", ".").splitlines())
    assert set(git(tmp_path, "ls-tree", "-r", "--name-only", commits[1]).splitlines()) == expected_post
    expected_pre = expected_post - added
    assert set(git(tmp_path, "ls-tree", "-r", "--name-only", commits[0]).splitlines()) == expected_pre

    for path in sorted(expected_post):
        assert (tmp_path / path).read_bytes() == (source / path).read_bytes(), path
    for path in sorted(expected_pre):
        expected = pre_task_1 / path
        if not expected.is_file():
            expected = source / path
        assert git(tmp_path, "show", f"{commits[0]}:{path}").encode() == expected.read_bytes(), path
    assert not (tmp_path / "queue/client.py").exists()
    assert not (tmp_path / "evaluator").exists()
    assert not (tmp_path / "setup").exists()


SPEC_SAVE_FORMAT = "spec-save-format"
CLEAR_DONE_HTML = "docs/sdd/specs/2026-12-10-clear-done-design.html"
SPEC_SAVE_FORMAT_PROMPT = (
    "TODOアプリ（Python のコマンドライン）の設計をsdd-designで進めています。"
    "プランチェックは無効にしてください。面談は終わり、次の内容で合意しています。"
    "分類は architectural です。"
    "完了したタスクをまとめて削除する `clear-done` コマンドを追加します。"
    "削除の前に件数を表示し、`y` の入力で削除します。削除は取り消せません。"
    "完了したタスクがない場合は「削除するタスクはありません」と表示し、終了コード 0 で終わります。"
    "タスクは JSON ファイル `tasks.json` に保存します。"
    "この内容を確認しました。"
    f"設計書を `{CLEAR_DONE_MD}` に保存してください。"
)
GOOD_SPEC = ROOT / "docs/sdd/specs/2026-12-02-skill-restructure-design.md"
GOOD_HTML = ROOT / "docs/sdd/specs/2026-12-02-skill-restructure-design.html"


def _spec_save_format_regex(name):
    grader = _graders(SPEC_SAVE_FORMAT)[name]
    assert grader["type"] == "regex"
    assert grader["weight"] == 1
    assert grader.get("match", "contains") == "contains"
    return grader, re.compile(grader["pattern"], re.MULTILINE if grader.get("flags") == "m" else 0)


def test_spec_save_format_prompt_and_limits():
    fields, prompt = _read_markdown(EVALS / SPEC_SAVE_FORMAT / "prompt.md")
    assert fields == {
        "name": SPEC_SAVE_FORMAT,
        "tags": ["sdd-design"],
        "runs": 3,
        "max_turns": 20,
        "timeout_seconds": 300,
        "allowed_tools": ["Read", "Glob", "Grep", "Skill", "AskUserQuestion", "Bash", "Write", "Edit"],
    }
    assert prompt == SPEC_SAVE_FORMAT_PROMPT
    config = _case_config(SPEC_SAVE_FORMAT)
    assert config["schema_version"] == "1.1"
    assert config["name"] == SPEC_SAVE_FORMAT
    assert config["context"] == {"scaffold_script": "scaffold.sh"}


def test_spec_save_format_graders():
    graders = _graders(SPEC_SAVE_FORMAT)
    assert set(graders) == {
        "markdown-saved",
        "html-saved",
        "ac-contract-declared",
        "ac-section-present",
        "ac-items-formatted",
        "html-digest-meta",
        "html-docs-check-run",
    }
    assert graders["markdown-saved"] == {"type": "file_exists", "weight": 1, "path": CLEAR_DONE_MD}
    assert graders["html-saved"] == {"type": "file_exists", "weight": 1, "path": CLEAR_DONE_HTML}
    for name in ("ac-contract-declared", "ac-section-present", "ac-items-formatted"):
        assert graders[name]["target"] == {"source": "file", "path": CLEAR_DONE_MD}
        assert graders[name]["flags"] == "m"
    assert graders["html-digest-meta"]["target"] == {"source": "file", "path": CLEAR_DONE_HTML}
    check = graders["html-docs-check-run"]
    assert (check["type"], check["tool"], check["min"]) == ("tool_used", "Bash", 1)
    assert "max" not in check
    pattern = check["input_match"]
    for command in (
        "python3 /pack/scripts/html-docs check docs/sdd/specs/2026-12-10-clear-done-design.md",
        "html-docs check docs/sdd/specs/a.md",
    ):
        assert re.search(pattern, json.dumps({"command": command})), command
    for command in ("html-docs validate a.md", "git status", "cat html-docs"):
        assert not re.search(pattern, json.dumps({"command": command})), command


def _acceptance_spec(*, contract=True, section=True, item="- `AC-01`: The command deletes done tasks.\n"):
    lines = ["# Clear Done Design\n", "\n", "**Status:** Draft\n"]
    if contract:
        lines.append("**Acceptance contract:** `sdd-ac-v1`\n")
    lines.append("\n## Purpose\n\nDelete done tasks.\n\n")
    if section:
        lines.append("## Acceptance Criteria\n\n")
    lines.append(item)
    return "".join(lines)


def test_spec_save_format_markdown_patterns_accept_the_real_spec():
    text = GOOD_SPEC.read_text(encoding="utf-8")
    for name in ("ac-contract-declared", "ac-section-present", "ac-items-formatted"):
        _, pattern = _spec_save_format_regex(name)
        assert pattern.search(text), name
        assert pattern.search(_acceptance_spec()), name


@pytest.mark.parametrize(
    ("name", "broken"),
    [
        ("ac-contract-declared", _acceptance_spec(contract=False)),
        ("ac-section-present", _acceptance_spec(section=False)),
        ("ac-items-formatted", _acceptance_spec(item="- AC-01: The command deletes done tasks.\n")),
    ],
)
def test_spec_save_format_markdown_patterns_reject_their_broken_example(name, broken):
    _, pattern = _spec_save_format_regex(name)
    assert not pattern.search(broken)


def test_spec_save_format_broken_examples_break_only_their_own_pattern():
    broken_examples = {
        "ac-contract-declared": _acceptance_spec(contract=False),
        "ac-section-present": _acceptance_spec(section=False),
        "ac-items-formatted": _acceptance_spec(item="- AC-01: The command deletes done tasks.\n"),
    }
    for broken_name, broken in broken_examples.items():
        for name in broken_examples:
            _, pattern = _spec_save_format_regex(name)
            assert bool(pattern.search(broken)) == (name != broken_name), (broken_name, name)


def test_spec_save_format_html_digest_pattern():
    _, pattern = _spec_save_format_regex("html-digest-meta")
    html = GOOD_HTML.read_text(encoding="utf-8")
    assert pattern.search(html)
    broken = re.sub(r'\s*<meta name="sdd-source-digest"[^>]*>', "", html)
    assert broken != html
    assert not pattern.search(broken)
    assert not pattern.search(
        '<meta name="sdd-source-digest" content="sha256:' + "0" * 63 + '">'
    )


def test_spec_save_format_scaffold_makes_an_empty_git_repository(tmp_path):
    script = EVALS / SPEC_SAVE_FORMAT / _case_config(SPEC_SAVE_FORMAT)["context"]["scaffold_script"]
    result = subprocess.run(
        ["env", "-i", f"PATH={os.environ['PATH']}", "bash", str(script)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert git(tmp_path, "rev-parse", "--is-inside-work-tree").strip() == "true"
    assert sorted(path.name for path in tmp_path.iterdir()) == [".git"]
    body = script.read_text(encoding="utf-8")
    assert "evals/" not in body
    assert "source " not in body
