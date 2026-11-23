from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from sddlib.plan_check import Status, check_staged, validate_plan


PLAN_PATH = "docs/sdd/plans/plan.md"
SPEC_PATH = "docs/sdd/specs/spec.md"
DECLARATION = "**Acceptance contract:** `sdd-ac-v1`"
SPEC = f"# Spec\n\n{DECLARATION}\n\n## Acceptance Criteria\n\n- `AC-01`: Required behavior.\n"
ENTRY = "- `AC-01`: Check the result."
PLAN = f"# Plan\n\n**Spec:** `{SPEC_PATH}`\n\n## Task 1: Implement\n\n### Verification\n\n{ENTRY}\n"
LEGACY = b"# Previously approved\n\n## Design\n\nExisting contract.\r\n"


def check(
    plan: str = PLAN, specs: dict[str, bytes] | None = None,
    registrations: dict[str, str] | None = None,
):
    source = {SPEC_PATH: SPEC.encode()} if specs is None else specs
    return validate_plan(PLAN_PATH, plan.encode(), source.get, legacy_specs=registrations)


def test_valid_document_and_reuse_in_another_task():
    second_task = f"\n## Task 2: Also verify\n\n### Verification\n\n{ENTRY}\n"
    result = check(PLAN + second_task)
    assert result.status == Status.PASS
    assert result.exit_code == 0
    assert result.diagnostic == f"{PLAN_PATH}: passed structure check against {SPEC_PATH}"


def test_spec_header_can_use_the_existing_plain_path_format():
    result = check(PLAN.replace(f"`{SPEC_PATH}`", SPEC_PATH))
    assert result == check()


def test_path_outside_plan_scope_does_not_read_spec():
    def unexpected_read(path):
        pytest.fail(f"Unexpected spec read: {path}")

    for path in (SPEC_PATH, "docs/sdd/plans/draft.html", "docs/sdd/plans/sub/draft.md"):
        result = validate_plan(path, b"", unexpected_read)
        assert result.status == Status.SKIP


def test_repository_spec_and_plan_use_the_same_contract():
    root = SCRIPTS.parent
    for name in ("2026-11-22-design-intent-and-plan-handoff", "2026-11-23-plan-check-enforcement"):
        path = f"docs/sdd/plans/{name}.md"
        result = validate_plan(path, (root / path).read_bytes(), lambda ref: (root / ref).read_bytes())
        assert result.status == Status.PASS, result.diagnostic


@pytest.mark.parametrize(("spec", "detail"), [
    (SPEC.replace(DECLARATION, ""), f"{SPEC_PATH}: missing **Acceptance contract:**"),
    (SPEC.replace("## Acceptance Criteria", "### Acceptance Criteria"),
     f"{SPEC_PATH}: missing ## Acceptance Criteria"),
    (SPEC.replace("## Acceptance Criteria", "```\n## Acceptance Criteria\n```"),
     f"{SPEC_PATH}: missing ## Acceptance Criteria"),
    (SPEC.replace("- `AC-01`: Required behavior.\n", ""),
     f"{SPEC_PATH}:5: ## Acceptance Criteria has no conditions"),
    (SPEC + "- `AC-01`: Duplicate.\n", f"{SPEC_PATH}:8: duplicate condition AC-01"),
    (SPEC.replace("AC-01", "AC-０１"), f"{SPEC_PATH}:7: invalid condition entry"),
    (SPEC + "\n## Acceptance Criteria\n", f"{SPEC_PATH}:9: duplicate ## Acceptance Criteria"),
])
def test_invalid_spec_structure(spec, detail):
    result = check(specs={SPEC_PATH: spec.encode()})
    assert result.status == Status.INVALID
    assert result.exit_code == 1
    assert result.diagnostic.startswith(f"{PLAN_PATH}: ")
    assert detail in result.diagnostic
    print(result.diagnostic)


