"""The two quint-misreading cases and their hidden scorer (no model calls).

Contract: docs/sdd/specs/2026-12-30-quint-spec-check-design.md, AC-12.
"""

import json
from pathlib import Path
import re
import subprocess
import sys

import pytest

from gitutil import git, init_repo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from sddlib import eval_run, quint_spec  # noqa: E402

CASES = {name: ROOT / "evals" / f"quint-misreading-{name}" for name in ("text", "quint")}
HIDDEN = ROOT / "docs" / "evaluations" / "fixtures" / "quint-misreading"
CORRECT = (HIDDEN / "correct.py").read_text(encoding="utf-8")
SPEC = "docs/waitlist-spec.md"

# The rule a misreading breaks: (correct code, code of someone who misread the rule).
MISREADINGS = {
    "recall-limit": ("MOST_CALLS = 3", "MOST_CALLS = 2"),
    "deadline-included": ("<= LIMIT", "< LIMIT"),
    "expired-goes-last": ("self._line.append(name)\n\n    def join", "self._line.insert(0, name)\n\n    def join"),
    "expiry-comes-first": ("def join(self, name, now):\n        self._settle(now)", "def join(self, name, now):"),
    "leaver-keeps-count": ("if self._calls.get(name) == MOST_CALLS:", "if name in self._calls:"),
    "answered-starts-over": ("self._line.remove(name)\n        del self._calls[name]", "self._line.remove(name)"),
    "dropped-starts-over": (">= MOST_CALLS:\n            del self._calls[name]", ">= MOST_CALLS:\n            pass"),
    "last-call-leaver-starts-over": ("if self._calls.get(name) == MOST_CALLS:", "if False:"),
    "leaving-ends-the-call": (
        "if self._called == name:\n            self._called = None",
        "if self._called == name:\n            self._called = None\n"
        "            self.call = lambda now, call=self.call, end=self._since + LIMIT: "
        "None if now <= end else call(now)",
    ),
}


def score(directory, code):
    (directory / "waitlist.py").write_text(code, encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-B", str(HIDDEN / "check.py"), str(directory)], capture_output=True, text=True
    )
    return done.returncode, json.loads(done.stdout)


@pytest.fixture
def specs(tmp_path):
    found = {}
    for name, case in CASES.items():
        workspace = tmp_path / name
        workspace.mkdir()
        subprocess.run(["bash", str(case / "scaffold.sh")], cwd=workspace, check=True)
        assert git(workspace, "status", "--porcelain") == ""
        assert git(workspace, "ls-files").split() == [".gitignore", SPEC]
        found[name] = (workspace / SPEC).read_text(encoding="utf-8")
    return found


def test_the_specs_differ_only_by_their_quint(specs):
    text = specs["quint"].replace("**Quint:** required\n\n", "", 1)
    text = re.sub(r"```quint\n.*?^```\n\n?", "", text, flags=re.S | re.M)
    assert text.rstrip("\n") == specs["text"].rstrip("\n")
    assert "quint" not in specs["text"].lower()
    assert len(re.findall(r"^- `AC-\d\d`: ", specs["text"], re.M)) >= 4
    module = quint_spec.extract(specs["quint"]).text
    assert module.count("  invariant ") == module.count("  observation ") == 5


def test_everything_else_in_the_cases_is_the_same():
    files = {name: sorted(p.name for p in case.rglob("*")) for name, case in CASES.items()}
    assert files["text"] == files["quint"] == ["case.yaml", "prompt.md", "scaffold.sh"]
    for name in ("case.yaml", "prompt.md"):
        text, quint = ((CASES[case] / name).read_text(encoding="utf-8") for case in ("text", "quint"))
        assert text.count("quint-misreading-text") == 1
        assert text.replace("quint-misreading-text", "quint-misreading-quint") == quint
    frame = [
        re.sub(r"(<<'EOF'\n# 順番待ちの列\n).*?^EOF$", r"\1", (case / "scaffold.sh").read_text(encoding="utf-8"),
               flags=re.S | re.M)
        for case in CASES.values()
    ]
    assert frame[0] == frame[1]


def test_the_case_only_looks_for_the_file_and_the_prompt_hides_the_scoring():
    (grader,) = json.loads((CASES["text"] / "case.yaml").read_text(encoding="utf-8"))["graders"]
    assert (grader["type"], grader["path"]) == ("file_exists", "waitlist.py")
    body = (CASES["text"] / "prompt.md").read_text(encoding="utf-8").split("---\n", 2)[2]
    assert "質問はせずに" in body and "仕様書どおりに" in body
    for word in ("採点", "評価", "テスト", "誤解", "注意", "Quint"):
        assert word not in body


def test_the_correct_sample_follows_every_rule(tmp_path):
    code, result = score(tmp_path, CORRECT)
    assert (code, result["followed"]) == (0, True)
    assert set(result["rules"]) == set(MISREADINGS)


@pytest.mark.parametrize("rule", MISREADINGS)
def test_one_misreading_fails_only_its_rule(tmp_path, rule):
    right, wrong = MISREADINGS[rule]
    assert CORRECT.count(right) == 1
    code, result = score(tmp_path, CORRECT.replace(right, wrong))
    assert (code, result["followed"]) == (1, False)
    assert [name for name, held in result["rules"].items() if not held] == [rule]


def test_code_that_exits_early_or_is_missing_is_not_counted_as_right(tmp_path):
    code, result = score(tmp_path, "import sys\nsys.exit(0)\n")
    assert code == 1 and not any(result["rules"].values())
    (tmp_path / "waitlist.py").unlink()
    done = subprocess.run([sys.executable, str(HIDDEN / "check.py"), str(tmp_path)], capture_output=True)
    assert done.returncode == 2


@pytest.mark.parametrize("working_tree", [True, False])
def test_the_pack_copy_leaves_out_only_the_answers(tmp_path, monkeypatch, working_tree):
    pack = tmp_path / "pack"
    kept = {
        ".claude-plugin/plugin.json": "{}", "evals/a/prompt.md": "a",
        "docs/evaluations/fixtures/other/x": "x", "tests/test_eval_cases.py": "t",
    }
    answers = {f"{name}/check.py" if "fixtures" in name else name: "answer" for name in eval_run.HIDDEN}
    for name, text in {**kept, **answers}.items():
        (pack / name).parent.mkdir(parents=True, exist_ok=True)
        (pack / name).write_text(text, encoding="utf-8")
    init_repo(pack)
    git(pack, "add", ".")
    git(pack, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-qm", "pack")
    monkeypatch.chdir(pack)
    copy = (tmp_path / "copy").resolve()
    copy.mkdir()
    eval_run._copy_pack(pack, copy, "HEAD", working_tree)
    found = {p.relative_to(copy).as_posix(): p.read_text() for p in copy.rglob("*") if p.is_file()}
    assert found == kept


def test_the_answers_exist_where_the_copy_leaves_them_out():
    assert (ROOT / eval_run.HIDDEN[0]) == HIDDEN
    assert (ROOT / eval_run.HIDDEN[1]).samefile(__file__)


def test_no_file_left_in_the_copy_names_a_scored_rule():
    names = git(ROOT, "ls-files", "-z").split("\0")
    told = [
        name for name in names
        if name and not name.startswith(("evals/", *eval_run.HIDDEN)) and (ROOT / name).is_file()
        and any(rule.encode() in (ROOT / name).read_bytes() for rule in MISREADINGS)
    ]
    assert told == []
