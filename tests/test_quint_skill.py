"""What the skills must say about Quint in specs (no model calls).

Contract: docs/sdd/specs/2026-12-30-quint-spec-check-design.md. Each rule is a
phrase its section cannot lose.
"""

from pathlib import Path
import re
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from sddlib import quint_spec  # noqa: E402

SKILL = "skills/sdd-design/SKILL.md"
GUIDE = "skills/sdd-design/references/quint.md"
SECTIONS = "skills/sdd-design/references/spec-sections.md"
PLAN = "skills/sdd-plan/SKILL.md"
EXECUTE = "skills/sdd-execute/SKILL.md"
IMPLEMENTER = "skills/sdd-execute/implementer-prompt.md"
CONTRACT = "Acceptance contract for new individual architectural specs"
DIFFER = "If the spec's text and its Quint say different things"
NO_DEFAULT = "Never prefer either one by default."

# (criterion, file, section or None for the whole file, phrase)
RULES = [
    ("AC-01", SKILL, CONTRACT, "and `<pack-root>/skills/sdd-design/references/quint.md`"),
    ("AC-01", SECTIONS, "Quint", "Every new individual architectural spec has one `**Quint:**` line"),
    ("AC-01", GUIDE, "Which specs", "This applies only to a new individual architectural spec."),
    ("AC-01", GUIDE, "Which specs", "Do not write Quint in a bounded change, a spike, a roadmap, a plan, `CONTEXT.md`, or an ADR"),
    ("AC-01", GUIDE, "Which specs", "**Quint:** required"),
    ("AC-01", GUIDE, "Which specs", "**Quint:** none — <reason>"),
    ("AC-01", GUIDE, "Which specs", "Use `required` when the spec has a rule about order, state, or permission"),
    ("AC-01", GUIDE, "Which specs", "always give the reason"),
    ("AC-01", GUIDE, "Which specs", "tell the human which line you will use and why"),
    ("AC-04", GUIDE, "Write the rules", "at least one `observation` for each invariant"),
    ("AC-07", GUIDE, "Install", "ask the human whether to install it, and wait for the answer"),
    ("AC-07", GUIDE, "Install", "about 260 MB"),
    ("AC-07", GUIDE, "Install", "Only after they agree, run"),
    ("AC-07", GUIDE, "Install", "is not agreement to install"),
    ("AC-07", GUIDE, "Install", "If they decline, Node.js is missing, or the download fails, continue without a check"),
    ("AC-07", GUIDE, "Install", "Never install Node.js or Java yourself"),
    ("AC-07", GUIDE, "Install", "Ask once per design."),
    ("AC-07", GUIDE, "Install", "Ask only after the spec Markdown is saved and `html-docs check` has passed."),
    ("AC-08", SKILL, CONTRACT, "While `quint-spec check` returns `failed` or `error`, do not ask for approval of the spec."),
    ("AC-08", GUIDE, "Check", "| `failed` | A rule broke, or a situation in `unreached` never happened | Do not ask for approval."),
    ("AC-08", GUIDE, "Check", "Never report `error` as passed or as not checked."),
    ("AC-08", GUIDE, "When a rule breaks", "Do not ask for approval until the check passes."),
    ("AC-08", GUIDE, "When a rule breaks", "in plain words, without Quint names"),
    ("AC-08", GUIDE, "When a rule breaks", "ask which to use, and wait"),
    ("AC-08", GUIDE, "When a rule breaks", "The human makes every choice that changes the agreed behavior."),
    ("AC-08", GUIDE, "When a rule breaks", "write that exception as a rule in both the text and the Quint"),
    ("AC-08", GUIDE, "When a rule breaks", "Never make the check pass by removing or weakening an `invariant` or `observation`, lowering a limit"),
    ("AC-09", GUIDE, "Record the result", "`## Quint check`"),
    ("AC-09", GUIDE, "Record the result", "- the Quint version;"),
    ("AC-09", GUIDE, "Record the result", "- which check ran"),
    ("AC-09", GUIDE, "Record the result", "- the limits"),
    ("AC-09", GUIDE, "Record the result", "- the result;"),
    ("AC-09", GUIDE, "Record the result", "was not done, and why."),
    ("AC-09", GUIDE, "Record the result", "If the Quint changes before approval, check again and rewrite this section."),
    ("AC-09", GUIDE, "Ask for approval", "Before the question that asks for approval, tell the human which check ran and its result."),
    ("AC-09", GUIDE, "Ask for approval", "was not done and why, and let them choose"),
    ("AC-10", GUIDE, "Write the rules", "1. its acceptance condition with the ID"),
    ("AC-10", GUIDE, "Write the rules", "2. the rule in plain words"),
    ("AC-10", GUIDE, "Write the rules", "3. directly below, a `quint` code block with the same meaning."),
    ("AC-10", GUIDE, "Compare the text and the Quint", "before asking for approval, go through the rules one by one"),
    ("AC-11", GUIDE, "Compare the text and the Quint", "show both to the human, ask which is right, and wait"),
    ("AC-11", GUIDE, "Compare the text and the Quint", "Never prefer the text or the Quint by default."),
    ("AC-11", PLAN, None, DIFFER + ", stop, show both to the human, and ask which is right."),
    ("AC-11", PLAN, None, NO_DEFAULT),
    ("AC-11", EXECUTE, "Approved documents", "If the spec's text and its Quint differ, stop, show both to the human, and ask which is right."),
    ("AC-11", EXECUTE, "Approved documents", NO_DEFAULT),
    ("AC-11", IMPLEMENTER, None, DIFFER + ", return BLOCKED and quote both."),
    ("AC-11", IMPLEMENTER, None, NO_DEFAULT),
]
FILES = (SKILL, GUIDE, SECTIONS, PLAN, EXECUTE, IMPLEMENTER)


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def section(text, heading):
    """Return one section on one line, not ending it at a heading in a code block."""

    if heading is None:
        return " ".join(text.split())
    found, inside, fence = [], False, None
    for line in text.splitlines():
        mark = re.match(r" {0,3}(`{3,}|~{3,})", line)
        if mark and fence is None:
            fence = mark.group(1)
        elif mark and line.strip() == fence:
            fence = None
        elif fence is None and line.startswith("## "):
            inside = line == f"## {heading}"
            continue
        if inside:
            found.append(line)
    return " ".join(" ".join(found).split())


