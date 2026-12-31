"""What the skills must say about replaying a spec's Quint (no model calls).

Contract: docs/sdd/specs/2026-12-31-quint-replay-design.md. Each rule is a
phrase its section cannot lose.
"""

import json
import re

import pytest

from sddlib import quint_spec
from test_quint_replay_fixtures import EXAMPLE, VERSIONS, pinned
from test_quint_skill import ROOT, read, section

REPLAY = "skills/sdd/references/quint-replay.md"
QUINT = "skills/sdd-design/references/quint.md"
EXPLORE = "skills/sdd-design/references/exploration.md"
SECTIONS = "skills/sdd-design/references/spec-sections.md"
PLAN = "skills/sdd-plan/SKILL.md"
EXECUTE = "skills/sdd-execute/SKILL.md"
IMPLEMENTER = "skills/sdd-execute/implementer-prompt.md"
FINISH = "skills/sdd-finish/SKILL.md"
ROUTER = "skills/sdd/SKILL.md"
POINTER = "<pack-root>/skills/sdd/references/quint-replay.md"
CHANGE = "Change rules of an earlier spec"

# (criterion, file, section or None for the whole file, phrase)
RULES = [
    ("AC-04", REPLAY, "Later changes", "A change is complete only when each one passes on the final code, or the human has allowed an exception for this change."),
    ("AC-04", REPLAY, "Later changes", "An earlier pass or an earlier exception does not count."),
    ("AC-04", EXECUTE, "Approved documents", "For a plan with a `## Replay` section, follow `" + POINTER + "`, as must a subagent."),
    ("AC-04", EXECUTE, "Approved documents", "A Task is not complete until its replay steps are done."),
    ("AC-04", IMPLEMENTER, None, POINTER + " first and follow it."),
    ("AC-04", IMPLEMENTER, None, "Do not report DONE until its steps are finished."),
    ("AC-05", REPLAY, "Break each rule once", "Do this for every replayed rule"),
    ("AC-05", REPLAY, "Break each rule once", "the output must show a different state"),
    ("AC-05", REPLAY, "Break each rule once", "A compile error or an exception does not count."),
    ("AC-05", REPLAY, "Break each rule once", "If the replay does not notice, correct the driver, commit it, and start this rule again."),
    ("AC-06", REPLAY, "Break each rule once", "Never commit the broken code."),
    ("AC-06", REPLAY, "Break each rule once", "confirm with `git diff` that nothing of it is left"),
    ("AC-06", REPLAY, "Break each rule once", "The Task is not complete until that replay passes."),
    ("AC-07", REPLAY, "When it cannot run", "Stop. Tell the human what is missing and why the replay cannot run"),
    ("AC-07", REPLAY, "When it cannot run", "- fix the environment, so that the replay runs;"),
    ("AC-07", REPLAY, "When it cannot run", "- use ordinary tests instead, this time only."),
    ("AC-07", REPLAY, "When it cannot run", "Wait for the answer."),
    ("AC-07", REPLAY, "When it cannot run", "Never switch to ordinary tests on your own"),
    ("AC-07", REPLAY, "When it cannot run", "An exception covers this change only."),
    ("AC-07", REPLAY, "Run it", '| `not-run` | Quint or Node.js is missing | Follow "When it cannot run" |'),
    ("AC-07", REPLAY, "Run it", "Never report it as passed or as `not-run`"),
    ("AC-07", IMPLEMENTER, None, "Where it says to stop and ask the human, return NEEDS_CONTEXT"),
    ("AC-08", REPLAY, "Later changes", "stop, and ask the human whether to change the old rule or the new behavior"),
    ("AC-08", REPLAY, "Later changes", "Until they decide, do not rewrite the replay or the Quint, and do not report the work as complete."),
    ("AC-08", REPLAY, "When the replay fails", "Never make a replay pass by changing the copy, the Quint, or what the driver compares or returns."),
    ("AC-08", REPLAY, "When the replay fails", "If the spec looks wrong, stop, show the human both results, and ask."),
    ("AC-09", REPLAY, "Plan it", "Add a top-level `## Replay` section to the plan"),
    ("AC-09", REPLAY, "Plan it", "- for each rule in the Quint, whether it is replayed;"),
    ("AC-09", REPLAY, "Plan it", "- for each rule that is not, the reason and the other way to verify it."),
    ("AC-09", REPLAY, "Plan it", "- the library and its version."),
    ("AC-09", REPLAY, "Plan it", "- where the copy and the driver go;"),
    ("AC-09", REPLAY, "Plan it", "- the replay command;"),
    ("AC-09", REPLAY, "Plan it", 'If the replay cannot run, do not save the plan: follow "When it cannot run".'),
    ("AC-09", REPLAY, "When it cannot run", "a rule turns out after approval to be one that cannot be replayed"),
    ("AC-09", PLAN, "Task content", "When the spec says `**Quint:** required`, read `" + POINTER + "` before drafting"),
    ("AC-09", PLAN, "Task content", "stop and ask before saving the plan"),
    ("AC-10", REPLAY, "When it applies", "Write an ordinary test for each rule in the Quint."),
    ("AC-10", REPLAY, "When it applies", "Say in the plan and in the replay record that nothing was replayed"),
    ("AC-10", REPLAY, "Keep the record", 'Write it for another language too, with "none" as the command.'),
    ("AC-11", REPLAY, "Write the driver", "Never return a value the spec expects as if the code had produced it."),
    ("AC-11", REPLAY, "Write the driver", "Start every sequence from a new state."),
    ("AC-11", REPLAY, "Write the driver", "fail on an action you do not know"),
    ("AC-11", REPLAY, "Write the driver", "Compare all state that a rule depends on."),
    ("AC-11", REPLAY, "Write the driver", "write the reason in the replay record"),
    ("AC-11", REPLAY, "Write the driver", "Never edit the copy by hand"),
    ("AC-12", REPLAY, "Write the driver", "with a command of its own"),
    ("AC-12", REPLAY, "Write the driver", "The project's ordinary test command must not need Quint"),
    ("AC-12", REPLAY, "Keep the record", "Write `docs/sdd/replays/<name>.md`"),
    ("AC-13", REPLAY, "Later changes", "Run every recorded replay on the final code"),
    ("AC-13", REPLAY, "Later changes", "If there are no records, do nothing more here."),
    ("AC-13", FINISH, None, 'follow "Later changes" in `' + POINTER + "`. Do not show the menu until every replay"),
    ("AC-13", ROUTER, "Implementation entry", 'follow "Later changes" in `' + POINTER + "`"),
    ("AC-13", ROUTER, "Implementation entry", "Before you report a code change made without a plan as complete"),
    ("AC-14", QUINT, CHANGE, "Write every rule in the new spec, in the text and in Quint, including the rules that stay as they are."),
    ("AC-14", QUINT, CHANGE, "write all the rules of each of them"),
    ("AC-14", QUINT, CHANGE, "Before saving, show the human the earlier rules in three lists: changed, unchanged, and removed."),
    ("AC-14", QUINT, CHANGE, "wait until they confirm"),
    ("AC-14", QUINT, CHANGE, "top-level `## Changed rules` section"),
    ("AC-14", QUINT, CHANGE, "Leave the earlier spec and plan, Markdown and HTML, as they are."),
    ("AC-14", SECTIONS, "Quint", "also has a `## Changed rules` section"),
    ("AC-14", EXPLORE, "Explore", "If `docs/sdd/replays/` exists, read the records there"),
    ("AC-14", REPLAY, "Replace an earlier replay", "Export the new spec over the old copy, and change the driver to match it."),
    ("AC-14", REPLAY, "Replace an earlier replay", "put the new spec as the current spec"),
    ("AC-14", REPLAY, "Replace an earlier replay", "break each rule once again"),
    ("AC-14", REPLAY, "Replace an earlier replay", "The work is not complete while the old replay is still in place."),
]


