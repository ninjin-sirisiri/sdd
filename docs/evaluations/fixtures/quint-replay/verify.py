#!/usr/bin/env python3
"""Replay the booking example in three languages with the real libraries.

Downloads the libraries from npm, crates.io and PyPI into a temporary folder,
which is removed at the end. Needs Node.js 22.19 or later, Rust, Python 3.11 or
later, and the Quint that ``quint-spec install`` makes. Prints one JSON document;
exits 0 only when every run ended as expected.
"""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
QUINT_SPEC = HERE.parents[3] / "scripts" / "quint-spec"
QUINT_STORE = Path.home() / ".sdd" / "quint"
RUNS = ("correct", "capacity", "order", "twice", "restored")
ANSI = re.compile(r"\x1b\[[0-9;]*m")

VENV = "venv/bin/python"
SETUP = {
    "rust": [["cargo", "test", "--no-run"]],
    "js": [["npm", "install", "--ignore-scripts", "--no-audit", "--no-fund"]],
    "python": [
        [sys.executable, "-m", "venv", "venv"],
        [VENV, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", "requirements.txt"],
    ],
}
REPLAY = {
    "rust": ["cargo", "test", "--test", "replay", "--", "--nocapture"],
    "js": ["node", "replay.js"],
    "python": [VENV, "-m", "pytest", "--quint-fresh", "replay_booking.py"],
}
# The operation where each drift must first show.
ACTION = {"capacity": "book", "order": "cancel", "twice": "book"}
# What each library prints for a difference between the spec and the code: the
# operation, then both states. A compile error or an exception prints none of these.
DIFFERENCE = {
    "rust": re.compile(
        r"Action taken: (\w+)\n(?:(?!Action taken:).)*?"
        r"(Specification and implementation states diverge\n.*?\n +\}\n)", re.S),
    "js": re.compile(r'State mismatch at .*?action "(\w+)".*\n(Expected: .+\nActual: .+)'),
    "python": re.compile(
        r"implementation state differs from the model\n(?:.*\n)*?.* after action (\w+)\(.*\n"
        r"(?:.*\n)*?(  \S+: .+\n      expected: .+\n      actual: .+)"),
}
# What each library prints when it replayed all 100 traces.
ALL_TRACES = {
    "rust": re.compile(r"Generating 100 traces(?s:.*)\[OK\] replay"),
    "js": re.compile(r"^replayed 100 traces$", re.M),
    "python": re.compile(r"=+ 101 passed in"),  # 100 traces and the check of quint-connect.json
}


def files(directory: Path) -> list[str]:
    return sorted(str(path.relative_to(directory)) for path in directory.rglob("*"))


def replay(language: str, drift: str, directory: Path) -> dict:
    env = {**os.environ, "QUINT_VERBOSE": "2", "NO_COLOR": "1"}
    env.pop("REPLAY_DRIFT", None)
    if drift not in ("correct", "restored"):
        env["REPLAY_DRIFT"] = drift
    done = subprocess.run(
        [sys.executable, "-B", str(QUINT_SPEC), "replay", "--", *REPLAY[language]],
        cwd=directory, env=env, capture_output=True, text=True,
    )
    result = json.loads(done.stdout)
    output = ANSI.sub("", done.stderr)
    difference = DIFFERENCE[language].search(output)
    if "REPLAY_DRIFT" in env:
        ended = result["result"] == "failed" and difference and difference[1] == ACTION[drift]
    else:
        ended = result["result"] == "passed" and not difference and ALL_TRACES[language].search(output)
    return {
        "language": language,
        "code": drift,
        "result": result["result"],
        "quint_calls": result["quint_calls"],
        "action": difference[1] if difference else None,
        "difference": difference[2] if difference else None,
        "as_expected": bool(ended) and result["quint_calls"] > 0,
        "output_end": output[-1500:],
    }


def language_runs(language: str, root: Path) -> list[dict]:
    directory = root / language
    env = {**os.environ, "QUINT_VERBOSE": "2"}  # read by quint-connect when it compiles
    for command in SETUP[language]:
        done = subprocess.run(command, cwd=directory, env=env, capture_output=True, text=True)
        if done.returncode != 0:
            raise SystemExit(f"{language}: {' '.join(command)} failed\n{done.stdout}{done.stderr}")
    return [replay(language, drift, directory) for drift in RUNS]


def main() -> int:
    before = files(QUINT_STORE)
    with tempfile.TemporaryDirectory(prefix="quint-replay-") as temporary:
        root = Path(temporary) / "example"
        shutil.copytree(HERE, root)
        with ThreadPoolExecutor() as pool:
            runs = [run for each in pool.map(lambda name: language_runs(name, root), REPLAY) for run in each]
    unchanged = files(QUINT_STORE) == before
    passed = unchanged and all(run["as_expected"] for run in runs)
    json.dump(
        {"passed": passed, "quint_files_unchanged": unchanged, "runs": runs},
        sys.stdout, ensure_ascii=False, indent=2,
    )
    print()
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
