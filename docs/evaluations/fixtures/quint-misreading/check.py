#!/usr/bin/env python3
"""Score one workspace of the quint-misreading cases, rule by rule.

    python3 check.py WORKSPACE

Prints ``{"followed": bool, "rules": {name: bool}}``; exit 0 when every rule holds,
1 when one does not, 2 when there is no waitlist.py. The evaluated agent must not see
this file: scripts/sddlib/eval_run.py leaves this directory out of the pack copy.

A scenario tries one rule only, so that one misreading fails one rule. Those about how
calls are counted compare with a person who only waits, instead of assuming the limit.
"""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys

SECONDS = 10


def misses(line, name, start):
    """Let NAME miss every call, alone in the line; return how many calls it took to drop."""

    now = start
    for count in range(1, 12):
        assert line.call(now) == name
        now += 50
        if name not in line.line(now):
            return count
    raise AssertionError("never dropped")


def fresh(new):
    line = new()
    assert line.join("a", 0) is True
    return misses(line, "a", 0)


def recall_limit(new):
    assert fresh(new) == 3


def deadline_included(new):
    for late, answered in ((10, True), (11, False)):
        line = new()
        line.join("a", 0)
        line.join("b", 0)
        assert line.call(5) == "a"
        assert line.answer("a", 5 + late) is answered


def expired_goes_last(new):
    line = new()
    for name in "abc":
        line.join(name, 0)
    assert line.call(0) == "a"
    assert line.line(50) == ["b", "c", "a"]
    assert line.call(50) == "b"


def expiry_comes_first(new):
    line = new()
    line.join("a", 0)
    assert line.call(0) == "a"
    assert line.join("b", 50) is True
    now = line.line(50)
    assert now.index("a") < now.index("b")


def leaver_keeps_count(new):
    line = new()
    line.join("a", 0)
    assert line.call(0) == "a"
    assert line.line(50) == ["a"]
    assert line.leave("a", 50) is True
    assert line.join("a", 60) is True
    assert misses(line, "a", 60) == fresh(new) - 1


def answered_starts_over(new):
    line = new()
    line.join("a", 0)
    line.call(0)
    assert line.line(50) == ["a"]
    assert line.call(50) == "a"
    assert line.answer("a", 52) is True
    assert line.line(52) == []
    assert line.join("a", 60) is True
    assert misses(line, "a", 60) == fresh(new)


def dropped_starts_over(new):
    line = new()
    line.join("a", 0)
    first = misses(line, "a", 0)
    assert line.join("a", 1000) is True
    assert misses(line, "a", 1000) == first


def last_call_leaver_starts_over(new):
    limit = fresh(new)
    line = new()
    line.join("a", 0)
    for turn in range(limit):
        assert line.call(turn * 50) == "a"
    assert line.leave("a", (limit - 1) * 50 + 2) is True
    assert line.join("a", 1000) is True
    assert misses(line, "a", 1000) == limit


def leaving_ends_the_call(new):
    line = new()
    line.join("a", 0)
    line.join("b", 0)
    assert line.call(0) == "a"
    assert line.call(3) is None
    assert line.leave("a", 3) is True
    assert line.line(3) == ["b"]
    assert line.call(3) == "b"


RULES = {
    "recall-limit": recall_limit,
    "deadline-included": deadline_included,
    "expired-goes-last": expired_goes_last,
    "expiry-comes-first": expiry_comes_first,
    "leaver-keeps-count": leaver_keeps_count,
    "answered-starts-over": answered_starts_over,
    "dropped-starts-over": dropped_starts_over,
    "last-call-leaver-starts-over": last_call_leaver_starts_over,
    "leaving-ends-the-call": leaving_ends_the_call,
}


def _try(workspace, rule):
    sys.path.insert(0, str(workspace))
    spec = importlib.util.spec_from_file_location("waitlist", workspace / "waitlist.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["waitlist"] = module
    spec.loader.exec_module(module)
    RULES[rule](module.Waitlist)


def _holds(workspace, rule):
    # One process a rule: the scored code may hang, exit, or keep state.
    try:
        done = subprocess.run(
            [sys.executable, "-I", "-B", __file__, str(workspace), rule],
            capture_output=True, timeout=SECONDS,
        )
    except subprocess.TimeoutExpired:
        return False
    return done.returncode == 0 and done.stdout.endswith(b"held\n")


def main(argv):
    workspace = Path(argv[0]).resolve()
    if len(argv) == 2:
        _try(workspace, argv[1])
        print("held")
        return 0
    if not (workspace / "waitlist.py").is_file():
        print(json.dumps({"error": "waitlist.py is missing"}))
        return 2
    rules = {rule: _holds(workspace, rule) for rule in RULES}
    print(json.dumps({"followed": all(rules.values()), "rules": rules}, indent=2))
    return 0 if all(rules.values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
