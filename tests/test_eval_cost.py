"""The cost watcher of execution-mode runs, with synthetic records and fake processes."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from sddlib import eval_cost  # noqa: E402

OPUS, SONNET = "claude-opus-test", "claude-sonnet-test"
# What Claude Code 2.1.358 itself charged for five Opus and two Sonnet replies.
USAGE = {
    "input_tokens": 3, "output_tokens": 4000, "cache_read_input_tokens": 100000,
    "cache_creation_input_tokens": 30000,
    "cache_creation": {"ephemeral_5m_input_tokens": 10000, "ephemeral_1h_input_tokens": 20000},
}


def _line(identifier, model=OPUS, **usage):
    message = {"id": identifier, "model": model, "usage": {**USAGE, **usage}}
    return json.dumps({"type": "assistant", "message": message}) + "\n"


def _eval_directory(root, main=(), subagent=(), trace=()):
    session = root / "config" / "projects" / "work"
    (session / "s1" / "subagents").mkdir(parents=True)
    (root / "out").mkdir()
    (session / "s1.jsonl").write_text('{"type": "user"}\n' + "".join(main))
    (session / "s1" / "subagents" / "agent-1.jsonl").write_text("".join(subagent))
    (root / "out" / "trace.jsonl").write_text("".join(trace))
    return root


def test_the_estimate_equals_what_claude_code_reported(tmp_path):
    main = [_line(f"m{n}") for n in range(5)]
    subagent = [_line(f"s{n}", SONNET) for n in range(2)]
    cost, readable = eval_cost.estimate(_eval_directory(tmp_path, main, subagent))
    assert (round(cost, 6), readable) == (1.860072, True)


def test_a_reply_counts_once_with_its_final_tokens(tmp_path):
    # Each block of a reply is a line, and the trace has too few output tokens.
    early = _line("m1", output_tokens=8)
    directory = _eval_directory(
        tmp_path, [early, _line("m1"), _line("m1"), '{"message": {"id": "m2", "mod'], trace=[early]
    )
    cost, _ = eval_cost.estimate(directory)
    assert cost == pytest.approx(eval_cost.message_cost(OPUS, USAGE))


def test_a_reply_missing_from_the_transcripts_still_counts(tmp_path):
    directory = _eval_directory(tmp_path, [_line("m1")], trace=[_line("m1"), _line("s1", SONNET)])
    cost, readable = eval_cost.estimate(directory)
    expected = eval_cost.message_cost(OPUS, USAGE) + eval_cost.message_cost(SONNET, USAGE)
    assert cost == pytest.approx(expected) and readable


def test_a_trace_without_any_transcript_is_not_readable(tmp_path):
    assert eval_cost.estimate(_eval_directory(tmp_path, trace=[_line("m1")]))[1] is False


def test_an_unknown_model_or_cache_duration_takes_the_higher_price():
    usage = {"cache_creation_input_tokens": 1_000_000}
    assert eval_cost.message_cost("something-new", usage) == 8.0


# -- stopping --------------------------------------------------------------------

# Writes one reply per 0.1 s, as long as it lives, and starts a child of its own.
SPENDER = """
import json, os, pathlib, signal, subprocess, sys, time
root = pathlib.Path(os.environ["TMPDIR"], "claude-eval-new")
stubborn = sys.argv[1] == "stubborn"
# Set both: a shell's background job passes on an ignored SIGINT.
signal.signal(signal.SIGINT, signal.SIG_IGN if stubborn else signal.default_int_handler)
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
pathlib.Path(os.environ["TMPDIR"], "child.pid").write_text(str(child.pid))
out = root / "out"; out.mkdir(parents=True)
where = out / "trace.jsonl"
if sys.argv[1] != "blind":
    projects = root / "config" / "projects"; projects.mkdir(parents=True)
    where = projects / "s.jsonl"
try:
    for number in range(int(sys.argv[2])):
        usage = {"output_tokens": 10000}
        with where.open("a") as stream:
            stream.write(json.dumps({"message": {"id": number, "model": "opus", "usage": usage}}) + "\\n")
        time.sleep(0.1)
except KeyboardInterrupt:
    (out / "saved").write_text("results saved")
    sys.exit(2)
child.kill()
"""


@pytest.fixture
def temporary(tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(eval_cost, "POLL_SECONDS", 0.1)
    monkeypatch.setattr(eval_cost, "STOP_SECONDS", 1.0)
    # An earlier eval's cost must not count.
    _eval_directory(tmp_path / "claude-eval-old", [_line(f"m{n}") for n in range(99)])
    return tmp_path


def _spend(temporary, kind, replies, limit):
    return eval_cost.run(
        [sys.executable, "-c", SPENDER, kind, str(replies)], cwd=temporary,
        env={**os.environ, "TMPDIR": str(temporary)}, limit_usd=limit,
    )


def _gone(temporary):
    pid = int((temporary / "child.pid").read_text())
    for _ in range(50):
        state = subprocess.run(
            ["ps", "-p", str(pid), "-o", "stat="], capture_output=True, text=True
        ).stdout.strip()
        if not state or state.startswith("Z"):
            return True
        time.sleep(0.1)
    return False


def test_a_run_below_the_limit_is_left_alone(temporary):
    code, watch = _spend(temporary, "polite", 5, 5.0)
    assert (code, watch.stopped) == (0, None)
    assert watch.estimated_usd == pytest.approx(1.0)


@pytest.mark.parametrize("kind", ["polite", "stubborn"])
def test_a_run_is_stopped_before_its_limit_with_its_children(temporary, kind):
    bystander = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    try:
        code, watch = _spend(temporary, kind, 1000, 2.0)
        assert code != 0
        assert watch.stop_at_usd == 1.5
        assert 1.5 <= watch.estimated_usd < 2.0 + 0.5
        assert "stopped by the cost watcher: an estimated" in watch.stopped
        # An interrupted eval saves its results; one that does not react is killed.
        assert (temporary / "claude-eval-new/out/saved").exists() is (kind == "polite")
        assert _gone(temporary)
        assert bystander.poll() is None
    finally:
        bystander.kill()
        bystander.wait()


def test_a_run_whose_cost_cannot_be_read_is_stopped(temporary, monkeypatch):
    monkeypatch.setattr(eval_cost, "BLIND_SECONDS", 0.5)
    code, watch = _spend(temporary, "blind", 1000, 500.0)
    assert code != 0 and "cannot read the cost" in watch.stopped
    assert _gone(temporary)


def test_an_interrupted_watcher_leaves_nothing_running(temporary, monkeypatch):
    def interrupt(directory):
        if (temporary / "child.pid").exists():
            raise KeyboardInterrupt
        return 0.0, True

    monkeypatch.setattr(eval_cost, "estimate", interrupt)
    with pytest.raises(KeyboardInterrupt):
        _spend(temporary, "polite", 1000, 500.0)
    assert _gone(temporary)
