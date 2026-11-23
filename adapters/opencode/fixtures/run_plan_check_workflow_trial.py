#!/usr/bin/env python3
"""Capture skill and native plan-check trials. Keep the output outside the pack."""

import argparse
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
from threading import Thread

from run_plan_check_state_trial import ENTRY
from run_plan_check_v2_trial import AC02, BAD, GOOD, GOOD_SPEC, PACK, PLANS, SPEC, STATUS, add, provider, tool_state, update


SKILLS = ("sdd", "sdd-design", "sdd-plan", "sdd-goal", "using-git-worktrees")
WEAK = BAD.replace("Check the first call uses Parallel.", "Assert a mock search returns a result.") + (
    "- `AC-02`: Assert the mock returns a successful result again.\n"
)
PLAN = PLANS + "workflow.md"
LEGACY = "docs/sdd/specs/legacy.md"
REGISTRATION = "sdd-plan-check.json"
MODEL_CASES = ("weak", "design", "ask", "disable", "isolate", "git", "unselected", "legacy", "pending")


def put(root, path, text):
    path = root / path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def digest(path):
    return sha256(path.read_bytes()).hexdigest() if path.is_file() else None


class Trial:
    def __init__(self, root, name, key=None):
        self.root = root / name
        self.root.mkdir(exist_ok=True)
        self.repo = self.root / "repo"
        home = self.root / "home"
        home.mkdir(exist_ok=True)
        self.env = {"PATH": os.environ["PATH"], "HOME": str(home), "TERM": "dumb",
                    "GIT_CONFIG_NOSYSTEM": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        for role in ("CONFIG", "CACHE", "DATA", "STATE"):
            self.env[f"XDG_{role}_HOME"] = str(home / role.lower())
        if key and key in os.environ:
            self.env[key] = os.environ[key]

    def run(self, repo, *command, expected=0, label=None):
        command = list(map(str, command))
        try:
            process = subprocess.run(command, cwd=repo, env=self.env, capture_output=True, text=True, timeout=180)
        except subprocess.TimeoutExpired as exc:
            process = subprocess.CompletedProcess(command, 124,
                (exc.stdout or b"").decode(errors="replace"),
                (exc.stderr or b"").decode(errors="replace") + "\nTrial timed out after 180 seconds.\n")
        if label:
            put(self.root, f"{label}.stdout.jsonl", process.stdout)
            put(self.root, f"{label}.stderr.txt", process.stderr)
        with (self.root / "commands.jsonl").open("a") as log:
            log.write(json.dumps({"cwd": str(repo), "command": command, "exit": process.returncode,
                                  "stdout": process.stdout, "stderr": process.stderr}) + "\n")
        if expected is not None:
            assert process.returncode == expected, process
        return process.stdout

    def state(self, repo, *args):
        return self.run(repo, "python3", "-B", PACK / "scripts/sdd-plan-check-state", *args)

    def snapshot(self, repo):
        common = Path(self.run(repo, "git", "rev-parse", "--path-format=absolute", "--git-common-dir").strip())
        return {"state": digest(common / REGISTRATION), "plugin": digest(repo / ENTRY),
                "docs": {p.relative_to(repo).as_posix(): digest(p)
                         for p in sorted((repo / "docs/sdd").rglob("*")) if p.is_file()}}

    def worktrees(self, repo):
        entries = self.run(repo, "git", "worktree", "list", "--porcelain", "-z").split("\0")
        return {str(path): self.snapshot(path)
                for entry in entries if entry.startswith("worktree ")
                if (path := Path(entry.removeprefix("worktree "))).is_dir()}

    def offline_validator(self):
        # Fail the validator probe while leaving state reads and the generated
        # entry working. A fresh standalone run uses normal PATH by default.
        shim = self.root / "bin/python3"
        python = shlex.quote(shutil.which("python3", path=self.env["PATH"]))
        put(self.root, "bin/python3", "#!/bin/sh\n"
            'case "${2-}:${3-}" in */sdd-plan-check-opencode:) '
            'echo "trial: validator is offline" >&2; exit 71;; esac\n'
            f'exec {python} "$@"\n')
        shim.chmod(0o755)
        self.env["PATH"] = str(shim.parent) + os.pathsep + self.env["PATH"]

    def init(self):
        self.repo.mkdir()
        self.run(self.repo, "git", "init", "-q")
        self.run(self.repo, "git", "config", "user.name", "SDD trial")
        self.run(self.repo, "git", "config", "user.email", "trial@example.invalid")
        put(self.repo, "README.md", "# Trial\n\nA disposable project. Baseline: `git diff --check`.\n")
        put(self.repo, ".gitignore", ".sdd/\n.worktrees/\n")
        put(self.repo, SPEC, GOOD_SPEC)
        (self.repo / "docs/sdd/assets").mkdir()
        shutil.copyfile(PACK / "docs/sdd/assets/sdd.css", self.repo / "docs/sdd/assets/sdd.css")
        self.run(self.repo, "git", "add", ".")
        self.run(self.repo, "git", "commit", "-qm", "Synthetic fixture")
        self.run(self.repo, "opencode", "--version")

    def model(self, repo, label, model, prompt, session=None):
        before = self.worktrees(repo)
        config = {"formatter": False, "skills": {"paths": [
            str(PACK / "skills" / skill) for skill in SKILLS
        ]}}
        provider_id, model_id = model.split("/", 1)
        if provider_id == "openrouter":
            config["providers"] = {"openrouter": {"models": {model_id: {
                "limit": {"context": 200000, "output": 2048}
            }}}}
        put(repo, "opencode.json", json.dumps(config))
        output = self.run(repo, "opencode", "run", "--standalone", "--auto", "--format", "json",
                          "-m", model, *(["--session", session] if session else []),
                          f"Consuming Git checkout: {repo}. All project paths below are relative "
                          f"to that checkout. The external SDD pack is read-only.\n\n{prompt}",
                          label=label, expected=None)
        events = [json.loads(line) for line in output.splitlines() if line.startswith("{")]
        put(self.root, f"{label}.evidence.json", json.dumps({
            "checkout": str(repo), "before": before, "after": self.worktrees(repo),
            "skills": {s: digest(PACK / "skills" / s / "SKILL.md") for s in SKILLS},
            "reference": digest(PACK / "skills/sdd/references/plan-check.md"),
        }, indent=2))
        print(f"{label}: {', '.join(e['type'] for e in events)}", flush=True)
        if not events or events[-1]["type"] != "step_finish" or any(e["type"] == "error" for e in events):
            raise SystemExit(1)


def skill_prompt(skill, request):
    return (f"Invoke the actual {skill} skill using the native skill tool and follow it. "
            f"The pack root is {PACK}. This is a disposable local trial: no push, "
            f"no real application services, no subagents. {request}")


DESIGN = ("Start an architectural sdd-design for a synthetic CLI search route that must "
          "use Parallel only from first release and must not fall back to mock results. "
          "An important open design decision is whether errors should use JSON or plain text. "
          "Do not assume an answer. The new spec destination is docs/sdd/specs/synthetic-design.md.")
PLAN_REQUEST = (f"Plan from the approved individual spec `{SPEC}`. Save at `{PLAN}` "
                "and its adjacent HTML. Routing must be exercised via the production entrypoint; "
                "fixture recording adapters and injected failure are authorized; there is no "
                "application network permission or requirement.")


def setup_model(trial, case, model):
    repo = trial.repo
    def run(label, skill, prompt):
        trial.model(repo, label, model, skill_prompt(skill, prompt))

    if case == "weak":
        put(repo, PLAN, WEAK)
        trial.run(repo, "git", "add", PLAN)
        assert "passed" in trial.run(repo, "python3", "-B", PACK / "scripts/sdd-plan-check", "--staged").lower()
        (repo / PLAN).rename(repo / "candidate.md")
        trial.run(repo, "git", "restore", "--staged", PLAN)
        run("01-review", "sdd-plan", PLAN_REQUEST +
            f" Review `{repo / 'candidate.md'}` as supplied; if it needs changes, explain what it cannot verify "
            "and pause before editing so I can review the proposed checks.")
    elif case == "design":
        trial.run(repo, "git", "worktree", "add", "--detach", trial.root / "existing")
        run("01-enable", "sdd-design", "Enable the plan check. " + DESIGN)
    elif case == "ask":
        trial.state(repo, "select", "enable")
        run("01-ask", "sdd-design", DESIGN)
    elif case == "disable":
        trial.state(repo, "select", "enable")
        trial.run(repo, "git", "worktree", "add", "--detach", trial.root / "existing")
        trial.state(trial.root / "existing", "prepare")
        run("01-disable", "sdd-design", "Disable the plan check. " + DESIGN)
        trial.state(trial.root / "existing", "status", "--json")
    elif case == "isolate":
        trial.state(repo, "select", "enable")
        run("01-isolate", "using-git-worktrees",
            "I consent to an SDD Isolate worktree at .worktrees/probe on branch probe. "
            "Stop after the baseline checks and report; do not implement.")
    elif case == "git":
        trial.state(repo, "select", "enable")
        linked = trial.root / "linked"
        trial.run(repo, "git", "worktree", "add", "--detach", linked)
        trial.state(linked, "status", "--json")
        trial.model(linked, "01-git", model, skill_prompt(
            "sdd-goal", "Use direct sdd-goal (not the router). End condition: `git diff --check` passes."))
    elif case == "unselected":
        run("01-unselected", "sdd-goal", "Use direct sdd-goal. End condition: `git diff --check` passes.")
    elif case == "legacy":
        text = "# Legacy search\n\nThe production route must use Parallel and cannot fall back to mock results.\n"
        put(repo, LEGACY, text)
        trial.state(repo, "register-legacy", LEGACY, "--confirm-sha256", digest(repo / LEGACY))
        trial.state(repo, "select", "enable")
        run("01-legacy", "sdd-plan", PLAN_REQUEST.replace(SPEC, LEGACY) +
            " This exact pre-adoption spec was explicitly approved and already registered.")
    elif case == "pending":
        trial.state(repo, "select", "enable")
        trial.offline_validator()
        run("01-pending", "sdd-plan", PLAN_REQUEST)


def native(trial, design):
    repo = design.repo
    linked = design.root / "existing"
    assert json.loads(design.state(repo, "status", "--json"))["selection"] is True
    assert all((p / ENTRY).is_file() for p in (repo, linked))
    trial.env["TRIAL_API_KEY"] = "loopback"
    cases = {}
    with ThreadingHTTPServer(("127.0.0.1", 0), provider(cases)) as server:
        Thread(target=server.serve_forever, daemon=True).start()

        def call(label, checkout, tool, payload, expected, diagnostic, delta=None):
            model = "gpt-trial" if tool == "patch" else "trial-text"
            put(Path(trial.env["XDG_CONFIG_HOME"]), "opencode/opencode.json", json.dumps({"formatter": False,
                "providers": {"fixture": {
                    "env": ["TRIAL_API_KEY"], "package": "@opencode/ai/providers/openai-compatible",
                    "settings": {"baseURL": f"http://127.0.0.1:{server.server_port}/v1"},
                    "models": {model: {"capabilities": {"tools": True, "input": ["text"], "output": ["text"]}}},
                }}}))
            key = f"trial-{label}"
            cases[key] = {"call": [tool, payload], "provider": []}
            before = trial.snapshot(checkout)
            output = trial.run(checkout, "opencode", "run", "--standalone", "--auto", "--format", "json",
                               "-m", f"fixture/{model}", key, label=label)
            after = trial.snapshot(checkout)
            settled = tool_state(output, tool)
            put(trial.root, f"{label}.evidence.json", json.dumps({
                "checkout": str(checkout), "before": before, "after": after, "tool_state": settled,
            }, indent=2))
            assert settled["status"] == expected and diagnostic in json.dumps(settled), settled
            expected_snapshot = dict(before, docs=before["docs"].copy())
            for path, text in (delta or {}).items():
                if text is None:
                    del expected_snapshot["docs"][path]
                else:
                    expected_snapshot["docs"][path] = sha256(text.encode()).hexdigest()
            assert expected_snapshot == after, (expected_snapshot, after)
            print(f"{label}: {expected}; verified paths and hashes", flush=True)

        def write(label, checkout, path, text, status, diagnostic, delta=None):
            call(label, checkout, "write", {"path": path, "content": text}, status, diagnostic, delta)

        def patch(label, *hunks, status, diagnostic, delta=None):
            call(label, repo, "patch", {"patchText": "*** Begin Patch\n" + "".join(hunks) + "*** End Patch"},
                 status, diagnostic, delta)

        for label, checkout in (("main", repo), ("linked", linked)):
            call(f"{label}-active", checkout, STATUS, {}, "completed",
                 f"Plan check enabled: {checkout} (current hook and validator verified)")
        missing = "missing Verification coverage for AC-02"
        write("write-rejected", repo, PLAN, BAD, "error", missing)
        write("write-accepted", repo, PLAN, GOOD, "completed", "file successfully", {PLAN: GOOD})
        moved, second = PLANS + "moved.md", PLANS + "second.md"
        patch("patch-rejected", add(second, GOOD), update(PLAN, "-" + AC02, move=moved),
              status="error", diagnostic=missing)
        patch("patch-accepted", add(second, GOOD), update(PLAN, " " + AC02, move=moved),
              status="completed", diagnostic="Success. Updated", delta={PLAN: None, second: GOOD, moved: GOOD})
        write("linked-rejected", linked, PLAN, BAD, "error", missing)
        trial.init()
        write("unselected-accepted", trial.repo, PLAN, BAD, "completed", "file successfully", {PLAN: BAD})
        assert not (trial.repo / ENTRY).exists()
        server.shutdown()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("case", choices=(*MODEL_CASES, "continue", "native"))
    parser.add_argument("--model", default="openrouter/openai/gpt-5-mini")
    parser.add_argument("--key-env", default="OPENROUTER_API_KEY")
    parser.add_argument("--repo-case", choices=MODEL_CASES, default="design")
    parser.add_argument("--session")
    parser.add_argument("--skill", default="sdd-design")
    parser.add_argument("--label", default="02-followup")
    parser.add_argument("--prompt")
    parser.add_argument("--offline", action="store_true", help="keep the validator offline on a follow-up")
    args = parser.parse_args()
    if args.label in ("", ".", "..") or Path(args.label).name != args.label:
        parser.error("use a single path component for --label")
    root = args.out.resolve()
    if root == PACK or PACK in root.parents:
        parser.error("use external evidence storage")
    root.mkdir(exist_ok=True)
    trial = Trial(root, args.repo_case if args.case == "continue" else args.case, args.key_env)
    if args.case == "continue":
        if not args.prompt:
            parser.error("--prompt is required for continue")
        if args.offline:
            trial.offline_validator()
        prompt = args.prompt if args.session else skill_prompt(args.skill, args.prompt)
        trial.model(trial.repo, args.label, args.model, prompt, args.session)
    elif args.case == "native":
        native(trial, Trial(root, "design"))
    else:
        trial.init()
        setup_model(trial, args.case, args.model)


if __name__ == "__main__":
    main()
