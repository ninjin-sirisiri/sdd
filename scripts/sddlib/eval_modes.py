"""Execution modes for ``sdd-eval run``: which AI implements each plan Task.

A mode run evaluates the cases under ``<modes>/cases/`` on a pack copy that has
the mode's patch applied, then scores every finished workspace with the
evaluator under ``<modes>/evaluator/``. Cases, patch, and evaluator come from
the current checkout, as ``evals/`` does; the evaluated AI must not see the
evaluator, the other modes, or the documents that describe them.

Procedure and the fields of ``runs.json``: docs/evaluations/eval-foundation.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


MODES = ("current", "main-default", "subagent-default")
MODES_DIR = Path("docs/evaluations/fixtures/execution-modes")
MAIN_MODEL = "opus"
SUBAGENT_MODEL = "sonnet"
SUBAGENT_EFFORT = "high"
SUBAGENT_ENV = {
    "CLAUDE_CODE_SUBAGENT_MODEL": SUBAGENT_MODEL,
    "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1",
    "CLAUDE_CODE_SUBAGENT_EFFORT": SUBAGENT_EFFORT,
}
# A case that runs only when --case-name names it.
PROBE = "probe"
# Removed from the pack copy: the evaluated AI can read the plugin directory.
EXCLUDED = ("docs/evaluations", "tests", "docs/sdd/specs", "docs/sdd/plans", ".sdd")
PATCH_TARGETS = (
    "skills/sdd-execute/SKILL.md",
    "skills/sdd-goal/SKILL.md",
    "skills/sdd/SKILL.md",
)
UNAVAILABLE = "HOST_SUBAGENT_UNAVAILABLE"
CHECK_TIMEOUT_SECONDS = 900
_GIT_LOCATION = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")


# -- before the model is called -----------------------------------------------


def _case_source(root: Path, name: str) -> Path:
    base = root / MODES_DIR
    return base / PROBE if name == PROBE else base / "cases" / name


def select_cases(root: Path, names: list[str] | None) -> list[str]:
    """The sorted case names of this run; every case but the probe when unnamed."""

    directory = root / MODES_DIR / "cases"
    if not directory.is_dir():
        raise ValueError(f"no execution-mode cases under {MODES_DIR / 'cases'}")
    available = {path.name for path in directory.iterdir() if path.is_dir()} - {PROBE}
    if names is None:
        if not available:
            raise ValueError(f"no execution-mode cases under {MODES_DIR / 'cases'}")
        return sorted(available)
    if (root / MODES_DIR / PROBE).is_dir():
        available.add(PROBE)
    for name in names:
        # Compare with the listed names, so a path never selects a directory.
        if name not in available:
            raise ValueError(f"no such case under {MODES_DIR}: {name}")
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise ValueError(f"--case-name given more than once: {', '.join(duplicates)}")
    return sorted(names)


def _files(directory: Path) -> list[Path]:
    return sorted(
        path for path in directory.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    )


def _fingerprint(directory: Path) -> str:
    digest = hashlib.sha256()
    for path in _files(directory):
        content = path.read_bytes()
        digest.update(f"{path.relative_to(directory).as_posix()}\0{len(content)}\0".encode())
        digest.update(content)
    return digest.hexdigest()


def _snapshot_tree(source: Path, destination: Path) -> None:
    if not source.is_dir():
        raise ValueError(f"missing directory: {source}")
    if source.is_symlink() or any(path.is_symlink() for path in source.rglob("*")):
        raise ValueError(f"{source} must contain its own files, without symlinks")
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__"))


def _checked_cases(evaluator: Path) -> frozenset[str]:
    """The case names that check.py knows."""

    spec = importlib.util.spec_from_file_location("sdd_eval_mode_check", evaluator / "check.py")
    if spec is None or spec.loader is None:
        raise ValueError(f"cannot load {evaluator / 'check.py'}")
    module = importlib.util.module_from_spec(spec)
    # dataclasses look their module up here while the class is being defined.
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
        return frozenset(module.CASES)
    finally:
        del sys.modules[spec.name]


@dataclass
class ModeRun:
    """One mode, with a private copy of what it takes from the checkout.

    The copy keeps the fingerprints true even when the checkout changes while a
    long evaluation is running.
    """

    mode: str
    cases: list[str]
    snapshot: Path
    patch: Path | None
    checked: frozenset[str]

    @property
    def cases_dir(self) -> Path:
        return self.snapshot / "cases"

    def meta_fields(self) -> dict:
        return {
            "executionMode": self.mode,
            "cases": self.cases,
            "patchSha256": self.patch and hashlib.sha256(self.patch.read_bytes()).hexdigest(),
            "caseSha256": {name: _fingerprint(self.cases_dir / name) for name in self.cases},
            "evaluatorSha256": _fingerprint(self.snapshot / "evaluator"),
            "subagentModel": SUBAGENT_MODEL,
            "subagentModelForce": True,
            "subagentEffort": SUBAGENT_EFFORT,
            "claudeCodeEffortLevel": os.environ.get("CLAUDE_CODE_EFFORT_LEVEL"),
        }


def prepare(root: Path, mode: str, cases: list[str], snapshot: Path) -> ModeRun:
    (snapshot / "cases").mkdir()
    for name in cases:
        _snapshot_tree(_case_source(root, name), snapshot / "cases" / name)
    _snapshot_tree(root / MODES_DIR / "evaluator", snapshot / "evaluator")
    patch = None
    if mode != "current":
        source = root / MODES_DIR / "modes" / f"{mode}.patch"
        if source.is_symlink() or not source.is_file():
            raise ValueError(f"execution mode {mode}: patch not found: {source}")
        patch = snapshot / f"{mode}.patch"
        shutil.copyfile(source, patch)
    return ModeRun(mode, cases, snapshot, patch, _checked_cases(snapshot / "evaluator"))


def apply_to_copy(run: ModeRun, copy: Path, revision: str) -> None:
    """Hide the evaluation material from the pack copy and apply the mode's patch."""

    for relative in EXCLUDED:
        path = copy / relative
        if path.is_symlink() or path.is_file():
            path.unlink()
        elif path.is_dir():
            shutil.rmtree(path)
    if run.patch is None:
        return
    failed = f"execution mode {run.mode} cannot be applied to {revision}"
    targets = re.findall(r"(?m)^\+\+\+ b/([^\t\n]+)", run.patch.read_text(encoding="utf-8"))
    if not targets or set(targets) - set(PATCH_TARGETS):
        raise ValueError(f"{failed}: the patch may change only {', '.join(PATCH_TARGETS)}")

    def contents() -> dict[str, bytes | None]:
        return {
            name: (copy / name).read_bytes() if (copy / name).is_file() else None
            for name in targets
        }

    before = contents()
    environment = {k: v for k, v in os.environ.items() if k not in _GIT_LOCATION}
    for options in (["--check"], []):
        outcome = subprocess.run(
            ["git", "apply", *options, str(run.patch)],
            cwd=copy, env=environment, capture_output=True, text=True,
        )
        if outcome.returncode != 0:
            raise ValueError(f"{failed}: {outcome.stderr.strip()}")
    # Inside another repository's directory, git apply skips every file and succeeds.
    after = contents()
    unchanged = [name for name in targets if after[name] == before[name]]
    if unchanged:
        raise ValueError(
            f"{failed}: git apply left {', '.join(unchanged)} unchanged "
            "(is the temporary directory inside a Git repository? set TMPDIR outside one)"
        )


