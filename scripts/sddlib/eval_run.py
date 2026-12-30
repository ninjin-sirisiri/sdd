import argparse
from datetime import datetime, timezone
from decimal import Decimal
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile

from . import eval_compaction, eval_cost, eval_modes


MIN_VERSION = (2, 1, 269)
DEFAULT_MODEL = "claude-sonnet-5-5"
PACK_COPY = "<pack-copy>"
PLUGIN_MANIFEST = ".claude-plugin/plugin.json"
# Answers to eval cases. The evaluated agent can read the pack copy, so they stay out of it.
HIDDEN = (
    "docs/evaluations/fixtures/quint-misreading",
    "tests/test_quint_eval_cases.py",
    "docs/evaluations/quint-spec-check.md",  # The results name the scored rules.
)


def _label(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9._-]+", value) or value in (".", ".."):
        raise argparse.ArgumentTypeError("label must use letters, digits, '.', '_' or '-'")
    return value


def _positive_cost(value: str) -> str:
    if re.fullmatch(r"\+?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", value):
        amount = float(value)
        if math.isfinite(amount) and amount > 0:
            return value
    raise argparse.ArgumentTypeError("cost must be a positive finite amount in USD")


def _positive_runs(value: str) -> int:
    count = int(value)
    if count < 1:
        raise argparse.ArgumentTypeError("runs must be positive")
    return count


def _option_value(value: str) -> str:
    # These values are passed as separate arguments to another option parser.
    if not value or value.startswith("-"):
        raise argparse.ArgumentTypeError("must be nonempty and cannot start with '-'")
    return value


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sdd-eval", allow_abbrev=False)
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("run", allow_abbrev=False, help="evaluate a copy of this pack")
    run.add_argument("--label", type=_label, required=True)
    run.add_argument("--max-cost-usd", type=_positive_cost, required=True)
    source = run.add_mutually_exclusive_group()
    source.add_argument("--revision", default="HEAD")
    source.add_argument("--working-tree", action="store_true")
    run.add_argument("--runs", type=_positive_runs, default=3)
    run.add_argument("--model", type=_option_value, help=f"default: {DEFAULT_MODEL}")
    run.add_argument("--case", type=_option_value)
    run.add_argument("--case-name", type=_option_value, action="append")
    run.add_argument(
        "--auto-html", action="store_true",
        help="enable HTML auto authoring in each selected case's scaffold (pack copy only) "
        "and put the evaluating claude first on PATH",
    )
    run.add_argument(
        "--execution-mode", choices=eval_modes.MODES,
        help="compare who implements plan Tasks: run the execution-mode cases on a "
        "patched pack copy, main model opus and subagents sonnet",
    )
    run.add_argument(
        "--force-compaction", type=eval_compaction.percent, metavar="PERCENT",
        help="trial of resuming after compaction: compact at this percentage of a "
        f"{eval_compaction.WINDOW_TOKENS} token window; needs --execution-mode current and "
        f"--case-name {eval_compaction.CASE}",
    )
    run.add_argument("--keep-temp", action="store_true")
    run.add_argument("--dry-run", action="store_true")
    compare = commands.add_parser("compare", allow_abbrev=False, help="compare two saved evaluations")
    compare.add_argument("before", type=_label)
    compare.add_argument("after", type=_label)
    modes = commands.add_parser(
        "compare-modes", allow_abbrev=False,
        help="compare saved --execution-mode evaluations: one of mode current and at least "
        "one other; a later run of a mode replaces its cases that had unmeasured runs",
    )
    modes.add_argument("labels", type=_label, nargs="+", metavar="label")
    return parser


def _output_path(root: Path, label: str) -> Path:
    output = root / ".sdd" / "evals" / label
    for path in (output.parent.parent, output.parent, output):
        if path.is_symlink():
            raise ValueError(f"result path must not be a symlink: {path}")
    return output


def _claude_version(executable: str) -> str:
    result = subprocess.run(
        [executable, "--version"], check=True, capture_output=True, text=True
    )
    match = re.match(r"\s*(\d+)\.(\d+)\.(\d+)(?:\s|$)", result.stdout)
    if not match:
        raise ValueError(f"could not read Claude Code version: {result.stdout.strip()!r}")
    version = ".".join(match.groups())
    if tuple(map(int, match.groups())) < MIN_VERSION:
        minimum = ".".join(map(str, MIN_VERSION))
        raise ValueError(f"Claude Code {version} is too old; need {minimum} or later")
    return version


