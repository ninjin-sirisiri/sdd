from __future__ import annotations

from pathlib import Path
import sys

from sddlib.md import extract_task, unclosed_fence_line


class UnclosedFenceError(Exception):
    def __init__(self, line: int) -> None:
        super().__init__(line)
        self.line = line


def write_brief(plan_path: Path, n: int, *, cwd: Path) -> Path:
    plan_text = plan_path.read_text(encoding="utf-8")
    line = unclosed_fence_line(plan_text)
    if line is not None:
        raise UnclosedFenceError(line)
    text = extract_task(plan_text, n)
    if text is None:
        raise FileNotFoundError(n)
    out = cwd / ".sdd" / "briefs" / f"task-{n}-brief.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print("usage: task-brief PLAN_FILE N", file=sys.stderr)
        return 2
    plan = Path(args[0])
    if not plan.is_file():
        plan = Path.cwd() / args[0]
    if not plan.is_file():
        print(f"no such plan file: {args[0]}", file=sys.stderr)
        return 2
    try:
        n = int(args[1])
    except ValueError:
        print("usage: task-brief PLAN_FILE N", file=sys.stderr)
        return 2
    try:
        out = write_brief(plan, n, cwd=Path.cwd())
    except FileNotFoundError:
        print(f"task {n} not found in {plan}", file=sys.stderr)
        return 3
    except UnclosedFenceError as exc:
        print(f"unclosed code fence in {plan}: opened at line {exc.line}", file=sys.stderr)
        return 3
    print(out)
    return 0