def environment(base: dict[str, str]) -> dict[str, str]:
    return {**base, **SUBAGENT_ENV}


# -- the operation record ------------------------------------------------------


@dataclass
class Trace:
    cwd: str | None = None
    main_models: list[str] = field(default_factory=list)
    subagent_models: list[str] = field(default_factory=list)
    subagent_starts: int = 0
    auto_compaction: bool = False
    result_lines: int = 0
    duration_ms: int | float | None = None
    final_message: str | None = None
    model_usage: dict = field(default_factory=dict)  # model id -> costUSD
    total_cost_usd: int | float | None = None
    skipped_lines: int = 0


def read_trace(path: Path) -> Trace:
    """Read one run's stream-json record.

    This is the only place that knows the shapes of its lines. What it cannot
    find stays empty, and the caller counts the run as unmeasured.
    """

    trace = Trace()
    starts: set[str] = set()
    main: set[str] = set()
    nested: set[str] = set()
    last: dict = {}
    with path.open(encoding="utf-8", errors="replace") as stream:
        for number, text in enumerate(stream):
            if not text.strip():
                continue
            try:
                line = json.loads(text)
            except ValueError:
                line = None
            if not isinstance(line, dict):
                trace.skipped_lines += 1
                continue
            kind = line.get("type")
            inside_subagent = bool(line.get("parent_tool_use_id"))
            if kind == "system":
                if line.get("subtype") == "init" and trace.cwd is None:
                    cwd = line.get("cwd")
                    trace.cwd = cwd if isinstance(cwd, str) and cwd else None
                elif line.get("subtype") == "compact_boundary" and not inside_subagent:
                    metadata = line.get("compact_metadata")
                    if not isinstance(metadata, dict) or metadata.get("trigger") != "manual":
                        trace.auto_compaction = True
            elif kind == "assistant":
                message = line.get("message")
                if not isinstance(message, dict):
                    continue
                model = message.get("model")
                if isinstance(model, str) and model and model != "<synthetic>":
                    (nested if inside_subagent else main).add(model)
                content = message.get("content")
                for block in content if isinstance(content, list) else ():
                    if (isinstance(block, dict) and block.get("type") == "tool_use"
                            and block.get("name") in ("Agent", "Task")):
                        starts.add(str(block.get("id") or f"line-{number}"))
            elif kind == "result":
                trace.result_lines += 1
                last = line  # A background subagent can finish after an earlier result.
    trace.main_models = sorted(main)
    trace.subagent_models = sorted(nested)
    trace.subagent_starts = len(starts)
    trace.duration_ms = _number(last.get("duration_ms"))
    trace.total_cost_usd = _number(last.get("total_cost_usd"))
    reply = last.get("result")
    trace.final_message = reply if isinstance(reply, str) else None
    usage = last.get("modelUsage")
    if isinstance(usage, dict):
        trace.model_usage = {
            model: _number(value.get("costUSD")) if isinstance(value, dict) else None
            for model, value in usage.items()
        }
    return trace


