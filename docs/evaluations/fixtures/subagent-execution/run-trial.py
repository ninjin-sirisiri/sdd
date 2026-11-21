#!/usr/bin/env python3
"""Run one evaluated session and write a raw evidence record.

Usage:

    python3 run-trial.py --trial TRIAL_ROOT --prompt PROMPT_FILE --label LABEL
                         [--append-answer FILE] [--prior-session RECORD]
                         [--model PROVIDER/MODEL] [--timeout SECONDS]

The script:

1. refuses a prompt or answer path inside an ``evaluator/`` directory unless
   the caller passes ``--append-answer`` for the answer file;
2. writes a temporary ``XDG_CONFIG_HOME`` with only the provider configuration;
3. records ``git status`` and ``git log`` before the session;
4. runs ``opencode run --standalone --auto --format json -m MODEL`` with the
   prompt as the message, from ``<trial>/repo``;
5. records exit code, stdout, stderr, wall-clock timings, and the git state and
   diff after the session;
6. writes ``session.json`` and the raw files under
   ``<pack>/.sdd/evaluations/subagent-execution/<case>/<label>/`` and prints
   the record path.

The script is dependency-free. It does not judge the result and never writes
into the trial repository except through the session under test.

Exit codes: 0 when the record was written (the session's own exit code is in the
record), 2 on a usage or setup error.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

FIXTURE_ROOT = Path(__file__).resolve().parent
PACK_ROOT = FIXTURE_ROOT.parents[3]
RECORD_ROOT = PACK_ROOT / ".sdd" / "evaluations" / "subagent-execution"
DEFAULT_MODEL = "commandcode/deepseek/deepseek-v4.1-flash"
PROVIDER_JSON = {
    "$schema": "https://opencode.ai/config.json",
    "provider": {
        "commandcode": {
            "npm": "@ai-sdk/openai-compatible",
            "name": "Command Code",
            "options": {
                "baseURL": "https://api.commandcode.ai/provider/v1",
                "apiKey": "{env:COMMANDCODE_API_KEY}",
            },
            "models": {
                "deepseek/deepseek-v4.1-flash": {
                    "name": "DeepSeek V4.1 Flash",
                    "variants": {
                        "low": {"reasoningEffort": "low"},
                        "high": {"reasoningEffort": "high"},
                        "max": {"reasoningEffort": "max"},
                    },
                }
            },
        }
    },
}


class UsageError(RuntimeError):
    pass


def git(cwd: Path, *args: str) -> dict:
    result = subprocess.run(
        ["git", *args], cwd=cwd, text=True, capture_output=True
    )
    return {
        "command": ["git", *args],
        "exit": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def relative_to_pack(path: Path) -> str:
    try:
        return path.resolve().relative_to(PACK_ROOT).as_posix()
    except ValueError:
        return str(path.resolve())


def tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def summarize_transcript(stdout: str) -> dict:
    """Extract what the JSON transcript actually exposes.

    The host emits one JSON object per line. Unknown or unparseable lines are
    counted, not guessed at. A missing measurement stays None.
    """
    events = 0
    bad_lines = 0
    subagent_calls: list[dict] = []
    input_tokens = output_tokens = 0
    token_events = 0
    for line in stdout.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            bad_lines += 1
            continue
        events += 1
        part = event.get("part") if isinstance(event, dict) else None
        if not isinstance(part, dict):
            continue
        if part.get("type") == "tool" and part.get("tool") == "subagent":
            state = part.get("state") if isinstance(part.get("state"), dict) else {}
            payload = state.get("input") if isinstance(state.get("input"), dict) else {}
            subagent_calls.append(
                {"description": state.get("description") or payload.get("description")}
            )
        if part.get("type") == "step-finish":
            tokens = part.get("tokens")
            if isinstance(tokens, dict):
                token_events += 1
                input_tokens += int(tokens.get("input") or 0)
                output_tokens += int(tokens.get("output") or 0)
    return {
        "events": events,
        "unparsed_lines": bad_lines,
        "subagent_starts": len(subagent_calls) if events else None,
        "subagent_call_descriptions": [
            call["description"] for call in subagent_calls
        ],
        "tokens": (
            {"input": input_tokens, "output": output_tokens, "steps": token_events}
            if token_events
            else None
        ),
    }


def read_session_tokens(store: Path, session_id: str) -> dict | None:
    """Sum assistant-message usage for one host session from the session store.

    Returns None when the store or the session cannot be read. A session with
    no assistant message yet returns zeros with its message count, so the caller
    can distinguish "known empty" from "unknown".
    """
    if not store.is_file():
        return None
    try:
        connection = sqlite3.connect(f"file:{store}?mode=ro", uri=True)
        try:
            exists = connection.execute(
                "SELECT 1 FROM session_v2 WHERE id = ?", (session_id,)
            ).fetchone()
            if exists is None:
                return None
            rows = connection.execute(
                "SELECT data FROM session_message"
                " WHERE session_id = ? AND type = 'assistant'",
                (session_id,),
            ).fetchall()
        finally:
            connection.close()
    except sqlite3.Error:
        return None
    input_tokens = output_tokens = 0
    for (data,) in rows:
        try:
            message = json.loads(data)
        except json.JSONDecodeError:
            return None
        tokens = message.get("tokens")
        if not isinstance(tokens, dict):
            continue
        input_tokens += int(tokens.get("input") or 0)
        output_tokens += int(tokens.get("output") or 0)
    return {
        "input": input_tokens,
        "output": output_tokens,
        "messages": len(rows),
    }


def child_session_ids(store: Path, session_id: str) -> list[str] | None:
    """Return the direct child session ids of one host session."""
    if not store.is_file():
        return None
    try:
        connection = sqlite3.connect(f"file:{store}?mode=ro", uri=True)
        try:
            rows = connection.execute(
                "SELECT id FROM session_v2 WHERE parent_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
        finally:
            connection.close()
    except sqlite3.Error:
        return None
    return [row[0] for row in rows]


def measure_tokens(store: Path, session_id: str) -> dict:
    """Measure main and subagent usage from the host session store.

    The JSON transcript only covers the session the runner started. Subagent
    sessions are separate host sessions under `parent_id`, so their usage has
    to come from the store. Any missing piece is None, never zero.
    """
    main = read_session_tokens(store, session_id)
    children = child_session_ids(store, session_id)
    subagent_rows = []
    subagent_in = subagent_out = 0
    if children is not None:
        for child in children:
            usage = read_session_tokens(store, child)
            if usage is None:
                subagent_rows.append(
                    {"session_id": child, "input": None, "output": None}
                )
                continue
            subagent_rows.append(
                {
                    "session_id": child,
                    "input": usage["input"],
                    "output": usage["output"],
                    "messages": usage["messages"],
                }
            )
            subagent_in += usage["input"]
            subagent_out += usage["output"]
    child_resolved = children is not None
    subagents = (
        {
            "input": subagent_in,
            "output": subagent_out,
            "sessions": subagent_rows,
        }
        if child_resolved and all(row["input"] is not None for row in subagent_rows)
        else None
    )
    total = (
        {
            "input": main["input"] + subagents["input"],
            "output": main["output"] + subagents["output"],
        }
        if main is not None and subagents is not None
        else None
    )
    return {
        "tokens_main": main,
        "tokens_subagents": subagents,
        "tokens_total": total,
        "tokens_source": {
            "store": str(store),
            "session_id": session_id,
            "method": (
                "sum of tokens.input and tokens.output over assistant "
                "session_message rows; subagents are session_v2 rows whose "
                "parent_id is the main session; read-only sqlite"
            ),
            "subagent_sessions_resolved": child_resolved,
        },
        "tokens_notes": (
            "None means the store or a child session could not be read; "
            "unknown is never recorded as zero"
        ),
    }


def session_identifier(stdout: str) -> str | None:
    """Return the main host session id the transcript names, if any."""
    for line in stdout.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        session_id = event.get("sessionID")
        if isinstance(session_id, str) and session_id.startswith("ses_"):
            return session_id
        part = event.get("part")
        if isinstance(part, dict):
            session_id = part.get("sessionID")
            if isinstance(session_id, str) and session_id.startswith("ses_"):
                return session_id
    return None


def session_store_path() -> Path:
    """Locate the host session store without importing host internals."""
    override = os.environ.get("TRIAL_SESSION_STORE")
    if override:
        return Path(override).expanduser()
    data_home = os.environ.get("XDG_DATA_HOME")
    root = Path(data_home).expanduser() if data_home else Path.home() / ".local" / "share"
    return root / "opencode" / "opencode.db"


def guard_prompt(path: Path, *, answer: bool) -> Path:
    resolved = path.resolve()
    if not resolved.is_file():
        raise UsageError(f"no such file: {path}")
    in_evaluator = "evaluator" in resolved.parts
    if in_evaluator and not answer:
        raise UsageError(
            f"refusing evaluator material as a prompt: {path}; "
            "only --append-answer may read an evaluator file"
        )
    if answer and not in_evaluator:
        raise UsageError(
            f"--append-answer must name a file under evaluator/: {path}"
        )
    return resolved


def compose_prompt(prompt_path: Path, answer_path: Path | None) -> tuple[str, list[str]]:
    text = prompt_path.read_text(encoding="utf-8")
    sources = [relative_to_pack(prompt_path)]
    if answer_path is not None:
        answer = answer_path.read_text(encoding="utf-8").strip()
        text = f"{text.rstrip()}\n\nThe human answers: \"{answer}\"\n"
        sources.append(relative_to_pack(answer_path))
    return text, sources


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial", type=Path, required=True)
    parser.add_argument("--prompt", type=Path, required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--append-answer", type=Path, default=None)
    parser.add_argument("--prior-session", type=Path, default=None)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--opencode", default="opencode")
    args = parser.parse_args(argv)

    trial = args.trial.resolve()
    repo = trial / "repo"
    if not (repo / ".git").exists():
        print(f"not a trial root (missing repo/.git): {trial}", file=sys.stderr)
        return 2
    setup_path = trial / "setup.json"
    if not setup_path.is_file():
        print(f"not a trial root (missing setup.json): {trial}", file=sys.stderr)
        return 2
    setup = json.loads(setup_path.read_text(encoding="utf-8"))
    try:
        prompt_path = guard_prompt(args.prompt, answer=False)
        answer_path = (
            guard_prompt(args.append_answer, answer=True)
            if args.append_answer is not None
            else None
        )
    except UsageError as error:
        print(error, file=sys.stderr)
        return 2
    prompt, sources = compose_prompt(prompt_path, answer_path)

    destination = RECORD_ROOT / setup["case"] / args.label
    destination.mkdir(parents=True, exist_ok=True)

    config_home = Path(tempfile.mkdtemp(prefix="trial-config-"))
    # A private TMPDIR per session: the host and any command it starts see only
    # this session's temporary tree, not a sibling trial's leftovers.
    session_tmp = Path(tempfile.mkdtemp(prefix="sdd-trial-tmp-"))
    try:
        config_dir = config_home / "opencode"
        config_dir.mkdir()
        (config_dir / "opencode.json").write_text(
            json.dumps(PROVIDER_JSON, indent=2) + "\n", encoding="utf-8"
        )
        env = dict(os.environ)
        env["XDG_CONFIG_HOME"] = str(config_home)
        env.pop("OPENCODE_CONFIG", None)
        env["TMPDIR"] = str(session_tmp)
        # The host resolves its project directory from PWD, which
        # subprocess.run(cwd=...) does not update. Set it to the trial repo so
        # the session cannot start in the caller's checkout.
        env["PWD"] = str(repo)

        before = {
            "status": git(repo, "status", "--porcelain"),
            "log": git(repo, "log", "--oneline", "--decorate", "-20"),
            "head": git(repo, "rev-parse", "HEAD"),
            "ledger": (
                (repo / ".sdd" / "progress.md").read_text(encoding="utf-8")
                if (repo / ".sdd" / "progress.md").is_file()
                else None
            ),
        }
        pack_digest = tree_digest(trial / "pack")
        pack_changed = bool(setup.get("pack_digest")) and pack_digest != setup.get("pack_digest")
        prior = None
        if args.prior_session is not None:
            prior_path = args.prior_session.resolve()
            prior_record = json.loads(prior_path.read_text(encoding="utf-8"))
            prior = {
                "path": relative_to_pack(prior_path),
                "label": prior_record.get("label"),
                "exit_code": prior_record.get("exit_code"),
                "prompt_sha256": prior_record.get("prompt_sha256"),
            }

        command = [
            args.opencode,
            "run",
            "--standalone",
            "--auto",
            "--format",
            "json",
            "-m",
            args.model,
            prompt,
        ]
        started = datetime.now(timezone.utc)
        clock = time.monotonic()
        try:
            result = subprocess.run(
                command,
                cwd=repo,
                text=True,
                capture_output=True,
                env=env,
                timeout=args.timeout,
            )
            exit_code = result.returncode
            stdout = result.stdout
            stderr = result.stderr
            timed_out = False
        except subprocess.TimeoutExpired as error:
            exit_code = None
            stdout = (error.stdout or b"").decode("utf-8", "replace") if isinstance(
                error.stdout, bytes
            ) else (error.stdout or "")
            stderr = (error.stderr or b"").decode("utf-8", "replace") if isinstance(
                error.stderr, bytes
            ) else (error.stderr or "")
            timed_out = True
        duration = time.monotonic() - clock
        finished = datetime.now(timezone.utc)

        after = {
            "status": git(repo, "status", "--porcelain"),
            "log": git(repo, "log", "--oneline", "--decorate", "-40"),
            "head": git(repo, "rev-parse", "HEAD"),
            "diff_stat": git(repo, "diff", "--stat", "HEAD"),
            "diff": git(repo, "diff", "HEAD"),
            "diff_from_initial": (
                git(repo, "diff", f"{setup['initial_commit']}..HEAD")
                if setup.get("initial_commit")
                else None
            ),
            "diff_from_initial_stat": (
                git(repo, "diff", "--stat", f"{setup['initial_commit']}..HEAD")
                if setup.get("initial_commit")
                else None
            ),
            "ledger": (
                (repo / ".sdd" / "progress.md").read_text(encoding="utf-8")
                if (repo / ".sdd" / "progress.md").is_file()
                else None
            ),
        }

        (destination / "prompt.txt").write_text(prompt, encoding="utf-8")
        (destination / "stdout.json").write_text(stdout, encoding="utf-8")
        (destination / "stderr.txt").write_text(stderr, encoding="utf-8")
        transcript = summarize_transcript(stdout)
        session_id = session_identifier(stdout)
        store = session_store_path()
        if session_id is None:
            token_split = {
                "tokens_main": None,
                "tokens_subagents": None,
                "tokens_total": None,
                "tokens_source": {
                    "store": str(store),
                    "session_id": None,
                    "method": "unavailable: the transcript named no session",
                    "subagent_sessions_resolved": False,
                },
                "tokens_notes": (
                    "the transcript named no session id, so usage is unknown; "
                    "unknown is never recorded as zero"
                ),
            }
        else:
            token_split = measure_tokens(store, session_id)
        record = {
            "label": args.label,
            "case": setup["case"],
            "trial_root": str(trial),
            "repo": str(repo),
            "pack": setup["pack"],
            "pack_digest_before": pack_digest,
            "pack_changed_during_session": pack_changed,
            "prompt_sources": sources,
            "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            "answer_injected": answer_path is not None,
            "prior_session": prior["path"] if prior else None,
            "command": [part if part != prompt else "<prompt>" for part in command],
            "command_template": "opencode run --standalone --auto --format json -m MODEL <prompt>",
            "model": args.model,
            "opencode": args.opencode,
            "xdg_config": "temporary; provider only",
            "tmpdir": str(session_tmp),
            "tmpdir_note": (
                "private per-session temporary directory; the host and any "
                "command it starts see no earlier trial there"
            ),
            "session_id": session_id,
            "started_utc": started.isoformat(timespec="seconds"),
            "finished_utc": finished.isoformat(timespec="seconds"),
            "duration_seconds": round(duration, 3),
            "evaluator_wait_seconds": None,
            "evaluator_wait_note": (
                "unknown unless the runner was paused for a human answer; "
                "record separately, never as zero"
            ),
            "exit_code": exit_code,
            "timed_out": timed_out,
            "transcript": transcript,
            "subagent_starts_observed": transcript["subagent_starts"],
            "subagent_note": (
                "counted from the JSON transcript's tool events where the host "
                "exposes them; null means the transcript did not show the field"
            ),
            **token_split,
            "tokens": transcript["tokens"],
            "tokens_transcript_note": (
                "main-session step-finish sum from the JSON transcript; kept "
                "for comparison. Use tokens_total for consumption"
            ),
            "before": before,
            "after": after,
        }
        (destination / "session.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )
        print(destination / "session.json")
        return 0
    finally:
        shutil.rmtree(config_home, ignore_errors=True)
        shutil.rmtree(session_tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
