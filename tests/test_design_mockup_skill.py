"""What sdd-design must say about mockups (no model calls).

Contract: docs/sdd/specs/2026-12-27-design-mockup-preview-design.md. Each rule is
a phrase its section cannot lose.
"""

import json
from pathlib import Path
import subprocess
import sys

import pytest

from gitutil import git, init_repo

ROOT = Path(__file__).resolve().parents[1]
SKILL = "skills/sdd-design/SKILL.md"
GUIDE = "skills/sdd-design/references/design-mockups.md"
HTML_DOCS = ROOT / "scripts" / "html-docs"

# (criterion, file, section, phrase)
RULES = [
    ("AC-01", SKILL, "Interview", "Before the first question about how something looks, read `<pack-root>/skills/sdd-design/references/design-mockups.md`."),
    ("AC-01", GUIDE, "Offer once", "When the first question about how something looks comes up in this design, ask whether to show mockups."),
    ("AC-01", GUIDE, "Offer once", "wait for the answer"),
    ("AC-01", GUIDE, "Offer once", "Ask this only once per design."),
    ("AC-01", GUIDE, "Offer once", "do not ask again; keep to the answer"),
    ("AC-01", GUIDE, "Offer once", "takes extra time and usage"),
    ("AC-02", GUIDE, "Offer once", "Declined: make no mockup in this design. Continue in text."),
    ("AC-03", GUIDE, "Which questions", "Use a mockup only for a question about how something looks"),
    ("AC-03", GUIDE, "Which questions", "Ask every other question in text, even after the human accepted mockups"),
    ("AC-03", GUIDE, "Which questions", 'ask "How many days should the data be kept?" in text'),
    ("AC-04", GUIDE, "Show it on the same computer", "design-mockup start <topic>"),
    ("AC-04", GUIDE, "Show it on the same computer", "put that URL in the chat"),
    ("AC-05", GUIDE, "Author the mockup", 'When the environment variable `CLAUDE_CODE_REMOTE` is `true`, follow "Show it in a cloud session".'),
    ("AC-05", GUIDE, "Show it in a cloud session", "Show the same HTML file inside the app with the host's file display tool."),
    ("AC-05", GUIDE, "Show it in a cloud session", '`SendUserFile` with `display: "render"`'),
    ("AC-05", GUIDE, "Show it in a cloud session", "ask them to press that file in the conversation to open it"),
    ("AC-05", GUIDE, "Show it in a cloud session", '"delivered" does not mean that the human can see the mockup'),
    ("AC-05", GUIDE, "Show it in a cloud session", "Do not start the server"),
    ("AC-05", GUIDE, "Show it in a cloud session", "do not give a `localhost` or `127.0.0.1` URL"),
    ("AC-05", GUIDE, "Show it in a cloud session", "A description in text does not replace showing the mockup."),
    ("AC-06", GUIDE, "Wait for the answer", "wait for the human to answer in the conversation"),
    ("AC-06", GUIDE, "Wait for the answer", "Showing a mockup is not agreement."),
    ("AC-06", GUIDE, "Wait for the answer", "Neither is an opened page or no reply."),
    ("AC-11", GUIDE, "Finish", "When the design ends, or is abandoned partway, stop the server"),
    ("AC-11", GUIDE, "Finish", "design-mockup stop <topic>"),
    ("AC-11", SKILL, "Endings", "follow `Keep the chosen mockup` and `Finish` in design-mockups.md"),
    ("AC-13", GUIDE, "Author the mockup", "Use no script and no reference to another file or site"),
    ("AC-13", GUIDE, "Author the mockup", "Before showing it, run the check"),
    ("AC-13", GUIDE, "Keep the chosen mockup", "Before saving it, run `design-mockup check` on it."),
    ("AC-14", GUIDE, "Keep the chosen mockup", "contains only the chosen option"),
    ("AC-14", GUIDE, "Keep the chosen mockup", "Save it as `docs/sdd/mockups/<spec-stem>.html`"),
    ("AC-14", GUIDE, "Keep the chosen mockup", "Link to it from the spec with a relative path"),
    ("AC-14", GUIDE, "Keep the chosen mockup", "Do not copy the comparison page or an option that was not chosen into `docs/`."),
    ("AC-14", GUIDE, "Keep the chosen mockup", "Do this only when the human has approved saving the spec."),
    ("AC-15", GUIDE, "When it cannot be shown", "Tell the human the reason"),
    ("AC-15", GUIDE, "When it cannot be shown", "ask whether to continue in text, and wait for the answer"),
    ("AC-15", GUIDE, "When it cannot be shown", "Do not switch to text silently."),
]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def section(text, heading):
    return " ".join(text.partition(f"\n## {heading}\n")[2].partition("\n## ")[0].split())