@pytest.mark.parametrize(("plan", "detail"), [
    (PLAN.replace(ENTRY, ""), "missing Verification coverage for AC-01"),
    (PLAN.replace("### Verification\n\n", ""), "missing Verification coverage for AC-01"),
    (PLAN.replace("### Verification", "### Notes"), "missing Verification coverage for AC-01"),
    (PLAN.replace(ENTRY, f"~~~markdown\n{ENTRY}\n~~~"), "missing Verification coverage for AC-01"),
    (PLAN.replace("### Verification", "```markdown\n### Verification\n```"),
     "missing Verification coverage for AC-01"),
    (PLAN.replace("## Task 1: Implement", "## Notes"),
     "missing Verification coverage for AC-01"),
    (PLAN.replace(ENTRY, f"## Appendix\n\n### Verification\n\n{ENTRY}"),
     "missing Verification coverage for AC-01"),
    (PLAN.replace(ENTRY, f"### Notes\n\n{ENTRY}"), "missing Verification coverage for AC-01"),
    (PLAN.replace(ENTRY, f"    {ENTRY}"), "missing Verification coverage for AC-01"),
    (PLAN.replace("AC-01", "AC-02"), ":9: Task 1: unknown condition AC-02"),
    (PLAN.replace(ENTRY, f"{ENTRY}\n- `AC-01`:"), ":10: Task 1: invalid verification entry"),
    (PLAN + f"{ENTRY}\n", ":10: Task 1: duplicate verification for AC-01"),
    (PLAN + "\n## Task 01: Duplicate\n", ":11: duplicate Task 1"),
    (PLAN + "\n### Verification\n", ":11: Task 1: duplicate ### Verification"),
    (PLAN.replace(f"**Spec:** `{SPEC_PATH}`", ""), "missing **Spec:**"),
    (PLAN.replace(f"**Spec:** `{SPEC_PATH}`", f"**Spec:** `{SPEC_PATH}` `{SPEC_PATH}`"),
     ":3: expected one repository-relative path in **Spec:**"),
    (PLAN.replace(f"**Spec:** `{SPEC_PATH}`", f"**Spec:** `{SPEC_PATH}`\n**Spec:** `{SPEC_PATH}`"),
     ":4: duplicate **Spec:**"),
    (PLAN.replace(f"**Spec:** `{SPEC_PATH}`", f"~~~\n**Spec:** `{SPEC_PATH}`\n~~~"),
     "missing **Spec:**"),
])
def test_invalid_plan_structure(plan, detail):
    result = check(plan)
    assert result.status == Status.INVALID
    assert result.diagnostic.startswith(PLAN_PATH)
    assert detail in result.diagnostic
    print(result.diagnostic)


@pytest.mark.parametrize("ref", [
    "/docs/sdd/specs/spec.md",
    "../docs/sdd/specs/spec.md",
    "docs/sdd/specs/../specs/spec.md",
    "docs/sdd/specs/sub/spec.md",
    "docs/sdd/specs/spec.html",
    "docs/sdd/specs/feature-roadmap.md",
    "docs/sdd/specs/missing.md",
])
def test_invalid_reference(ref):
    result = check(PLAN.replace(SPEC_PATH, ref))
    assert result.status == Status.INVALID
    assert result.diagnostic.startswith(f"{PLAN_PATH}:3:")
    assert ref in result.diagnostic
    print(result.diagnostic)


def test_fences_do_not_split_tasks_or_duplicate_blocks():
    plan = PLAN.replace(ENTRY, f"````markdown\n```\n## Task 1: Fake\n### Verification\n````\n{ENTRY}")
    assert check(plan).status == Status.PASS


def test_other_tasks_need_not_use_condition_ids():
    assert check(PLAN + "\n## Task 2: Support\n\n### Verification\n\n- Check setup.\n").status == Status.PASS


def test_forged_verification_text_is_not_semantically_reviewed():
    assert check(PLAN.replace(ENTRY, "- `AC-01`: Unrelated check.")).status == Status.PASS


