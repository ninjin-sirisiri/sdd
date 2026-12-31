"""Structure checks for every skills/*/SKILL.md (no model calls).

Contract (docs/sdd/specs/2026-12-02-skill-restructure-design.md):
- each SKILL.md is at most 16,000 characters (UTF-8 decoded, frontmatter included);
- every `<pack-root>/skills/...` reference in a SKILL.md points at a file in the pack;
- sdd-design keeps its approval and saving gates as headings in SKILL.md.

The interview-alignment contract also keeps the new interview rules inline.

Who implements plan Tasks, and the independent check
(docs/sdd/specs/2026-12-25-execution-mode-comparison-design.md): the adopted text is
the evaluated one, applies to Claude Code only, and leaves the records and stops alone.
"""

from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

import pytest

from gitutil import git, init_repo
from sddlib.ledger import extract_baseline, extract_plan, parse_ledger

ROOT = Path(__file__).resolve().parents[1]
SDD_DESIGN_SKILL = ROOT / "skills" / "sdd-design" / "SKILL.md"
SKILL_LIMIT = 16_000
REFERENCE_PATTERN = re.compile(r"<pack-root>/(skills/[^\s`'\"<>()\[\]]+)")


def skill_files(pack_root):
    return sorted(Path(pack_root).glob("skills/*/SKILL.md"))


def oversized_skills(pack_root, limit=SKILL_LIMIT):
    """Return (file name relative to the pack, character count) for each SKILL.md over the limit."""
    pack_root = Path(pack_root)
    found = []
    for path in skill_files(pack_root):
        count = len(path.read_text(encoding="utf-8"))
        if count > limit:
            found.append((path.relative_to(pack_root).as_posix(), count))
    return found


def references_in(text):
    refs = []
    for match in REFERENCE_PATTERN.finditer(text):
        target = match.group(1).rstrip(".,;:")
        if target not in refs:
            refs.append(target)
    return refs


def missing_references(pack_root):
    """Return (referencing SKILL.md, referenced path) for each `<pack-root>/skills/...` reference
    that does not name an existing file in the pack."""
    pack_root = Path(pack_root)
    found = []
    for path in skill_files(pack_root):
        source = path.relative_to(pack_root).as_posix()
        for target in references_in(path.read_text(encoding="utf-8")):
            if not (pack_root / target).is_file():
                found.append((source, target))
    return found


def write_skill(pack_root, name, body):
    path = Path(pack_root) / "skills" / name / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


def test_every_skill_is_within_the_length_limit():
    over = oversized_skills(ROOT)
    assert not over, "SKILL.md over %d characters: %s" % (
        SKILL_LIMIT,
        "; ".join("%s (%d chars)" % item for item in over),
    )


def test_every_pack_root_reference_exists():
    missing = missing_references(ROOT)
    assert not missing, "SKILL.md references a missing file: " + "; ".join(
        "%s -> %s" % item for item in missing
    )


def test_length_check_counts_characters_not_bytes_and_checks_every_skill(tmp_path):
    write_skill(tmp_path, "small", "x" * SKILL_LIMIT)
    write_skill(tmp_path, "japanese", "あ" * SKILL_LIMIT)
    write_skill(tmp_path, "other", "y" * (SKILL_LIMIT + 1))
    write_skill(tmp_path, "sdd-design", "short\n")
    assert oversized_skills(tmp_path) == [("skills/other/SKILL.md", SKILL_LIMIT + 1)]


def test_length_check_reports_a_skill_other_than_sdd_design(tmp_path):
    write_skill(tmp_path, "sdd-design", "short\n")
    write_skill(tmp_path, "sdd-plan", "z" * 16_001)
    assert oversized_skills(tmp_path) == [("skills/sdd-plan/SKILL.md", 16_001)]


def test_length_check_includes_frontmatter(tmp_path):
    frontmatter = "---\nname: big\ndescription: " + "d" * 100 + "\n---\n"
    write_skill(tmp_path, "big", frontmatter + "b" * (SKILL_LIMIT + 1 - len(frontmatter)))
    assert oversized_skills(tmp_path) == [("skills/big/SKILL.md", SKILL_LIMIT + 1)]


def test_missing_reference_is_reported_with_source_and_target(tmp_path):
    write_skill(
        tmp_path,
        "alpha",
        "Before writing, read `<pack-root>/skills/alpha/references/nope.md`.\n",
    )
    assert missing_references(tmp_path) == [
        ("skills/alpha/SKILL.md", "skills/alpha/references/nope.md")
    ]


def test_existing_reference_is_accepted_and_trailing_punctuation_is_ignored(tmp_path):
    ref = tmp_path / "skills" / "alpha" / "references" / "there.md"
    ref.parent.mkdir(parents=True)
    ref.write_text("detail\n", encoding="utf-8")
    write_skill(
        tmp_path,
        "alpha",
        "Read `<pack-root>/skills/alpha/references/there.md`. Also <pack-root>/skills/alpha/references/there.md.\n",
    )
    assert missing_references(tmp_path) == []


def test_reference_to_another_skill_is_checked(tmp_path):
    write_skill(tmp_path, "alpha", "See `<pack-root>/skills/beta/SKILL.md`.\n")
    assert missing_references(tmp_path) == [
        ("skills/alpha/SKILL.md", "skills/beta/SKILL.md")
    ]
    write_skill(tmp_path, "beta", "beta\n")
    assert missing_references(tmp_path) == []


def test_sdd_design_keeps_its_gate_headings():
    text = SDD_DESIGN_SKILL.read_text(encoding="utf-8")
    headings = {line.strip() for line in text.splitlines() if line.startswith("## ")}
    for heading in ("## Confirm before saving", "## Implementation approval", "## Endings"):
        assert heading in headings, "skills/sdd-design/SKILL.md lacks %s" % heading