def test_the_skills_keep_every_replay_rule():
    assert [rule for rule in RULES if rule[3] not in section(read(rule[1]), rule[2])] == []


@pytest.mark.parametrize("rule", RULES, ids=lambda rule: f"{rule[0]}-{rule[1]}-{rule[3][:30]}")
def test_losing_one_rule_is_noticed(rule):
    _, path, heading, phrase = rule
    words = r"\s+".join(re.escape(word) for word in phrase.split())
    assert phrase not in section(re.sub(words, "", read(path)), heading)


def test_every_condition_for_the_skills_has_a_rule():
    assert {rule[0] for rule in RULES} == {f"AC-{number:02}" for number in range(4, 15)}


def test_every_result_has_a_next_action():
    table = section(read(REPLAY), "Run it")
    assert set(re.findall(r"\| `([a-z-]+)` \|", table)) == {"result", *quint_spec.REPLAY_EXIT_CODES}


def test_the_example_record_has_every_item():
    record = re.search(r"^````markdown\n(.*?)^````$", read(REPLAY), re.S | re.M).group(1)
    for item in (
        "Current spec", "Replaced specs", "Copy", "Driver", "Command", "Versions", "Tried",
        "Not compared", "Without this pack", "Exceptions",
    ):
        assert re.search(rf"^- {item}: \S", record, re.M), item
    assert "| Rule | Replayed | Broken on purpose | Other verification |" in record


def test_the_versions_are_the_same_everywhere():
    guide, readme = read(REPLAY), read("README.md")
    assert pinned(EXAMPLE)[0] == VERSIONS
    names = {"rust": "quint-connect", "js": "@firfi/quint-connect", "python": "pytest-quint-connect"}
    for language, version in VERSIONS.items():
        assert f"| `{names[language]}` | `{version}` |" in guide
        assert f"`{names[language]}` {version}" in readme
        assert f"| `{language}/` |" in guide and (EXAMPLE / language).is_dir()
    assert f'"quint_version": "{quint_spec.VERSION}"' in guide
    settings = json.loads((EXAMPLE / "python" / "quint-connect.json").read_text())
    assert settings["convention"] == "mbt" and "init" in settings["actions"]


def test_the_files_the_guide_names_exist():
    for path in re.findall(r"<pack-root>/([\w./-]+)", read(REPLAY)):
        assert (ROOT / path).exists(), path