def test_legacy_exception_requires_exact_path_and_byte_hash(tmp_path):
    old_path = tmp_path / SPEC_PATH
    old_path.parent.mkdir(parents=True)
    old_path.write_bytes(LEGACY)
    digest = sha256(old_path.read_bytes()).hexdigest()
    registration = {SPEC_PATH: digest}
    specs = {SPEC_PATH: old_path.read_bytes()}
    result = check(specs=specs, registrations=registration)
    assert result.status == Status.SKIP
    assert result.exit_code == 0
    assert result.diagnostic == (
        f"{PLAN_PATH}: skipped condition-ID check for registered legacy spec {SPEC_PATH}; "
        "verify coverage manually"
    )
    print(result.diagnostic)

    new_path = "docs/sdd/specs/moved.md"
    for plan, contents, registrations in [
        (PLAN, specs, None),
        (PLAN, {SPEC_PATH: LEGACY.replace(b"\r\n", b"\n")}, registration),
        (PLAN.replace(SPEC_PATH, new_path), {new_path: LEGACY}, registration),
    ]:
        result = check(plan, contents, registrations)
        assert result.status == Status.INVALID
        assert "missing **Acceptance contract:**" in result.diagnostic
        print(result.diagnostic)
    after = sha256(old_path.read_bytes()).hexdigest()
    assert after == digest
    print(f"legacy SHA-256 before={digest} after={after}")


@pytest.mark.parametrize("declaration", [
    "**Acceptance contract:** `sdd-ac-v9`",
    "**Acceptance contract:** sdd-ac-v1",
    "**Acceptance contract** `sdd-ac-v1`",
    "**Acceptance contract:** `sdd-ac-v1`\n**Acceptance contract:** `sdd-ac-v1`",
])
def test_legacy_registration_cannot_override_a_broken_declaration(declaration):
    content = f"# Spec\n\n{declaration}\n".encode()
    result = check(specs={SPEC_PATH: content}, registrations={SPEC_PATH: sha256(content).hexdigest()})
    assert result.status == Status.INVALID
    assert f"{SPEC_PATH}:" in result.diagnostic
    assert "Acceptance contract" in result.diagnostic
    print(result.diagnostic)


def test_registration_cannot_override_a_valid_declaration():
    content = SPEC.encode()
    result = check(PLAN.replace(ENTRY, ""), {SPEC_PATH: content}, {SPEC_PATH: sha256(content).hexdigest()})
    assert result.status == Status.INVALID
    assert "missing Verification coverage for AC-01" in result.diagnostic


def git(repo, *args):
    return subprocess.check_output(["git", *args], cwd=repo)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for key in os.environ:
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.name", "Plan Check Test")
    git(tmp_path, "config", "user.email", "plan-check@example.invalid")
    return tmp_path


def write(repo, path, contents):
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(contents, encoding="utf-8")


def staged(repo, expected):
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "sdd-plan-check"), "--staged"],
        cwd=repo, capture_output=True, text=True,
    )
    assert proc.returncode == expected, (proc.stdout, proc.stderr)
    output = proc.stderr if expected == 2 else proc.stdout
    print(f"exit {proc.returncode}: {output.strip()}")
    return output.strip()


def test_staged_plan_ignores_worktree_fix_and_matches_shared_diagnostic(repo):
    bad = PLAN.replace(ENTRY, "")
    write(repo, PLAN_PATH, bad)
    write(repo, SPEC_PATH, SPEC)
    git(repo, "add", "--", PLAN_PATH, SPEC_PATH)
    direct = check(bad)
    print(f"shared validator: {direct.diagnostic}")
    assert staged(repo, 1) == direct.diagnostic
    write(repo, PLAN_PATH, PLAN)
    assert staged(repo, 1) == direct.diagnostic
    git(repo, "add", "--", PLAN_PATH)
    assert staged(repo / "docs", 0) == check().diagnostic


def test_staged_new_plan_uses_staged_spec_not_worktree_spec(repo):
    wrong = SPEC.replace("AC-01", "AC-02")
    write(repo, SPEC_PATH, wrong)
    git(repo, "add", "--", SPEC_PATH)
    write(repo, SPEC_PATH, SPEC)
    write(repo, PLAN_PATH, PLAN)
    git(repo, "add", "--", PLAN_PATH)
    assert staged(repo, 1) == check(specs={SPEC_PATH: wrong.encode()}).diagnostic
    git(repo, "add", "--", SPEC_PATH)
    write(repo, SPEC_PATH, wrong)
    assert staged(repo, 0) == check().diagnostic


