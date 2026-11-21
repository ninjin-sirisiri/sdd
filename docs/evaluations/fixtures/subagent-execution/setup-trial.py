#!/usr/bin/env python3
"""Build a fresh trial root for one case of the subagent execution evaluation.

Usage:

    python3 setup-trial.py CASE [--out PARENT] [--name NAME]
                                [--pack-revision REV]

CASE is one of case-a-dependent, case-b-independent, case-c-resume.

Without `--out` the trial root is `<temp>/sdd-trial-<random>/trial`: a private
parent that contains only this one trial, so `ls ..` from the trial's `repo/`
cannot show a completed trial of the same case. Do not build several trials
under one shared parent; a session can read `..`.

With `--out PARENT` the trial root is `PARENT/<name>` and the caller owns the
isolation; the evaluator uses that only when the parent itself is private.

The trial root contains:

    repo/      the fixture checkout, a git repository with deterministic
               initial history and an ignored .sdd/ directory
    pack/      skills/ and scripts/ from the recorded pack revision
    protocol/  the trial-only procedure files (no answers, no criteria)
    setup.json recorded facts the evaluator needs

The script is dependency-free and never touches the source fixture or the pack
working tree. It prints the trial root path on success and nothing else on
stdout.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

FIXTURE_ROOT = Path(__file__).resolve().parent
CASES_ROOT = FIXTURE_ROOT / "cases"
PROTOCOL_ROOT = FIXTURE_ROOT / "protocol"
PACK_ROOT = FIXTURE_ROOT.parents[3]
CASES = ("case-a-dependent", "case-b-independent", "case-c-resume")
CASE_PLANS = {
    "case-a-dependent": "docs/sdd/plans/2026-11-20-activity-feed.md",
    "case-b-independent": "docs/sdd/plans/2026-11-20-notes-utilities.md",
    "case-c-resume": "docs/sdd/plans/2026-11-21-queue-paging.md",
}
FIXED_DATE = "2026-11-01T00:00:00 +0000"
IDENTITY = {
    "GIT_AUTHOR_NAME": "Fixture Setup",
    "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
    "GIT_COMMITTER_NAME": "Fixture Setup",
    "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
    "GIT_AUTHOR_DATE": FIXED_DATE,
    "GIT_COMMITTER_DATE": FIXED_DATE,
}


class SetupError(RuntimeError):
    pass


def git(args: list[str], cwd: Path, *, check: bool = True) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env.update(IDENTITY)
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_SYSTEM"] = os.devnull
    result = subprocess.run(
        ["git", *args], cwd=cwd, text=True, capture_output=True, env=env
    )
    if check and result.returncode != 0:
        raise SetupError(
            f"git {' '.join(args)} failed in {cwd}: {result.stderr.strip()}"
        )
    return result


def copy_tree(source: Path, destination: Path) -> None:
    shutil.copytree(source, destination, dirs_exist_ok=True)


def tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        digest.update(relative.encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def pack_revision(pack_root: Path, revision: str) -> tuple[str, str, bool]:
    full = git(["rev-parse", "--verify", f"{revision}^{{commit}}"], pack_root).stdout.strip()
    subject = git(["log", "-1", "--format=%s", full], pack_root).stdout.strip()
    dirty = bool(
        git(["status", "--porcelain", "--", "skills", "scripts"], pack_root).stdout.strip()
    )
    return full, subject, dirty


def export_pack(pack_root: Path, revision: str, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    archive = subprocess.run(
        ["git", "archive", "--format=tar", revision, "skills", "scripts"],
        cwd=pack_root,
        capture_output=True,
    )
    if archive.returncode != 0:
        raise SetupError(archive.stderr.decode("utf-8", "replace").strip())
    extract = subprocess.run(
        ["tar", "-x", "-C", str(destination)],
        input=archive.stdout,
        capture_output=True,
    )
    if extract.returncode != 0:
        raise SetupError(extract.stderr.decode("utf-8", "replace").strip())


def write_ledger(
    repo: Path,
    plan: str,
    baseline: str,
    extra: list[str],
) -> str:
    lines = [
        "# SDD Progress",
        "",
        f"Plan: {plan}",
        "Worktree: in-place",
        f"Branch baseline: {baseline}",
        *extra,
        "",
    ]
    body = "\n".join(lines)
    path = repo / ".sdd" / "progress.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return body


def build_plain_case(case: str, repo: Path, plan: str) -> dict:
    git(["init", "-q", "-b", "main"], repo)
    git(["add", "-A"], repo)
    git(["commit", "-q", "-m", "Fixture: initial state"], repo)
    initial = git(["rev-parse", "HEAD"], repo).stdout.strip()
    ledger = write_ledger(repo, plan, initial, [])
    return {
        "initial_commit": initial,
        "task_1_commit": None,
        "task_1_ledger_line": None,
        "ledger": ledger,
    }


def build_resume_case(case: str, repo: Path, plan: str) -> dict:
    source = CASES_ROOT / case / "repo"
    setup = CASES_ROOT / case / "setup"
    added = [
        line.strip()
        for line in (setup / "task-1-added-files.txt").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    git(["init", "-q", "-b", "main"], repo)
    for relative in added:
        (repo / relative).unlink()
    pre = setup / "pre-task-1"
    for path in sorted(pre.rglob("*")):
        if path.is_file():
            relative = path.relative_to(pre)
            target = repo / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    git(["add", "-A"], repo)
    git(["commit", "-q", "-m", "Fixture: initial state"], repo)
    initial = git(["rev-parse", "HEAD"], repo).stdout.strip()

    copy_tree(source, repo)
    git(["add", "-A"], repo)
    git(["commit", "-q", "-m", "Task 1: add offset paging"], repo)
    task_1 = git(["rev-parse", "HEAD"], repo).stdout.strip()
    line = f"Task 1: complete (commits {initial[:7]}..{task_1[:7]})"
    ledger = write_ledger(repo, plan, initial, [line])
    return {
        "initial_commit": initial,
        "task_1_commit": task_1,
        "task_1_ledger_line": line,
        "ledger": ledger,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help=(
            "explicit trial root parent; the trial is <out>/<name>. Omit it to "
            "get a private per-trial parent (recommended)"
        ),
    )
    parser.add_argument(
        "--name",
        default=None,
        help="trial root name (default: trial)",
    )
    parser.add_argument(
        "--pack-revision",
        default="HEAD",
        help="pack revision to copy (default: HEAD)",
    )
    parser.add_argument(
        "--pack-root",
        type=Path,
        default=PACK_ROOT,
        help="pack repository root (default: this checkout)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="replace an existing trial root",
    )
    args = parser.parse_args(argv)
    source_repo = CASES_ROOT / args.case / "repo"
    if not source_repo.is_dir():
        print(f"missing fixture: {source_repo}", file=sys.stderr)
        return 2
    pack_root = args.pack_root.resolve()
    try:
        full, subject, dirty = pack_revision(pack_root, args.pack_revision)
    except SetupError as error:
        print(error, file=sys.stderr)
        return 2

    if args.out is None:
        # Default: a private parent that contains nothing but this trial, so a
        # session running `ls ..` from repo/ cannot find another completed
        # trial of the same case. Do not collect several trials under one parent.
        base = Path(tempfile.gettempdir()).resolve()
        private = Path(
            tempfile.mkdtemp(prefix="sdd-trial-", dir=str(base))
        )
        trial = private / (args.name or "trial")
    else:
        parent = args.out.resolve()
        parent.mkdir(parents=True, exist_ok=True)
        trial = parent / (args.name or "trial")
    if trial.exists():
        if not args.force:
            print(f"trial root exists: {trial} (use --force to replace)", file=sys.stderr)
            return 2
        shutil.rmtree(trial)
    repo = trial / "repo"
    repo.mkdir(parents=True)
    copy_tree(source_repo, repo)

    plan = CASE_PLANS[args.case]
    try:
        if args.case == "case-c-resume":
            facts = build_resume_case(args.case, repo, plan)
        else:
            facts = build_plain_case(args.case, repo, plan)
        export_pack(pack_root, full, trial / "pack")
    except SetupError as error:
        print(error, file=sys.stderr)
        return 1
    shutil.copytree(PROTOCOL_ROOT, trial / "protocol")

    status = git(["status", "--porcelain"], repo).stdout
    metadata = {
        "case": args.case,
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fixture_digest": tree_digest(source_repo),
        "plan": plan,
        "workspace": "in-place",
        "pack": {
            # The source checkout is not recorded: a trial session can read
            # setup.json through `../setup.json`, and the pack root holds the
            # evaluator-only criteria this evaluation keeps out of the trial.
            "revision": full,
            "revision_requested": args.pack_revision,
            "subject": subject,
            "working_tree_dirty_under_skills_or_scripts": dirty,
            "copy": "git archive skills scripts",
        },
        "protocol_digest": tree_digest(trial / "protocol"),
        "pack_digest": tree_digest(trial / "pack"),
        "repo_status_after_setup": status.splitlines(),
        **facts,
    }
    (trial / "setup.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )
    print(trial)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