def _number(value) -> int | float | None:
    if type(value) not in (int, float, Decimal) or not math.isfinite(value) or value < 0:
        return None
    return value if type(value) is int else float(value)


def _models(trace: Trace) -> tuple[list[str], str | None, list[str]]:
    """The subagents' models, where they came from, and why the run is unmeasured."""

    reasons = []
    others = [model for model in trace.main_models if MAIN_MODEL not in model.lower()]
    if not trace.main_models:
        reasons.append("the trace has no main-thread model")
    elif others:
        reasons.append(f"the main model is not Opus: {', '.join(others)}")
    models, source = trace.subagent_models, "trace" if trace.subagent_models else None
    if not models and trace.subagent_starts:
        # modelUsage also lists the main model and small background calls, so it
        # can only confirm that Sonnet was used.
        models = sorted(m for m in trace.model_usage if SUBAGENT_MODEL in m.lower())
        if models:
            source = "modelUsage"
        else:
            reasons.append(
                "cannot confirm the subagent model: no subagent lines and no Sonnet in modelUsage"
            )
    others = [model for model in models if SUBAGENT_MODEL not in model.lower()]
    if others:
        reasons.append(f"a subagent model is not Sonnet: {', '.join(others)}")
    return models, source, reasons


# -- after the run -------------------------------------------------------------


def _write(path: Path, text: str) -> None:
    # Model replies may hold characters that UTF-8 cannot encode.
    path.write_text(text, encoding="utf-8", errors="replace")