def design_section(heading):
    text = SDD_DESIGN_SKILL.read_text(encoding="utf-8")
    return text.partition(f"\n## {heading}\n")[2].partition("\n## ")[0]


def assert_phrases(text, location, *phrases, path="skills/sdd-design/SKILL.md"):
    normalized = " ".join(text.split())
    missing = [phrase for phrase in phrases if phrase not in normalized]
    assert not missing, f"{path} {location} lacks: {', '.join(missing)}"


def test_sdd_design_requires_asking_for_the_purpose_first():
    assert_phrases(
        design_section("Purpose at design entry"),
        "## Purpose at design entry",
        "ask only for the purpose and wait",
        "A feature name alone is not a purpose",
        "Ask one question in its own turn after any plan-check answer",
    )


def test_sdd_design_limits_investigation_before_the_first_design_question():
    assert_phrases(
        "\n##\n".join(map(design_section, ("Purpose at design entry", "Explore"))),
        "## Purpose at design entry or ## Explore",
        "as soon as you find one decision for the human",
        "facts that decision needs",
        "Continue the remaining investigation after the answer",
        "documents that directly govern the named target",
    )


def test_sdd_design_routes_entry_to_a_targeted_first_question():
    text = SDD_DESIGN_SKILL.read_text(encoding="utf-8")
    headings = [line for line in text.splitlines() if line.startswith("## ")]
    purpose = headings.index("## Purpose at design entry")
    assert headings[purpose + 1] == "## Explore"
    first, separator, later = design_section("Explore").partition("### Remaining investigation")
    assert separator
    assert_phrases(
        first,
        "## Explore, before the first answer",
        "start with documents that directly govern the named target",
        "Inspect its code only for a missing fact",
        "the user would experience with each option",
        "Ask one question and end the turn",
        "Defer broad scans, unrelated pointers, and authoring or validation details",
        "follow Spec roadmaps before designing an individual piece",
        "search the case before interviewing",
    )
    early_references = {Path(ref).name for ref in references_in(first)}
    assert early_references.isdisjoint(
        {"exploration.md", "interview-practice.md", "target-companions.md"}
    )
    assert any(ref.endswith("/exploration.md") for ref in references_in(later))


def test_sdd_design_scopes_the_first_question_and_bypasses_it_for_save_or_resume():
    explore = design_section("Explore")
    first = explore.partition("### First design question")[2]
    routes, steps, flow = first.partition("\n1. ")
    assert steps
    assert_phrases(
        routes,
        "## Explore, before first-question work",
        "Explicit save approval: follow Confirm before saving without a new question",
        "On resume, pick up where you left off",
        "Only for a new design with a stated purpose and a decision for the human",
    )
    assert "Defer broad scans" not in routes
    assert "Defer broad scans" in flow.partition("### Remaining investigation")[0]


def test_sdd_design_explains_terms_options_and_unmatched_or_confused_answers():
    assert_phrases(
        design_section("Interview"),
        "## Interview",
        "Explain each term at its first use",
        "For each option, say what changes for the user if it is chosen, with a concrete example",
        "If an answer does not fit the question",
        "keep that question undecided",
    )


def test_sdd_design_checks_first_uses_throughout_the_interview_reply():
    assert_phrases(
        design_section("Interview"),
        "## Interview",
        "Prefer plain language",
        "at its first use anywhere in the reply",
        "including context before questions",
        "including proposed names",
    )


def test_sdd_design_applies_plain_language_to_the_status_summary_after_plan_check_setup():
    text = (ROOT / "skills" / "sdd-design" / "references" / "plan-check-entry.md").read_text(encoding="utf-8")
    step = text.partition("\n3. Close the setup decision")[2]
    assert_phrases(
        step,
        "step 3 in plan-check-entry.md",
        'plain-language rule in SKILL.md "Normal interview"',
        "explain each technical term, tool name, and code name there at first use",
        "or leave it out if the decision does not need it",
    )


def test_sdd_design_asks_about_outcomes_and_omits_unneeded_jargon():
    assert_phrases(
        design_section("Interview"),
        "## Interview",
        "ask about user outcomes",
        "Omit internal names and jargon unless needed for the human's decision",
        "Use plain words for",
        "Draft questions in the user's words",
    )


def test_sdd_design_names_and_explains_references_only_when_needed_for_a_decision():
    assert_phrases(
        design_section("Interview"),
        "## Interview",
        "Mention an ADR number, a document name, or a code name only when the human's decision needs it",
        "say in plain words what it decided or does",
    )


def test_sdd_design_reexplains_the_same_scenario_and_waits_for_a_decision():
    assert_phrases(
        design_section("Interview"),
        "## Interview",
        "show what each option does in the same concrete scenario",
        "Ask again and wait for their answer",
        "keep that question undecided",
        "no default, further design, or save",
    )


def test_sdd_design_makes_a_confused_followup_a_stop_before_normal_interview_work():
    text = SDD_DESIGN_SKILL.read_text(encoding="utf-8")
    entry = text.partition("\n## Entry: choose the plan check\n")[0]
    assert_phrases(entry, "before entry", "go straight to Re-explain and wait")
    branch, separator, normal = design_section("Interview").partition("### Normal interview")
    assert separator
    assert_phrases(
        branch,
        "## Interview, before normal interview work",
        "### Re-explain and wait",
        "show what each option does in the same concrete scenario",
        "Ask again and wait for their answer",
        "End this turn with the question",
        "Do not offer a fallback or default, even conditionally",
        "no default, further design, or save",
    )
    assert any(ref.endswith("/interview-practice.md") for ref in references_in(normal))


