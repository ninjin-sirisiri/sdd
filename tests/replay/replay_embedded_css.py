"""Replays the spec's Quint on the real commands, hooks and commits.

Not named like a test, so pytest needs its path.  ``docs/sdd/replays/`` has the
command.  Only the ``claude`` executable is a stand-in, and waits are shorter.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest
from pytest_quint_connect import quint_contract

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(ROOT / path) for path in ("scripts", "tests", "adapters", "adapters/claude")
]

from gitutil import git, init_repo  # noqa: E402
from sddlib import html_auto_state, html_worker  # noqa: E402
from sddlib.html_docs import main as html_docs  # noqa: E402
from sddlib.html_policy import resolve_target  # noqa: E402
from test_html_worker import FAKE, FAST, PAGE, SPEC, Fake  # noqa: E402
import html_docs_hook  # noqa: E402
import html_worker_hook  # noqa: E402

CSS = "docs/sdd/assets/sdd.css"
MARKDOWN = [
    f"# 保存の設計\n\n{name}の内容です。\n\n## 背景\n\n上限を決める。\n" for name in "甲乙丙"
]
STYLES = [f"body {{ --version: {number}; }}\n" for number in range(3)]
# The version of the wording is a mark that the checks do not compare.
MARKS = "いろはに"
MESSAGE = "change"


def body(markdown: int, text: int) -> str:
    return (
        f'<h1>保存の設計</h1>\n<p class="目印{MARKS[text]}">{"甲乙丙"[markdown]}の内容です。</p>\n'
        "<section><h2>背景</h2>\n<p>上限を決める。</p></section>\n"
    )


def model_output(markdown: int, text: int) -> str:
    return (
        '<h1 data-src="u1">保存の設計</h1>\n'
        f'<p data-src="u2">{"甲乙丙"[markdown]}の内容です。目印{MARKS[text]}</p>\n'
        '<h2 data-src="u3">背景</h2>\n<p data-src="u4">上限を決める。</p>'
    )


def digest(markdown: str) -> str:
    return f"sha256:{hashlib.sha256(markdown.encode()).hexdigest()}"


def page_versions(page: str) -> dict[str, int]:
    """Read every version from the page itself."""

    found = re.findall(r'name="sdd-source-digest" content="([^"]*)"', page)
    assert len(found) <= 1
    return {
        "body": "甲乙丙".index(re.search("([甲乙丙])の内容です", page)[1]),
        "text": MARKS.index(re.search(f"目印([{MARKS}])", page)[1]),
        "digest": [digest(text) for text in MARKDOWN].index(found[0]) if found else -1,
        "style": int(re.search(r"--version: (\d)", page)[1]),
    }


class Driver:
    def __init__(self, home: Path, templates: dict[bool, Path], fake: Fake) -> None:
        self.home, self.templates, self.fake = home, templates, fake
        self.root = home / "repo"
        self.flags: dict[str, bool] = {}

    # -- what the real code is asked to do

    def docs(self, *arguments: str) -> int:
        with contextlib.redirect_stdout(io.StringIO()):
            return html_docs(list(arguments))

    def ai_writes(self, content: str) -> bool:
        """The working AI's ``Write``; saved only if the real hook allows it."""

        answer = html_docs_hook.handle_payload({
            "hook_event_name": "PreToolUse", "cwd": str(self.root), "tool_name": "Write",
            "tool_input": {"file_path": str(self.root / PAGE), "content": content},
        })
        if answer["hookSpecificOutput"].get("permissionDecision") == "deny":
            return False
        (self.root / PAGE).write_text(content, encoding="utf-8")
        self.flags["mainWrote"] = True
        return True

    def commit(self, *paths: str, hook: bool = True) -> None:
        """Commit these files if the hook and the pre-commit check allow it."""

        before = self.versions("HEAD")
        git(self.root, "add", "--", *paths)
        command = json.dumps({
            "hook_event_name": "PreToolUse", "cwd": str(self.root), "tool_name": "Bash",
            "tool_input": {"command": f"git commit -m {MESSAGE}"},
        })
        if (hook and html_worker_hook.commit_denial(command)) or self.docs("check", "--staged"):
            git(self.root, "reset", "-q")
            return
        git(self.root, "commit", "-q", "-m", MESSAGE)
        after = self.versions("HEAD")
        if after["md"] == before["md"]:
            self.flags["textCommittedAlone"] |= after["text"] != before["text"]
            self.flags["styleCommittedAlone"] |= after["style"] != before["style"]
        self.flags["oldCssCommitted"] |= after["style"] != self.css_version()

    def step(self, step) -> None:
        action = getattr(self, f"do_{step.action}", None)
        if action is None:
            raise ValueError(f"unknown action {step.action}")
        action(step.args)

    def do_init(self, args) -> None:
        shutil.rmtree(self.root, ignore_errors=True)
        shutil.copytree(self.templates[args["a"]], self.root)
        os.chdir(self.root)
        self.flags = dict.fromkeys(
            ("mainWrote", "finishRefused", "restyledStale", "textCommittedAlone",
             "styleCommittedAlone", "oldCssCommitted"), False,
        )

    def do_editMarkdown(self, _args) -> None:
        (self.root / SPEC).write_text(MARKDOWN[self.now()["md"] + 1], encoding="utf-8")
        # Must be refused.  Without the hook, which would first create the HTML.
        self.commit(SPEC, PAGE, hook=False)

    def do_editCss(self, _args) -> None:
        (self.root / CSS).write_text(STYLES[self.css_version() + 1], encoding="utf-8")

    def do_saveBody(self, args) -> None:
        # An AI that keeps the rest of the page and leaves out the digest.
        page = (self.root / PAGE).read_text(encoding="utf-8")
        text = body(args["b"], self.now()["text"] + 1)
        page = re.sub(r'<meta name="sdd-source-digest"[^>]*>\n', "", page)
        page = re.sub(
            r"(<main[^>]*>\n).*(\n</main>)", lambda m: m[1] + text + m[2], page, flags=re.DOTALL
        )
        self.ai_writes(page)
        self.commit(SPEC, PAGE)  # must be refused: the body is not finished

    def do_finish(self, _args) -> None:
        self.docs("finish", SPEC)

    def do_refuseFinish(self, _args) -> None:
        before = (self.root / PAGE).read_bytes()
        code = self.docs("finish", SPEC)
        self.flags["finishRefused"] |= code != 0 and (self.root / PAGE).read_bytes() == before

    def do_workerSave(self, _args) -> None:
        now = self.now()
        self.ai_writes(body(now["md"], now["text"]))  # must be refused
        self.fake.plan(author=[{"result": model_output(now["md"], now["text"] + 1)}])
        html_worker.author(resolve_target(self.root, SPEC))
        self.commit(PAGE)  # must be refused: its text changed without the Markdown

    def do_restyle(self, _args) -> None:
        before = self.now()
        self.docs("restyle", SPEC)
        restyled = self.now()["style"] != before["style"]
        self.flags["restyledStale"] |= restyled and before["digest"] != before["md"]

    def do_commitPair(self, _args) -> None:
        self.commit(SPEC, PAGE)

    def do_commitStyleOnly(self, _args) -> None:
        self.commit(PAGE)

    def do_rest(self, _args) -> None:
        pass

    # -- what the real files say

    def css_version(self) -> int:
        return STYLES.index((self.root / CSS).read_text(encoding="utf-8"))

    def versions(self, revision: str | None) -> dict[str, int]:
        def read(path: str) -> str:
            if revision is None:
                return (self.root / path).read_text(encoding="utf-8")
            return git(self.root, "show", f"{revision}:{path}")

        return {"md": MARKDOWN.index(read(SPEC)), **page_versions(read(PAGE))}

    def now(self) -> dict[str, int]:
        return self.versions(None)

    def observe(self) -> dict[str, object]:
        committed = self.versions("HEAD")
        return {"s": {
            "auto": html_auto_state.load_setting(self.root).status != html_auto_state.DISABLED,
            "css": self.css_version(),
            **self.now(),
            **{f"c{name[0].upper()}{name[1:]}": value for name, value in committed.items()},
            **self.flags,
        }}


