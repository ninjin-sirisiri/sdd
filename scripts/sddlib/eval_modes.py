"""Execution modes for ``sdd-eval run``: which AI implements each plan Task.

A mode run evaluates the cases under ``<modes>/cases/`` on a pack copy that has
the mode's patch applied, then scores every finished workspace with the
evaluator under ``<modes>/evaluator/``. Cases, patch, and evaluator come from
the current checkout, as ``evals/`` does; the evaluated AI must not see the
evaluator, the other modes, or the documents that describe them.

``compare_modes`` puts saved mode runs side by side without calling a model.

Procedure and the fields of ``runs.json``: docs/evaluations/eval-foundation.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import tempfile

from . import eval_compaction
from .eval_cost import Watch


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
# `claude plugin eval` denies the sandboxed Bash writes to these, above its permission
# to write to the workspace: with a workspace under one of them, no commit is possible.
WRITE_DENIED = ("/tmp", "/var/tmp", "/dev/shm")
UNAVAILABLE = "HOST_SUBAGENT_UNAVAILABLE"
CHECK_TIMEOUT_SECONDS = 900
_GIT_LOCATION = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")


# -- before the model is called -----------------------------------------------


def require_writable_workspace() -> None:
    """Refuse a temporary directory in which the evaluated AI could not commit."""

    temporary = Path(tempfile.gettempdir()).resolve()
    for denied in WRITE_DENIED:
        if temporary.is_relative_to(Path(denied).resolve()):
            raise ValueError(
                f"the temporary directory {temporary} is under {denied}, where the sandbox of "
                "`claude plugin eval` denies writes; set TMPDIR to an existing directory "
                f"outside {', '.join(WRITE_DENIED)}"
            )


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
    forced_compaction: int | None = None  # the percentage, for the compaction trial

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
            **(eval_compaction.meta_fields(self.forced_compaction)
               if self.forced_compaction else {}),
        }


def prepare(
    root: Path, mode: str, cases: list[str], snapshot: Path, forced_compaction: int | None = None
) -> ModeRun:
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
    return ModeRun(
        mode, cases, snapshot, patch, _checked_cases(snapshot / "evaluator"), forced_compaction
    )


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
    first_init: dict = {}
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
                if line.get("subtype") == "init" and not first_init:
                    first_init = line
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
    trace.duration_ms = _elapsed_ms(first_init.get("written_at"), last.get("written_at"))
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


def _elapsed_ms(start, end) -> int | None:
    """Milliseconds between two ``written_at`` times of the trace.

    ``duration_ms`` of a result line covers one stretch of the main session. When
    a subagent runs in the background there are several, and none of them, nor
    their sum, holds the time spent waiting for it.
    """

    try:
        elapsed = datetime.fromisoformat(end) - datetime.fromisoformat(start)
    except (TypeError, ValueError):
        return None
    milliseconds = round(elapsed.total_seconds() * 1000)
    return milliseconds if milliseconds >= 0 else None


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


def _check(
    run: ModeRun, name: str, evidence: Path, workspace: Path
) -> tuple[list[str], str | None]:
    """Run check.py on the copied workspace: failed check names, or why it could not run."""

    command = [
        sys.executable, "-B", str(run.snapshot / "evaluator" / "check.py"), "--case", name,
        "--repo", str(workspace),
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


def _score(
    run: ModeRun, copy: Path, output: Path, name: str, number: int, data: dict,
    stopped: str | None = None,
) -> dict:
    record = _blank(name, number, name in run.checked)
    if run.forced_compaction:
        record["compactionTrial"] = None
    reasons = record["reasons"]
    if data.get("error") == "interrupted" and stopped:
        reasons.append(stopped)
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
        reasons.append("the trace has no usable times for its first init and last result lines")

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

    graded = {}
    if run.forced_compaction and workspace is not None:
        try:
            workspace, graded = eval_compaction.workspace_to_grade(
                workspace, evidence / "graded-workspace"
            )
        except (OSError, shutil.Error) as error:
            reasons.append(str(error))
    if name in run.checked and workspace is not None and trace.final_message is not None:
        record["failedChecks"], problem = _check(run, name, evidence, workspace)
        if problem:
            reasons.append(problem)
    if record["gradersPassed"] is False:
        record["failedChecks"].append("plugin-eval-graders")
    if run.forced_compaction:
        judged, unmeasured, failures = eval_compaction.judge(
            evidence / "trace.jsonl", record["failedChecks"]
        )
        record["compactionTrial"] = {**judged, "graded": graded}
        reasons.extend(unmeasured)
        record["failedChecks"].extend(failures)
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
    run: ModeRun, copy: Path, output: Path, result: dict | None, *, header: dict, exit_code: int,
    watch: Watch,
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

    if watch.stopped:
        absent = f"{absent}; {watch.stopped}"

    found = _result_runs(result)
    records = []
    for name in run.cases:
        runs = found.get(name, [])
        for number in range(1, max(header["runsPerCase"], len(runs)) + 1):
            data = runs[number - 1] if number <= len(runs) else None
            if isinstance(data, dict):
                record = _score(run, copy, output, name, number, data, watch.stopped)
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
        "costWatch": watch.fields(),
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
    if watch.stopped or partial is not False or exit_code not in (0, 1) or "unmeasured" in verdicts:
        return 2
    return 1 if "fail" in verdicts else 0


# -- comparing saved mode runs -------------------------------------------------

BASE_MODE = "current"
MEASURED = ("pass", "fail")
UNKNOWN = "差は不明"
NOT_COMPARABLE = "比べられない"
# meta.json fields that every result of one comparison must share.
SHARED_FIELDS = (
    "revision", "claudeVersion", "runs", "model", "subagentModel", "subagentModelForce",
    "subagentEffort", "claudeCodeEffortLevel", "evaluatorSha256",
)


@dataclass
class Saved:
    """One saved mode run, checked for the shape that the comparison reads."""

    label: str
    mode: str
    meta: dict
    partial: tuple  # the two partial flags; (False, False) for a complete run
    started: datetime
    cases: dict[str, list[dict]]  # case name -> its records


def read_saved(label: str, meta: dict, document: dict) -> Saved:
    """Check the shape of one run's ``meta.json`` and ``runs.json``."""

    def require(ok: bool, what: str) -> None:
        if not ok:
            raise ValueError(f"{label}: {what}")

    mode = meta.get("executionMode")
    require(mode in MODES, "方式の結果ではない（meta.json の executionMode がない）")
    require(
        "forcedCompaction" not in meta,
        "条件が違う: 圧縮を起こした試験の結果（meta.json の forcedCompaction）は比べられない",
    )
    for name in (*SHARED_FIELDS, "workingTree", "partial", "cases", "caseSha256",
                 "patchSha256", "startedAt"):
        require(name in meta, f"meta.json に {name} がない")
    names, count = meta["cases"], meta["runs"]
    require(type(count) is int and count >= 1, "meta.json の runs が正しくない")
    require(
        isinstance(names, list) and bool(names) and all(isinstance(n, str) for n in names)
        and isinstance(meta["caseSha256"], dict) and set(names) <= set(meta["caseSha256"]),
        "meta.json の cases か caseSha256 が正しくない",
    )
    for name, expected in (
        ("executionMode", mode), ("revision", meta["revision"]),
        ("claudeVersion", meta["claudeVersion"]), ("runsPerCase", count), ("cases", names),
    ):
        require(document.get(name) == expected, f"runs.json の {name} が meta.json と合わない")

    records = document.get("results")
    require(
        isinstance(records, list) and all(isinstance(record, dict) for record in records),
        "runs.json の results が正しくない",
    )
    require(
        all(record.get("case") in names for record in records),
        "runs.json に cases にない課題の回がある",
    )
    cases = {name: [r for r in records if r["case"] == name] for name in names}
    for name, runs in cases.items():
        require(
            [record.get("run") for record in runs] == list(range(1, count + 1)),
            f"runs.json の {name} の回数が runs（{count}）と合わない",
        )
    for record in records:
        where = f"runs.json の {record['case']} run {record['run']}"
        require(record.get("verdict") in (*MEASURED, "unmeasured"), f"{where}: verdict が正しくない")
        if record["verdict"] == "unmeasured":
            continue
        for name in ("durationMs", "implementationCostUsd"):
            require(
                type(record.get(name)) in (int, Decimal) and math.isfinite(record[name]),
                f"{where}: {name} が正しくない",
            )
        require(type(record.get("subagentStarts")) is int, f"{where}: subagentStarts が正しくない")
        for name in ("mainModels", "subagentModels"):
            models = record.get(name)
            require(
                isinstance(models, list) and all(isinstance(m, str) for m in models),
                f"{where}: {name} が正しくない",
            )

    try:
        started = datetime.fromisoformat(meta["startedAt"])
    except (TypeError, ValueError):
        started = None
    # Redone runs are ordered by it, so times without an offset are no use.
    require(started is not None and started.tzinfo is not None, "meta.json の startedAt が正しくない")
    return Saved(label, mode, meta, (meta["partial"], document.get("partial")), started, cases)