def test_sdd_design_does_not_recommend_or_default_when_reexplaining():
    text = SDD_DESIGN_SKILL.read_text(encoding="utf-8")
    ask_and_stop = text.partition("3. **Ask and stop.**")[2].partition("### Remaining investigation")[0]
    assert_phrases(
        ask_and_stop,
        "Ask and stop",
        "For meaningful choices, recommend one and say why, except when re-explaining",
    )
    branch = design_section("Interview").partition("### Normal interview")[0]
    assert_phrases(
        branch,
        "### Re-explain and wait",
        "Do not recommend one",
        "Do not say what you will do if they stay unsure",
    )


def test_sdd_design_keeps_details_that_follow_from_an_agreement_out_of_agent_decisions():
    text = (ROOT / "skills" / "sdd-design" / "references" / "spec-sections.md").read_text(encoding="utf-8")
    section = text.partition("## Agent decisions")[2].partition("## Self-review")[0]
    assert_phrases(
        section,
        "## Agent decisions in spec-sections.md",
        "A detail that restates or follows from an agreement is part of that agreement",
        "Write it with the requirements, not in `## Agent decisions`",
    )


def test_sdd_design_keeps_an_open_items_interim_handling_inside_the_open_item():
    text = (ROOT / "skills" / "sdd-design" / "references" / "spec-sections.md").read_text(encoding="utf-8")
    section = text.partition("\n## Agent decisions\n")[2].partition("\n## Self-review\n")[0]
    assert_phrases(
        section,
        "## Agent decisions in spec-sections.md",
        "until an open item is decided, inside that open item",
        "Do not write that handling in requirements, acceptance criteria, or `## Agent decisions`",
        "or record an agent decision justified by the open point",
        "A non-goals section may only refer to the open item; do not restate the handling there",
    )


def test_sdd_design_confirms_examples_and_distinguishes_agent_decisions_before_saving():
    assert_phrases(
        design_section("Confirm before saving"),
        "## Confirm before saving",
        "concrete examples of the result",
        "list the Agent decisions",
        "Never put a human decision or an undecided item in Agent decisions",
        "An unanswered recommendation is not agreement",
    )


def test_sdd_design_carries_preview_decisions_and_open_items_into_the_spec():
    assert_phrases(
        design_section("Confirm before saving"),
        "## Confirm before saving",
        "carry over every previewed agent decision with its reason",
        "Confirming the preview or authorizing the save does not make these human decisions",
        "Record open items separately",
        "with its impact and the point where it must be resolved",
    )


def test_sdd_design_honors_explicit_save_approval_without_another_preview():
    assert_phrases(
        design_section("Confirm before saving"),
        "## Confirm before saving",
        "Explicit save approval",
        "states that they confirmed the content and asks you to save",
        "do not ask for another approval",
        "show the Examples and Agent decisions in the completion report",
    )


def test_sdd_design_keeps_the_limits_on_explicit_save_approval():
    assert_phrases(
        design_section("Confirm before saving"),
        "## Confirm before saving",
        "Without explicit save approval, do not save",
        "If a detail you add conflicts with the agreed behavior, do not save; ask",
        "Agent decisions are not human agreement",
    )


def test_sdd_design_bounded_ending_shows_examples_and_agent_decisions():
    bounded = next(
        (p for p in design_section("Endings").split("\n\n") if p.startswith("**Bounded:**")),
        "",
    )
    assert_phrases(
        bounded, "## Endings (Bounded)", "concrete examples of the result", "Agent decisions"
    )


def test_sdd_design_requires_reading_the_spec_sections_reference_before_writing():
    assert_phrases(
        design_section("Acceptance contract for new individual architectural specs"),
        "## Acceptance contract for new individual architectural specs",
        "read `<pack-root>/skills/sdd-design/references/spec-sections.md`",
    )


def test_sdd_design_shows_what_changes_for_the_user_in_each_option():
    assert_phrases(
        design_section("Interview"),
        "## Interview",
        "say in one sentence what changes for the user if they choose it",
        "Mention an ADR number, a document name, or a code name only when the human's decision needs it",
    )


def test_sdd_design_asks_once_about_a_point_the_human_left_undecided_before_saving():
    assert_phrases(
        design_section("Confirm before saving"),
        "## Confirm before saving",
        "If the human said a point is still undecided",
        "before reading the save procedure references",
        "ask once whether to decide it now or save it as undecided",
        "even when they confirmed the content",
    )


def test_sdd_design_routes_an_undecided_point_to_the_question_before_any_save_reference():
    explore = design_section("Explore")
    first = explore.partition("### First design question")[2]
    routes = first.partition("\n1. ")[0]
    assert_phrases(
        routes,
        "## Explore, ### First design question, before first-question work",
        "Explicit save approval: follow Confirm before saving",
        "a point the human said is still undecided",
    )
    text = SDD_DESIGN_SKILL.read_text(encoding="utf-8")
    entry_at = text.index("a point the human said is still undecided")
    save_references = ("target-companions.md", "spec-sections.md", "acceptance-contract.md")
    for name in save_references:
        assert entry_at < text.index(name), f"the undecided-point routing must come before {name}"


def test_sdd_design_does_not_ask_again_after_the_human_chooses_to_save_it_undecided():
    section = design_section("Confirm before saving")
    assert_phrases(
        section,
        "## Confirm before saving",
        "After they answer to save it as undecided, do not ask about it again",
        "write its impact and when it must be decided in the open items",
    )
    approval = section.partition("### Explicit save approval for new individual architectural specs")[2]
    approval = approval.partition("\n### ")[0]
    assert_phrases(
        approval,
        "### Explicit save approval for new individual architectural specs",
        "only when no point the human said is still undecided remains, or after they answer to save it as undecided",
    )


def test_sdd_design_reconciles_agreements_decisions_and_open_items_before_saving():
    assert_phrases(
        design_section("Confirm before saving"),
        "## Confirm before saving",
        "Before saving, list the agreements, the delegated decisions, and the open items",
        "each delegated decision with its reason in Agent decisions",
        "keep agreements out of Agent decisions",
    )