def holds(rule, texts):
    _, path, heading, phrase = rule
    return phrase in section(texts[path], heading)


def test_the_skills_keep_every_quint_rule():
    texts = {path: read(path) for path in FILES}
    assert [rule for rule in RULES if not holds(rule, texts)] == []


@pytest.mark.parametrize("rule", RULES, ids=lambda rule: f"{rule[0]}-{rule[1]}-{rule[3][:30]}")
def test_losing_one_rule_is_noticed(rule):
    _, path, heading, phrase = rule
    words = r"\s+".join(re.escape(word) for word in phrase.split())
    text = re.sub(words, "", read(path))
    assert not holds(rule, {path: text})


def test_every_result_has_a_next_action():
    table = section(read(GUIDE), "Check")
    assert set(re.findall(r"\| `([a-z-]+)` \|", table)) == {"result", *quint_spec.EXIT_CODES}


def test_the_numbers_match_the_command():
    guide, readme = read(GUIDE), read("README.md")
    assert f"({quint_spec.FULL_STEPS}, {quint_spec.SIMPLE_STEPS}, and {quint_spec.SAMPLES})" in guide
    assert quint_spec.DOWNLOAD_SIZE in guide and quint_spec.DOWNLOAD_SIZE in readme
    assert f"`{quint_spec.VERSION}`" in readme and f"Java {quint_spec.JAVA_MINIMUM}" in readme


def test_the_example_puts_the_id_and_the_text_right_above_the_quint():
    example = re.search(r"^````markdown\n(.*?)^````$", read(GUIDE), re.S | re.M).group(1)
    found = quint_spec.extract(example).text
    assert found.startswith("module page {") and found.rstrip().endswith("}")
    for word in ("action init", "action step", "invariant ", "observation "):
        assert word in found
    rule = "- `AC-01`: While the page is older than the text, it cannot be committed.\n\n```quint\n  invariant"
    assert rule in example