def _git_output(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


def _archive_members(archive: tarfile.TarFile, copy: Path):
    for member in archive:
        # The selected revision's eval definitions must never enter the copy.
        if member.name.split("/", 1)[0] == "evals":
            continue
        path = copy / member.name
        if not path.resolve().is_relative_to(copy):
            raise ValueError(f"archive path points outside the pack copy: {member.name}")
        if member.issym():
            target = Path(member.linkname)
            if target.is_absolute() or not (path.parent / target).resolve().is_relative_to(copy):
                raise ValueError(f"symlink points outside the pack copy: {member.name}")
        elif not (member.isfile() or member.isdir()):
            raise ValueError(f"unsupported archive member: {member.name}")
        yield member


def _copy_working_tree(root: Path, copy: Path) -> None:
    names = _git_output("ls-files", "-z", "-co", "--exclude-standard").split(b"\0")
    for name in dict.fromkeys(filter(None, names)):
        relative = Path(os.fsdecode(name))
        source = root / relative
        if relative.parts[0] == "evals" or source.parent.resolve() != source.parent:
            continue
        if source.is_symlink():
            if Path(os.readlink(source)).is_absolute() or not source.resolve().is_relative_to(root):
                raise ValueError(f"symlink points outside the pack copy: {relative}")
        elif not source.is_file():
            continue  # A tracked file may have been deleted from the working tree.
        target = copy / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target, follow_symlinks=False)


def _case_names(root: Path, args: argparse.Namespace) -> list[str] | None:
    names = args.case_name
    if names is None:
        return None
    if args.case is not None:
        raise ValueError("--case-name cannot be combined with --case")
    available = {path.name for path in (root / "evals").iterdir() if path.is_dir()}
    for name in names:
        # A name must be exactly one directory directly under evals/.
        if Path(name).name != name or name in (".", ".."):
            raise ValueError(f"--case-name must be a directory name under evals/: {name}")
        # Compare with the listed names so case-insensitive filesystems do not match.
        if name not in available:
            raise ValueError(f"no such eval case under evals/: {name}")
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise ValueError(f"--case-name given more than once: {', '.join(duplicates)}")
    return sorted(names)


def _case_directories(evals: Path, case_names: list[str] | None) -> list[Path]:
    """The case directories the copy will hold for these names (all when None)."""

    tops = [evals] if case_names is None else [evals / name for name in case_names]
    return sorted(
        {
            definition.parent
            for top in tops
            for pattern in ("case.yaml", "prompt.md")
            for definition in top.rglob(pattern)
        }
    )


def _require_scaffolds(root: Path, case_names: list[str] | None) -> None:
    # --auto-html turns the setting on from the scaffold, so a case without one
    # would silently run with auto authoring off.
    evals = root / "evals"
    missing = [
        case.relative_to(evals).as_posix()
        for case in _case_directories(evals, case_names)
        if not (case / "scaffold.sh").is_file()
    ]
    if missing:
        raise ValueError(
            "--auto-html needs a scaffold.sh in every selected case "
            f"(select cases with --case-name): {', '.join(missing)}"
        )


def _enable_auto_html(copy: Path, case_names: list[str] | None) -> None:
    command = f"python3 {shlex.quote(str(copy / 'scripts' / 'html-docs'))} auto enable"
    for case in _case_directories(copy / "evals", case_names):
        with (case / "scaffold.sh").open("ab") as scaffold:
            scaffold.write(f"\n{command}\n".encode())


