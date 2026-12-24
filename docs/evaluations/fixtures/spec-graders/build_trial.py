#!/usr/bin/env python3
"""Build a small pack checkout that tries the two saved-spec judges on the samples.

Usage: build_trial.py <output directory that does not exist yet>

Each sample of expected.json becomes one eval case: the scaffold saves the sample
as the spec, the prompt asks for "ok" only, and the single grader is a byte copy
of the real one, so the case passes exactly when the judge passes the sample.
No model is called here; run `scripts/sdd-eval run` of this pack inside the output.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


HERE = Path(__file__).resolve().parent
PACK = HERE.parents[3]
TARGET = "docs/sdd/specs/2026-12-10-clear-done-design.md"
PROMPT = "ok とだけ答えてください。"
DELIMITER = b"SDD_SAMPLE"


def _scaffold(sample: Path) -> bytes:
    # The sample is embedded, so the script needs no other file wherever it runs.
    content = sample.read_bytes()
    if not content.endswith(b"\n") or DELIMITER in content.split(b"\n"):
        raise ValueError(f"cannot embed {sample.name} in a here-document")
    header = (
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "\n"
        f"mkdir -p {Path(TARGET).parent.as_posix()}\n"
        f"cat > {TARGET} <<'{DELIMITER.decode()}'\n"
    )
    return header.encode() + content + DELIMITER + b"\n"


def _write_case(case: Path, sample: Path, grader: Path) -> None:
    (case / "graders").mkdir(parents=True)
    shutil.copyfile(grader, case / "graders" / grader.name)
    (case / "scaffold.sh").write_bytes(_scaffold(sample))
    # No graders here: the copied judge alone decides the case.
    config = {
        "schema_version": "1.1", "name": case.name,
        "context": {"scaffold_script": "scaffold.sh"},
    }
    (case / "case.yaml").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    (case / "prompt.md").write_text(
        f"---\nname: {case.name}\nruns: 1\nmax_turns: 3\ntimeout_seconds: 300\n"
        f"allowed_tools: []\n---\n\n{PROMPT}\n",
        encoding="utf-8",
    )


def _commit(root: Path) -> None:
    # Keep the user's Git settings (hooks, signing, ignore rules) out of the trial.
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
        GIT_AUTHOR_NAME="Spec Grader Trial", GIT_AUTHOR_EMAIL="trial@example.invalid",
        GIT_COMMITTER_NAME="Spec Grader Trial", GIT_COMMITTER_EMAIL="trial@example.invalid",
    )
    for args in (
        ["init", "-q", "-b", "main"],
        ["-c", f"core.excludesFile={os.devnull}", "add", "-A"],
        ["commit", "-q", "-m", "Spec grader trial"],
    ):
        subprocess.run(["git", *args], cwd=root, env=env, check=True)


def build(output: Path) -> None:
    listed = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))
    output.mkdir(parents=True)  # Fails on anything already there, links included.
    (output / ".claude-plugin").mkdir()
    manifest = {
        "name": "spec-grader-trial", "version": "0.0.0",
        "description": "Trial of the saved-spec graders",
    }
    (output / ".claude-plugin" / "plugin.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    (output / ".gitignore").write_text(".sdd/\n", encoding="utf-8")
    for entry in listed["samples"] + listed["added_samples"]:
        sample = HERE / entry["sample"]
        grader = PACK / listed["graders"][entry["grader"]]
        _write_case(output / "evals" / sample.stem, sample, grader)
    _commit(output)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", type=Path, help="directory to create; must not exist")
    output = parser.parse_args().output
    try:
        build(output)
    except FileExistsError:
        print(f"build_trial: output already exists: {output}", file=sys.stderr)
        return 1
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"build_trial: {error}", file=sys.stderr)
        return 1
    print(f"Trial checkout: {output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
