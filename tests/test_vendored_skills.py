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

VERIFY_BASE = "#### Verify the base commit (after 1a or 1b, before Step 2)"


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


def test_base_check_covers_both_creation_routes_before_step_2():
    text = worktrees_skill()
    positions = [text.index(heading) for heading in (
        "#### 1a. Native Worktree Tools (preferred)",
        "#### 1b. Git Worktree Fallback",
        VERIFY_BASE,
        "### Step 2: Project Setup",
    )]
    assert positions == sorted(positions)

    native = section(text, "#### 1a. Native Worktree Tools (preferred)")
    assert "Verify the base commit" in native
    assert "the base check, Step 2, Step 3, and all later work at the returned path" in native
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


# sdd-finish

# AC-18: the menu as it was before the cleanup section was added.
MENU = """\
Implementation complete. What would you like to do?

1. Merge back to <base-branch> locally
2. Push and create a Pull Request
3. Keep the branch as-is (I'll handle it later)
4. Push stacked PRs, one per plan Task

Which option?
"""


def finish_skill() -> str:
    return read_skill("sdd-finish")


def cleanup() -> str:
    return section(finish_skill(), "## Worktree cleanup")


def cleanup_words() -> str:
    return " ".join(cleanup().split())


def listing_commands() -> list[str]:
    [block] = code_blocks(cleanup(), "bash")
    commands = block.splitlines()
    assert len(commands) == 2
    return commands


def inline_commands() -> list[str]:
    """The Git commands the cleanup section gives inline that take exact file names."""
    spans = re.findall(r"`([^`\n]+)`", cleanup())
    return [c for c in spans if c.startswith("git --literal-pathspecs ")]


def used_worktree(repo: Path) -> Path:
    """A worktree with each kind of file that removing it could lose."""
    commit(repo, ".gitignore", ".sdd/\n.env\n")
    commit(repo, "tracked.txt", "committed\n")
    worktree = new_worktree(repo, head(repo))
    (worktree / "memo.txt").write_text("memo\n", encoding="utf-8")
    (worktree / "tracked.txt").write_text("changed\n", encoding="utf-8")
    (worktree / ".sdd").mkdir()
    (worktree / ".sdd" / "progress.md").write_text("Plan: p\n", encoding="utf-8")
    (worktree / ".env").write_text("KEY=1\n", encoding="utf-8")
    return worktree


def run_listing(repo: Path, worktree: Path) -> list[subprocess.CompletedProcess[str]]:
    results = []
    for command in listing_commands():
        result = bash(command.replace("<worktree>", str(worktree)), repo)
        print(f"$ {command}\nexit {result.returncode}: {result.stdout}{result.stderr}")
        results.append(result)
    return results


def test_cleanup_menu_is_unchanged():
    assert code_blocks(section(finish_skill(), "## Menu"), "") == [MENU]


def test_cleanup_follows_execute_and_is_limited_to_a_merged_own_worktree():
    text = finish_skill()
    assert text.index("\n## Execute\n") < text.index("\n## Worktree cleanup\n")
    assert "out of scope" not in text
    assert "follow `## Worktree cleanup`" in section(text, "## Execute")

    words = cleanup_words()
    for phrase in (
        "Only after option 1 has merged and the tests passed",
        "only for a worktree you created in this conversation",
        "After options 2, 3, and 4, and for a worktree you were handed, keep the worktree "
        "and its branch.",
        "from outside the worktree",
        "`git branch -d <feature-branch>` only after the worktree is gone",
        "A file committed above is not merged: keep the branch",
    ):
        assert phrase in words
    assert "branch -D" not in text


def test_cleanup_shows_what_would_be_lost_and_asks():
    words = cleanup_words()

    for phrase in (
        "every uncommitted file by name",
        "whether `.sdd/` is there",
        "only the top name of each other ignored entry",
        "say nothing would be lost, and still ask before removing the worktree",
        "The choices are delete, move, or leave",
        "can also be committed to the branch",
        "With no answer, keep the worktree and the branch and tell the human where they are.",
        "no output means there are none, and its exit status 1 is `grep` finding no match, "
        "not an error",
        "it deletes them silently",
        "add `-c core.quotePath=false` after `git` to read the real name",
    ):
        assert phrase in words


