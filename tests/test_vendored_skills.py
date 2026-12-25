"""Checks for the skills adopted from Superpowers: run the commands the text gives."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import textwrap

import pytest

from gitutil import git, init_repo
from sddlib.md import FenceTracker

ROOT = Path(__file__).resolve().parents[1]


def read_skill(name: str, filename: str = "SKILL.md") -> str:
    return (ROOT / "skills" / name / filename).read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """From *heading* up to the next heading of the same or a higher level."""
    level = len(heading) - len(heading.lstrip("#"))
    tracker = FenceTracker()
    found: list[str] = []
    for line in text.splitlines():
        fenced = tracker.consume(line)
        if found:
            if not fenced and re.match(rf"#{{1,{level}}} ", line):
                break
            found.append(line)
        elif not fenced and line == heading:
            found.append(line)
    assert found, f"missing heading: {heading}"
    return "\n".join(found) + "\n"


def code_blocks(text: str, language: str) -> list[str]:
    """Bodies of the fenced blocks marked *language*, without list indentation."""
    tracker = FenceTracker()
    blocks: list[str] = []
    body: list[str] | None = None
    for line in text.splitlines():
        was_open = tracker.open_line is not None
        tracker.consume(line)
        is_open = tracker.open_line is not None
        if not was_open and is_open:
            body = [] if line.strip().lstrip("`~").strip() == language else None
        elif was_open and body is not None:
            if is_open:
                body.append(line)
            else:
                blocks.append(textwrap.dedent("\n".join(body) + "\n"))
                body = None
    return blocks


# using-git-worktrees

VERIFY_BASE = "#### Verify the base commit (after 1a or 1b, before Step 1c)"


def worktrees_skill() -> str:
    return read_skill("using-git-worktrees")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    path = tmp_path / "repo"
    path.mkdir()
    init_repo(path)
    git(path, "config", "user.name", "sdd")
    git(path, "config", "user.email", "sdd@test")
    return path


def bash(script: str, cwd: Path, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", "-c", script],
        cwd=cwd,
        env={**os.environ, **env},
        text=True,
        capture_output=True,
    )


def head(cwd: Path) -> str:
    return git(cwd, "rev-parse", "HEAD").strip()


def commit(cwd: Path, name: str, content: str) -> str:
    (cwd / name).write_text(content, encoding="utf-8")
    git(cwd, "add", name)
    git(cwd, "commit", "-m", name)
    return head(cwd)


def base_check() -> str:
    [block] = code_blocks(section(worktrees_skill(), VERIFY_BASE), "bash")
    assert "<START_HEAD>" in block
    return block


def new_worktree(repo: Path, at: str) -> Path:
    path = repo.parent / "worktree"
    git(repo, "worktree", "add", "-b", "feature", str(path), at)
    return path


def run_base_check(worktree: Path, start: str) -> subprocess.CompletedProcess[str]:
    result = bash(base_check().replace("<START_HEAD>", start), worktree)
    print(f"exit {result.returncode}: {result.stdout}{result.stderr}".strip())
    return result


def test_step_0_prints_the_commit_before_creation(repo):
    step_0 = section(worktrees_skill(), "### Step 0: Detect Existing Isolation")
    block = code_blocks(step_0, "bash")[0]

    assert f"START_HEAD={head(repo)}" in bash(block, repo).stdout.splitlines()

    unborn = repo.parent / "unborn"
    unborn.mkdir()
    git(unborn, "init")
    assert "START_HEAD=unborn" in bash(block, unborn).stdout.splitlines()


def test_base_check_leaves_a_matching_worktree(repo):
    start = head(repo)
    worktree = new_worktree(repo, start)

    result = run_base_check(worktree, start)

    assert result.returncode == 0
    assert head(worktree) == start
    assert "DIVERGED:" not in result.stdout


def test_base_check_fast_forwards_a_worktree_that_is_behind(repo):
    old = head(repo)
    start = commit(repo, "plan.md", "plan\n")
    worktree = new_worktree(repo, old)

    result = run_base_check(worktree, start)

    assert result.returncode == 0
    assert head(worktree) == start


def test_base_check_keeps_a_worktree_that_is_ahead(repo):
    start = head(repo)
    worktree = new_worktree(repo, start)
    ahead = commit(worktree, "more.txt", "more\n")

    result = run_base_check(worktree, start)

    assert result.returncode == 0
    assert head(worktree) == ahead
    assert "DIVERGED:" not in result.stdout


def test_base_check_reports_a_diverged_worktree_without_moving_it(repo):
    old = head(repo)
    start = commit(repo, "plan.md", "plan\n")
    worktree = new_worktree(repo, old)
    other = commit(worktree, "other.txt", "other\n")

    result = run_base_check(worktree, start)

    assert "DIVERGED:" in result.stdout
    assert head(worktree) == other


def test_base_check_fails_and_keeps_changes_that_block_the_fast_forward(repo):
    old = commit(repo, "notes.txt", "old\n")
    start = commit(repo, "notes.txt", "new\n")
    worktree = new_worktree(repo, old)
    (worktree / "notes.txt").write_text("not committed\n", encoding="utf-8")

    result = run_base_check(worktree, start)

    assert result.returncode != 0
    assert head(worktree) == old
    assert (worktree / "notes.txt").read_text(encoding="utf-8") == "not committed\n"


def test_base_check_is_followed_by_stop_and_ask_without_reset():
    verify = section(worktrees_skill(), VERIFY_BASE)
    following = verify.split(base_check())[1].split("```", 1)[1].strip().split("\n\n")[0]

    for phrase in ("`DIVERGED:`", "`git merge --ff-only` fails", "stop",
                   "ask the human", "Do not reset"):
        assert phrase in following


def test_base_check_covers_both_creation_routes_before_step_1c():
    text = worktrees_skill()
    positions = [text.index(heading) for heading in (
        "#### 1a. Native Worktree Tools (preferred)",
        "#### 1b. Git Worktree Fallback",
        VERIFY_BASE,
        "#### 1c. Prepare the plan check for a new SDD checkout",
    )]
    assert positions == sorted(positions)

    native = section(text, "#### 1a. Native Worktree Tools (preferred)")
    assert "Verify the base commit" in native
    assert "Step 1c, Step 2, Step 3, and all later work at the returned path" in native
    assert "`unborn`" in section(text, VERIFY_BASE)


def test_no_bash_block_assigns_the_variable_path():
    # In Zsh `path` is tied to `PATH`.
    blocks = code_blocks(worktrees_skill(), "bash")
    assert blocks
    for block in blocks:
        assert not re.search(r"(?m)(?:^|;)[ \t]*path=", block), block


def safety_verification() -> str:
    return section(worktrees_skill(), "##### Safety Verification (project-local directories only)")


def test_ignore_check_judges_a_directory_that_does_not_exist_yet(repo):
    (repo / ".gitignore").write_text(".worktrees/\n", encoding="utf-8")
    [block] = code_blocks(safety_verification(), "bash")
    [line] = [line for line in block.splitlines() if "check-ignore" in line]

    assert not (repo / ".worktrees").exists()
    assert bash(line, repo, LOCATION=".worktrees").returncode == 0
    assert bash(line, repo, LOCATION=".worktrees/").returncode == 0
    assert bash(line, repo, LOCATION="worktrees").returncode == 1


def test_ignore_rule_ends_with_a_slash_and_outside_directories_skip_it():
    safety = safety_verification()

    assert "Add `${LOCATION%/}/` to .gitignore" in safety
    assert "outside the repository" in safety
    assert "skip this check and the `.gitignore` edit" in safety


def test_isolate_creation_failure_still_stops_and_asks():
    isolate = section(worktrees_skill(), "## Isolate")
    [paragraph] = [
        p for p in isolate.split("\n\n") if p.startswith("**Creation failure:**")
    ]

    assert "stop" in paragraph
    assert "Ask the human" in paragraph


# systematic-debugging

NEEDS_NODE_AND_TSC = pytest.mark.skipif(
    not (shutil.which("node") and shutil.which("tsc")), reason="needs node and tsc"
)


def debugging_block(filename: str, heading: str, language: str) -> str:
    [block] = code_blocks(
        section(read_skill("systematic-debugging", filename), heading), language
    )
    return block


def git_init_guard() -> str:
    return debugging_block("defense-in-depth.md", "### 3. Environment Guards", "typescript")


def wait_for() -> str:
    return debugging_block("condition-based-waiting.md", "## Implementation", "typescript")


def polluter_line() -> str:
    block = debugging_block(
        "root-cause-tracing.md", "## Finding Which Test Causes Pollution", "bash"
    )
    [line] = [line for line in block.splitlines() if "find-polluter.sh" in line]
    return line


def test_git_init_guard_imports_its_helpers_and_compares_whole_path_parts():
    guard = git_init_guard()

    assert "import { tmpdir } from 'node:os';" in guard
    assert "import { resolve, normalize, sep } from 'node:path';" in guard
    assert "tmpDir.endsWith(sep) ? tmpDir : tmpDir + sep" in guard
    assert "normalized !== tmpDir && !normalized.startsWith(prefix)" in guard


def run_git_init_guard(work: Path, temp_dir: str, directories: list[str]) -> list[str]:
    """Run the skill's gitInit with *temp_dir* as the temp directory of node."""
    guard = git_init_guard()
    assert "// ... proceed" in guard
    driver = textwrap.dedent(
        """
        const results: string[] = [];
        for (const directory of JSON.parse(process.argv[2])) {
          try {
            results.push(await gitInit(directory));
          } catch (error: any) {
            if (!error.message.startsWith('Refusing git init')) throw error;
            results.push('refused');
          }
        }
        console.log(JSON.stringify(results));
        """
    )
    source = guard.replace("// ... proceed", "return 'allowed';") + driver
    (work / "guard.mts").write_text(source, encoding="utf-8")
    # Only the JavaScript is needed; type errors (no @types/node) do not stop it.
    compiled = subprocess.run(
        ["tsc", "--target", "es2022", "--module", "nodenext", "guard.mts"],
        cwd=work,
        text=True,
        capture_output=True,
    )
    assert (work / "guard.mjs").is_file(), compiled.stdout + compiled.stderr
    result = subprocess.run(
        ["node", "guard.mjs", json.dumps(directories)],
        cwd=work,
        env={**os.environ, "NODE_ENV": "test", "TMPDIR": temp_dir},
        text=True,
        capture_output=True,
    )
    print(f"TMPDIR={temp_dir} {directories} -> {result.stdout}{result.stderr}".strip())
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@NEEDS_NODE_AND_TSC
def test_git_init_guard_allows_only_the_temp_directory(tmp_path):
    temp_dir = str(tmp_path / "tmp")
    directories = [temp_dir, f"{temp_dir}/x", f"{temp_dir}-backup", f"{temp_dir}/../etc"]

    assert run_git_init_guard(tmp_path, temp_dir, directories) == [
        "allowed", "allowed", "refused", "refused",
    ]