def test_target_companions_saves_a_body_then_finishes_it():
    path = "skills/sdd-design/references/target-companions.md"
    text = (ROOT / path).read_text(encoding="utf-8")
    steps = text.partition("\n## After a successful Canonical Markdown edit\n")[2].partition("\n## ")[0]
    assert_phrases(
        steps,
        "## After a successful Canonical Markdown edit",
        "only the content of `<body>`",
        "Do not write the CSS, the source digest, the security policy, the heading `id`s, or the outline",
        "python3 <pack-root>/scripts/html-docs finish <target>.md",
        "as a single command; do not chain it with other commands",
        "the HTML is unchanged: fix every reported problem in the body, save it, and run the command again; do not change the Markdown",
        "python3 <pack-root>/scripts/html-docs check --paths <target>.md <target>.html",
        path=path,
    )
    assert steps.index("html-docs finish") < steps.index("html-docs check")
    assert "html-docs prepare" not in text


def test_sdd_plan_saves_a_body_then_finishes_it():
    path = "skills/sdd-plan/SKILL.md"
    text = (ROOT / path).read_text(encoding="utf-8")
    steps = text.partition("\n## Agent-authored HTML and commit\n")[2].partition("\n## ")[0]
    assert_phrases(
        steps,
        "## Agent-authored HTML and commit",
        "Write only the content of `<body>`",
        "python3 <pack-root>/scripts/html-docs finish docs/sdd/plans/<file>.md",
        "as a single command, not chained with other commands",
        "fix the reported problems in the body, save it, and run the command again",
        path=path,
    )
    assert steps.index("html-docs finish") < steps.index("html-docs check")


def test_readers_are_told_that_sdd_adds_the_css():
    for path, phrases in {
        "skills/sdd-design/references/target-companions.md": (
            "You write only the body",
            "sdd automatically adds the CSS, the source digest, and the security policy",
            "is normal: do not read that block to correct it, and do not edit or remove it",
            "html-docs restyle --all",
        ),
        "skills/sdd-plan/SKILL.md": (
            "Write only the content of `<body>`",
            "sdd then adds the CSS and the rest automatically. That is normal: do not edit or remove what it added",
        ),
        "README.md": (
            "The agent writes only the body",
            "sdd automatically adds the CSS, the source digest, and the security policy",
            "do not edit or remove that part",
            "restyle --all",
            "finish CONTEXT.md",
        ),
    }.items():
        assert_phrases((ROOT / path).read_text(encoding="utf-8"), path, *phrases, path=path)


TARGET_COMPANIONS = "skills/sdd-design/references/target-companions.md"
# The pointer every other skill file uses instead of repeating the steps.
BRANCH_REFERENCE = "<pack-root>/skills/sdd-design/references/target-companions.md"


def pack_section(path, heading):
    text = (ROOT / path).read_text(encoding="utf-8")
    body = text.partition(f"\n## {heading}\n")[2].partition("\n## ")[0]
    assert body, f"{path} lacks ## {heading}"
    return body


def test_target_companions_branches_on_the_auto_setting_before_any_html():
    assert_phrases(
        pack_section(TARGET_COMPANIONS, "Choose the route first"),
        "## Choose the route first",
        "html-docs auto status",
        "`enabled`: follow \"With auto authoring enabled\"",
        "`disabled`: skip that section and follow the others",
        "`unreadable`: tell the human the cause in `message` and stop. Do not write HTML",
        "On any other host, do not run it",
        path=TARGET_COMPANIONS,
    )
    text = (ROOT / TARGET_COMPANIONS).read_text(encoding="utf-8")
    assert text.index("## Choose the route first") < text.index("## Default architectural spec path")
    assert text.index("## Choose the route first") < text.index("html-docs finish")


def test_target_companions_enabled_route_checks_and_never_writes_html_instead():
    assert_phrases(
        pack_section(TARGET_COMPANIONS, "With auto authoring enabled"),
        "## With auto authoring enabled",
        "html-docs check --paths <target>.md <target>.html",
        "as a single command, with both paths and the Bash `timeout` set to `600000`",
        "html-docs author <target>.md`, then stop",
        "Do not write the HTML yourself or have another AI write it",
        "Run `author` only when the human asks",
        "then `git commit` as a separate command",
        path=TARGET_COMPANIONS,
    )


def test_skills_change_the_auto_setting_only_when_the_human_asks():
    assert_phrases(
        pack_section(TARGET_COMPANIONS, "Choose the route first"),
        "## Choose the route first",
        "Run `html-docs auto enable` or `html-docs auto disable` only when the human asks you to",
        path=TARGET_COMPANIONS,
    )
    assert_phrases(
        pack_section("skills/sdd/SKILL.md", "HTML synchronization"),
        "## HTML synchronization",
        "Run `html-docs auto enable` or `auto disable` only when the human asks",
        path="skills/sdd/SKILL.md",
    )


def test_skill_files_that_author_html_point_at_the_auto_branch():
    assert_phrases(
        design_section("Target companions"),
        "## Target companions",
        "take its `auto status` branch",
        "`enabled` means write no HTML anywhere, only check",
        "`unreadable` means stop",
        "Otherwise, after a successful Markdown edit",
    )
    for path, heading in (
        ("skills/sdd-plan/SKILL.md", "Agent-authored HTML and commit"),
        ("skills/sdd/SKILL.md", "HTML synchronization"),
    ):
        assert_phrases(
            pack_section(path, heading),
            f"## {heading}",
            "html-docs auto status",
            BRANCH_REFERENCE,
            "write no",
            path=path,
        )
    for name in ("context-and-adr.md", "roadmap.md"):
        path = f"skills/sdd-design/references/{name}"
        assert_phrases(
            (ROOT / path).read_text(encoding="utf-8"),
            "auto authoring branch",
            "`auto status`",
            BRANCH_REFERENCE,
            "do not author",
            path=path,
        )