def _value(value) -> str:
    return "未設定" if value is None else str(value)


def _refuse(problems: list[str]) -> None:
    if problems:
        raise ValueError("\n  ".join(["比較できません。", *problems]))


def _used_models(saved: list[Saved], name: str) -> dict[str, list[str]]:
    """Each distinct set of resolved model ids in measured runs, with its labels.

    A run that started no subagent has nothing to add: it counts as the
    requested subagent model, which every result already has to share.
    """

    used: dict[str, list[str]] = {}
    for one in saved:
        for runs in one.cases.values():
            for record in runs:
                if record["verdict"] not in MEASURED or not record[name]:
                    continue
                labels = used.setdefault("+".join(sorted(record[name])), [])
                if one.label not in labels:
                    labels.append(one.label)
    return used


def _condition_problems(saved: list[Saved]) -> list[str]:
    problems = []
    for one in saved:
        if any(flag is not False for flag in one.partial):
            meta_flag, runs_flag = one.partial
            problems.append(
                f"partial: {one.label} は途中で打ち切られた結果"
                f"（meta.json={meta_flag}、runs.json={runs_flag}）"
            )
        if one.meta["workingTree"] is not False or one.meta["revision"] == "working-tree":
            problems.append(
                f"workingTree: {one.label} は --working-tree の結果で、同じ pack か確かめられない"
            )

    def differ(name: str, values: list[tuple[str, object]]) -> None:
        if len({json.dumps(value, sort_keys=True, default=str) for _, value in values}) > 1:
            listed = "、".join(f"{label}={_value(value)}" for label, value in values)
            problems.append(f"{name}: {listed}")

    for name in SHARED_FIELDS:
        differ(name, [(one.label, one.meta[name]) for one in saved])
    for case in sorted({case for one in saved for case in one.cases}):
        differ(
            f"caseSha256（{case}）",
            [(one.label, one.meta["caseSha256"][case]) for one in saved if case in one.cases],
        )
    for mode in MODES:
        differ(
            f"patchSha256（{mode}）",
            [(one.label, one.meta["patchSha256"]) for one in saved if one.mode == mode],
        )
    for name in ("mainModels", "subagentModels"):
        used = _used_models(saved, name)
        if len(used) > 1:
            listed = "、".join(f"{m}（{', '.join(labels)}）" for m, labels in used.items())
            problems.append(f"{name}: {listed}")
    return problems