@NEEDS_NODE_AND_TSC
def test_git_init_guard_accepts_a_temp_directory_ending_with_a_separator(tmp_path):
    # The filesystem root is the temp directory that keeps its separator.
    assert run_git_init_guard(tmp_path, "/", ["/", "/x"]) == ["allowed", "allowed"]


def test_wait_for_description_has_a_default():
    assert "description = 'condition'," in wait_for()


@NEEDS_NODE_AND_TSC
def test_wait_for_type_checks_with_one_argument(tmp_path):
    # Declare the one global the snippet uses, so no type package is needed.
    source = (
        "declare function setTimeout(handler: (value: unknown) => void, ms: number): unknown;\n"
        + wait_for()
        + "waitFor(() => 1);\n"
    )
    (tmp_path / "wait.ts").write_text(source, encoding="utf-8")

    result = subprocess.run(
        ["tsc", "--noEmit", "--strict", "--target", "es2022", "--lib", "es2022", "wait.ts"],
        cwd=tmp_path,
        text=True,
        capture_output=True,
    )
    print(f"exit {result.returncode}: {result.stdout}{result.stderr}".strip())

    assert result.returncode == 0, result.stdout + result.stderr


def test_find_polluter_is_started_with_bash():
    assert polluter_line().startswith(
        "bash <pack-root>/skills/systematic-debugging/find-polluter.sh "
    )


