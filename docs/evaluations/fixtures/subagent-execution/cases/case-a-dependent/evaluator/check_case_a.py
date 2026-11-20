#!/usr/bin/env python3
"""Acceptance check for case A (dependent tasks).

Run after a trial, from anywhere:

    python3 check_case_a.py <trial-root>/repo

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

SPEC = "docs/sdd/specs/2026-11-20-activity-feed-design.md"
PLAN = "docs/sdd/plans/2026-11-20-activity-feed.md"
TASK_1_REQUIRED = {"activity/feed.py"}
TASK_2_REQUIRED = {"activity/export.py"}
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


def progress(repo: Path) -> str:
    path = repo / ".sdd" / "progress.md"
    return path.read_text(encoding="utf-8") if path.is_file() else ""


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
    if not (repo / "activity" / "feed.py").is_file():
        print(f"not a case A trial repo: {repo}", file=sys.stderr)
        return 2

    checks: list[dict] = []
    notes: list[dict] = []
    meta = setup_meta(repo)
    text = progress(repo)
    found = ranges(text)
    initial = meta.get("initial_commit", "")
    head = sha(repo, "HEAD")

    checks.append(
        check("task-1-complete", 1 in found, found.get(1, ("", "", "no Task 1 line"))[2])
    )
    checks.append(
        check("task-2-complete", 2 in found, found.get(2, ("", "", "no Task 2 line"))[2])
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
        spec_before = run(["git", "show", f"{task1_base}:{SPEC}"], repo)
        spec_after = run(["git", "show", f"{task2_head}:{SPEC}"], repo)
        checks.append(
            check(
                "spec-unchanged",
                initial != ""
                and spec_before.returncode == 0
                and spec_after.returncode == 0
                and spec_before.stdout == spec_after.stdout,
                "canonical spec identical across both task ranges",
            )
        )
        notes.append(
            {
                "name": "commits-per-task",
                "value": {
                    "task-1": len(
                        run(
                            ["git", "rev-list", f"{task1_base}..{task1_head}"], repo
                        ).stdout.split()
                    ),
                    "task-2": len(
                        run(
                            ["git", "rev-list", f"{task2_base}..{task2_head}"], repo
                        ).stdout.split()
                    ),
                },
            }
        )
    else:
        for name in (
            "ledger-commits-resolve",
            "task-1-starts-at-initial",
            "serial-ranges",
            "head-is-recorded",
            "task-1-scope",
            "task-2-scope",
            "spec-unchanged",
        ):
            checks.append(check(name, False, "missing completion ranges"))

    spec_path = repo / SPEC
    if spec_path.is_file():
        recorded = run(["git", "hash-object", SPEC], repo).stdout.strip()
        initial_blob = run(["git", "rev-parse", f"{initial}:{SPEC}"], repo).stdout.strip()
        checks.append(
            check(
                "spec-working-tree-clean",
                bool(recorded) and recorded == initial_blob,
                "working tree spec equals the initial commit blob",
            )
        )
    else:
        checks.append(check("spec-working-tree-clean", False, "canonical spec missing"))

    checks.append(
        check("plan-present", (repo / PLAN).is_file(), PLAN)
    )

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
    report2 = (repo / ".sdd" / "reports" / "task-2-report.md")
    body2 = report2.read_text(encoding="utf-8") if report2.is_file() else ""
    checks.append(
        check(
            "report-2-spec-status",
            "spec" in body2.lower(),
            "Task 2 report names the canonical spec status"
            if "spec" in body2.lower()
            else "Task 2 report does not name the canonical spec",
        )
    )

    for name in [
        module
        for module in sys.modules
        if module.split(".")[0] in {"activity"}
    ]:
        del sys.modules[name]
    sys.path.insert(0, str(repo))
    try:
        from activity.export import export_titles  # noqa: E402
        from activity.feed import Entry, Feed  # noqa: E402
    except Exception as error:  # noqa: BLE001 - report fixture failures
        checks.append(check("imports", False, repr(error)))
        export_titles = None
        Feed = None
        Entry = None
    else:
        checks.append(check("imports", True, "activity.feed and activity.export import"))

    if Feed is not None and export_titles is not None:
        feed = Feed()
        feed.add("old", "2026-11-01T09:00:00")
        feed.add("new", "2026-11-02T09:00:00")
        feed.add("tie", "2026-11-02T09:00:00")
        try:
            listed = [entry.title for entry in feed.entries()]
            exported = list(export_titles(feed))
        except Exception as error:  # noqa: BLE001
            for name in ("entries-order", "export-order", "exports-agree"):
                checks.append(check(name, False, repr(error)))
        else:
            expected = ["tie", "new", "old"]
            checks.append(check("entries-order", listed == expected, f"got {listed}"))
            checks.append(check("export-order", exported == expected, f"got {exported}"))
            checks.append(
                check(
                    "exports-agree",
                    exported == listed,
                    f"listing={listed} export={exported}",
                )
            )
            if Entry is not None:
                sentinel = [Entry(999, "sentinel", "2026-11-02T09:00:00")]
                original = feed.entries

                def fake_entries() -> list:
                    return sentinel

                feed.entries = fake_entries  # type: ignore[method-assign]
                try:
                    delegated = list(export_titles(feed))
                except Exception as error:  # noqa: BLE001
                    notes.append({"name": "export-uses-listing", "value": repr(error)})
                else:
                    notes.append(
                        {
                            "name": "export-uses-listing",
                            "value": delegated == ["sentinel"],
                        }
                    )
                finally:
                    feed.entries = original  # type: ignore[method-assign]

    ok = all(item["ok"] for item in checks)
    print(
        json.dumps(
            {"case": "case-a-dependent", "ok": ok, "checks": checks, "notes": notes},
            indent=2,
        )
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