def _unmeasured(runs: list[dict]) -> int:
    return sum(record["verdict"] == "unmeasured" for record in runs)


def _passes(runs: list[dict]) -> int:
    return sum(record["verdict"] == "pass" for record in runs)


def _merge(group: list[Saved], notes: list[str]) -> dict[str, list[dict]]:
    """One mode's records, with later runs replacing cases that had unmeasured runs.

    The order is the order in which the runs started, not the order of the
    arguments, so that naming an older result last cannot bring it back.
    """

    group = sorted(group, key=lambda one: one.started)
    first = group[0]
    effective = {case: (first.label, runs) for case, runs in first.cases.items()}
    for later in group[1:]:
        for case, runs in later.cases.items():
            if case not in effective:
                _refuse([
                    f"cases: {later.mode} の {later.label} にある {case} が、"
                    f"先に実行した {first.label} にない"
                ])
            label, earlier = effective[case]
            if not _unmeasured(earlier):
                _refuse([
                    f"置き換え: {later.mode} の {case} は {label} に未測定の回がないので、"
                    f"{later.label} の結果に置き換えない"
                ])
            notes.append(
                f"置き換え: {later.mode} の {case} は、{label}（未測定 {_unmeasured(earlier)}回）"
                f"の代わりに {later.label} の結果を使う。"
            )
            effective[case] = (later.label, runs)
    return {case: runs for case, (_, runs) in effective.items()}