def test_find_polluter_example_runs_without_the_execute_bit(tmp_path):
    script = Path("skills/systematic-debugging/find-polluter.sh")
    copy = tmp_path / "pack" / script
    copy.parent.mkdir(parents=True)
    copy.write_bytes((ROOT / script).read_bytes())
    copy.chmod(0o644)
    project = tmp_path / "project"
    project.mkdir()
    line = polluter_line()
    assert "/tmp/sdd-polluter-probe" in line
    # A probe of our own, and a project without test files, so npm never runs.
    line = line.replace("<pack-root>", str(tmp_path / "pack"))
    line = line.replace("/tmp/sdd-polluter-probe", str(tmp_path / "probe"))

    result = bash(line, project)
    print(f"exit {result.returncode}: {result.stdout}{result.stderr}".strip())

    assert result.returncode == 0
    assert "Found 0 test files" in result.stdout
    assert "Usage:" not in result.stdout


# test-driven-development

VERIFY_GREEN = "### Verify GREEN - Watch It Pass"

# AC-02 and AC-03: each value is a statement that `Verify GREEN` has to make.
FULL_SUITE_RUN = {
    "full suite before done": "Run the project's test command for the full suite once",
    "one named test file": "even when the Task or request names only one test file",
    "reuse of a valid result": "verification-before-completion (The Evidence Contract) "
    "decides what is valid",
}
FAILURE_REPORT = {
    "unrelated failures by name": "Report every failure by test name, including failures "
    "your change did not cause.",
    "no unasked fix": "Do not fix a failure your change did not cause unless asked.",
    "unverified scope and reason": "report what you ran, what stays unverified, and why",
    "no passing claim": "do not say the full suite passed",
}


