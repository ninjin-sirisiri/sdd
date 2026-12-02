"""Structure checks for every skills/*/SKILL.md (no model calls).

Contract (docs/sdd/specs/2026-12-02-skill-restructure-design.md):
- each SKILL.md is at most 16,000 characters (UTF-8 decoded, frontmatter included);
- every `<pack-root>/skills/...` reference in a SKILL.md points at a file in the pack;
- sdd-design keeps its approval and saving gates as headings in SKILL.md.
"""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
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
    text = (ROOT / "skills" / "sdd-design" / "SKILL.md").read_text(encoding="utf-8")
    headings = {line.strip() for line in text.splitlines() if line.startswith("## ")}
    for heading in ("## Confirm before saving", "## Implementation approval", "## Endings"):
        assert heading in headings, "skills/sdd-design/SKILL.md lacks %s" % heading
