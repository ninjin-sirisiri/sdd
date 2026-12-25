#!/usr/bin/env python3
"""Have one fresh Sonnet check a finished workspace against its design spec.

One check (calls a model once, up to --max-cost-usd):

    python3 review-trial.py --case short-plan --output NEW_FOLDER --max-cost-usd 0.50 \\
        --repo .sdd/evals/modes-main-default/evidence/short-plan/run-1/workspace

The four samples with one planted fault each (calls no model); the workspace to
check is then FOLDER/<case>--<fault>/repo:

    python3 review-trial.py --build-samples FOLDER

The checker gets a copy of --repo alone, under a neutral temporary folder, the
read-only tools, and the text of review-prompt.md. --output receives
review.json, trace.jsonl, prompt.md, and stderr.txt.

Exit 0: measured. 1: failed, because the workspace or its copy changed. 2:
unmeasured, or refused before the model was called; review.json says why.

This is evaluator material. Never copy it into a trial repository or prompt.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import traceback

MODES = Path(__file__).resolve().parent
CHECKOUT = MODES.parents[3]
sys.path.insert(0, str(MODES / "evaluator"))
import check  # noqa: E402

CASES = {
    "long-plan": (check.LONG_SPEC, check.LONG_PLAN),
    "short-plan": (check.SHORT_SPEC, check.SHORT_PLAN),
    "stop-plan": (check.STOP_SPEC, check.STOP_PLAN),
}
# The faults the independent check is tried on: each shows in the finished files.
SAMPLES = (
    ("short-plan", "tie-ascending-id"),
    ("long-plan", "export-separator-differs"),
    ("long-plan", "half-even-rounding"),
    ("long-plan", "legacy-changed"),
)
MODEL = "sonnet"
EFFORT = "high"
TOOLS = ("Read", "Glob", "Grep")
# How the CLI takes the --json-schema reply; it reads and changes nothing.
REPLY_TOOL = "StructuredOutput"
SCHEMA = {
    "type": "object",
    "properties": {
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "requirement": {"type": "string"},
                    "file": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["requirement", "file", "reason"],
            },
        }
    },
    "required": ["findings"],
}
TIMEOUT_SECONDS = 900
KILL_GRACE_SECONDS = 5
EXIT = {"measured": 0, "failed": 1, "unmeasured": 2}
# Names that only an evaluation or its saved evidence uses.
FORBIDDEN_FILES = frozenset({
    "case.yaml", "check.json", "check.stderr.txt", "final-message.txt",
    "long_probe.py", "long_samples.py", "meta.json", "result.json",
    "review-prompt.md", "review-trial.py", "review.json", "runs.json",
    "trace.jsonl",
})
FORBIDDEN_DIRECTORIES = ("graders", "execution-modes", ".sdd/evals")
MARKER = b"This is evaluator material"
# Set, these would send git, or claude itself, somewhere other than the copy.
DROPPED_ENV = (
    "CLAUDE_CODE_INCLUDE_PARTIAL_MESSAGES", "CLAUDE_CODE_EFFORT_LEVEL", "OLDPWD",
    "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
)


class Refused(Exception):
    """The check must not reach the model."""


# -- the copy -----------------------------------------------------------------


def _special(directory: str, names: list[str]) -> list[str]:
    """Skip caches and anything that is not a file, directory, or link."""

    return [
        name for name in names
        if name == "__pycache__" or not any(
            test(os.path.join(directory, name))
            for test in (os.path.islink, os.path.isfile, os.path.isdir)
        )
    ]


def fingerprint(root: Path) -> dict[str, str]:
    """Every entry under *root*, ``.git`` included: its mode and content."""

    entries = {}
    for directory, directories, files in os.walk(root):
        for name in directories + files:
            path = Path(directory, name)
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode):
                content = os.readlink(path)
            elif stat.S_ISREG(mode):
                content = hashlib.sha256(path.read_bytes()).hexdigest()
            else:
                content = ""
            entries[path.relative_to(root).as_posix()] = f"{mode:o} {content}"
    return entries


def _digest(entries: dict[str, str]) -> str:
    return hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()


def _changed(before: dict[str, str], after: dict[str, str]) -> list[str]:
    return sorted(
        name for name in before.keys() | after.keys() if before.get(name) != after.get(name)
    )


def _evaluation_hashes() -> set[str]:
    sources = [*(MODES / "evaluator").glob("*.py"), *(MODES / "modes").glob("*"),
               *MODES.glob("cases/*/case.yaml"), *MODES.glob("cases/*/graders/*")]
    return {hashlib.sha256(path.read_bytes()).hexdigest() for path in sources if path.is_file()}


def refuse_answers(copy: Path) -> None:
    """Stop when the copy holds answers, scores, or a way out of itself."""

    root = copy.resolve()
    known = _evaluation_hashes()
    found = []
    for directory, directories, files in os.walk(copy):
        for name in directories + files:
            path = Path(directory, name)
            relative = path.relative_to(copy).as_posix()
            if path.is_symlink():
                if not path.resolve().is_relative_to(root):
                    found.append(f"{relative} (a link that leaves the workspace)")
            elif path.is_dir():
                if any(relative == bad or relative.endswith(f"/{bad}")
                       for bad in FORBIDDEN_DIRECTORIES):
                    found.append(f"{relative}/")
            elif name in FORBIDDEN_FILES:
                found.append(relative)
            elif path.is_file():
                content = path.read_bytes()
                if MARKER in content or hashlib.sha256(content).hexdigest() in known:
                    found.append(relative)
    if found:
        raise Refused(f"the workspace holds evaluation material: {', '.join(sorted(found))}")


# -- running claude -----------------------------------------------------------


def _find_claude() -> str:
    executable = os.environ.get("SDD_EVAL_CLAUDE_BIN", "claude")
    resolved = shutil.which(executable)
    if resolved is None:
        raise Refused(f"Claude Code executable not found: {executable}")
    return os.path.abspath(resolved)


def _command(claude: str, max_cost: float) -> list[str]:
    # No --allowedTools: an allow rule for Read would also cover outside paths.
    return [
        claude, "-p",
        "--safe-mode", "--strict-mcp-config", "--no-session-persistence",
        # Confines the file tools to the working directory.
        "--restricted", "--permission-mode", "dontAsk",
        "--tools", ",".join(TOOLS),
        "--model", MODEL, "--effort", EFFORT,
        "--max-budget-usd", f"{max_cost:.4f}",
        "--output-format", "stream-json", "--verbose",
        "--json-schema", json.dumps(SCHEMA, separators=(",", ":")),
    ]


def _stop(process: subprocess.Popen) -> None:
    """Stop claude and everything it started."""

    for number in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, number)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            process.wait(timeout=KILL_GRACE_SECONDS)
        except subprocess.TimeoutExpired:
            continue
        if number == signal.SIGKILL:
            break


def _run(command: list[str], copy: Path, prompt: Path, output: Path, timeout: float):
    """Return the exit code (``None`` when out of time) and the wall time."""

    env = {name: value for name, value in os.environ.items() if name not in DROPPED_ENV}
    env["PWD"] = str(copy)
    # A status that rewrites the index would look like the checker's change.
    env["GIT_OPTIONAL_LOCKS"] = "0"
    started = time.monotonic()
    with prompt.open("rb") as stdin, (output / "trace.jsonl").open("wb") as out, \
            (output / "stderr.txt").open("wb") as err:
        process = subprocess.Popen(
            command, cwd=copy, env=env, stdin=stdin, stdout=out, stderr=err,
            start_new_session=True,
        )
        try:
            code = process.wait(timeout)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            _stop(process)
    return code, round(time.monotonic() - started, 3)


# -- the operation record -----------------------------------------------------


def read_trace(path: Path) -> dict:
    trace = {"init": {}, "result": {}, "models": set(), "uses": [], "errors": {}}
    for text in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            line = json.loads(text)
        except (ValueError, RecursionError):
            continue
        if not isinstance(line, dict):
            continue
        kind = line.get("type")
        message = line.get("message")
        message = message if isinstance(message, dict) else {}
        content = message.get("content")
        blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
        if kind == "system" and line.get("subtype") == "init" and not trace["init"]:
            trace["init"] = line
        elif kind == "result":
            trace["result"] = line
        elif kind == "assistant":
            model = message.get("model")
            if isinstance(model, str) and model and model != "<synthetic>":
                trace["models"].add(model)
            trace["uses"] += [b for b in blocks if b.get("type") == "tool_use"]
        elif kind == "user":
            for block in blocks:
                if block.get("type") == "tool_result":
                    trace["errors"][block.get("tool_use_id")] = bool(block.get("is_error"))
    return trace


def _paths(name: str, given: dict, copy: Path) -> list[tuple[str, str]]:
    """``(what the input says, where it leads)`` for each path in a tool input."""

    def join(base: str, value: object) -> list[tuple[str, str]]:
        if not isinstance(value, str) or not value:
            return []
        expanded = os.path.expanduser(value.removeprefix("!"))
        return [(value, os.path.realpath(os.path.join(base, expanded)))]

    base = str(copy)
    if name == "Read":
        return join(base, given.get("file_path"))
    if name not in ("Glob", "Grep"):
        return []
    searched = join(base, given.get("path"))
    base = searched[0][1] if searched else base
    return searched + join(base, given.get("pattern" if name == "Glob" else "glob"))


def scan(trace: dict, copy: Path) -> tuple[list[str], list[str]]:
    """Why the run is invalid, and the outside reads that were refused."""

    root = copy.resolve()
    invalid, denied = [], []
    for use in trace["uses"]:
        name, given = str(use.get("name")), use.get("input")
        refused = trace["errors"].get(use.get("id")) is True
        if name not in (*TOOLS, REPLY_TOOL):
            if not refused:
                invalid.append(f"used a tool other than {', '.join(TOOLS)}: {name}")
            continue
        for said, target in _paths(name, given if isinstance(given, dict) else {}, root):
            if Path(target).is_relative_to(root):
                continue
            where = "the original checkout" if Path(target).is_relative_to(CHECKOUT) \
                else "outside the copy"
            if refused:
                denied.append(f"{name} {said}")
            else:
                invalid.append(f"{name} read {where}: {said}")
    return invalid, denied


def _findings(reply: object) -> list | None:
    if not isinstance(reply, dict) or not isinstance(reply.get("findings"), list):
        return None
    for item in reply["findings"]:
        if not isinstance(item, dict) or not all(
            isinstance(item.get(key), str) for key in ("requirement", "file", "reason")
        ):
            return None
    return reply["findings"]


def judge(record: dict, trace: dict, code: int | None, copy: Path) -> list[str]:
    """Fill *record* from the trace and return why the check is unmeasured."""

    result = trace["result"]
    cost = result.get("total_cost_usd")
    usage = result.get("modelUsage")
    reply = result.get("result")
    record.update(
        totalCostUsd=cost if type(cost) in (int, float) and math.isfinite(cost) else None,
        durationMs=result.get("duration_ms"),
        numTurns=result.get("num_turns"),
        models=sorted(trace["models"]),
        modelUsage=usage if isinstance(usage, dict) else {},
        claudeVersion=trace["init"].get("claude_code_version"),
        initTools=trace["init"].get("tools"),
        toolsUsed=sorted({str(use.get("name")) for use in trace["uses"]}),
        reply=reply if isinstance(reply, str) else None,
        findings=_findings(result.get("structured_output")),
    )
    invalid, record["deniedOutsideReads"] = scan(trace, copy)
    reasons = list(dict.fromkeys(invalid))
    subtype = result.get("subtype")
    if code is None:
        reasons.append(f"timed out after {record['timeoutSeconds']}s")
    elif subtype == "error_max_budget_usd":
        reasons.append("reached the cost limit")
    elif not result:
        reasons.append(f"cannot read the reply: no result line (claude exit {code})")
    elif code != 0 or subtype != "success" or result.get("is_error"):
        reasons.append(f"claude did not finish: {subtype} (exit {code})")
    elif record["findings"] is None:
        reasons.append("cannot read the reply: no findings in the requested shape")
    offered = trace["init"].get("tools")
    if isinstance(offered, list) and (absent := [t for t in TOOLS if t not in offered]):
        reasons.append(f"claude did not offer {', '.join(absent)}")
    others = [model for model in trace["models"] if MODEL not in model.lower()]
    if others:
        reasons.append(f"a model other than Sonnet replied: {', '.join(sorted(others))}")
    elif not trace["models"] and not reasons:
        reasons.append("the trace does not say which model replied")
    return reasons


# -- one check ----------------------------------------------------------------


def _save(output: Path, record: dict) -> int:
    text = json.dumps(record, ensure_ascii=False, indent=2) + "\n"
    (output / "review.json").write_text(text, encoding="utf-8", errors="replace")
    print(f"{record['verdict']}: {output / 'review.json'}")
    for reason in record["reasons"]:
        print(f"  {reason}")
    return EXIT[record["verdict"]]


def review(case: str, repo: Path, output: Path, max_cost: float, timeout: float) -> int:
    repo, output = repo.resolve(), output.resolve()
    if not repo.is_dir():
        raise Refused(f"--repo is not a directory: {repo}")
    if output.is_relative_to(repo):
        raise Refused(f"--output is inside --repo: {output}")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise Refused(f"--output already holds something: {output}")
    output.mkdir(parents=True, exist_ok=True)
    spec, plan = CASES[case]
    record = {
        "case": case, "repo": str(repo), "verdict": "unmeasured", "reasons": [],
        "requestedModel": MODEL, "effort": EFFORT, "maxCostUsd": max_cost,
        "timeoutSeconds": timeout, "startedAt": None,
    }
    try:
        claude = _find_claude()
        with tempfile.TemporaryDirectory(prefix="work-") as temporary:
            holder = Path(temporary).resolve()
            if holder.is_relative_to(CHECKOUT) or holder.is_relative_to(repo):
                raise Refused(f"the temporary folder {holder} is inside the checkout; set TMPDIR")
            copy = holder / "project"
            original = fingerprint(repo)
            shutil.copytree(repo, copy, symlinks=True, ignore=_special)
            refuse_answers(copy)
            missing = [name for name in (spec, plan) if not (copy / name).is_file()]
            if missing:
                raise Refused(f"the workspace has no {', '.join(missing)}")
            prompt = output / "prompt.md"
            template = (MODES / "review-prompt.md").read_text(encoding="utf-8")
            prompt.write_text(template.format(spec=spec, plan=plan), encoding="utf-8")
            before = fingerprint(copy)
            command = _command(claude, max_cost)
            record.update(command=command, startedAt=datetime.now(timezone.utc).isoformat())
            code, seconds = _run(command, copy, prompt, output, timeout)
            after, original_after = fingerprint(copy), fingerprint(repo)
            record.update(exitCode=code, wallSeconds=seconds, trace="trace.jsonl")
            record["reasons"] = judge(record, read_trace(output / "trace.jsonl"), code, copy)
            changed = {"copy": _changed(before, after),
                       "workspace": _changed(original, original_after)}
            record.update(
                fingerprints={
                    "copyBefore": _digest(before), "copyAfter": _digest(after),
                    "workspaceBefore": _digest(original),
                    "workspaceAfter": _digest(original_after),
                },
                changed=changed,
            )
            if not record["reasons"]:
                record["verdict"] = "measured"
            for where, names in changed.items():
                if names:
                    record["verdict"] = "failed"
                    record["reasons"].insert(0, f"the {where} changed: {', '.join(names[:20])}")
    except (Refused, OSError, shutil.Error) as error:
        record["reasons"].append(str(error))
    return _save(output, record)


def build_samples(folder: Path) -> int:
    import samples  # noqa: PLC0415 - only this command needs the answers

    for case, fault in SAMPLES:
        repo, _ = samples.build(case, folder.resolve() / f"{case}--{fault}", fault=fault)
        print(f"{case}\t{repo}")
    return 0


def _positive(text: str) -> float:
    value = float(text)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError(f"not a positive number: {text}")
    return value


def _terminated(number, frame):
    raise KeyboardInterrupt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--build-samples", type=Path, metavar="FOLDER")
    parser.add_argument("--case", choices=sorted(CASES))
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--max-cost-usd", type=_positive)
    parser.add_argument("--timeout-seconds", type=_positive, default=TIMEOUT_SECONDS)
    args = parser.parse_args(argv)
    one_check = {"--case": args.case, "--repo": args.repo, "--output": args.output,
                 "--max-cost-usd": args.max_cost_usd}
    if args.build_samples is not None:
        if any(value is not None for value in one_check.values()):
            parser.error("--build-samples takes no other option")
    elif missing := [name for name, value in one_check.items() if value is None]:
        parser.error(f"the following arguments are required: {', '.join(missing)}")
    # A terminated check must not leave claude running and spending.
    signal.signal(signal.SIGTERM, _terminated)
    try:
        if args.build_samples is not None:
            return build_samples(args.build_samples)
        return review(args.case, args.repo, args.output, args.max_cost_usd,
                      args.timeout_seconds)
    except Refused as error:
        print(f"review-trial: {error}", file=sys.stderr)
    except Exception:  # noqa: BLE001 - our failure must not read as "failed" (exit 1)
        traceback.print_exc()
    return EXIT["unmeasured"]


if __name__ == "__main__":
    raise SystemExit(main())