def test_readme_states_the_cost_of_auto_authoring_and_the_limits_of_its_check():
    assert_phrases(
        pack_section("README.md", "HTML Auto Authoring"),
        "## HTML Auto Authoring",
        "auto enable",
        "auto disable",
        "The text of each Target document is sent",
        "part of your usage allowance",
        "about 0.16 USD and 56 s",
        "hard limit of 2 USD",
        "html-docs\" author",
        "not retried automatically",
        "The Haiku check reduces mistakes but can miss them",
        "cannot show that a page passed the Haiku check",
        "changes only a companion is rejected",
        "is never overwritten",
        path="README.md",
    )
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "There is no automatic HTML generation" not in readme


# -- who implements plan Tasks, and the independent check ----------------------------

MODES_DIR = ROOT / "docs" / "evaluations" / "fixtures" / "execution-modes"
# The three skills as evaluated, before the adoption. test_execution_modes.py checks them
# against the patches.
EVALUATED = MODES_DIR / "base"
EXECUTE = "skills/sdd-execute/SKILL.md"
MODE_SKILLS = (EXECUTE, "skills/sdd-goal/SKILL.md", "skills/sdd/SKILL.md")
MAIN_SESSION = "## Implementing in the main session (Claude Code only)"
CHECK = "## Independent check (Claude Code only)"
CHECK_PROMPT = "skills/sdd-execute/independent-check-prompt.md"
CHANGES_FILE = ".sdd/reports/independent-check-changes.md"
CHANGES_RULE = (
    "The changes file lists the commits, the changed files, and the diff from before this work "
    "to now. Use it for every condition about what must stay as it was: for each file or "
    "behavior the spec says not to change, look for it in the list of changed files, and if it "
    "is there, read its diff. Such a condition is not met when the diff changes what the spec "
    "protects, even if the file looks correct as it is now. A change the spec allows is not a "
    'problem. If the changes file is "not available" or cannot be read, say which of these '
    "conditions you could not check, apart from your findings."
)
# The only text that the independent check adds outside its own section.
CHECK_MENTIONS = {
    "": " The one check that runs without being asked is the Independent check below, on "
        "Claude Code only; it is not a review gate.",
    "## Close": ", and on Claude Code after the Independent check",
}
CHECK_IS_NOT_A_REVIEWER = "; the Independent check is not one"
# The one paragraph that sdd-retro added to Close.
RETRO_OFFER = (
    "On Claude Code, once per plan, after the Independent check and before sdd-finish, follow "
    "`End of a plan` in `<pack-root>/skills/sdd-retro/SKILL.md`: it decides whether there is a "
    "failure to offer the human for a retrospective. On other hosts, skip this paragraph.\n\n"
)

# The one paragraph that docs/sdd/specs/2026-12-30-quint-spec-check-design.md added to
# Approved documents.
QUINT_DIFFERS = (
    "If the spec's text and its Quint differ, stop, show both to the human, and ask\n"
    "which is right. Never prefer either one by default.\n\n"
)
# What docs/sdd/specs/2026-12-31-quint-replay-design.md added after it, and to the router.
QUINT_REPLAY = (
    "For a plan with a `## Replay` section, follow\n"
    "`<pack-root>/skills/sdd/references/quint-replay.md`, as must a subagent. A Task\n"
    "is not complete until its replay steps are done.\n\n"
)
ROUTER_REPLAY = (
    "Before you report a code change made without a plan as complete, including a review fix, "
    'follow "Later changes" in `<pack-root>/skills/sdd/references/quint-replay.md`: every replay '
    "recorded in `docs/sdd/replays/` runs again on the final code. Without records there is "
    "nothing to do.\n\n"
)


def read_pack(path):
    return (ROOT / path).read_text(encoding="utf-8")


def sections_of(text):
    """The text before the first ``##`` under "", then each section by its heading line."""
    parts = re.split(r"(?m)^(?=## )", text)
    return {"": parts[0], **{part.partition("\n")[0]: part for part in parts[1:]}}


@pytest.fixture
def evaluated_main_default(tmp_path):
    """The evaluated skills with the evaluated main-default patch applied."""
    shutil.copytree(EVALUATED / "skills", tmp_path / "skills")
    init_repo(tmp_path)
    git(tmp_path, "apply", str(MODES_DIR / "modes" / "main-default.patch"))
    return {name: (tmp_path / name).read_text(encoding="utf-8") for name in MODE_SKILLS}


# What the main session does after compaction (adopted text, evaluated text). The evaluated
# skill handed the remaining Tasks to subagents; that switch was never evaluated.
# docs/sdd/specs/2026-12-26-main-session-after-compaction-design.md replaced it.
RESUME = "## Resuming after compaction (Claude Code only)"
SWITCH_ITEM = (
    "  - The conversation has been automatically compacted, so your context holds a summary of "
    "the earlier conversation in place of the messages themselves. From then on, each remaining "
    "Task, including one already in progress, goes to a new subagent as in Loop step 3. For a "
    "Task in progress, keep its BASE and say in `[CONTEXT]` what is already changed or "
    "committed.\n"
)
MAIN_AFTER_COMPACTION = {
    "## Host": (
        (
            "However often and whenever the conversation is compacted, it implements every "
            "remaining Task (see Resuming after compaction). It uses a subagent only in this "
            "case:\n",
            "It uses a subagent only in these two cases:\n",
        ),
        ("  Use the Agent tool,", SWITCH_ITEM + "  In both cases use the Agent tool,"),
    ),
    "## Loop": (
        (
            "implement it in the main session (see Host).",
            "implement it in the main session unless the conversation has been compacted "
            "(see Host).",
        ),
    ),
}


