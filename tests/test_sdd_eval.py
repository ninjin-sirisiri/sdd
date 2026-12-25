from datetime import datetime
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

import pytest

from gitutil import git, init_repo


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "sdd-eval"
MODEL = "claude-sonnet-5-5"


def _write_json(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def _result(*passed, partial=False):
    return {
        "schemaVersion": 1,
        "claudeVersion": "2.1.330",
        "partial": partial,
        "cases": [
            {
                "name": "approval-before-save",
                "arms": {
                    "with": [
                        {
                            "passed": passed_run,
                            "costUsd": 0.126,
                            "judgeCostUsd": 0.00015,
                            "error": None,
                        }
                        for passed_run in passed
                    ]
                },
            }
        ],
    }


def _run(pack, *args):
    return subprocess.run(
        [str(SCRIPT), *args], cwd=pack, capture_output=True, text=True
    )


def _show(result):
    print(f"exit={result.returncode}")
    if result.stdout:
        print(result.stdout.rstrip())
    if result.stderr:
        print(result.stderr.rstrip())


def _calls(log):
    calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    print(f"fake claude calls: {json.dumps(calls, ensure_ascii=False)}")
    return calls


@pytest.fixture
def pack(tmp_path):
    repo = tmp_path / "pack"
    repo.mkdir()
    init_repo(repo)
    (repo / ".gitignore").write_text(".sdd/\nignored.txt\n")
    (repo / ".claude-plugin").mkdir()
    _write_json(repo / ".claude-plugin" / "plugin.json", {"name": "example"})
    (repo / "evals").mkdir()
    (repo / "evals" / "historical.txt").write_text("old eval")
    (repo / "tracked.txt").write_text("at revision")
    (repo / "deleted.txt").write_text("at revision")
    git(repo, "add", ".")
    git(repo, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-m", "pack")

    (repo / "evals" / "historical.txt").unlink()
    (repo / "evals" / "current.txt").write_text("current eval")
    (repo / "tracked.txt").write_text("in working tree")
    (repo / "deleted.txt").unlink()
    (repo / "untracked space.txt").write_text("in working tree")
    (repo / "ignored.txt").write_text("ignored")
    return repo


@pytest.fixture(autouse=True)
def fake_claude(tmp_path, monkeypatch):
    fake = tmp_path / "fake-claude"
    log = tmp_path / "calls.jsonl"
    response = tmp_path / "fake-result.json"
    _write_json(response, _result(True, True, True))
    fake.write_text(
        f"#!{sys.executable}\n"
        """import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

args = sys.argv[1:]
record = {"args": args}
if args[:2] == ["plugin", "eval"]:
    copy = Path(args[2])
    record["cwd"] = str(Path.cwd())
    record["path"] = os.environ["PATH"]
    record["env"] = {
        name: os.environ.get(name)
        for name in ("CLAUDE_CODE_INCLUDE_PARTIAL_MESSAGES", "SDD_EVAL_TEST_MARKER")
    }
    found = shutil.which("claude")
    record["claude"] = found and {
        "which": found,
        "realpath": os.path.realpath(found),
        "version": subprocess.run(
            [found, "--version"], capture_output=True, text=True,
            env={**os.environ, "FAKE_CLAUDE_LOG": os.devnull},
        ).stdout.strip(),
    }
    record["evals"] = sorted(path.name for path in (copy / "evals").iterdir())
    record["files"] = {
        str(file.relative_to(copy)): file.read_text()
        for file in copy.rglob("*.txt")
    }
    record["cases"] = {
        file.relative_to(copy).as_posix(): file.read_bytes().hex()
        for file in sorted((copy / "evals").rglob("*"))
        if file.is_file()
    }
with Path(os.environ["FAKE_CLAUDE_LOG"]).open("a") as log:
    log.write(json.dumps(record) + "\\n")
if args == ["--version"]:
    print(os.environ.get("FAKE_CLAUDE_VERSION", "2.1.330") + " (Claude Code)")
else:
    result = Path(args[args.index("--json") + 1])
    result.write_bytes(Path(os.environ["FAKE_CLAUDE_RESULT"]).read_bytes())
    sys.exit(int(os.environ.get("FAKE_CLAUDE_EXIT", "0")))
"""
    )
    fake.chmod(0o755)
    # The fake runs the `claude` it finds on PATH: keep the installed one out of reach.
    on_path = tmp_path / "on-path"
    on_path.mkdir()
    (on_path / "claude").symlink_to(fake)
    monkeypatch.setenv("PATH", f"{on_path}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("SDD_EVAL_CLAUDE_BIN", str(fake))
    monkeypatch.setenv("FAKE_CLAUDE_LOG", str(log))
    monkeypatch.setenv("FAKE_CLAUDE_RESULT", str(response))
    return log, response


@pytest.mark.parametrize(
    ("options", "reason"),
    [
        ([], "the following arguments are required: --max-cost-usd"),
        (["--max-cost-usd", "1", "--publish-report"], "unrecognized arguments"),
        (["--max-cost-usd", "1", "--keep-t"], "unrecognized arguments"),
        (["--max-cost", "1", "--max-cost-usd", "1"], "unrecognized arguments"),
        (["--max-cost-usd", "nan"], "positive"),
        (["--max-cost-usd", "1", "--case=--publish-report"], "--case"),
        (["--max-cost-usd", "1", "--model=--publish-report"], "--model"),
    ],
)
def test_refuses_arguments_without_calling_claude(pack, fake_claude, options, reason):
    outcome = _run(pack, "run", "--label", "baseline", *options)
    _show(outcome)
    assert outcome.returncode == 2
    assert reason in outcome.stderr
    assert _calls(fake_claude[0]) == []
    assert not (pack / ".sdd").exists()


@pytest.mark.parametrize("label", [".", "..", "../other", "two words"])
def test_refuses_invalid_labels(pack, fake_claude, label):
    outcome = _run(pack, "run", "--label", label, "--max-cost-usd", "1")
    assert outcome.returncode == 2
    assert "label" in outcome.stderr
    assert _calls(fake_claude[0]) == []
    assert not (pack / ".sdd").exists()


def test_old_or_missing_claude_is_refused(pack, fake_claude, monkeypatch):
    monkeypatch.setenv("FAKE_CLAUDE_VERSION", "2.1.268")
    command = ("run", "--label", "baseline", "--max-cost-usd", "1")
    outcome = _run(pack, *command)
    _show(outcome)
    assert outcome.returncode == 2
    assert "2.1.269" in outcome.stderr and "2.1.268" in outcome.stderr
    assert _calls(fake_claude[0]) == [{"args": ["--version"]}]
    assert not (pack / ".sdd").exists()

    monkeypatch.setenv("SDD_EVAL_CLAUDE_BIN", str(pack / "not-a-claude"))
    outcome = _run(pack, *command)
    _show(outcome)
    assert outcome.returncode == 2
    assert "not-a-claude" in outcome.stderr
    assert _calls(fake_claude[0]) == [{"args": ["--version"]}]
    assert not (pack / ".sdd").exists()


def test_run_requires_pack_checkout(tmp_path, fake_claude):
    outcome = _run(tmp_path, "run", "--label", "baseline", "--max-cost-usd", "1")
    assert outcome.returncode == 2
    assert "pack checkout" in outcome.stderr
    assert _calls(fake_claude[0]) == []
    assert not (tmp_path / ".sdd").exists()


def test_run_refuses_manifest_redirecting_evals(pack, fake_claude):
    _write_json(
        pack / ".claude-plugin" / "plugin.json",
        {"name": "example", "experimental": {"evals": "different-cases"}},
    )
    outcome = _run(pack, "run", "--label", "redirected", "--max-cost-usd", "1", "--working-tree")
    _show(outcome)
    assert outcome.returncode == 2
    assert "experimental.evals" in outcome.stderr
    assert _calls(fake_claude[0]) == [{"args": ["--version"]}]
    assert not (pack / ".sdd").exists()


def test_existing_label_is_untouched(pack, fake_claude):
    output = pack / ".sdd" / "evals" / "before"
    output.mkdir(parents=True)
    original = output / "result.json"
    original.write_text("existing data")
    outcome = _run(pack, "run", "--label", "before", "--max-cost-usd", "1")
    assert outcome.returncode == 2
    assert "already exists" in outcome.stderr
    assert _calls(fake_claude[0]) == []
    assert list(output.iterdir()) == [original]
    assert original.read_text() == "existing data"


def test_dry_run_previews_without_writes_or_claude(pack, fake_claude):
    outcome = _run(
        pack, "run", "--label", "preview", "--max-cost-usd", "0.25",
        "--dry-run", "--case", "my case*", "--keep-temp",
    )
    _show(outcome)
    assert outcome.returncode == 0
    argv = shlex.split(outcome.stdout)
    assert argv[1:4] == ["plugin", "eval", "<pack-copy>"]
    assert argv[-7:] == ["--case", "my case*", "--keep-temp", "--allow-tools", "Write", "Edit", "Bash"]
    assert "--no-publish" in argv
    assert _calls(fake_claude[0]) == []
    assert not (pack / ".sdd").exists()


def test_run_archives_revision_and_replaces_its_evals(pack, fake_claude):
    base = git(pack, "rev-parse", "HEAD").strip()
    (pack / "new-head.txt").write_text("not in requested revision")
    git(pack, "add", "new-head.txt")
    git(pack, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-m", "new head")

    outcome = _run(pack, "run", "--label", "before", "--max-cost-usd", "0.50", "--revision", "HEAD^")
    _show(outcome)
    assert outcome.returncode == 0, outcome.stderr
    version, invocation = _calls(fake_claude[0])
    assert version == {"args": ["--version"]}
    copied_pack = Path(invocation["args"][2])
    assert copied_pack != pack
    assert Path(invocation["cwd"]) == copied_pack
    assert invocation["files"] == {
        "tracked.txt": "at revision",
        "deleted.txt": "at revision",
        "evals/current.txt": "current eval",
    }
    assert not copied_pack.exists()

    output = pack / ".sdd" / "evals" / "before"
    assert invocation["args"] == [
        "plugin", "eval", str(copied_pack),
        "--scaffold", "--ablation", "none", "--no-publish", "--trust-plugin",
        "--runs", "3", "--model", MODEL, "--max-cost-usd", "0.50", "-j", "1",
        "--json", str(output / "result.json"), "--output-dir", str(output / "raw"),
        "--allow-tools", "Write", "Edit", "Bash",
    ]
    assert json.loads((output / "result.json").read_text()) == _result(True, True, True)
    meta = json.loads((output / "meta.json").read_text())
    print(f"meta.json: {json.dumps(meta)}")
    started = datetime.fromisoformat(meta.pop("startedAt"))
    assert started.utcoffset().total_seconds() == 0
    assert meta == {
        "label": "before", "revision": base, "workingTree": False,
        "model": MODEL, "claudeVersion": "2.1.330", "runs": 3, "maxCostUsd": 0.5,
        "partial": False, "exitCode": 0, "caseFilter": None,
        "caseNames": None,
        "autoHtml": False,
        "command": [meta["command"][0], "plugin", "eval", "<pack-copy>", *invocation["args"][3:]],
    }
    assert Path(meta["command"][0]).name == "fake-claude"


@pytest.mark.parametrize(("exit_code", "partial", "expected"), [(1, False, 1), (2, True, 2), (99, False, 2)])
def test_run_keeps_results_and_records_exit(pack, fake_claude, monkeypatch, exit_code, partial, expected):
    monkeypatch.setenv("FAKE_CLAUDE_EXIT", str(exit_code))
    result = _result(False, partial=partial)
    if partial:
        result["cases"] = []
    _write_json(fake_claude[1], result)
    outcome = _run(pack, "run", "--label", "stopped", "--max-cost-usd", "1")
    _show(outcome)
    assert outcome.returncode == expected
    output = pack / ".sdd" / "evals" / "stopped"
    assert (output / "result.json").read_bytes() == fake_claude[1].read_bytes()
    meta = json.loads((output / "meta.json").read_text())
    print(f"meta.json: {json.dumps(meta)}")
    assert meta["revision"] == git(pack, "rev-parse", "HEAD").strip()
    assert meta["partial"] is partial
    assert meta["exitCode"] == exit_code
    assert not Path(_calls(fake_claude[0])[1]["args"][2]).exists()


def test_scaffold_failure_is_an_execution_error(pack, fake_claude, monkeypatch):
    result = _result(False)
    result["cases"][0]["arms"]["with"][0]["error"] = "scaffold failed: exit 1"
    _write_json(fake_claude[1], result)
    monkeypatch.setenv("FAKE_CLAUDE_EXIT", "1")
    outcome = _run(pack, "run", "--label", "scaffold", "--max-cost-usd", "1")
    _show(outcome)
    assert outcome.returncode == 2
    assert "approval-before-save: scaffold failed: exit 1" in outcome.stderr
    output = pack / ".sdd" / "evals" / "scaffold"
    assert json.loads((output / "result.json").read_text()) == result
    assert json.loads((output / "meta.json").read_text())["exitCode"] == 1


def test_working_tree_copies_tracked_and_unignored_files_and_can_keep_copy(pack, fake_claude, monkeypatch, tmp_path):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    outcome = _run(
        pack, "run", "--label", "working", "--max-cost-usd", "1", "--working-tree",
        "--keep-temp", "--case", "approval-*", "--model", "other-model", "--runs", "1",
    )
    _show(outcome)
    assert outcome.returncode == 0, outcome.stderr
    invocation = _calls(fake_claude[0])[1]
    assert invocation["args"][-7:] == [
        "--case", "approval-*", "--keep-temp", "--allow-tools", "Write", "Edit", "Bash",
    ]
    assert invocation["files"] == {
        "tracked.txt": "in working tree",
        "untracked space.txt": "in working tree",
        "evals/current.txt": "current eval",
    }
    copied_pack = Path(invocation["args"][2])
    assert copied_pack.is_dir()
    assert str(copied_pack) in outcome.stdout
    shutil.rmtree(copied_pack)
    meta = json.loads((pack / ".sdd" / "evals" / "working" / "meta.json").read_text())
    print(f"meta.json: {json.dumps(meta)}")
    assert meta["workingTree"] is True
    assert meta["revision"] == "working-tree"
    assert meta["caseFilter"] == "approval-*"
    assert meta["model"] == "other-model"
    assert meta["runs"] == 1


def _save(pack, label, result, **metadata):
    output = pack / ".sdd" / "evals" / label
    output.mkdir(parents=True)
    meta = {
        "revision": label + "-sha", "model": MODEL, "runs": 3,
        "claudeVersion": "2.1.330", "partial": False, **metadata,
    }
    _write_json(output / "meta.json", meta)
    _write_json(output / "result.json", result)
    return output


@pytest.mark.parametrize(
    ("cases", "reason"),
    [
        (None, "nonempty cases list"),
        ([], "nonempty cases list"),
        (_result()["cases"], "approval-before-save: no eval runs"),
    ],
    ids=["missing-cases", "empty-suite", "empty-with-arm"],
)
def test_run_and_compare_reject_incomplete_results(pack, fake_claude, cases, reason):
    result = _result(True)
    if cases is None:
        del result["cases"]
    else:
        result["cases"] = cases
    _write_json(fake_claude[1], result)

    run = _run(pack, "run", "--label", "invalid", "--max-cost-usd", "1")
    _show(run)
    for label in ("before", "after"):
        _save(pack, label, result)
    comparison = _run(pack, "compare", "before", "after")
    _show(comparison)

    assert (run.returncode, comparison.returncode) == (2, 2)
    assert reason in run.stderr and reason in comparison.stderr
    assert comparison.stdout == ""


@pytest.mark.parametrize(("before", "after", "expected"), [(3, 2, 1), (2, 2, 0), (2, 3, 0)])
def test_compare_displays_pass_counts_costs_and_regressions(pack, fake_claude, before, after, expected):
    for label, count in (("before", before), ("after", after)):
        result = _result(True, True, True)
        if count < 3:
            run = result["cases"][0]["arms"]["with"][2]
            if label == "before":
                run["passed"] = False
            else:
                # Errors count as failures even when the grader marked the run passed.
                run["error"] = "run error"
        _save(pack, label, result)
    outcome = _run(pack, "compare", "before", "after")
    _show(outcome)
    assert outcome.returncode == expected
    assert f"approval-before-save: {before}/3 ($0.378) -> {after}/3 ($0.378)" in outcome.stdout
    for detail in ("before-sha", "after-sha", MODEL, "2.1.330"):
        assert detail in outcome.stdout
    assert ("悪化の疑い" in outcome.stdout) is (expected == 1)
    assert _calls(fake_claude[0]) == []


@pytest.mark.parametrize(
    ("mismatch", "value", "reason"),
    [
        ("model", "other-model", "model"),
        ("runs", 4, "runs"),
        ("claudeVersion", "2.1.331", "claudeVersion"),
        ("result_claudeVersion", "2.1.331", "claudeVersion"),
        ("cases", "different-case", "case set"),
        ("partial_result", True, "partial"),
        ("partial", True, "partial"),
    ],
)
def test_compare_refuses_mismatches(pack, fake_claude, mismatch, value, reason):
    _save(pack, "before", _result(True, True, True))
    after = _result(True, True, True)
    if mismatch == "claudeVersion":
        after["claudeVersion"] = value
        _save(pack, "after", after, claudeVersion=value)
    elif mismatch == "result_claudeVersion":
        after["claudeVersion"] = value
        _save(pack, "after", after)
    elif mismatch == "cases":
        after["cases"][0]["name"] = value
        _save(pack, "after", after)
    elif mismatch == "partial_result":
        after["partial"] = value
        _save(pack, "after", after)
    else:
        _save(pack, "after", after, **{mismatch: value})
    outcome = _run(pack, "compare", "before", "after")
    _show(outcome)
    assert outcome.returncode == 2
    assert reason in outcome.stderr
    assert outcome.stdout == ""
    assert _calls(fake_claude[0]) == []


def test_compare_missing_or_unreadable_is_read_only(pack, fake_claude):
    before = _save(pack, "before", _result(True, True, True))
    after = _save(pack, "after", _result(True, True, True))
    (after / "result.json").write_text("not JSON")
    records = {file: file.read_bytes() for file in (pack / ".sdd").rglob("*.json")}
    for label in ("missing", "after"):
        outcome = _run(pack, "compare", "before", label)
        _show(outcome)
        assert outcome.returncode == 2
        assert label in outcome.stderr
        assert outcome.stdout == ""
    assert not (before.parent / "missing").exists()
    assert {file: file.read_bytes() for file in (pack / ".sdd").rglob("*.json")} == records
    assert _calls(fake_claude[0]) == []


@pytest.fixture
def cases_pack(pack):
    for name in ("a-one", "b-two", "c-three"):
        (pack / "evals" / name).mkdir()
        (pack / "evals" / name / "prompt.txt").write_text(f"prompt of {name}")
        (pack / "evals" / name / "case.yaml").write_text(f"name: {name}\n")
    return pack


def _tmp_copies(tmp):
    return sorted(path.name for path in tmp.glob("sdd-eval-*"))


@pytest.fixture
def private_tmp(tmp_path, monkeypatch):
    tmp = tmp_path / "private-tmp"
    tmp.mkdir()
    monkeypatch.setenv("TMPDIR", str(tmp))
    return tmp


def test_case_name_copies_only_the_selected_cases(cases_pack, fake_claude, private_tmp):
    outcome = _run(
        cases_pack, "run", "--label", "named", "--max-cost-usd", "1",
        "--case-name", "c-three", "--case-name", "a-one",
    )
    _show(outcome)
    assert outcome.returncode == 0, outcome.stderr
    version, invocation = _calls(fake_claude[0])
    assert version == {"args": ["--version"]}
    assert invocation["evals"] == ["a-one", "c-three"]
    assert {name for name in invocation["files"] if name.startswith("evals/")} == {
        "evals/a-one/prompt.txt", "evals/c-three/prompt.txt",
    }
    assert invocation["files"]["evals/c-three/prompt.txt"] == "prompt of c-three"
    assert invocation["files"]["tracked.txt"] == "at revision"
    assert "--case" not in invocation["args"]
    assert not any(arg.startswith("--case") for arg in invocation["args"])
    output = cases_pack / ".sdd" / "evals" / "named"
    meta = json.loads((output / "meta.json").read_text())
    print(f"meta.json: {json.dumps(meta)}")
    assert meta["caseNames"] == ["a-one", "c-three"]
    assert meta["caseFilter"] is None
    assert "--case" not in meta["command"]
    assert meta["command"][1:4] == ["plugin", "eval", "<pack-copy>"]
    assert _tmp_copies(private_tmp) == []


def test_case_name_works_with_working_tree_and_keep_temp(cases_pack, fake_claude, private_tmp):
    outcome = _run(
        cases_pack, "run", "--label", "named", "--max-cost-usd", "1", "--working-tree",
        "--keep-temp", "--case-name", "b-two",
    )
    _show(outcome)
    assert outcome.returncode == 0, outcome.stderr
    invocation = _calls(fake_claude[0])[1]
    assert invocation["evals"] == ["b-two"]
    assert "--keep-temp" in invocation["args"]
    assert invocation["files"]["tracked.txt"] == "in working tree"
    assert Path(invocation["args"][2]).exists()
    meta = json.loads((cases_pack / ".sdd" / "evals" / "named" / "meta.json").read_text())
    assert meta["caseNames"] == ["b-two"]


def test_case_name_ignores_symlinks_outside_the_selection_but_refuses_them_inside(
    cases_pack, fake_claude, private_tmp
):
    (cases_pack / "evals" / "b-two" / "link.txt").symlink_to("prompt.txt")
    ok = _run(cases_pack, "run", "--label", "named", "--max-cost-usd", "1",
              "--case-name", "a-one", "--case-name", "c-three")
    _show(ok)
    assert ok.returncode == 0, ok.stderr
    refused = _run(cases_pack, "run", "--label", "linked", "--max-cost-usd", "1",
                   "--case-name", "b-two")
    _show(refused)
    assert refused.returncode == 2
    assert "symlink" in refused.stderr
    calls = _calls(fake_claude[0])
    assert [call["args"][:2] for call in calls].count(["plugin", "eval"]) == 1  # only the first run
    assert not (cases_pack / ".sdd" / "evals" / "linked").exists()
    assert _tmp_copies(private_tmp) == []


@pytest.mark.parametrize("dry_run", [False, True])
@pytest.mark.parametrize(
    ("options", "reason"),
    [
        (["--case-name", "missing"], "no such eval case"),
        (["--case-name", "a-one", "--case-name", "missing"], "no such eval case"),
        (["--case-name", "a-ONE"], "no such eval case"),
        (["--case-name", "a-one", "--case-name", "a-one"], "more than once"),
        (["--case-name", "a-one", "--case-name", "c-three", "--case-name", "a-one"], "more than once"),
        (["--case-name", "a-one", "--case", "a-*"], "cannot be combined"),
        (["--case", "a-*", "--case-name", "a-one"], "cannot be combined"),
        (["--case-name", "current.txt"], "no such eval case"),
        (["--case-name", ".."], "directory name"),
        (["--case-name", "."], "directory name"),
        (["--case-name", "a-one/../b-two"], "directory name"),
        (["--case-name", "./a-one"], "directory name"),
    ],
)
def test_case_name_refusals_create_nothing(cases_pack, fake_claude, private_tmp, options, reason, dry_run):
    existing = cases_pack / ".sdd" / "evals" / "existing"
    (existing / "raw").mkdir(parents=True)
    (existing / "result.json").write_text("existing data")
    (existing / "meta.json").write_text("existing meta")
    before = sorted(str(p.relative_to(cases_pack)) for p in (cases_pack / ".sdd").rglob("*"))
    extra = ["--dry-run"] if dry_run else []
    outcome = _run(cases_pack, "run", "--label", "refused", "--max-cost-usd", "1", *options, *extra)
    _show(outcome)
    assert outcome.returncode == 2
    assert reason in outcome.stderr
    assert outcome.stdout == ""
    assert not fake_claude[0].exists()
    assert _calls(fake_claude[0]) == []
    assert not (cases_pack / ".sdd" / "evals" / "refused").exists()
    assert _tmp_copies(private_tmp) == []
    assert sorted(str(p.relative_to(cases_pack)) for p in (cases_pack / ".sdd").rglob("*")) == before
    assert (existing / "result.json").read_text() == "existing data"
    assert (existing / "meta.json").read_text() == "existing meta"


@pytest.mark.parametrize("dry_run", [False, True])
def test_case_name_refusal_on_existing_label_leaves_it_untouched(cases_pack, fake_claude, private_tmp, dry_run):
    output = cases_pack / ".sdd" / "evals" / "before"
    output.mkdir(parents=True)
    (output / "result.json").write_text("existing data")
    extra = ["--dry-run"] if dry_run else []
    outcome = _run(cases_pack, "run", "--label", "before", "--max-cost-usd", "1",
                   "--case-name", "missing", *extra)
    _show(outcome)
    assert outcome.returncode == 2
    assert not fake_claude[0].exists()
    assert [p.name for p in output.iterdir()] == ["result.json"]
    assert (output / "result.json").read_text() == "existing data"
    assert _tmp_copies(private_tmp) == []


def test_case_name_refuses_option_like_values(cases_pack, fake_claude):
    outcome = _run(cases_pack, "run", "--label", "named", "--max-cost-usd", "1",
                   "--case-name=--publish-report")
    _show(outcome)
    assert outcome.returncode == 2
    assert "--case-name" in outcome.stderr
    assert _calls(fake_claude[0]) == []
    assert not (cases_pack / ".sdd").exists()


def test_case_name_dry_run_prints_command_then_sorted_names(cases_pack, fake_claude, private_tmp):
    outcome = _run(
        cases_pack, "run", "--label", "preview", "--max-cost-usd", "0.25", "--dry-run",
        "--keep-temp", "--case-name", "c-three", "--case-name", "a-one",
    )
    _show(outcome)
    assert outcome.returncode == 0, outcome.stderr
    lines = outcome.stdout.splitlines()
    assert lines[1:] == ["a-one", "c-three"]
    argv = shlex.split(lines[0])
    assert argv[1:4] == ["plugin", "eval", "<pack-copy>"]
    assert "--case" not in argv
    assert argv[-5:] == ["--keep-temp", "--allow-tools", "Write", "Edit", "Bash"]
    assert _calls(fake_claude[0]) == []
    assert not fake_claude[0].exists()
    assert not (cases_pack / ".sdd").exists()
    assert _tmp_copies(private_tmp) == []


def test_without_case_name_dry_run_prints_only_the_command(cases_pack):
    outcome = _run(cases_pack, "run", "--label", "preview", "--max-cost-usd", "1", "--dry-run")
    assert outcome.returncode == 0
    assert len(outcome.stdout.splitlines()) == 1


def test_without_case_name_the_whole_evals_directory_is_copied(cases_pack, fake_claude):
    outcome = _run(cases_pack, "run", "--label", "all", "--max-cost-usd", "1")
    assert outcome.returncode == 0, outcome.stderr
    invocation = _calls(fake_claude[0])[1]
    assert invocation["evals"] == ["a-one", "b-two", "c-three", "current.txt"]
    meta = json.loads((cases_pack / ".sdd" / "evals" / "all" / "meta.json").read_text())
    assert meta["caseNames"] is None


# --auto-html: only the copied scaffold.sh changes, and only when asked (AC-15).


SCAFFOLD = "#!/usr/bin/env bash\nset -euo pipefail\n\ngit init -q -b main\n"


@pytest.fixture
def auto_pack(pack):
    scripts = SCRIPT.parent
    shutil.copytree(scripts, pack / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    (pack / "assets").mkdir()
    shutil.copy2(scripts.parent / "assets" / "sdd.css", pack / "assets" / "sdd.css")
    git(pack, "add", "scripts", "assets")
    git(pack, "-c", "user.email=sdd@test", "-c", "user.name=sdd", "commit", "-m", "scripts")
    for name, scaffold in (("a-one", SCAFFOLD), ("b-two", SCAFFOLD.rstrip("\n"))):
        case = pack / "evals" / name
        (case / "graders").mkdir(parents=True)
        (case / "prompt.md").write_text(f"---\nname: {name}\n---\n\nprompt of {name}\n")
        (case / "case.yaml").write_text(json.dumps({"context": {"scaffold_script": "scaffold.sh"}}))
        (case / "graders" / "saved.md").write_text("grade it\n")
        (case / "scaffold.sh").write_text(scaffold)
    (pack / "evals" / "no-scaffold").mkdir()
    (pack / "evals" / "no-scaffold" / "prompt.md").write_text("no scaffold here\n")
    return pack


def _case_files(evals, *names):
    return {
        f"evals/{file.relative_to(evals).as_posix()}": file.read_bytes().hex()
        for name in names
        for file in (evals / name).rglob("*")
        if file.is_file()
    }


def test_auto_html_appends_only_to_the_copied_scaffolds(auto_pack, fake_claude, tmp_path, monkeypatch):
    # A space and a quote in the copy's path must survive the appended line.
    tmp = tmp_path / "it's a tmp"
    tmp.mkdir()
    monkeypatch.setenv("TMPDIR", str(tmp))
    evals = auto_pack / "evals"
    original = _case_files(evals, "a-one", "b-two")
    selection = ("--case-name", "a-one", "--case-name", "b-two", "--keep-temp")

    plain = _run(auto_pack, "run", "--label", "plain", "--max-cost-usd", "1", *selection)
    auto = _run(auto_pack, "run", "--label", "auto", "--max-cost-usd", "1", *selection, "--auto-html")
    _show(plain)
    _show(auto)
    assert plain.returncode == auto.returncode == 0, plain.stderr + auto.stderr
    plain_call, auto_call = [call for call in _calls(fake_claude[0]) if "cases" in call]

    # Without the flag the copy is the original, byte for byte.
    assert plain_call["cases"] == original
    changed = sorted(name for name in original if auto_call["cases"][name] != original[name])
    print(f"changed in the --auto-html copy: {changed}")
    assert auto_call["cases"].keys() == original.keys()
    assert changed == ["evals/a-one/scaffold.sh", "evals/b-two/scaffold.sh"]
    copy = Path(auto_call["args"][2])
    line = f"python3 {shlex.quote(str(copy / 'scripts' / 'html-docs'))} auto enable"
    for name in changed:
        before = bytes.fromhex(original[name])
        assert bytes.fromhex(auto_call["cases"][name]) == before + f"\n{line}\n".encode()
    # The pack's own evals/ is untouched.
    assert _case_files(evals, "a-one", "b-two") == original

    # The changed scaffold really turns the setting on in an eval workspace.
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    subprocess.run(["bash", str(copy / "evals" / "a-one" / "scaffold.sh")], cwd=workspace, check=True)
    status = subprocess.run(
        [sys.executable, "-B", str(copy / "scripts" / "html-docs"), "auto", "status"],
        cwd=workspace, capture_output=True, text=True, check=True,
    )
    print(status.stdout.rstrip())
    assert json.loads(status.stdout)["auto"]["status"] == "enabled"

    metas = [
        json.loads((auto_pack / ".sdd" / "evals" / label / "meta.json").read_text())
        for label in ("plain", "auto")
    ]
    assert [meta["autoHtml"] for meta in metas] == [False, True]
    assert [arg.replace("/auto/", "/plain/") for arg in metas[1]["command"]] == metas[0]["command"]
    assert "--auto-html" not in metas[1]["command"]
    for call in (plain_call, auto_call):
        shutil.rmtree(call["args"][2])


@pytest.mark.parametrize("dry_run", [(), ("--dry-run",)])
@pytest.mark.parametrize(
    "selection", [(), ("--case-name", "a-one", "--case-name", "no-scaffold"), ("--case", "a-*")]
)
def test_auto_html_refuses_a_case_without_scaffold_before_claude(
    auto_pack, fake_claude, private_tmp, selection, dry_run
):
    outcome = _run(
        auto_pack, "run", "--label", "auto", "--max-cost-usd", "1", "--auto-html", *selection, *dry_run
    )
    _show(outcome)
    assert outcome.returncode == 2
    assert "scaffold.sh" in outcome.stderr and "no-scaffold" in outcome.stderr
    assert _calls(fake_claude[0]) == []
    assert not (auto_pack / ".sdd").exists()
    assert _tmp_copies(private_tmp) == []


def test_auto_html_dry_run_prints_the_same_command(auto_pack, fake_claude):
    command = ("run", "--label", "auto", "--max-cost-usd", "1", "--dry-run", "--case-name", "a-one")
    plain = _run(auto_pack, *command)
    auto = _run(auto_pack, *command, "--auto-html")
    _show(auto)
    assert plain.returncode == auto.returncode == 0
    assert auto.stdout == plain.stdout
    assert _calls(fake_claude[0]) == []


# --auto-html: the eval finds the evaluating `claude` on PATH (AC-15).


def _other_claude(tmp_path, monkeypatch):
    """A default `claude` of another version, first on the caller's PATH."""

    directory = tmp_path / "default-bin"
    directory.mkdir()
    other = directory / "claude"
    other.write_text(f"#!{sys.executable}\nprint('2.1.999 (Claude Code)')\n")
    other.chmod(0o755)
    path = f"{directory}{os.pathsep}{os.environ['PATH']}"
    monkeypatch.setenv("PATH", path)
    return other, path


def _eval_calls(log):
    return [call for call in _calls(log) if "cases" in call]


@pytest.mark.parametrize("install", ["binary", "npm-symlink"])
def test_auto_html_puts_the_evaluating_claude_first_on_path(
    auto_pack, fake_claude, private_tmp, tmp_path, monkeypatch, install
):
    other, path = _other_claude(tmp_path, monkeypatch)
    fake = Path(os.environ["SDD_EVAL_CLAUDE_BIN"])
    if install == "npm-symlink":
        launcher = tmp_path / "node_modules" / ".bin" / "claude"
        launcher.parent.mkdir(parents=True)
        launcher.symlink_to(os.path.relpath(fake, launcher.parent))
        monkeypatch.setenv("SDD_EVAL_CLAUDE_BIN", str(launcher))
    command = ("run", "--max-cost-usd", "1", "--case-name", "a-one", "--label")

    for outcome in (_run(auto_pack, *command, "plain"), _run(auto_pack, *command, "auto", "--auto-html")):
        _show(outcome)
        assert outcome.returncode == 0, outcome.stderr
    plain, auto = _eval_calls(fake_claude[0])

    assert plain["path"] == path
    assert plain["claude"]["which"] == str(other)
    link_dir, rest = auto["path"].split(os.pathsep, 1)
    print(f"claude found inside the --auto-html eval: {auto['claude']}")
    assert rest == path
    assert auto["claude"] == {
        "which": str(Path(link_dir) / "claude"),
        "realpath": str(fake.resolve()),
        "version": "2.1.330 (Claude Code)",
    }
    meta = json.loads((auto_pack / ".sdd" / "evals" / "auto" / "meta.json").read_text())
    assert meta["claudeVersion"] == "2.1.330"
    # Neither the link nor the caller's default `claude` is left changed.
    assert not Path(link_dir).exists()
    assert list(private_tmp.iterdir()) == []
    assert "2.1.999" in other.read_text()


def test_auto_html_stops_when_the_link_reports_another_version(
    auto_pack, fake_claude, private_tmp, tmp_path, monkeypatch
):
    # A launcher that answers by the name it was called with.
    fake = Path(os.environ["SDD_EVAL_CLAUDE_BIN"])
    fake.write_text(fake.read_text().replace(
        "args = sys.argv[1:]\n",
        "args = sys.argv[1:]\n"
        "if Path(sys.argv[0]).name == 'claude':\n"
        "    print('2.1.999 (Claude Code)')\n"
        "    sys.exit(0)\n",
    ))
    outcome = _run(
        auto_pack, "run", "--label", "auto", "--max-cost-usd", "1", "--case-name", "a-one", "--auto-html"
    )
    _show(outcome)
    assert outcome.returncode == 2
    assert "2.1.999" in outcome.stderr and "2.1.330" in outcome.stderr
    assert _calls(fake_claude[0]) == [{"args": ["--version"]}]
    assert not (auto_pack / ".sdd").exists()
    assert list(private_tmp.iterdir()) == []


@pytest.mark.parametrize("failure", ["exit", "unreadable-result", "launch"])
def test_auto_html_removes_the_link_when_the_eval_fails(
    auto_pack, fake_claude, private_tmp, monkeypatch, failure
):
    if failure == "exit":
        monkeypatch.setenv("FAKE_CLAUDE_EXIT", "99")
    elif failure == "unreadable-result":
        fake_claude[1].write_text("{")
    else:
        # The version checks pass, then the executable disappears before the eval starts.
        fake = Path(os.environ["SDD_EVAL_CLAUDE_BIN"])
        fake.write_text(fake.read_text().replace(
            "if args == [\"--version\"]:\n",
            "if args == [\"--version\"]:\n"
            "    if Path(sys.argv[0]).name == 'claude':\n"
            f"        Path({str(fake)!r}).unlink()\n",
        ))
    outcome = _run(
        auto_pack, "run", "--label", "auto", "--max-cost-usd", "1", "--case-name", "a-one", "--auto-html"
    )
    _show(outcome)
    assert outcome.returncode == 2
    assert list(private_tmp.iterdir()) == []


def test_auto_html_dry_run_creates_nothing(auto_pack, fake_claude, private_tmp):
    outcome = _run(
        auto_pack, "run", "--label", "auto", "--max-cost-usd", "1", "--dry-run", "--auto-html",
        "--case-name", "a-one",
    )
    assert outcome.returncode == 0, outcome.stderr
    assert list(private_tmp.iterdir()) == []
    assert not (auto_pack / ".sdd").exists()


# Partial messages would leave the eval's recorded traces in fragments (AC-12).
@pytest.mark.parametrize("auto_html", [(), ("--auto-html",)], ids=["plain", "auto-html"])
def test_run_drops_partial_messages_from_the_eval_environment(
    auto_pack, fake_claude, monkeypatch, auto_html
):
    monkeypatch.setenv("CLAUDE_CODE_INCLUDE_PARTIAL_MESSAGES", "true")
    monkeypatch.setenv("SDD_EVAL_TEST_MARKER", "kept")
    outcome = _run(
        auto_pack, "run", "--label", "env", "--max-cost-usd", "1", "--case-name", "a-one", *auto_html
    )
    _show(outcome)
    assert outcome.returncode == 0, outcome.stderr
    (call,) = _eval_calls(fake_claude[0])
    print(f"environment of the eval: {call['env']}")
    assert call["env"] == {
        "CLAUDE_CODE_INCLUDE_PARTIAL_MESSAGES": None,
        "SDD_EVAL_TEST_MARKER": "kept",
    }