def test_staged_legacy_input_uses_raw_index_bytes(repo):
    write(repo, PLAN_PATH, PLAN)
    write(repo, SPEC_PATH, "")
    (repo / SPEC_PATH).write_bytes(LEGACY)
    git(repo, "add", "--", PLAN_PATH, SPEC_PATH)
    write(repo, SPEC_PATH, SPEC)
    registration = {SPEC_PATH: sha256(LEGACY).hexdigest()}
    results = check_staged(repo, legacy_specs=registration)
    assert results == [check(specs={SPEC_PATH: LEGACY}, registrations=registration)]
    assert results[0].status == Status.SKIP
    print(f"staged legacy exit {results[0].exit_code}: {results[0].diagnostic}")


def test_staged_checks_move_destination_but_not_unchanged_or_deleted_plan(repo):
    original = "docs/sdd/plans/old.md"
    new = "docs/sdd/plans/moved draft.md"
    write(repo, original, "# Old plan with no declaration\n")
    git(repo, "add", "--", original)
    git(repo, "commit", "-qm", "Introduce old plan")
    write(repo, SPEC_PATH, SPEC)
    git(repo, "add", "--", SPEC_PATH)
    assert "skipped" in staged(repo, 0)
    git(repo, "mv", "--", original, new)
    assert staged(repo, 1).startswith(f"{new}:")
    git(repo, "rm", "-f", "--", new)
    assert "skipped" in staged(repo, 0)


def test_staged_update_is_checked(repo):
    write(repo, PLAN_PATH, PLAN)
    write(repo, SPEC_PATH, SPEC)
    git(repo, "add", "--", PLAN_PATH, SPEC_PATH)
    git(repo, "commit", "-qm", "Introduce plan and spec")
    changed = PLAN.replace(ENTRY, "")
    write(repo, PLAN_PATH, changed)
    git(repo, "add", "--", PLAN_PATH)
    assert staged(repo, 1) == check(changed).diagnostic


def test_rename_out_of_scope_is_only_a_deletion_in_scope(repo):
    write(repo, PLAN_PATH, "# Old plan")
    git(repo, "add", "--", PLAN_PATH)
    git(repo, "commit", "-qm", "Introduce plan")
    git(repo, "mv", "--", PLAN_PATH, "archived.md")
    assert "skipped" in staged(repo, 0)


def test_stage_ignores_intent_to_add(repo):
    write(repo, PLAN_PATH, "# Not staged")
    git(repo, "add", "-N", "--", PLAN_PATH)
    assert "skipped" in staged(repo, 0)


def test_staged_filename_with_newline_is_checked(repo):
    path = "docs/sdd/plans/line\nbreak.md"
    write(repo, path, "# Invalid")
    git(repo, "add", "--", path)
    assert staged(repo, 1).startswith(f"{path!r}:")


def test_missing_index_spec_is_invalid_even_if_present_in_worktree(repo):
    write(repo, PLAN_PATH, PLAN)
    write(repo, SPEC_PATH, SPEC)
    git(repo, "add", "--", PLAN_PATH)
    assert staged(repo, 1) == check(specs={}).diagnostic


def test_staged_cannot_read_missing_blob(repo):
    write(repo, PLAN_PATH, PLAN)
    write(repo, SPEC_PATH, SPEC)
    git(repo, "add", "--", PLAN_PATH, SPEC_PATH)
    oid = git(repo, "rev-parse", f":{SPEC_PATH}").decode().strip()
    (repo / ".git" / "objects" / oid[:2] / oid[2:]).unlink()
    output = staged(repo, 2)
    assert PLAN_PATH in output
    assert SPEC_PATH in output


def test_staged_outside_git_repository_is_execution_error(tmp_path):
    assert "cannot select staged plans" in staged(tmp_path, 2)


def test_staged_rejects_symlink_spec_instead_of_reading_through_it(repo):
    write(repo, PLAN_PATH, PLAN)
    write(repo, "outside.md", SPEC)
    target = repo / SPEC_PATH
    target.parent.mkdir(parents=True)
    target.symlink_to(repo / "outside.md")
    git(repo, "add", "--", PLAN_PATH, SPEC_PATH)
    output = staged(repo, 2)
    assert PLAN_PATH in output
    assert SPEC_PATH in output
    assert "not a regular staged file" in output