def test_cleanup_removes_nothing_before_the_answer():
    words = cleanup_words()

    for phrase in (
        "Until the human has seen the list and answered about the listed items, remove and "
        "move nothing",
        "no `rm`, `git clean`, `git stash`, `git checkout`, `git restore`, or "
        "`git worktree remove` (with or without `--force`)",
        "A request to clean up made before they saw the list is not that answer.",
        "do not overwrite it; ask",
        "If `<name>` is taken, choose another.",
        "If a move or commit fails, do not remove the worktree.",
        "nothing was listed and they have not said to remove the worktree",
        "Immediately before removing, run both commands of step 1 again.",
        'Remove with `git worktree remove "<worktree>"`, never with `--force`.',
        "never with its discard or force option",
        "If Git or the tool refuses, stop",
    ):
        assert phrase in words
    assert words.index("remove and move nothing") < words.index("1. List what removal")


def test_cleanup_has_no_forced_removal_in_a_code_block():
    tracker = FenceTracker()
    fenced = [line for line in finish_skill().splitlines() if tracker.consume(line)]

    assert any("status --porcelain" in line for line in fenced)
    for line in fenced:
        assert not re.search(r"worktree\s+remove\b.*\s(--force|-f)\b", line), line


def test_cleanup_listing_shows_every_file_that_would_be_lost(repo):
    worktree = used_worktree(repo)

    uncommitted, ignored = run_listing(repo, worktree)

    assert uncommitted.returncode == 0
    assert {" M tracked.txt", "?? memo.txt"} <= set(uncommitted.stdout.splitlines())
    assert {"!! .sdd/", "!! .env"} <= set(ignored.stdout.splitlines())


def test_cleanup_listing_of_a_clean_worktree_is_empty(repo):
    worktree = new_worktree(repo, head(repo))

    uncommitted, ignored = run_listing(repo, worktree)

    assert (uncommitted.returncode, uncommitted.stdout) == (0, "")
    assert (ignored.returncode, ignored.stdout, ignored.stderr) == (1, "", "")


def test_cleanup_listing_ignores_a_setting_that_hides_untracked_files(repo):
    worktree = used_worktree(repo)
    git(repo, "config", "status.showUntrackedFiles", "no")

    uncommitted, ignored = run_listing(repo, worktree)

    assert "?? memo.txt" in uncommitted.stdout.splitlines()
    assert {"!! .sdd/", "!! .env"} <= set(ignored.stdout.splitlines())


def test_cleanup_listing_names_with_spaces_and_non_ascii_letters_can_be_read(repo):
    worktree = new_worktree(repo, head(repo))
    for name in ("my memo.txt", "メモ.txt"):
        (worktree / name).write_text("memo\n", encoding="utf-8")

    uncommitted, _ = run_listing(repo, worktree)
    command = listing_commands()[0].replace("git ", "git -c core.quotePath=false ", 1)
    readable = bash(command.replace("<worktree>", str(worktree)), repo).stdout

    assert '?? "my memo.txt"' in uncommitted.stdout.splitlines()
    assert "\\343" in uncommitted.stdout
    assert {'?? "my memo.txt"', "?? メモ.txt"} <= set(readable.splitlines())


def test_plain_worktree_remove_keeps_an_untracked_file_but_not_ignored_ones(repo):
    commit(repo, ".gitignore", ".env\n")
    worktree = new_worktree(repo, head(repo))
    (worktree / ".env").write_text("KEY=1\n", encoding="utf-8")
    (worktree / "memo.txt").write_text("memo\n", encoding="utf-8")
    remove = f'git worktree remove "{worktree}"'

    refused = bash(remove, repo)

    assert refused.returncode != 0
    assert (worktree / "memo.txt").read_text(encoding="utf-8") == "memo\n"
    assert (worktree / ".env").is_file()

    (worktree / "memo.txt").unlink()
    removed = bash(remove, repo)

    assert removed.returncode == 0, removed.stderr
    assert not worktree.exists()


