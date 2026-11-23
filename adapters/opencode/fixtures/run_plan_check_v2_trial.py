#!/usr/bin/env python3
"""Run the plan guard against native tools using only disposable repos and loopback."""

import argparse
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
from threading import Thread


PACK = Path(__file__).resolve().parents[3]
PLUGIN = PACK / "adapters/opencode/plan_check_v2_plugin.ts"
PLANS = "docs/sdd/plans/"
SPEC = "docs/sdd/specs/parallel.md"
GOOD_SPEC = (
    "# Trial\n\n**Acceptance contract:** `sdd-ac-v1`\n\n## Acceptance Criteria\n\n"
    "- `AC-01`: Use Parallel from the first call.\n"
    "- `AC-02`: No simulated production fallback.\n"
)
BAD = (
    f"# Trial\n\n**Spec:** `{SPEC}`\n\n## Task 1: Parallel\n\n### Verification\n\n"
    "- `AC-01`: Check the first call uses Parallel.\n"
)
AC02 = "- `AC-02`: Check that production has no simulated fallback."
GOOD = BAD + AC02 + "\n"
STATUS = "sdd_plan_check_status"


def add(path, content):
    body = "".join("+" + line + "\n" for line in content.splitlines())
    return f"*** Add File: {path}\n{body}"


def update(path, change, move=None, context="", eof=False):
    move_line = f"*** Move to: {move}\n" if move is not None else ""
    eof_line = "*** End of File\n" if eof else ""
    return f"*** Update File: {path}\n{move_line}@@{context}\n{change}\n{eof_line}"


def digest_tree(repo):
    files = [*repo.glob("docs/sdd/**/*.md"), repo / "notes.txt"]
    return {
        p.relative_to(repo).as_posix(): sha256(p.read_bytes()).hexdigest()
        for p in sorted(files) if p.is_file()
    }


def tool_state(output, tool):
    events = [json.loads(line) for line in output.splitlines() if line.startswith("{")]
    matches = [e["part"]["state"] for e in events if e.get("part", {}).get("tool") == tool]
    assert len(matches) == 1, events
    return matches[0]