# What sdd-retro added to the evaluated router (adopted text, evaluated text).
RETRO_ROUTES = (
    ("sdd-finish, sdd-review-fix, or sdd-retro, and", "sdd-finish, or sdd-review-fix, and"),
    (" a branch finish, a retrospective on a failure, TDD,", " a branch finish, TDD,"),
    ("| Look back on a failure of the agent or this pack, at any time | sdd-retro |\n", ""),
    (
        "| Work on an Issue of the pack that reports such a failure (the human names it) "
        "| sdd-retro |\n", "",
    ),
)


# What dropping Cursor and OpenCode changed (adopted text, evaluated text).
DROPPED_HOSTS = {
    EXECUTE: (
        ("## Host\n\n", "## Host\n\n- Cursor: Task tool, fresh subagent, no inherited chat.\n"),
        ("(or the host `/goal`)", "(or the host `/goal` / CreateGoal)"),
    ),
    "skills/sdd-goal/SKILL.md": (
        (
            "## Host\n\n",
            "## Host\n\n- **Cursor:** the user asked for a goal — call CreateGoal with the condition. "
            "UpdateGoal `complete` only when the condition holds. You cannot pause via the tool; the "
            "human pauses. If they paused and ask to resume, UpdateGoal `active`.\n",
        ),
        ("the previous condition.", "the previous condition (Cursor: CreateGoal again)."),
        ("**Met** — stop.", "**Met** — Cursor: UpdateGoal `complete`. Stop."),
        (
            "**Impossible** — stop.",
            "**Impossible** — stop. Cursor: leave the goal active (do not mark complete).",
        ),
        (
            "Say the condition was not met.",
            "Say the condition was not met. Cursor: do not mark complete.",
        ),
    ),
    "skills/sdd/SKILL.md": (
        ("Host adapters\nonly translate", "Cursor, Claude Code, and OpenCode\nadapters only translate"),
        # The CSS that sdd embeds, and the command that finishes a body.
        (
            "- Check of a hand-written body, and everything sdd adds around it:\n"
            "  `html-docs finish <target>.md`.\n"
            "- Shared CSS put into existing companions: `html-docs restyle --all`.\n",
            "",
        ),
        (
            "The policy never writes the body of a companion; sdd adds the CSS,\n"
            "the digest, and the security policy automatically, so do not edit those. A\n",
            "The policy never creates or repairs Agent-authored HTML. A\n",
        ),
        ("unchanged for Claude Code.", "unchanged for Cursor, Claude Code, and OpenCode."),
    ),
}


def with_dropped_hosts(name):
    text = read_pack(name)
    for adopted, evaluated in DROPPED_HOSTS.get(name, ()):
        assert text.count(adopted) == 1, adopted
        text = text.replace(adopted, evaluated)
    return text


def without_retro_routes(text):
    for added, evaluated in RETRO_ROUTES:
        assert text.count(added) == 1, added
        text = text.replace(added, evaluated)
    return text


def test_the_adopted_skills_are_the_evaluated_ones_plus_the_independent_check(
    evaluated_main_default,
):
    for name in MODE_SKILLS[1:]:
        text = with_dropped_hosts(name)
        if name == "skills/sdd/SKILL.md":
            text = without_retro_routes(text)
            assert text.count(ROUTER_REPLAY) == 1
            text = text.replace(ROUTER_REPLAY, "")
        assert text == evaluated_main_default[name], name
    adopted = sections_of(with_dropped_hosts(EXECUTE))
    assert adopted.pop(CHECK)
    for heading, mention in CHECK_MENTIONS.items():
        assert adopted[heading].count(mention) == 1, heading
        adopted[heading] = adopted[heading].replace(mention, "")
    assert adopted["## Close"].count(RETRO_OFFER) == 1
    adopted["## Close"] = (
        adopted["## Close"].replace(CHECK_IS_NOT_A_REVIEWER, "").replace(RETRO_OFFER, "")
    )
    for added in (QUINT_DIFFERS, QUINT_REPLAY):
        assert adopted["## Approved documents"].count(added) == 1
        adopted["## Approved documents"] = adopted["## Approved documents"].replace(added, "")
    assert adopted.pop(RESUME)
    for heading, changes in MAIN_AFTER_COMPACTION.items():
        for added, evaluated in changes:
            assert adopted[heading].count(added) == 1, added
            adopted[heading] = adopted[heading].replace(added, evaluated)
    assert "".join(adopted.values()) == evaluated_main_default[EXECUTE]


# Each rule of the resume section, by the words that carry it.
RESUME_RULES = {
    "each time": "Whenever a summary replaces the earlier messages, do this before any Task work.",
    "not the summary alone": "The summary alone is not evidence.",
    "skill": "Reread this SKILL.md and implementer-prompt.md.",
    "ledger": "Run `sdd-ledger` as Preconditions says",
    "unreadable ledger": ", stop where it says to,",
    "progress": "and read `.sdd/progress.md`.",
    "not started": "Before Task 1, still do Workspace and Branch baseline.",
    "history": "Check `git log`",
    "uncommitted changes": "uncommitted changes (`git status`, `git diff`)",
    "brief": "run `task-brief`, then read the brief",
    "spec": "and its spec sections.",
    "task in progress": (
        "If it is in progress, read the changes since BASE and its report, then do what "
        "is left."
    ),
    "all complete": "If every Task is complete, go to Independent check.",
    "no redo": "Do not redo a completed Task.",
    "no discard": "Do not discard a change unchecked;",
    "unknown change": "if you cannot tell its Task or whether to keep it, ask the human.",
    "rerun checks": "If a test or check result is not in a file, run it again.",
}


def missing_resume_rules(execute):
    section = " ".join(sections_of(execute).get(RESUME, "").split())
    return [name for name, words in RESUME_RULES.items() if words not in section]