@pytest.mark.parametrize("staged", [False, True], ids=["unstaged", "staged"])
def test_cleanup_delete_command_touches_only_the_named_file(repo, staged):
    # A name that Git would read as a pattern without --literal-pathspecs.
    commit(repo, "*.txt", "committed\n")
    commit(repo, "other.txt", "committed\n")
    worktree = new_worktree(repo, head(repo))
    for name in ("*.txt", "other.txt"):
        (worktree / name).write_text("changed\n", encoding="utf-8")
    if staged:
        git(worktree, "add", "-A")

    [command] = [c for c in inline_commands() if " restore " in c]
    command = command.replace("<worktree>", str(worktree)).replace("<file>", "*.txt")

    result = bash(command, repo)

    assert result.returncode == 0, result.stderr
    assert (worktree / "*.txt").read_text(encoding="utf-8") == "committed\n"
    assert (worktree / "other.txt").read_text(encoding="utf-8") == "changed\n"


@pytest.mark.parametrize("staged", [False, True], ids=["unstaged", "staged"])
def test_cleanup_restore_command_undoes_a_rename_as_the_text_says(repo, staged):
    commit(repo, "old.txt", "committed\n" * 20)
    worktree = new_worktree(repo, head(repo))
    (worktree / "old.txt").rename(worktree / "new.txt")
    if staged:
        git(worktree, "add", "-A")
    uncommitted = run_listing(repo, worktree)[0].stdout.splitlines()
    [command] = [c for c in inline_commands() if " restore " in c]
    command = command.replace("<worktree>", str(worktree))
    both = command.replace('"<file>"', '"old.txt" "new.txt"')

    if staged:
        assert uncommitted == ["R  old.txt -> new.txt"]
        assert bash(both, repo).returncode == 0
    else:
        assert uncommitted == [" D old.txt", "?? new.txt"]
        assert bash(both, repo).returncode != 0
        (worktree / "new.txt").unlink()
        assert bash(command.replace("<file>", "old.txt"), repo).returncode == 0
    assert git(worktree, "status", "--porcelain") == ""
    assert (worktree / "old.txt").is_file()

    words = cleanup_words()
    assert "For a rename listed as one `R` entry, name both paths." in words
    assert "An unstaged rename is listed as two entries" in words
    assert "treat them separately" in words


def test_cleanup_commit_commands_commit_only_the_chosen_file(repo):
    worktree = used_worktree(repo)
    git(worktree, "add", "tracked.txt")
    commands = [c for c in inline_commands() if " restore " not in c]
    assert len(commands) == 2

    for command in commands:
        for name, value in (("worktree", str(worktree)), ("file", "memo.txt"),
                            ("message", "keep memo")):
            command = command.replace(f"<{name}>", value)
        result = bash(command, repo)
        assert result.returncode == 0, result.stderr

    changed = git(worktree, "show", "--name-only", "--format=", "HEAD").split()
    assert changed == ["memo.txt"]
    assert "M  tracked.txt" in git(worktree, "status", "--porcelain").splitlines()


# The notes on origin and reviewed version


@pytest.mark.parametrize("path, heading", [
    ("README.md", "## Supporting Superpowers skills"),
    ("LICENSE-superpowers.txt", None),
])
def test_origin_note_names_the_source_and_the_reviewed_version(path, heading):
    text = (ROOT / path).read_text(encoding="utf-8")
    note = section(text, heading) if heading else text
    assert "6.3.0" in note and "7.1.0" in note


# verification-before-completion

# docs/evaluations/failure-retrospectives.md: a "delivered" result was reported as shown.
SEEN_BY_THE_HUMAN = {
    "claim": "The human can see it",
    "evidence": "The human says so.",
    "without an answer": "Until then, say only that you sent it and how to open it",
    "not sufficient": 'A tool result such as "delivered", "sent", or "opened"',
}


def missing_from_seen_row(skill: str) -> list[str]:
    failures = section(skill, "## Common Failures")
    rows = [line for line in failures.splitlines() if line.startswith("| The human can see")]
    cells = [cell.strip() for cell in rows[0].strip("|").split("|")] if len(rows) == 1 else [""] * 3
    places = {"claim": 0, "evidence": 1, "without an answer": 1, "not sufficient": 2}
    return [name for name, text in SEEN_BY_THE_HUMAN.items() if text not in cells[places[name]]]


def test_a_delivered_file_is_not_evidence_that_the_human_sees_it():
    assert missing_from_seen_row(read_skill("verification-before-completion")) == []


@pytest.mark.parametrize("name, text", SEEN_BY_THE_HUMAN.items())
def test_losing_part_of_the_seen_rule_is_detected(name, text):
    skill = read_skill("verification-before-completion")
    assert name in missing_from_seen_row(skill.replace(text, ""))
