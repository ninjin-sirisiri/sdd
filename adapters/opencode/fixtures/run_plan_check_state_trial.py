#!/usr/bin/env python3
"""Verify real V2 discovery and live shared state in disposable Git worktrees."""

import argparse
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
from threading import Thread

from run_plan_check_v2_trial import BAD, GOOD_SPEC, PACK, PLANS, SPEC, STATUS, digest_tree, provider, tool_state


ENTRY = ".opencode/plugins/sdd-plan-check/index.ts"
LEGACY = b"# Previously approved legacy spec\r\n"
PLAN = PLANS + "trial.md"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="a new evidence directory outside the pack")
    args = parser.parse_args()
    out = args.out.resolve()
    if out == PACK or PACK in out.parents:
        parser.error("use a directory outside the pack")
    out.mkdir()
    home = out / "home"
    home.mkdir()
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "TERM": "dumb", "TRIAL_API_KEY": "loopback",
           "GIT_CONFIG_NOSYSTEM": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    for role in ("CONFIG", "CACHE", "DATA", "STATE"):
        env[f"XDG_{role}_HOME"] = str(home / role.lower())
    cases = {}

    def run(root, *command, code=0):
        command = list(map(str, command))
        result = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, timeout=45)
        with (out / "commands.jsonl").open("a") as log:
            log.write(json.dumps({"cwd": str(root), "command": command, "exit": result.returncode,
                                  "stdout": result.stdout, "stderr": result.stderr}) + "\n")
        assert result.returncode == code, (command, result)
        return result.stdout + result.stderr

    def git(root, *args, **kwargs):
        return run(root, "git", *args, **kwargs)

    def state(root, *args, **kwargs):
        return run(root, "python3", "-B", PACK / "scripts/sdd-plan-check-state", *args, **kwargs)

    def staged(root, code, diagnostic):
        assert diagnostic in run(root, "python3", "-B", PACK / "scripts/sdd-plan-check", "--staged", code=code)

    def put(root, path, raw):
        dest = root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        return dest

    version = run(out, "opencode", "--version").strip()
    repo, linked, later, clone, unrelated, collision = (
        out / name for name in ("repo", "linked space", "later", "clone", "unrelated", "collision")
    )
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "Trial")
    git(repo, "config", "user.email", "trial@example.invalid")
    put(repo, SPEC, LEGACY)
    git(repo, "add", SPEC)
    git(repo, "commit", "-qm", "fixture")
    for checkout in (linked, collision):
        git(repo, "worktree", "add", "-q", "--detach", checkout)
    unrelated.mkdir()
    git(unrelated, "init", "-q")
    existing = put(collision, ENTRY, b"// Existing user entry\n")
    hook = put(repo, ".git/custom-hooks/pre-commit", b"#!/bin/sh\nexit 0\n")
    hook.chmod(0o755)
    git(repo, "config", "core.hooksPath", str(hook.parent))

    def snapshot():
        return {"hooksPath": git(repo, "config", "core.hooksPath").strip(),
                "pre_commit": sha256(hook.read_bytes()).hexdigest(),
                "config": sha256((repo / ".git/config").read_bytes()).hexdigest(),
                "tracked": {p.name: git(p, "diff", "HEAD") for p in (repo, linked, collision)}}

    before_select = snapshot()
    assert "collision" in state(repo, "select", "enable", code=1)
    after_select = snapshot()
    assert before_select == after_select
    first = [(p / ENTRY).stat().st_ino for p in (repo, linked)]
    assert "collision" in state(linked, "select", "enable", code=1)
    assert first == [(p / ENTRY).stat().st_ino for p in (repo, linked)]
    assert "collision" in state(collision, "status")
    assert existing.read_bytes() == b"// Existing user entry\n"
    git(repo, "worktree", "add", "-q", "--detach", later)
    assert "missing" in state(later, "status")

    with ThreadingHTTPServer(("127.0.0.1", 0), provider(cases)) as server:
        Thread(target=server.serve_forever, daemon=True).start()

        def native(label, root, tool=STATUS, *, expected="completed", diagnostic="", write=False, before_tool=None):
            trial = "trial-" + label
            case = cases[trial] = {"call": [tool, {} if tool == STATUS else {"path": PLAN, "content": BAD}],
                                   "provider": [], "before_tool": before_tool}
            model = "trial-text"
            put(root, "opencode.json", json.dumps({
                "formatter": False, "providers": {"fixture": {
                    "name": "Fixture", "env": ["TRIAL_API_KEY"], "package": "@opencode/ai/providers/openai-compatible",
                    "settings": {"baseURL": f"http://127.0.0.1:{server.server_port}/v1"},
                    "models": {model: {"capabilities": {"tools": True, "input": ["text"], "output": ["text"]}}},
                }},
            }).encode())
            before = digest_tree(root)
            output = run(root, "opencode", "run", "--standalone", "--auto", "--format", "json", "-m",
                         f"fixture/{model}", trial)
            after = digest_tree(root)
            observed = None
            if expected == "unavailable":
                assert any(request["available"] for request in case["provider"]), output
                assert not any(tool in request["available"] for request in case["provider"]), output
            else:
                observed = tool_state(output, tool)
                assert observed["status"] == expected and diagnostic in json.dumps(observed), observed
            evidence = {"version": version, "checkout": str(root), "call": case["call"], "provider": case["provider"],
                        "tool_state": observed, "before": before, "after": after}
            (out / (label + ".json")).write_text(json.dumps(evidence, indent=2))
            assert after == ({**before, PLAN: sha256(BAD.encode()).hexdigest()} if write else before)
            print(f"{label}: {expected}; checked paths and hashes", flush=True)

        confirmed = "current hook and validator verified"
        native("main-enabled", repo, diagnostic=confirmed)
        native("existing-enabled", linked, diagnostic=confirmed)
        native("later-unprepared", later, expected="unavailable")
        state(later, "prepare")
        native("later-enabled", later, diagnostic=confirmed)
        native("collision-unconfirmed", collision, expected="unavailable")
        native("unrelated-unselected", unrelated, expected="unavailable")

        native("legacy-unregistered", linked, "write", expected="error", diagnostic="missing **Acceptance contract:**")
        put(linked, PLAN, BAD.encode())
        git(linked, "add", PLAN)
        staged(linked, 1, "missing **Acceptance contract:**")
        (linked / PLAN).unlink()
        digest = sha256(LEGACY).hexdigest()
        state(repo, "register-legacy", SPEC, "--confirm-sha256", digest)
        assert sha256((linked / SPEC).read_bytes()).hexdigest() == digest
        native("legacy-registered", linked, "write", diagnostic="verify coverage manually", write=True)
        staged(linked, 0, "verify coverage manually")

        git(repo, "clone", "-q", repo, clone)
        assert "unselected" in state(clone, "prepare")
        native("clone-unselected", clone, expected="unavailable")
        state(clone, "select", "enable")
        native("clone-legacy-still-unregistered", clone, "write", expected="error", diagnostic="missing **Acceptance contract:**")
        put(clone, PLAN, BAD.encode())
        git(clone, "add", PLAN)
        staged(clone, 1, "missing **Acceptance contract:**")

        (linked / PLAN).unlink()
        put(linked, SPEC, LEGACY + b"\n")
        git(linked, "add", SPEC)
        native("legacy-altered", linked, "write", expected="error", diagnostic="missing **Acceptance contract:**")
        staged(linked, 1, "missing **Acceptance contract:**")

        put(linked, SPEC, GOOD_SPEC.encode())
        git(linked, "add", SPEC)
        staged(linked, 1, "missing Verification coverage for AC-02")
        disable_snapshots = {}

        def disable(available):
            # The model has already received the linked checkout's tool list.
            assert STATUS in available
            disable_snapshots["before_disable"] = snapshot()
            assert "explicitly disabled" in state(repo, "select", "disable")
            disable_snapshots["after_disable"] = snapshot()
            assert disable_snapshots["before_disable"] == disable_snapshots["after_disable"]

        native("linked-loaded-live-disable", linked, "write", diagnostic="file successfully", write=True,
               before_tool=disable)
        staged(linked, 1, "missing Verification coverage for AC-02")
        native("linked-status-disabled", linked, diagnostic="Plan check disabled")
        assert len(disable_snapshots) == 2
        assert sha256((repo / SPEC).read_bytes()).hexdigest() == digest
        (out / "git-preservation.json").write_text(json.dumps({"before_select": before_select,
                                                               "after_select": after_select,
                                                               **disable_snapshots}, indent=2))
        server.shutdown()


if __name__ == "__main__":
    main()