def broken_rules(texts):
    return [rule for rule in RULES if rule[3] not in section(texts[rule[1]], rule[2])]


def test_the_skill_keeps_every_mockup_rule():
    assert broken_rules({SKILL: read(SKILL), GUIDE: read(GUIDE)}) == []


@pytest.mark.parametrize("rule", RULES, ids=lambda rule: f"{rule[0]}-{rule[3][:40]}")
def test_losing_one_rule_is_noticed(rule):
    texts = {path: "\n" + "\n".join(
        f"## {line[3:]}\n" if line.startswith("## ") else line for line in read(path).splitlines()
    ) for path in (SKILL, GUIDE)}
    _, path, heading, phrase = rule
    before, marker, rest = texts[path].partition(f"\n## {heading}\n")
    body, end, after = rest.partition("\n## ")
    body = " ".join(body.split())
    assert phrase in body
    texts[path] = before + marker + body.replace(phrase, "") + end + after
    assert rule in broken_rules(texts)


def test_the_look_question_in_interview_practice_points_to_mockups_first():
    text = section(read("skills/sdd-design/references/interview-practice.md"), "Ungrillable and stop conditions")
    assert "if the human accepted mockups, settle it with a mockup" in text
    assert text.index("design-mockups.md") < text.index("as a spike")


def test_a_linked_mockup_passes_the_html_pair_check(tmp_path):
    init_repo(tmp_path)
    specs = tmp_path / "docs" / "sdd" / "specs"
    mockups = tmp_path / "docs" / "sdd" / "mockups"
    specs.mkdir(parents=True)
    mockups.mkdir()
    (mockups / "x.html").write_text(
        '<!DOCTYPE html><html lang="ja"><meta charset="utf-8"><title>x</title><p>B</p></html>',
        encoding="utf-8",
    )
    spec = "docs/sdd/specs/x.md"
    (tmp_path / spec).write_text(
        "# 画面\n\n## 見た目\n\n[選んだ画面案](../mockups/x.html)\n", encoding="utf-8"
    )

    def html_docs(*args):
        result = subprocess.run(
            [sys.executable, str(HTML_DOCS), *args], cwd=tmp_path, capture_output=True, text=True
        )
        return json.loads(result.stdout)

    prepared = html_docs("prepare", spec)
    title, look = (item["id"] for item in prepared["headings"])
    csp = (
        "default-src 'none'; img-src 'self' data:; style-src 'self'; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    )
    (tmp_path / "docs/sdd/specs/x.html").write_text(
        '<!DOCTYPE html>\n<html lang="ja">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<meta http-equiv="Content-Security-Policy" content="{csp}">\n'
        f'{prepared["meta"]}\n<title>画面</title>\n'
        '<link rel="stylesheet" href="../assets/sdd.css">\n</head>\n<body>\n'
        '<a class="skip-link" href="#content">本文へ移動</a>\n'
        '<header class="document-header"><p class="document-kind">Spec</p></header>\n'
        '<main id="content" tabindex="-1">\n'
        '<aside aria-label="Document outline">\n<details open>\n<summary>On this page</summary>\n'
        f'<nav aria-label="On this page">\n<a href="#{look}">見た目</a>\n</nav>\n</details>\n</aside>\n'
        f'<h1 id="{title}">画面</h1>\n<section><h2 id="{look}">見た目</h2>\n'
        '<p><a href="../mockups/x.html">選んだ画面案</a></p></section>\n'
        "</main>\n</body>\n</html>\n",
        encoding="utf-8",
    )
    checked = html_docs("check", "--paths", spec, "docs/sdd/specs/x.html")
    assert checked["decision"] == "allow", checked

    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "x")
    (mockups / "x.html").write_text("<p>changed</p>", encoding="utf-8")
    alone = html_docs("check", "--paths", "docs/sdd/mockups/x.html")
    assert alone["decision"] == "allow", alone
