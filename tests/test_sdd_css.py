from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "assets" / "sdd.css").read_text(encoding="utf-8")


def test_pack_and_checked_in_stylesheets_are_byte_identical() -> None:
    assert (ROOT / "assets" / "sdd.css").read_bytes() == (
        ROOT / "docs" / "sdd" / "assets" / "sdd.css"
    ).read_bytes()


def test_css_exposes_shared_document_hooks() -> None:
    hooks = {
        "skip-link",
        "document-header",
        "document-kind",
        "document-layout",
        "document-outline",
        "metadata",
        "decision-article",
        "term-entry",
        "avoid-terms",
        "plan-task",
        "task-number",
        "task-rail",
        "sdd-figure",
        "sdd-figure-svg",
        "sdd-figure-plot",
        "sdd-figure-explanation",
        "sdd-data-table",
        "sdd-evidence",
    }
    assert all(f".{hook}" in CSS for hook in hooks)


def test_figure_table_and_evidence_hooks_are_theme_and_narrow_safe() -> None:
    assert ".sdd-figure {" in CSS
    assert "padding: var(--space-3);" in CSS
    assert ".sdd-figure svg" in CSS
    assert "color: var(--text);" in CSS
    assert ".sdd-figure-plot" in CSS
    assert "overflow-x: auto;" in CSS
    assert "min-width: 36rem;" in CSS
    assert ".sdd-figure svg text" in CSS
    assert "fill: currentColor;" in CSS
    assert ".sdd-data-table" in CSS
    assert ".sdd-evidence" in CSS
    assert "@media (max-width: 59.999rem)" in CSS
    assert ".sdd-figure { padding: var(--space-2); }" in CSS
    assert "stroke-dasharray" in CSS


def test_css_uses_relative_reading_tokens_and_local_overflow() -> None:
    assert "--measure: 68ch" in CSS
    assert "grid-template-columns: minmax(0, var(--outline-size)) minmax(0, var(--measure))" in CSS
    assert "@media (max-width: 59.999rem)" in CSS
    assert "position: static" in CSS
    assert "table" in CSS and "overflow-x: auto" in CSS
    assert "pre" in CSS and "overflow: auto" in CSS
    assert "overflow-x: hidden" in CSS
    assert "font-family: ui-sans-serif, system-ui, sans-serif" in CSS
    assert "font-family: ui-monospace, Menlo, monospace" in CSS


def test_css_covers_theme_focus_and_motion_preferences_without_forbidden_visuals() -> None:
    assert "@media (prefers-color-scheme: dark)" in CSS
    assert "@media (prefers-reduced-motion: reduce)" in CSS
    assert ":focus-visible" in CSS
    assert "outline: 3px solid var(--focus)" in CSS
    assert "background-image" not in CSS
    assert "gradient" not in CSS
    assert "@import" not in CSS
    assert "url(" not in CSS


def test_authored_rules_match_only_authored_pages() -> None:
    start = CSS.index("/* authored-v1 companions only")
    block = CSS[start : CSS.index("@media (max-width: 59.999rem)", start)]
    selectors = [
        selector.strip()
        for head in re.findall(r"([^{}]+)\{", re.sub(r"/\*.*?\*/", "", block, flags=re.DOTALL))
        for selector in re.split(r",(?![^()]*\))", head)
    ]

    assert selectors
    assert all(selector.startswith("body.sdd-authored") for selector in selectors)
    # Nothing outside that block names the classes only authored pages use.
    rest = CSS[:start] + CSS[CSS.index("@media (max-width: 59.999rem)", start) :]
    for line in rest.splitlines():
        if re.search(r"\.sdd-(summary|open|note|edge-label)\b", line):
            assert line.strip().startswith("body.sdd-authored"), line


def test_authored_outline_stays_short_on_narrow_screens_and_numbers_stay_inside() -> None:
    narrow = CSS[CSS.index("@media (max-width: 59.999rem)", CSS.index("/* authored-v1 companions only")) :]

    assert "body.sdd-authored .document-outline nav {" in narrow
    assert "max-height: 8.25rem;" in narrow and "overflow: auto;" in narrow
    assert "body.sdd-authored .document-outline a { display: inline; }" in CSS
    assert "body.sdd-authored .document-outline ol { padding-inline-start: 2.2em; }" in CSS