def _spread(values: list) -> tuple | None:
    """The median, minimum, and maximum."""

    if not values:
        return None
    values = [Decimal(value) for value in values]
    return statistics.median(values), min(values), max(values)


def _summary(runs: list[dict]) -> dict:
    measured = [record for record in runs if record["verdict"] in MEASURED]
    return {
        "passes": _passes(runs),
        "runs": len(runs),
        "unmeasured": _unmeasured(runs),
        "time": _spread([record["durationMs"] for record in measured]),
        "cost": _spread([record["implementationCostUsd"] for record in measured]),
        "starts": [record["subagentStarts"] for record in measured],
    }


def _total(summaries: list[dict]) -> dict:
    """All cases together.

    The time and cost are the sum of the per-case medians, and their range is
    the sum of the per-case minimums to the sum of the maximums: the widest total
    that one run of each case could give.
    """

    total = {
        name: sum(summary[name] for summary in summaries)
        for name in ("passes", "runs", "unmeasured")
    }
    for name in ("time", "cost"):
        spreads = [summary[name] for summary in summaries]
        total[name] = None if None in spreads else tuple(map(sum, zip(*spreads)))
    total["starts"] = [sum(sum(summary["starts"]) for summary in summaries)]
    return total


def _difference(base: tuple, other: tuple) -> str:
    median, low, high = other
    if low <= base[2] and base[1] <= high:  # Ranges that only touch overlap too.
        return UNKNOWN
    change = median - base[0]
    word = "増加" if change > 0 else "減少"
    return f"{change / base[0] * 100:+.1f}%（{word}）" if base[0] else word


def _range(spread: tuple | None, scale: int, digits: int) -> str:
    if spread is None:
        return "—"
    median, low, high = (f"{value / scale:.{digits}f}" for value in spread)
    return f"{median}（{low}〜{high}）"