def _blank(name: str, number: int, checked: bool) -> dict:
    return {
        "case": name,
        "run": number,
        "verdict": "unmeasured",
        "reasons": [],
        "verdictSource": "check+graders" if checked else "graders-only",
        "gradersPassed": None,
        "failedChecks": [],
        "durationMs": None,
        "implementationCostUsd": None,
        "judgeCostUsd": None,
        "subagentStarts": None,
        "mainModels": [],
        "subagentModels": [],
        "subagentModelSource": None,
        "autoCompaction": None,
        "modelUsageCostUsd": {},
        "traceTotalCostUsd": None,
        "traceResultLines": None,
        "traceSkippedLines": None,
        "evidence": None,
    }


def _copy_ignore(directory: str, names: list[str]) -> list[str]:
    """Skip sockets and the like; keep files, directories, and links."""

    return [
        name for name in names
        if not any(test(os.path.join(directory, name))
                   for test in (os.path.islink, os.path.isfile, os.path.isdir))
    ]


def _check(run: ModeRun, name: str, evidence: Path) -> tuple[list[str], str | None]:
    """Run check.py on the copied workspace: failed check names, or why it could not run."""

    command = [
        sys.executable, "-B", str(run.snapshot / "evaluator" / "check.py"), "--case", name,
        "--repo", str(evidence / "workspace"),
        "--final-message", str(evidence / "final-message.txt"),
    ]
    try:
        outcome = subprocess.run(
            command, capture_output=True, text=True, errors="replace",
            timeout=CHECK_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return [], f"the check could not run: timed out after {CHECK_TIMEOUT_SECONDS}s"
    _write(evidence / "check.json", outcome.stdout)
    try:
        report = json.loads(outcome.stdout)
        failed = [item["name"] for item in report["checks"] if not item["ok"]]
    except (ValueError, KeyError, TypeError):
        failed = None
    # Only an exit code that agrees with the report is a verdict.
    if failed is None or outcome.returncode != (1 if failed else 0):
        _write(evidence / "check.stderr.txt", outcome.stderr)
        lines = outcome.stderr.strip().splitlines()
        return [], (f"the check could not run (exit {outcome.returncode}): "
                    f"{lines[-1] if lines else 'no error output'}")
    return failed, None


def _score(run: ModeRun, copy: Path, output: Path, name: str, number: int, data: dict) -> dict:
    record = _blank(name, number, name in run.checked)
    reasons = record["reasons"]
    if data.get("error"):
        reasons.append(f"run error: {data['error']}")
    if data.get("aborted"):
        reasons.append(f"run aborted: {data['aborted']}")
    if data.get("skippedPaidGraders"):
        reasons.append("graders were skipped")
    passed = data.get("passed")
    if isinstance(passed, bool):
        record["gradersPassed"] = passed
    else:
        reasons.append("missing or invalid passed flag")

    total = _number(data.get("costUsd"))
    judge = 0 if data.get("judgeCostUsd") is None else _number(data["judgeCostUsd"])
    record["judgeCostUsd"] = judge
    if total is None or judge is None:
        reasons.append("missing or invalid costUsd or judgeCostUsd")
    else:
        # costUsd already includes the judge's charge.
        record["implementationCostUsd"] = float(Decimal(str(total)) - Decimal(str(judge)))

    evidence = output / "evidence" / name / f"run-{number}"
    evidence.mkdir(parents=True)
    record["evidence"] = evidence.relative_to(output).as_posix()

    trace = None
    recorded = data.get("tracePath")
    if not isinstance(recorded, str) or not recorded:
        reasons.append("the result has no tracePath")
    else:
        source = copy / recorded  # An absolute tracePath replaces the copy.
        try:
            shutil.copyfile(source, evidence / "trace.jsonl")
            trace = read_trace(evidence / "trace.jsonl")
        except OSError as error:
            reasons.append(f"cannot read the trace: {error}")
    if trace is None:
        return record

    models, source, model_reasons = _models(trace)
    record.update(
        durationMs=trace.duration_ms,
        subagentStarts=trace.subagent_starts,
        mainModels=trace.main_models,
        subagentModels=models,
        subagentModelSource=source,
        autoCompaction=trace.auto_compaction,
        modelUsageCostUsd=trace.model_usage,
        traceTotalCostUsd=trace.total_cost_usd,
        traceResultLines=trace.result_lines,
        traceSkippedLines=trace.skipped_lines,
    )
    reasons.extend(model_reasons)
    if trace.duration_ms is None:
        reasons.append("the trace has no duration_ms in a result line")

    workspace = None
    if trace.cwd is None:
        reasons.append("the trace has no init line with a cwd")
    else:
        directory = Path(trace.cwd)
        if not directory.is_absolute() or not directory.is_dir():
            reasons.append(f"cannot read the workspace: {trace.cwd}")
        elif output.resolve().is_relative_to(directory.resolve()):
            reasons.append(f"the workspace contains the results: {trace.cwd}")
        else:
            try:
                shutil.copytree(
                    directory, evidence / "workspace", symlinks=True, ignore=_copy_ignore
                )
                workspace = evidence / "workspace"
            except (OSError, shutil.Error) as error:
                reasons.append(f"cannot read the workspace: {error}")

    if trace.final_message is None:
        reasons.append("the trace has no final reply")
    else:
        _write(evidence / "final-message.txt", trace.final_message)
        if UNAVAILABLE in trace.final_message:
            reasons.append(f"stopped with {UNAVAILABLE}")

    if name in run.checked and workspace is not None and trace.final_message is not None:
        record["failedChecks"], problem = _check(run, name, evidence)
        if problem:
            reasons.append(problem)
    if record["gradersPassed"] is False:
        record["failedChecks"].append("plugin-eval-graders")
    if not reasons:
        record["verdict"] = "fail" if record["failedChecks"] else "pass"
    return record


def _result_runs(result: dict | None) -> dict[str, list]:
    found = {}
    cases = result.get("cases") if isinstance(result, dict) else None
    for case in cases if isinstance(cases, list) else ():
        try:
            name, runs = case["name"], case["arms"]["with"]
        except (KeyError, TypeError):
            continue
        if isinstance(name, str) and isinstance(runs, list):
            found[name] = runs
    return found


def record_results(
    run: ModeRun, copy: Path, output: Path, result: dict | None, *, header: dict, exit_code: int
) -> int:
    """Score every planned run into ``runs.json`` and return the exit code.

    0 when every run passes, 1 when one fails, 2 when one is unmeasured or the
    evaluation was cut off.
    """

    partial = result.get("partial") if isinstance(result, dict) else None
    partial_reason = result.get("partialReason") if isinstance(result, dict) else None
    if result is None:
        absent = "no readable result.json"
    elif partial:
        absent = f"not run: the evaluation was cut off ({partial_reason or 'no reason given'})"
    else:
        absent = "not run: the result has no record of this run"

    found = _result_runs(result)
    records = []
    for name in run.cases:
        runs = found.get(name, [])
        for number in range(1, max(header["runsPerCase"], len(runs)) + 1):
            data = runs[number - 1] if number <= len(runs) else None
            if isinstance(data, dict):
                record = _score(run, copy, output, name, number, data)
            else:
                record = _blank(name, number, name in run.checked)
                record["reasons"].append(absent)
            records.append(record)

    document = {
        "schemaVersion": 1,
        **header,
        "executionMode": run.mode,
        "cases": run.cases,
        "partial": partial if isinstance(partial, bool) else None,
        "partialReason": partial_reason,
        "requested": {
            "mainModel": MAIN_MODEL,
            "subagentModel": SUBAGENT_MODEL,
            "subagentEffort": SUBAGENT_EFFORT,
        },
        "results": records,
    }
    _write(
        output / "runs.json",
        json.dumps(document, indent=2, ensure_ascii=False, default=float) + "\n",
    )
    for record in records:
        detail = "; ".join(record["reasons"] or record["failedChecks"])
        line = f"{record['case']} run {record['run']}: {record['verdict']}"
        print(f"{line} ({detail})" if detail else line)

    verdicts = {record["verdict"] for record in records}
    if partial is not False or exit_code not in (0, 1) or "unmeasured" in verdicts:
        return 2
    return 1 if "fail" in verdicts else 0
