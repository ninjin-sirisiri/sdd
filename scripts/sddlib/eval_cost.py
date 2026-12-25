"""Run ``claude plugin eval`` and stop it before its cost passes the limit.

``--max-cost-usd`` is only checked before each run starts, so one long run can
pass it. This module estimates the cost while the eval is running and
interrupts the eval, which then records the current run as interrupted.

The estimate reads the session transcripts that Claude Code writes into every
``claude-eval-*`` directory of the temporary directory, one for the main session
and one for each subagent. The operation record (``out/trace.jsonl``) is not
enough: its lines do not hold the final number of output tokens.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time


# List prices in USD per million tokens: input, output, cache read. A cache write
# costs 1.25 times the input for 5 minutes and twice the input for 1 hour. Haiku
# has the higher of its two prices. An unknown model counts as the first entry.
PRICES = {"opus": (4.0, 20.0, 0.2), "sonnet": (2.0, 10.0, 0.1), "haiku": (0.5, 2.5, 0.05)}
# Room for requests that are being answered: they are not in a transcript yet.
MARGIN_USD = 0.5
POLL_SECONDS = 2.0
# How long a run may answer without a readable transcript before it is stopped.
BLIND_SECONDS = 60.0
STOP_SECONDS = 30.0


@dataclass
class Watch:
    limit_usd: float
    stop_at_usd: float
    estimated_usd: float = 0.0
    stopped: str | None = None

    def fields(self) -> dict:
        return {
            "limitUsd": self.limit_usd, "stopAtUsd": self.stop_at_usd,
            "estimatedUsd": round(self.estimated_usd, 6), "stopped": self.stopped,
        }


def _count(value) -> int:
    return value if type(value) is int and value > 0 else 0


def message_cost(model: str, usage: dict) -> float:
    """The list price of one reply, from the ``usage`` that Claude Code records."""

    family = next((name for name in PRICES if name in model.lower()), next(iter(PRICES)))
    fresh, output, read = PRICES[family]
    written = _count(usage.get("cache_creation_input_tokens"))
    detail = usage.get("cache_creation")
    short = _count(detail.get("ephemeral_5m_input_tokens")) if isinstance(detail, dict) else 0
    short = min(short, written)
    return (
        _count(usage.get("input_tokens")) * fresh
        + _count(usage.get("output_tokens")) * output
        + _count(usage.get("cache_read_input_tokens")) * read
        + short * fresh * 1.25
        + (written - short) * fresh * 2
    ) / 1_000_000


def _replies(path: Path) -> dict[str, float]:
    """The cost of each reply in one JSON Lines file; a reply spans several lines."""

    costs: dict[str, float] = {}
    try:
        with path.open(encoding="utf-8", errors="replace") as stream:
            for number, text in enumerate(stream):
                try:
                    message = json.loads(text)["message"]
                    usage, model = message["usage"], message["model"]
                except (ValueError, KeyError, TypeError):
                    continue  # Another kind of line, or one that is still being written.
                if isinstance(usage, dict) and isinstance(model, str):
                    key = str(message.get("id") or f"{path}:{number}")
                    costs[key] = max(costs.get(key, 0.0), message_cost(model, usage))
    except OSError:
        pass
    return costs


def estimate(directory: Path) -> tuple[float, bool]:
    """One eval directory's cost so far, and whether its transcripts can be read.

    A reply that is only in the trace still counts, with the tokens known there.
    """

    seen = _replies(directory / "out" / "trace.jsonl")
    transcripts: dict[str, float] = {}
    for path in (directory / "config" / "projects").rglob("*.jsonl"):
        for key, cost in _replies(path).items():
            transcripts[key] = max(transcripts.get(key, 0.0), cost)
    costs = {key: max(seen.get(key, 0.0), transcripts.get(key, 0.0)) for key in seen | transcripts}
    return sum(costs.values()), bool(transcripts) or not seen


def _tree(root: int) -> dict[int, str]:
    """The live processes under *root*, itself included, with their start times."""

    listing = subprocess.run(
        ["ps", "-A", "-o", "pid=,ppid=,lstart="], capture_output=True, text=True
    ).stdout
    rows = [line.split(None, 2) for line in listing.splitlines()]
    started = {int(pid): start.strip() for pid, _, start in rows}
    children: dict[int, list[int]] = {}
    for pid, parent, _ in rows:
        children.setdefault(int(parent), []).append(int(pid))
    found, queue = {}, [root]
    while queue:
        pid = queue.pop()
        if pid in started and pid not in found:
            found[pid] = started[pid]
            queue.extend(children.get(pid, []))
    return found


def _alive(pid: int, start: str) -> bool:
    outcome = subprocess.run(
        ["ps", "-p", str(pid), "-o", "lstart="], capture_output=True, text=True
    )
    return outcome.stdout.strip() == start


def stop(process: subprocess.Popen) -> None:
    """Interrupt the eval so that it saves its results, then end what is left of it.

    Only processes that this eval started are touched.
    """

    tree = _tree(process.pid)
    process.send_signal(signal.SIGINT)
    try:
        process.wait(STOP_SECONDS)
    except subprocess.TimeoutExpired:
        tree |= _tree(process.pid)
    for pid, start in tree.items():
        if _alive(pid, start):
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    process.wait()


def run(command: list[str], *, cwd: Path, env: dict[str, str], limit_usd: float) -> tuple[int, Watch]:
    """Run *command*, stopping it when the estimate reaches the limit less a margin."""

    watch = Watch(limit_usd, max(limit_usd - MARGIN_USD, limit_usd / 2))
    temporary = Path(tempfile.gettempdir())
    before = set(temporary.glob("claude-eval-*"))
    process = subprocess.Popen(command, cwd=cwd, env=env)
    readable_at = time.monotonic()
    try:
        while True:
            try:
                code = process.wait(POLL_SECONDS)
            except subprocess.TimeoutExpired:
                code = None
            directories = set(temporary.glob("claude-eval-*")) - before
            found = [estimate(directory) for directory in directories]
            watch.estimated_usd = sum(cost for cost, _ in found)
            if code is not None:
                return code, watch
            if found and all(readable for _, readable in found):
                readable_at = time.monotonic()
            if watch.estimated_usd >= watch.stop_at_usd:
                watch.stopped = (
                    f"stopped by the cost watcher: an estimated {watch.estimated_usd:.4f} USD "
                    f"reached {watch.stop_at_usd:.4f} (limit {limit_usd:.4f})"
                )
            elif time.monotonic() - readable_at > BLIND_SECONDS:
                watch.stopped = "stopped by the cost watcher: it cannot read the cost of the run"
            if watch.stopped:
                stop(process)
                return process.returncode, watch
    except BaseException:
        if process.poll() is None:
            stop(process)
        raise