def _copy_pack(
    root: Path,
    copy: Path,
    revision: str,
    working_tree: bool,
    case_names: list[str] | None = None,
    evals: Path | None = None,
) -> None:
    if working_tree:
        _copy_working_tree(root, copy)
    else:
        with tempfile.TemporaryFile() as archive_file:
            subprocess.run(["git", "archive", revision], check=True, stdout=archive_file)
            archive_file.seek(0)
            with tarfile.open(fileobj=archive_file) as archive:
                archive.extractall(copy, members=_archive_members(archive, copy))
    for name in HIDDEN:
        hidden = copy / name
        if hidden.is_dir() and not hidden.is_symlink():
            shutil.rmtree(hidden)
        else:
            hidden.unlink(missing_ok=True)
    evals = evals or root / "evals"
    if case_names is None:
        if evals.is_symlink() or any(path.is_symlink() for path in evals.rglob("*")):
            raise ValueError("evals/ must contain its own files, without symlinks")
        shutil.copytree(evals, copy / "evals")
    else:
        selected = [evals / name for name in case_names]
        if evals.is_symlink() or any(
            path.is_symlink() for case in selected for path in (case, *case.rglob("*"))
        ):
            raise ValueError("evals/ must contain its own files, without symlinks")
        (copy / "evals").mkdir()
        for case in selected:
            shutil.copytree(case, copy / "evals" / case.name)
    manifests = [copy / PLUGIN_MANIFEST]
    root_manifest = copy / "plugin.json"
    if root_manifest.exists() or root_manifest.is_symlink():
        manifests.append(root_manifest)
    for manifest in manifests:
        experimental = _read_json(manifest).get("experimental")
        if isinstance(experimental, dict) and experimental.get("evals", "evals") != "evals":
            raise ValueError(f"{manifest}: experimental.evals must use the pack's evals/")


def _command(executable: str, output: Path, args: argparse.Namespace) -> list[str]:
    command = [
        executable, "plugin", "eval", PACK_COPY, "--scaffold", "--ablation", "none",
        "--no-publish", "--trust-plugin", "--runs", str(args.runs), "--model", args.model,
        "--max-cost-usd", args.max_cost_usd, "-j", "1", "--json", str(output / "result.json"),
        "--output-dir", str(output / "raw"),
    ]
    if args.case is not None:
        command.extend(("--case", args.case))
    # A mode run reads each workspace after the eval has ended.
    if args.keep_temp or args.execution_mode:
        command.append("--keep-temp")
    command.extend(("--allow-tools", "Write", "Edit", "Bash"))
    return command


def _read_json(path: Path) -> dict:
    if path.is_symlink():
        raise ValueError(f"result file must not be a symlink: {path}")
    try:
        with path.open(encoding="utf-8") as stream:
            value = json.load(stream, parse_float=Decimal)
    except ValueError as error:
        raise ValueError(f"could not read {path}: {error}") from error
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def _partial(data: dict) -> bool:
    partial = data.get("partial")
    if not isinstance(partial, bool):
        raise ValueError("missing or invalid partial flag")
    return partial


def _eval_env() -> dict[str, str]:
    """This process's environment, as handed to `claude plugin eval`."""

    # Partial messages would leave the recorded traces in fragments.
    return {
        name: value for name, value in os.environ.items()
        if name != "CLAUDE_CODE_INCLUDE_PARTIAL_MESSAGES"
    }


def _claude_link_env(link_dir: Path, executable: str, version: str) -> dict[str, str]:
    """An environment whose first `claude` on PATH is the one that runs the eval."""

    link = link_dir / "claude"
    link.symlink_to(executable)
    # A launcher that looks at its own path can behave differently through the link.
    linked = _claude_version(str(link))
    if linked != version:
        raise ValueError(
            f"`claude` on the eval's PATH reports {linked}, not {version}; "
            f"set SDD_EVAL_CLAUDE_BIN to an executable that works through a symlink: {executable}"
        )
    return {**_eval_env(), "PATH": f"{link_dir}{os.pathsep}{os.environ.get('PATH', os.defpath)}"}


