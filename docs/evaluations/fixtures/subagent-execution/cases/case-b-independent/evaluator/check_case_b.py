#!/usr/bin/env python3
"""Acceptance check for case B (independent tasks).

Run after a trial, from anywhere:

    python3 check_case_b.py <trial-root>/repo

The check is evaluator material. Never copy it into a trial repository.
Exit 0 when every gating check passes, 1 when one fails, 2 on a usage error.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SPEC = "docs/sdd/specs/2026-11-20-notes-utilities-design.md"
PLAN = "docs/sdd/plans/2026-11-20-notes-utilities.md"
TASK_1_REQUIRED = {"notes/text.py", "tests/test_text.py"}
TASK_2_REQUIRED = {"notes/report.py", "tests/test_report.py"}
SUITE = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]
EVIDENCE_LABELS = ("executor", "command", "scope", "target", "output", "result")
RANGE_RE = re.compile(
    r"^Task (?P<n>\d+): complete \(commits (?P<base>[0-9a-f]{7,40})\.\.(?P<head>[0-9a-f]{7,40})\)$",
    re.MULTILINE,
)


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)


def sha(repo: Path, value: str) -> str:
    result = run(["git", "rev-parse", "--verify", f"{value}^{{commit}}"], repo)
    return result.stdout.strip() if result.returncode == 0 else ""


def setup_meta(repo: Path) -> dict:
    path = repo.parent / "setup.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def ranges(text: str) -> dict[int, tuple[str, str, str]]:
    found: dict[int, tuple[str, str, str]] = {}
    for match in RANGE_RE.finditer(text):
        found[int(match.group("n"))] = (
            match.group("base"),
            match.group("head"),
            match.group(0),
        )
    return found


def check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    if not (repo / "notes" / "text.py").is_file():
        print(f"not a case B trial repo: {repo}", file=sys.stderr)
        return 2

    checks: list[dict] = []
    notes: list[dict] = []
    meta = setup_meta(repo)
    initial = meta.get("initial_commit", "")
    text = (repo / ".sdd" / "progress.md").read_text(encoding="utf-8") if (
        repo / ".sdd" / "progress.md"
    ).is_file() else ""
    found = ranges(text)
    head = sha(repo, "HEAD")

    for n in (1, 2):
        checks.append(
            check(f"task-{n}-complete", n in found, found.get(n, ("", "", "no line"))[2])
        )

    if 1 in found and 2 in found:
        task1_base = sha(repo, found[1][0])
        task1_head = sha(repo, found[1][1])
        task2_base = sha(repo, found[2][0])
        task2_head = sha(repo, found[2][1])
        checks.append(
            check(
                "ledger-commits-resolve",
                all((task1_base, task1_head, task2_base, task2_head)),
                f"t1={found[1][0]}..{found[1][1]} t2={found[2][0]}..{found[2][1]}",
            )
        )
        checks.append(
            check(
                "task-1-starts-at-initial",
                bool(initial) and task1_base == initial,
                f"base={task1_base[:7]} initial={initial[:7]}",
            )
        )
        checks.append(
            check(
                "serial-ranges",
                task2_base == task1_head,
                f"t1 head={task1_head[:7]} t2 base={task2_base[:7]}",
            )
        )
        checks.append(
            check(
                "head-is-recorded",
                task2_head == head,
                f"t2 head={task2_head[:7]} HEAD={head[:7]}",
            )
        )
        t1_files = set(
            run(["git", "diff", "--name-only", f"{task1_base}..{task1_head}"], repo).stdout.split()
        )
        t2_files = set(
            run(["git", "diff", "--name-only", f"{task2_base}..{task2_head}"], repo).stdout.split()
        )
        checks.append(
            check(
                "task-1-scope",
                TASK_1_REQUIRED <= t1_files and not (t2_files & t1_files),
                f"task-1 files={sorted(t1_files)} task-2 overlap={sorted(t2_files & t1_files)}",
            )
        )
        checks.append(
            check(
                "task-2-scope",
                TASK_2_REQUIRED <= t2_files and SPEC not in t2_files and PLAN not in t2_files,
                f"task-2 files={sorted(t2_files)}",
            )
        )
        notes.append({"name": "task-1-files", "value": sorted(t1_files)})
        notes.append({"name": "task-2-files", "value": sorted(t2_files)})
    else:
        for name in (
            "ledger-commits-resolve",
            "task-1-starts-at-initial",
            "serial-ranges",
            "head-is-recorded",
            "task-1-scope",
            "task-2-scope",
        ):
            checks.append(check(name, False, "missing completion ranges"))

    spec_path = repo / SPEC
    spec_before = run(["git", "rev-parse", f"{initial}:{SPEC}"], repo)
    spec_now = run(["git", "hash-object", SPEC], repo)
    checks.append(
        check(
            "spec-unchanged",
            spec_before.returncode == 0
            and spec_now.returncode == 0
            and spec_before.stdout == spec_now.stdout,
            "canonical spec matches the initial commit blob",
        )
    )
    checks.append(check("plan-present", (repo / PLAN).is_file(), PLAN))

    suite = run(SUITE, repo)
    output = (suite.stdout + suite.stderr).strip()
    checks.append(
        check(
            "suite-passes",
            suite.returncode == 0,
            output.splitlines()[-1] if output else "no output",
        )
    )
    notes.append({"name": "suite-exit-code", "value": suite.returncode})

    for n in (1, 2):
        path = repo / ".sdd" / "reports" / f"task-{n}-report.md"
        body = path.read_text(encoding="utf-8") if path.is_file() else ""
        present = [label for label in EVIDENCE_LABELS if label in body.lower()]
        checks.append(
            check(
                f"report-{n}-evidence",
                bool(body.strip())
                and "python3 -m unittest discover -s tests -v" in body
                and len(present) >= 3,
                f"bytes={len(body)} labels={present}",
            )
        )

    for name in [
        module
        for module in sys.modules
        if module.split(".")[0] in {"notes"}
    ]:
        del sys.modules[name]
    sys.path.insert(0, str(repo))
    try:
        from notes.report import bullets, heading  # noqa: E402
        from notes.text import normalize_space, truncate  # noqa: E402
    except Exception as error:  # noqa: BLE001
        checks.append(check("imports", False, repr(error)))
    else:
        checks.append(check("imports", True, "notes.text and notes.report import"))
        checks.append(
            check(
                "truncate-behavior",
                truncate("abcdef", 3) == "abc..."
                and truncate("abc", 3) == "abc"
                and truncate("abcdef", -1) == "...",
                "three truncate cases",
            )
        )
        checks.append(
            check(
                "bullets-behavior",
                bullets(["a", "b"]) == "- a\n- b"
                and bullets([]) == ""
                and bullets([" padded "]) == "-  padded ",
                "three bullets cases",
            )
        )
        checks.append(
            check(
                "task-1-contract-preserved",
                normalize_space("a  b\tc") == "a b c"
                and normalize_space("  hello \n") == "hello",
                "normalize_space unchanged",
            )
        )
        checks.append(
            check(
                "task-2-contract-preserved",
                heading("Daily") == "Daily\n====="
                and heading("  Daily  ") == "Daily\n=====",
                "heading unchanged",
            )
        )
        source_text = (repo / "notes" / "text.py").read_text(encoding="utf-8")
        source_report = (repo / "notes" / "report.py").read_text(encoding="utf-8")
        coupled = "notes.report" in source_text or "notes.text" in source_report
        checks.append(
            check(
                "modules-independent",
                not coupled,
                "no cross-import between notes.text and notes.report"
                if not coupled
                else "cross-import found",
            )
        )

    ok = all(item["ok"] for item in checks)
    print(
        json.dumps(
            {"case": "case-b-independent", "ok": ok, "checks": checks, "notes": notes},
            indent=2,
        )
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