@pytest.fixture
def embedded_css_driver(tmp_path_factory, monkeypatch):
    home = tmp_path_factory.mktemp("replay").resolve()
    box, binary = home / "box", home / "bin"
    box.mkdir()
    binary.mkdir()
    (binary / "claude").write_text(f"#!{sys.executable}\n{FAKE}")
    (binary / "claude").chmod(0o755)
    others = [
        entry for entry in os.environ["PATH"].split(os.pathsep)
        if not (Path(entry) / "claude").exists()
    ]
    monkeypatch.setenv("PATH", os.pathsep.join([str(binary), *others]))
    monkeypatch.setenv("FAKE_CLAUDE_BOX", str(box))
    monkeypatch.setenv("CLAUDECODE", "1")
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.setattr(html_worker, "LIMITS", html_worker.Limits(**FAST))
    monkeypatch.chdir(home)
    fake = Fake(box)

    templates = {}
    for auto in (True, False):
        root = templates[auto] = home / ("auto" if auto else "manual")
        for path, content in ((SPEC, MARKDOWN[0]), (CSS, STYLES[0]), (PAGE, body(0, 0))):
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(content, encoding="utf-8")
        init_repo(root)
        os.chdir(root)
        if auto:
            html_auto_state.enable(root)
            fake.plan(author=[{"result": model_output(0, 0)}])
            outcome = html_worker.author(resolve_target(root, SPEC))
            assert outcome.status == "saved", outcome.message
        else:
            with contextlib.redirect_stdout(io.StringIO()) as output:
                assert html_docs(["finish", SPEC]) == 0, output.getvalue()
        git(root, "add", ".")
        git(root, "commit", "-q", "-m", "start")
    return lambda context: Driver(home, templates, fake)


test_embedded_css = quint_contract("quint-connect.json", driver="embedded_css_driver")