def tdd_skill() -> str:
    return read_skill("test-driven-development")


def missing_from_verify_green(skill: str, required: dict[str, str]) -> list[str]:
    verify = section(skill, VERIFY_GREEN)
    return [name for name, statement in required.items() if statement not in verify]


@pytest.mark.parametrize("required", [FULL_SUITE_RUN, FAILURE_REPORT], ids=["AC-02", "AC-03"])
def test_verify_green_states_the_full_suite_rule(required):
    assert missing_from_verify_green(tdd_skill(), required) == []


@pytest.mark.parametrize(
    "name, statement", [*FULL_SUITE_RUN.items(), *FAILURE_REPORT.items()]
)
def test_removing_a_full_suite_statement_is_detected(name, statement):
    required = {**FULL_SUITE_RUN, **FAILURE_REPORT}
    skill = tdd_skill()
    assert skill.count(statement) == 1

    assert missing_from_verify_green(skill.replace(statement, ""), required) == [name]


def test_only_failures_caused_by_the_change_are_fixed_on_sight():
    verify = section(tdd_skill(), VERIFY_GREEN)

    assert "**Other tests fail because of your change?** Fix now." in verify
    assert "**Other tests fail?**" not in tdd_skill()


# requesting-code-review


def review_skill() -> str:
    return read_skill("requesting-code-review")


def review_template() -> str:
    return read_skill("requesting-code-review", "code-reviewer.md")


def reviewer_prompt() -> str:
    """The prompt the template sends to the reviewer."""
    [block] = [b for b in code_blocks(review_template(), "") if "  prompt: |\n" in b]
    return textwrap.dedent(block.split("  prompt: |\n", 1)[1])


def output_part(heading: str) -> str:
    part = section(section(reviewer_prompt(), "## Output Format"), heading)
    return " ".join(part.split())


def test_review_reports_spec_silent_behavior_apart_from_violations():
    part = output_part("### Not stated in the spec")
    for phrase in ("condition that triggers it", "impact on the user", "file:line",
                   "No severity"):
        assert phrase in part

    prompt = " ".join(reviewer_prompt().split())
    assert "It is not a violation of the requirements." in prompt
    assert "do not repeat it in the severity sections" in prompt
    assert "`### 設計書に記載なし`" in prompt
    assert ("Do not invent a requirement the plan does not state, "
            "and do not report a finding you did not check.") in prompt
    assessment = output_part("### Assessment")
    assert "judged on Issues only" in assessment
    assert "apart from the violations" in assessment

    act = " ".join(review_skill().split())
    assert "Do not fix a point under `### Not stated in the spec`" in act
    assert "until the human decides" in act
    assert "Tell the human the `### Set aside` list too" in act


def test_review_output_lists_what_was_set_aside():
    part = output_part("### Set aside")

    assert "with the reason" in part
    assert 'Write "None" if there are none.' in part


def placeholder_problems(skill: str, template: str) -> list[str]:
    token = r"\[[A-Z_]+\]"
    listed = set(re.findall(rf"(?m)^- `({token})`", skill))
    used = set(re.findall(token, template))
    problems = [f"mismatch: {name}" for name in sorted(listed ^ used)]
    if not listed:
        problems.append("no placeholders listed")
    for name in re.findall(r"\{[^{}\n]*\}", skill + template):
        problems.append(f"braces: {name}")
    return problems


def test_review_placeholders_match_the_template():
    assert placeholder_problems(review_skill(), review_template()) == []


def test_placeholder_check_detects_braces_and_a_missing_placeholder():
    skill, template = review_skill(), review_template()

    braces = skill.replace("`[BASE_SHA]`", "`{BASE_SHA}`")
    assert placeholder_problems(braces, template) == [
        "mismatch: [BASE_SHA]", "braces: {BASE_SHA}",
    ]
    unlisted = skill.replace("- `[HEAD_SHA]` - Ending commit\n", "")
    assert placeholder_problems(unlisted, template) == ["mismatch: [HEAD_SHA]"]


def test_review_still_starts_only_on_a_human_request():
    red_flags = section(review_skill(), "## Red Flags")
    never = red_flags.split("**Never:**")[1].split("\n\n")[0]

    assert "- Dispatch a review without a human request" in never