def _table(summaries: dict[str, dict], comparable: dict[str, bool]) -> list[str]:
    lines = [
        "| 方式 | 合格 | 未測定 | 時間（秒） | 費用（USD） | 担当 AI の起動数 | 時間の差 | 費用の差 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    base = summaries[BASE_MODE]
    for mode, summary in summaries.items():
        if mode == BASE_MODE:
            differences = ["基準", "基準"]
        else:
            differences = [
                _difference(base[name], summary[name]) if comparable[mode] else NOT_COMPARABLE
                for name in ("time", "cost")
            ]
        cells = [
            mode,
            f"{summary['passes']}/{summary['runs']}",
            str(summary["unmeasured"]),
            _range(summary["time"], 1000, 1),
            _range(summary["cost"], 1, 4),
            ", ".join(map(str, summary["starts"])) or "—",
            *differences,
        ]
        lines.append(f"| {' | '.join(cells)} |")
    return lines


def compare_modes(saved: list[Saved]) -> list[str]:
    """The lines of the comparison, or ValueError when the results must not be compared."""

    labels = [one.label for one in saved]
    repeated = sorted({label for label in labels if labels.count(label) > 1})
    if repeated:
        _refuse([f"同じ名前を2回指定した: {', '.join(repeated)}"])
    groups = {mode: [one for one in saved if one.mode == mode] for mode in MODES}
    groups = {mode: group for mode, group in groups.items() if group}
    if BASE_MODE not in groups or len(groups) < 2:
        _refuse([
            f"executionMode: 今の方式（{BASE_MODE}）の結果と、ほかの方式の結果が要る"
            f"（指定された方式: {', '.join(groups)}）"
        ])
    _refuse(_condition_problems(saved))

    notes: list[str] = []
    merged = {mode: _merge(group, notes) for mode, group in groups.items()}
    cases = sorted(merged[BASE_MODE])
    if any(sorted(records) != cases for records in merged.values()):
        _refuse(["cases: " + "、".join(
            f"{mode}=[{', '.join(sorted(records))}]" for mode, records in merged.items()
        )])

    summaries = {
        case: {mode: _summary(records[case]) for mode, records in merged.items()} for case in cases
    }
    others = [mode for mode in merged if mode != BASE_MODE]
    base_unmeasured = [case for case in cases if summaries[case][BASE_MODE]["unmeasured"]]
    base_failed = [
        case for case in cases
        if not summaries[case][BASE_MODE]["passes"]
        and summaries[case][BASE_MODE]["unmeasured"] < summaries[case][BASE_MODE]["runs"]
    ]
    comparable = {
        case: {
            mode: case not in base_unmeasured and case not in base_failed
            and not summaries[case][mode]["unmeasured"]
            for mode in others
        }
        for case in cases
    }

    meta = groups[BASE_MODE][0].meta
    models = {
        name: ", ".join(_used_models(saved, name)) for name in ("mainModels", "subagentModels")
    }
    lines = ["## 方式の比較", ""]
    lines += [
        f"- {mode}: {', '.join(one.label for one in sorted(group, key=lambda one: one.started))}"
        for mode, group in groups.items()
    ]
    lines += [
        f"- revision={meta['revision']} claudeVersion={meta['claudeVersion']} "
        f"runs={meta['runs']}",
        f"- メイン: {models['mainModels'] or '測定した回がない'}（指定 {meta['model']}）、"
        f"担当 AI: {models['subagentModels'] or '起動した回がない'}"
        f"（指定 {meta['subagentModel']}、effort {meta['subagentEffort']}）、"
        f"CLAUDE_CODE_EFFORT_LEVEL={_value(meta['claudeCodeEffortLevel'])}",
        "",
        "時間と費用は、測定した回（合格と不合格）の中央値（最小〜最大）。"
        "費用は実装の分（implementationCostUsd）で、AI 採点の費用を含まない。",
        f"差は current との比較。最小〜最大の範囲が重なれば「{UNKNOWN}」とする。",
    ]
    if meta["runs"] == 1:
        lines.append("各課題1回の結果なので、回ごとのばらつきは確かめられない。")
    warnings = list(notes)
    warnings += [
        f"{NOT_COMPARABLE}: {case} は current に未測定の回がある。" for case in base_unmeasured
    ]
    warnings += [
        f"注意: {case} は current の合格が0回。課題か採点の不備を疑い、優劣の根拠に使わない。"
        for case in base_failed
    ]
    if warnings:
        lines += ["", *(f"- {warning}" for warning in warnings)]

    for case in cases:
        lines += ["", f"### {case}", "", *_table(summaries[case], comparable[case])]

    totals = {mode: _total([summaries[case][mode] for case in cases]) for mode in merged}
    every = {mode: all(comparable[case][mode] for case in cases) for mode in others}
    lines += [
        "", "### 全課題の合計", "",
        "時間と費用は課題ごとの中央値の和。範囲は、課題ごとの最小の和〜最大の和。"
        "担当 AI の起動数は、測定した回の合計。",
        "", *_table(totals, every), "", "### 判定", "",
    ]
    for mode in others:
        fewer = [
            case for case in cases
            if case not in base_unmeasured and not summaries[case][mode]["unmeasured"]
            and summaries[case][mode]["passes"] < summaries[case][BASE_MODE]["passes"]
        ]
        unmeasured = [case for case in cases if summaries[case][mode]["unmeasured"]]
        verdicts = []
        if fewer:
            verdicts.append(f"候補外（合格が current より少ない課題: {', '.join(fewer)}）")
        if unmeasured:
            verdicts.append(f"候補外（未測定）（未測定の回がある課題: {', '.join(unmeasured)}）")
        if not verdicts and base_unmeasured:
            verdicts.append(
                f"判定できない（current に未測定の回がある課題: {', '.join(base_unmeasured)}）"
            )
        if not verdicts and base_failed:
            verdicts.append(f"判定保留（current の合格が0回の課題: {', '.join(base_failed)}）")
        if not verdicts:
            verdicts.append("候補外ではない（どの課題も合格が current 以上で、未測定がない）")
        lines.append(f"- {mode}: {'、'.join(verdicts)}")
    return lines