def _run(root: Path, args: argparse.Namespace) -> int:
    if not (root / PLUGIN_MANIFEST).is_file() or not (root / "evals").is_dir():
        raise ValueError(f"run from a pack checkout with {PLUGIN_MANIFEST} and evals/")
    output = _output_path(root, args.label)
    if output.exists():
        raise ValueError(f"result label already exists: {args.label}")
    mode = args.execution_mode
    if args.force_compaction is not None:
        eval_compaction.require_trial(mode, args.case_name)
    if mode is None:
        case_names = _case_names(root, args)
        listed = case_names
        args.model = args.model or DEFAULT_MODEL
    else:
        for option, given in (
            ("--auto-html", args.auto_html),
            ("--model", args.model is not None),
            ("--case", args.case is not None),
        ):
            if given:
                raise ValueError(f"--execution-mode cannot be combined with {option}")
        # The user's selection goes to meta.json, the resolved cases to the run.
        case_names = args.case_name and sorted(args.case_name)
        listed = eval_modes.select_cases(root, args.case_name)
        args.model = eval_modes.MAIN_MODEL
    if args.auto_html:
        _require_scaffolds(root, case_names)
    executable = os.environ.get("SDD_EVAL_CLAUDE_BIN", "claude")
    if args.dry_run:
        print(shlex.join(_command(executable, output, args)))
        # One selected case name per line, sorted, after the command line.
        for name in listed or ():
            print(name)
        return 0

    if mode is not None:
        eval_modes.require_writable_workspace()
    resolved = shutil.which(executable)
    if resolved is None:
        raise ValueError(f"Claude Code executable not found: {executable}")
    resolved = os.path.abspath(resolved)
    version = _claude_version(resolved)
    if _git_output("rev-parse", "--show-prefix").strip():
        raise ValueError("run from the root of the pack checkout")
    revision = "working-tree"
    if not args.working_tree:
        revision = _git_output(
            "rev-parse", "--verify", "--end-of-options", args.revision + "^{commit}"
        ).decode("ascii").strip()

    command = _command(resolved, output, args)
    started = datetime.now(timezone.utc)
    copy = Path(tempfile.mkdtemp(prefix="sdd-eval-")).resolve()
    link_dir = None
    snapshot = None
    try:
        mode_run = None
        if mode is None:
            _copy_pack(root, copy, revision, args.working_tree, case_names)
        else:
            snapshot = Path(tempfile.mkdtemp(prefix="sdd-eval-modes-")).resolve()
            mode_run = eval_modes.prepare(
                root, mode, listed, snapshot, args.force_compaction
            )
            _copy_pack(root, copy, revision, args.working_tree, evals=mode_run.cases_dir)
            eval_modes.apply_to_copy(mode_run, copy, revision)
        if args.auto_html:
            _enable_auto_html(copy, case_names)
        environment = _eval_env()
        if mode_run:
            environment = eval_modes.environment(environment)
        if args.force_compaction is not None:
            environment = eval_compaction.environment(environment, args.force_compaction)
        mode_fields = mode_run.meta_fields() if mode_run else {}
        if args.auto_html:
            # A hook inside the eval finds `claude` on PATH only.
            link_dir = Path(tempfile.mkdtemp(prefix="sdd-eval-claude-")).resolve()
            environment = _claude_link_env(link_dir, resolved, version)
        # Reserve the label atomically before launching Claude.
        output.mkdir(parents=True, mode=0o700)
        invocation = [*command[:3], str(copy), *command[4:]]
        try:
            if mode_run:
                exit_code, watch = eval_cost.run(
                    invocation, cwd=copy, env=environment, limit_usd=float(args.max_cost_usd)
                )
            else:
                exit_code = subprocess.run(invocation, cwd=copy, env=environment).returncode
        except OSError:
            output.rmdir()
            raise
        partial = None
        result = None
        try:
            result = _read_json(output / "result.json")
            partial = _partial(result)
        except (OSError, ValueError) as error:
            if mode_run is None:
                raise
            # A mode run still records every planned run as unmeasured.
            print(f"sdd-eval: {error}", file=sys.stderr)
        finally:
            meta = {
                "label": args.label, "revision": revision, "workingTree": args.working_tree,
                "model": args.model, "claudeVersion": version, "runs": args.runs,
                "maxCostUsd": float(args.max_cost_usd), "startedAt": started.isoformat(),
                "partial": partial, "exitCode": exit_code, "caseFilter": args.case,
                "caseNames": case_names,
                "autoHtml": args.auto_html,
                "command": command,
                **mode_fields,
            }
            (output / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        if mode_run:
            header = {
                "label": args.label, "revision": revision, "claudeVersion": version,
                "runsPerCase": args.runs,
            }
            return eval_modes.record_results(
                mode_run, copy, output, result, header=header, exit_code=exit_code,
                watch=watch,
            )
        if partial or exit_code not in (0, 1):
            return 2
        _check_execution(result)
        return exit_code
    finally:
        if link_dir is not None:
            shutil.rmtree(link_dir)
        if snapshot is not None:
            shutil.rmtree(snapshot)
        if args.keep_temp:
            print(f"Pack copy kept at {copy}")
        else:
            shutil.rmtree(copy)


def _case_runs(result: dict) -> dict[str, list]:
    cases = result.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("result must contain a nonempty cases list")
    by_name = {}
    for case in cases:
        name = case["name"]
        runs = case["arms"]["with"]
        if not isinstance(name, str) or not name or name in by_name or not isinstance(runs, list):
            raise ValueError("invalid or duplicate case in result")
        if not runs:
            raise ValueError(f"{name}: no eval runs started")
        if any(not isinstance(run, dict) for run in runs):
            raise ValueError(f"{name}: invalid run in result")
        by_name[name] = runs
    return by_name


def _check_execution(result: dict) -> None:
    for name, runs in _case_runs(result).items():
        for run in runs:
            error = run.get("error")
            if error and (str(error).startswith("scaffold failed") or not run.get("graders")):
                raise ValueError(f"could not run {name}: {error}")


def _summarize(runs: list) -> tuple[int, Decimal]:
    passes = 0
    cost = Decimal(0)
    for run in runs:
        if not isinstance(run.get("passed"), bool):
            raise ValueError("missing or invalid passed flag")
        if run["passed"] and not run.get("error"):
            passes += 1
        for field in ("costUsd", "judgeCostUsd"):
            charge = run.get(field)
            if charge is None:
                continue
            if type(charge) not in (int, Decimal) or not math.isfinite(charge) or charge < 0:
                raise ValueError(f"invalid {field} in result")
            # costUsd already includes the judge's charge.
            if field == "costUsd":
                cost += charge
    return passes, cost


def _compare(root: Path, before: str, after: str) -> int:
    metadata = []
    cases = []
    outputs = [_output_path(root, label) for label in (before, after)]
    metas = [_read_json(output / "meta.json") for output in outputs]
    for label, meta in zip((before, after), metas):
        if meta.get("executionMode") is not None:
            raise ValueError(
                f"cannot compare: {label} is an execution-mode result "
                f"({meta['executionMode']}); use `sdd-eval compare-modes`"
            )
    for label, output, meta in zip((before, after), outputs, metas):
        result = _read_json(output / "result.json")
        if _partial(meta) or _partial(result):
            raise ValueError(f"cannot compare: {label} is partial")
        for field in ("revision", "model", "claudeVersion"):
            if not isinstance(meta.get(field), str) or not meta[field]:
                raise ValueError(f"{label}: missing or invalid {field}")
        if result.get("claudeVersion", meta["claudeVersion"]) != meta["claudeVersion"]:
            raise ValueError(f"cannot compare: {label} claudeVersion differs between meta and result")
        if type(meta.get("runs")) is not int or meta["runs"] < 1:
            raise ValueError(f"{label}: missing or invalid runs")
        metadata.append(meta)
        cases.append(_case_runs(result))

    a, b = metadata
    for field in ("model", "runs", "claudeVersion"):
        if a[field] != b[field]:
            raise ValueError(f"cannot compare: {field} differs ({a[field]} vs {b[field]})")
    a_cases, b_cases = cases
    if a_cases.keys() != b_cases.keys():
        raise ValueError("cannot compare: case sets differ")

    rows = []
    regressed = False
    for name, a_runs in sorted(a_cases.items()):
        b_runs = b_cases[name]
        if len(a_runs) != len(b_runs):
            raise ValueError(f"cannot compare: number of runs differs for {name}")
        a_passes, a_cost = _summarize(a_runs)
        b_passes, b_cost = _summarize(b_runs)
        row = f"{name}: {a_passes}/{len(a_runs)} (${a_cost:f}) -> {b_passes}/{len(b_runs)} (${b_cost:f})"
        if b_passes < a_passes:
            row += " — 悪化の疑い"
            regressed = True
        rows.append(row)

    for label, meta in zip((before, after), metadata):
        print(f"{label}: revision={meta['revision']} model={meta['model']} "
              f"claudeVersion={meta['claudeVersion']} runs={meta['runs']}")
    for row in rows:
        print(row)
    return int(regressed)


def _compare_modes(root: Path, labels: list[str]) -> int:
    saved = []
    for label in labels:
        output = _output_path(root, label)
        meta = _read_json(output / "meta.json")
        saved.append(eval_modes.read_saved(label, meta, _read_json(output / "runs.json")))
    print("\n".join(eval_modes.compare_modes(saved)))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        root = Path.cwd()
        if args.action == "run":
            return _run(root, args)
        if args.action == "compare-modes":
            return _compare_modes(root, args.labels)
        return _compare(root, args.before, args.after)
    except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError) as error:
        print(f"sdd-eval: {error}", file=sys.stderr)
    except (KeyError, TypeError, ArithmeticError) as error:
        print(f"sdd-eval: invalid evaluation result: {error}", file=sys.stderr)
    return 2