def compaction_switches(execute):
    """Sentences outside the resume section that make the implementer depend on compaction."""
    text = "".join(body for heading, body in sections_of(execute).items() if heading != RESUME)
    text = text.replace(MAIN_AFTER_COMPACTION["## Host"][0][0], "")
    allowed = ("Run it on every entry, including a resume after compaction.",
               "Do not ask again (including after compaction).",
               "(and again when resuming after compaction)",
               "After compaction, trust the ledger and `git log`.")
    for words in allowed:
        assert text.count(words) == 1, words
        text = text.replace(words, "")
    return re.findall(r"[^.\n]*compact[^.\n]*", text)


def test_compaction_does_not_change_who_implements():
    execute = read_pack(EXECUTE)
    assert compaction_switches(execute) == []
    assert "subagent" not in sections_of(execute)[RESUME]
    for heading, changes in MAIN_AFTER_COMPACTION.items():
        for added, evaluated in changes:
            assert sections_of(execute)[heading].count(added) == 1, added
    # The evaluated wording, put back one piece at a time, is found.
    for added, evaluated in (
        MAIN_AFTER_COMPACTION["## Host"][1], MAIN_AFTER_COMPACTION["## Loop"][0],
    ):
        assert compaction_switches(execute.replace(added, evaluated)), evaluated


def test_the_main_session_resumes_from_files_after_compaction():
    execute = read_pack(EXECUTE)
    assert missing_resume_rules(execute) == []
    headings = list(sections_of(execute))
    # Claude Code restores only the start of a skill (about 5,000 tokens) after compaction.
    assert headings.index(RESUME) == headings.index(MAIN_SESSION) + 1
    assert headings.index(RESUME) < headings.index("## Workspace")


@pytest.mark.parametrize("rule", RESUME_RULES)
def test_a_lost_resume_rule_is_found(rule):
    words = RESUME_RULES[rule]
    text = read_pack(EXECUTE)
    assert text.count(words) == 1
    assert missing_resume_rules(text.replace(words, "")) == [rule]


def readme_keeps_the_main_session(text):
    return (
        "once the conversation has been automatically compacted" not in text
        and "After the conversation has been automatically compacted, the main session keeps "
        "implementing" in text
    )


def test_the_readme_says_the_main_session_continues_after_compaction():
    text = read_pack("README.md")
    assert readme_keeps_the_main_session(text)
    old = (
        "it uses a subagent for a large investigation, and for each remaining Task once the "
        "conversation has been automatically compacted."
    )
    new = re.search(r"it uses a subagent only for a large investigation\..*?stopped\.", text)
    assert new and not readme_keeps_the_main_session(text.replace(new.group(), old))


def unscoped_main_session_lines(text, before):
    """Lines added since *before* that let the main session implement a plan Task without
    naming Claude Code. What a Claude Code bullet or section holds is scoped by its place."""
    text = "".join(
        body for heading, body in sections_of(text).items()
        if not heading.endswith("(Claude Code only)")
    )
    text = re.sub(r"(?m)^- Claude Code:.*\n(?:  .*\n)*", "", text)
    old = before.splitlines()
    return [
        line for line in text.splitlines()
        if line not in old and "Claude Code" not in line
        and re.search(r"main session|The exception", line)
    ]


def test_only_claude_code_implements_in_the_main_session():
    execute = read_pack(EXECUTE)
    host = sections_of(execute)["## Host"]
    assert (
        "On hosts other than Claude Code, every Task requires a subagent and the controller "
        "session does not implement." in host
    )
    assert "When a subagent implements it, which on other hosts is every Task" in execute
    assert MAIN_SESSION in sections_of(execute)
    for name in MODE_SKILLS:
        before = (EVALUATED / name).read_text(encoding="utf-8")
        assert unscoped_main_session_lines(read_pack(name), before) == [], name
    assert_phrases(
        read_pack("README.md"),
        "## Pipeline",
        "On Claude Code the main session implements the Tasks itself",
        "On other hosts it dispatches one isolated subagent per plan Task.",
        "Other hosts do not run this check.",
        path="README.md",
    )


@pytest.mark.parametrize(
    ("name", "scoped", "unscoped"),
    [
        (EXECUTE, MAIN_SESSION, "## Implementing in the main session"),
        (EXECUTE, "- Claude Code: the main session", "- Every host: the main session"),
        (MODE_SKILLS[1], "The exception is Claude Code running", "The exception is running"),
        (MODE_SKILLS[2], "Claude Code its main session", "every host its main session"),
    ],
)
def test_a_lost_limit_to_claude_code_is_found(name, scoped, unscoped):
    text = read_pack(name)
    assert text.count(scoped) == 1
    before = (EVALUATED / name).read_text(encoding="utf-8")
    assert unscoped_main_session_lines(text.replace(scoped, unscoped), before)


def test_the_records_and_the_stops_did_not_change():
    before = sections_of((EVALUATED / EXECUTE).read_text(encoding="utf-8"))
    after = sections_of(read_pack(EXECUTE))
    for added in (QUINT_DIFFERS, QUINT_REPLAY):
        assert after["## Approved documents"].count(added) == 1
        after["## Approved documents"] = after["## Approved documents"].replace(added, "")
    for heading in ("## Preconditions", "## Approved documents", "## Workspace",
                    "## Branch baseline", "## Controller stops"):
        assert after[heading] == before[heading], heading

    def steps(loop):
        return re.split(r"(?m)^(?=\d\. )", loop)

    old, new = steps(before["## Loop"]), steps(after["## Loop"])
    assert [i for i, (a, b) in enumerate(zip(old, new, strict=True)) if a != b] == [3]
    for kept in ("`Task N: complete (commits <base7>..<head7>)`", "Do not dispatch a reviewer."):
        assert kept in after["## Loop"], kept
    assert "`[REPORT_FILE]` (`.sdd/reports/task-N-report.md`)" in new[3]


