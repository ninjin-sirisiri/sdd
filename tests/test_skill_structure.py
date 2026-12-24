"""Structure checks for every skills/*/SKILL.md (no model calls).

Contract (docs/sdd/specs/2026-12-02-skill-restructure-design.md):
- each SKILL.md is at most 16,000 characters (UTF-8 decoded, frontmatter included);
- every `<pack-root>/skills/...` reference in a SKILL.md points at a file in the pack;
- sdd-design keeps its approval and saving gates as headings in SKILL.md.

The interview-alignment contract also keeps the new interview rules inline.
"""

from pathlib import Path
import re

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


def test_target_companions_authors_html_from_prepare_and_keeps_markdown_on_refusal():
    path = "skills/sdd-design/references/target-companions.md"
    text = (ROOT / path).read_text(encoding="utf-8")
    assert_phrases(
        text.partition("\n## After a successful Canonical Markdown edit\n")[2].partition("\n## ")[0],
        "## After a successful Canonical Markdown edit",
        "python3 <pack-root>/scripts/html-docs prepare <target>.md",
        "as a single command; do not chain it with other commands",
        "Use the returned `meta` element and heading `id`s as they are",
        "places `docs/sdd/assets/sdd.css` if it is missing",
        '<meta name="sdd-source-digest" content="sha256:<64 lowercase hexadecimal characters>">',
        "fix every reported error and save the HTML again; do not change the Markdown",
        "Save the current digest only with the complete HTML",
        "update the digest last",
        path=path,
    )


def test_sdd_plan_authors_html_from_prepare():
    path = "skills/sdd-plan/SKILL.md"
    text = (ROOT / path).read_text(encoding="utf-8")
    assert_phrases(
        text.partition("\n## Agent-authored HTML and commit\n")[2].partition("\n## ")[0],
        "## Agent-authored HTML and commit",
        "python3 <pack-root>/scripts/html-docs prepare docs/sdd/plans/<file>.md",
        "as a single command, not chained with other commands",
        "Use the returned `meta` element and heading `id`s as they are",
        path=path,
    )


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
    assert text.index("## Choose the route first") < text.index("html-docs prepare")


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