def provider(cases):
    class API(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            messages = body.get("messages", [])
            user_messages = [m["content"] for m in messages if m.get("role") == "user"]
            case = next((case for label, case in cases.items() if label in json.dumps(user_messages)), None)
            tool_calls = []
            if case is not None:
                available = [t["function"]["name"] for t in body.get("tools", []) if t["type"] == "function"]
                case["provider"].append({"path": self.path, "available": available})
                tool, arguments = case["call"]
                if tool in available and not any(m["role"] == "tool" for m in messages):
                    if before_tool := case.pop("before_tool", None):
                        before_tool(available)
                    tool_calls = [{"index": 0, "id": "call_trial", "type": "function",
                                   "function": {"name": tool, "arguments": json.dumps(arguments)}}]
            packet = {"id": "trial", "object": "chat.completion.chunk", "created": 0, "model": body.get("model")}
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            delta = {"role": "assistant", **({"tool_calls": tool_calls} if tool_calls else {"content": "Done."})}
            for data in [
                {**packet, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                {**packet, "choices": [{"index": 0, "delta": {},
                                      "finish_reason": "tool_calls" if tool_calls else "stop"}]},
            ]:
                self.wfile.write(f"data: {json.dumps(data)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")

        def log_message(self, *_):
            pass

    return API


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="a new evidence directory outside the pack")
    args = parser.parse_args()
    out = args.out.resolve()
    if out == PACK or PACK in out.parents:
        parser.error("use a directory outside the pack")
    out.mkdir()
    version = subprocess.check_output(["opencode", "--version"], text=True).strip()
    print(version, flush=True)
    cases = {}

    with ThreadingHTTPServer(("127.0.0.1", 0), provider(cases)) as server:
        Thread(target=server.serve_forever, daemon=True).start()

        def run(label, tool, payload, *, expected, text, changed=None, broken=False, unloaded=False, disabled=False,
                legacy=False):
            case_dir = out / label
            repo = case_dir / "repo"
            repo.mkdir(parents=True)
            home = case_dir / "home"
            home.mkdir()
            env = {"PATH": os.environ["PATH"], "HOME": str(home), "TERM": "dumb", "TRIAL_API_KEY": "loopback"}
            for role in ("CONFIG", "CACHE", "DATA", "STATE"):
                env[f"XDG_{role}_HOME"] = str(home / role.lower())
            subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
            spec = "# Legacy\n" if legacy else GOOD_SPEC
            for path, content in {SPEC: spec, PLANS + "existing.md": GOOD, PLANS + "legacy.md": "old invalid\n"}.items():
                file = repo / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(content)
            if not unloaded:
                entry = repo / ".opencode/plugins/plan-check/index.ts"
                entry.parent.mkdir(parents=True)
                flags = ', python: "/nonexistent/sdd-python3"' if broken else ""
                registrations = f", legacySpecs: {json.dumps({SPEC: sha256(spec.encode()).hexdigest()})}" if legacy else ""
                entry.write_text(
                    f'import {{ createPlanCheckV2Plugin }} from {json.dumps(str(PLUGIN))}\n'
                    f"export default createPlanCheckV2Plugin({{ loadState: () => ({{ enabled: "
                    f"{str(not disabled).lower()}{registrations} }}){flags} }})\n"
                )
            model = "gpt-trial" if tool == "patch" else "trial-text"
            (repo / "opencode.json").write_text(json.dumps({
                "formatter": False,
                "providers": {"fixture": {
                    "name": "Fixture", "env": ["TRIAL_API_KEY"],
                    "package": "@opencode/ai/providers/openai-compatible",
                    "settings": {"baseURL": f"http://127.0.0.1:{server.server_port}/v1"},
                    "models": {model: {"capabilities": {"tools": True, "input": ["text"], "output": ["text"]}}},
                }},
            }))
            trial = "trial-" + label
            cases[trial] = case = {"call": [tool, payload], "provider": []}
            command = ["opencode", "run", "--standalone", "--auto", "--format", "json", "-m", f"fixture/{model}", trial]
            before = digest_tree(repo)
            process = subprocess.run(command, cwd=repo, env=env, capture_output=True, text=True, timeout=45)
            after = digest_tree(repo)
            (case_dir / "stdout.jsonl").write_text(process.stdout)
            (case_dir / "stderr.txt").write_text(process.stderr)
            evidence = {"version": version, "command": command, "exit": process.returncode,
                        "configured_state": "disabled" if disabled else "unregistered" if unloaded else "enabled",
                        "checkout": str(repo), "before": before, "after": after, **case}
            path = case_dir / "evidence.json"
            path.write_text(json.dumps(evidence, indent=2))
            if unloaded:
                assert any(request["available"] for request in case["provider"]), path
                assert not any(tool in request["available"] for request in case["provider"]), path
            else:
                state = tool_state(process.stdout, tool)
                path.write_text(json.dumps({**evidence, "tool_state": state}, indent=2))
                assert state["status"] == expected and text in json.dumps(state, ensure_ascii=False), path
            wanted = before.copy()
            for file, content in (changed or {}).items():
                if content is None:
                    del wanted[file]
                else:
                    wanted[file] = sha256(content.encode()).hexdigest()
            assert after == wanted, path
            print(f"{label}: {expected}; verified before/after paths and hashes", flush=True)

        existing = PLANS + "existing.md"
        new = PLANS + "new.md"
        moved = PLANS + "moved draft.md"
        legacy = PLANS + "legacy.md"

        def write(label, file, content, **kwargs):
            run(label, "write", {"path": file, "content": content}, **kwargs)

        def patch(label, *hunks, **kwargs):
            run(label, "patch", {"patchText": "*** Begin Patch\n" + "".join(hunks) + "*** End Patch"}, **kwargs)

        denied = {"expected": "error", "text": "missing Verification coverage for AC-02"}
        written = {"expected": "completed", "text": "file successfully"}
        patched = {"expected": "completed", "text": "Success. Updated"}
        write("write-new-invalid", new, BAD, **denied)
        write("write-update-invalid", existing, BAD, **denied)
        write("write-corrected", new, GOOD, changed={new: GOOD}, **written)
        patch("patch-new-invalid", add(new, BAD), **denied)
        patch("patch-update-invalid", update(existing, "-  " + AC02 + " ", eof=True), **denied)
        patch("patch-fuzzy-control-disabled", update(existing, "-  " + AC02 + " ", eof=True),
              disabled=True, changed={existing: BAD}, **patched)
        patch("patch-move-invalid", update(existing, "-" + AC02, move=moved, eof=True), **denied)
        patch("patch-batch-invalid", add(new, GOOD), update(existing, "-" + AC02, move=moved), **denied)
        patch("patch-corrected", add(new, GOOD), update(existing, " " + AC02, move=moved),
              changed={new: GOOD, moved: GOOD, existing: None}, **patched)
        patch("patch-spec-conflict", add(new, GOOD), add(SPEC, GOOD_SPEC + "\n# Edit\n"),
              expected="error", text=f"change {SPEC} in a separate call")
        patch("patch-unknown-candidate", update(existing, "-not in source"), expected="error", text="cannot determine")
        write("write-broken-validator", new, GOOD, broken=True, expected="error", text="cannot run plan validator")
        write("write-spec-only", SPEC, "spec only\n", broken=True, changed={SPEC: "spec only\n"}, **written)
        patch("patch-unrelated", add("notes.txt", "outside scope\n"), broken=True,
              changed={"notes.txt": "outside scope\n"}, **patched)
        write("write-unchanged", legacy, "old invalid\n", broken=True, **written)
        patch("patch-delete-only", f"*** Delete File: {legacy}\n", broken=True, changed={legacy: None}, **patched)
        write("write-registered-legacy", new, BAD, legacy=True, changed={new: BAD},
              expected="completed", text="verify coverage manually")
        run("status-current", STATUS, {}, expected="completed", text="current hook and validator verified")
        run("status-other-session-broken", STATUS, {}, broken=True, expected="error", text="Plan check pending")
        run("status-disabled", STATUS, {}, disabled=True, expected="completed", text="Plan check disabled")
        run("status-no-registration", STATUS, {}, unloaded=True, expected="unavailable", text="")
        server.shutdown()


if __name__ == "__main__":
    main()