def test_the_independent_check_runs_once_after_all_tasks_and_before_finish():
    execute = read_pack(EXECUTE)
    headings = list(sections_of(execute))
    assert headings.index("## Loop") < headings.index(CHECK) < headings.index("## Close")
    assert headings[-1] == "## Close"
    assert_phrases(
        sections_of(execute)[CHECK],
        CHECK,
        "When every Task in the plan has its completion line, and before sdd-finish",
        "a new subagent that implemented none of this plan",
        "Do this once per plan. On other hosts, skip this section.",
        "If one says `done` or `not run`, the check is over",
        "`git rev-parse HEAD`, `git status --porcelain`, and `git hash-object .sdd/progress.md`",
        "Run the three commands again. If any output differs, tell the human",
        "Judge each finding yourself against the approved spec and the code",
        "would change the approved spec or plan:** do not fix it. Ask the human",
        "Do not rewrite a completion line",
        "Tell the human every finding and what you did about it.",
        "Do not run a second check, even after fixes.",
        "tell the human that nobody has independently checked the finished work",
        "does not replace a review the human asks for (requesting-code-review)",
        path=EXECUTE,
    )
    assert "Independent check: done, fixes <base7>..<head7>" in read_pack(
        "skills/sdd-finish/SKILL.md"
    )


def test_the_ledger_lines_of_the_check_are_not_read_as_anything_else():
    lines = re.findall(r"`(Independent check: [^`]+)`", sections_of(read_pack(EXECUTE))[CHECK])
    assert len(lines) == 4, lines
    for line in lines:
        written = re.sub(r"<(?:base7|head7)>", "abc1234", line).replace("<n>", "2") + "\n"
        assert parse_ledger(written) == []
        assert extract_plan(written) is None and extract_baseline(written) is None


def test_the_check_prompt_asks_for_what_was_tested():
    def words(text):
        return " ".join(text.replace("`", "").split())

    tested = words((MODES_DIR / "review-prompt.md").read_text(encoding="utf-8"))
    for old, new in (
        ("is your working directory.", "is your working directory: [WORKDIR]"),
        ("{spec}", "[SPEC_FILE]"),
        ("{plan}", "[PLAN_FILE] - Changes made by this work: [CHANGES_FILE]"),
        # Added after the trial: the check missed a change to a protected file.
        ("Report only the conditions", CHANGES_RULE + " Report only the conditions"),
        # The trial took the findings as JSON fields; here the reply is text.
        ("- requirement:", "- Requirement:"),
        ("- file:", "- File:"),
        ("- reason:", "- Reason:"),
        ("return an empty list.", 'reply "No findings".'),
    ):
        assert tested.count(old) == 1, old
        tested = tested.replace(old, new)
    # The trial offered only these tools; a subagent has to be told.
    tested += (
        " Use only tools that read or search files (Read, Glob, Grep); do not run commands."
    )
    template = read_pack(CHECK_PROMPT).partition("  prompt: |\n")[2].partition("\n```")[0]
    assert words(template) == tested


def test_the_check_gets_the_changes_since_the_branch_baseline(tmp_path):
    assert_phrases(
        sections_of(read_pack(EXECUTE))[CHECK],
        CHECK,
        "Prepare `[CHANGES_FILE]` as independent-check-prompt.md says.",
        "`[PLAN_FILE]`, and `[CHANGES_FILE]`",
        path=EXECUTE,
    )
    setup = sections_of(read_pack(CHECK_PROMPT))["## The changes file"]
    assert_phrases(
        setup,
        "## The changes file",
        "`Branch baseline:` line of `.sdd/progress.md`",
        "do not guess another starting point: fill it with `not available`",
        "tell the human that the check could not confirm which files changed",
        "tell the human that those changes are not in it",
        path=CHECK_PROMPT,
    )
    # Run the documented command: a change to a protected file must be in its output.
    init_repo(tmp_path)
    (tmp_path / "legacy.py").write_text("old = 1\n", encoding="utf-8")
    git(tmp_path, "add", "legacy.py")
    identity = ("-c", "user.email=sdd@test", "-c", "user.name=sdd")
    git(tmp_path, *identity, "commit", "-qm", "before")
    baseline = git(tmp_path, "rev-parse", "HEAD").strip()
    (tmp_path / "legacy.py").write_text("new = 2\n", encoding="utf-8")
    git(tmp_path, *identity, "commit", "-qam", "Task 1")
    command = re.search(r"(?m)^python3 .*$", setup).group()
    command = command.replace("<pack-root>", str(ROOT)).replace("<baseline>", baseline)
    subprocess.run([sys.executable, *shlex.split(command)[1:]], cwd=tmp_path, check=True)
    changes = (tmp_path / CHANGES_FILE).read_text(encoding="utf-8")
    assert "legacy.py | 2 +-" in changes
    assert "-old = 1\n+new = 2\n" in changes


def test_the_execute_skill_names_no_model():
    for name in (EXECUTE, "skills/sdd-execute/implementer-prompt.md", CHECK_PROMPT):
        assert not re.search(r"(?i)\b(opus|sonnet|haiku|fable)\b", read_pack(name)), name


def test_sdd_plan_reviews_interim_behavior_outside_the_conditions():
    path = "skills/sdd-plan/SKILL.md"
    assert_phrases(
        pack_section(path, "Before saving the plan"),
        "## Before saving the plan",
        "Read the rest of the spec too: open items, constraints, error handling",
        "may be written only inside its open item",
        "Fix any instruction that removes or blocks it, and any check that would pass only when it is gone",
        "Write it into the affected Task with a check of the unconfirmed case",
        "Do not treat an open item as decided or confirmed",
        path=path,
    )
