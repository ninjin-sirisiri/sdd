"""One complete authored-v1 page from the author model's output (AC-08, AC-09)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from sddlib.html_authored import assemble_page, read_segments, split_source
from sddlib.html_docs import _place_stylesheet
from sddlib.html_policy import parse_html, resolve_target, validate_html


SOURCE = """\
# 保存の設計

保存の流れを決める。

- 受け取る。
- 検査して保存する。

## 背景

上限は 12 件。
"""
# u1 h1, u2 paragraph, u3 and u4 list items, u5 h2, u6 paragraph.
FLOW = {
    "title": "保存の流れ",
    "boxes": [
        {"id": "a", "text": "受け取る", "src": ["u3"]},
        {"id": "b", "text": "検査して保存する", "src": ["u4"]},
    ],
    "arrows": [{"from": "a", "to": "b", "text": "次"}],
}


def _flow(value: object = FLOW) -> str:
    return f"<sdd-flow>{json.dumps(value, ensure_ascii=False)}</sdd-flow>"


LIST = '<ul>\n<li data-src="u3">受け取る。</li>\n<li data-src="u4">検査して保存する。</li>\n</ul>'
BODY = f"""\
<h1 data-src="u1">保存の設計</h1>
<p data-src="u2">保存の流れを決める。</p>
{_flow()}
{LIST}
<h2 data-src="u5">背景</h2>
<p data-src="u6">上限は 12 件。</p>"""

SPEC = "docs/sdd/specs/sample.md"


def _assemble(root: Path, body: str, path: str = SPEC, source: str = SOURCE):
    return assemble_page(source.encode(), resolve_target(root, path), body)


def _validate(root: Path, page: bytes, path: str = SPEC, source: str = SOURCE) -> dict:
    companion = resolve_target(root, path).companion_relative
    return validate_html(
        root,
        path,
        file_contents={path: source.encode(), companion: page},
        authoritative_contents=True,
    )


def _page(root: Path, body: str = BODY, path: str = SPEC, source: str = SOURCE) -> str:
    """Assemble, check that the page is valid, and return it."""

    assembly = _assemble(root, body, path, source)
    assert assembly.errors == ()
    result = _validate(root, assembly.page, path, source)
    assert result["decision"] == "allow", result["violations"]
    assert result["warnings"] == []
    assert b"sdd-flow>" not in assembly.page
    return assembly.page.decode()


def _nodes(page: str, tag: str) -> list:
    return [node for node in parse_html(page).nodes if node.tag == tag]


def _attribute(node, name: str) -> str | None:
    return dict(node.attrs).get(name)


@pytest.mark.parametrize(
    ("path", "href", "kind", "label"),
    [
        (SPEC, "../assets/sdd.css", "spec", "設計仕様"),
        ("docs/sdd/plans/sample.md", "../assets/sdd.css", "plan", "実装計画"),
        ("docs/adr/0001-sample.md", "../sdd/assets/sdd.css", "adr", "ADR"),
        ("CONTEXT.md", "docs/sdd/assets/sdd.css", "glossary", "用語集"),
    ],
)
def test_each_document_kind_gets_a_complete_valid_page(
    tmp_path: Path, path: str, href: str, kind: str, label: str
) -> None:
    page = _page(tmp_path, path=path)

    assert f'<link rel="stylesheet" href="{href}">' in page
    assert '<html lang="ja">' in page
    assert f'content="sha256:{hashlib.sha256(SOURCE.encode()).hexdigest()}"' in page
    assert "<title>保存の設計</title>" in page
    assert f'<body class="sdd-authored" data-document-kind="{kind}">' in page
    assert f'<p class="document-kind">{label}</p>' in page
    assert bool(_nodes(page, "section")) == (kind == "spec")
    assert bool(_nodes(page, "article")) == (kind == "adr")


def test_the_assembler_writes_no_file(tmp_path: Path) -> None:
    _page(tmp_path)

    assert list(tmp_path.iterdir()) == []


def test_the_stylesheet_is_placed_separately_and_never_overwritten(tmp_path: Path) -> None:
    stylesheet = tmp_path / "docs/sdd/assets/sdd.css"

    assert _place_stylesheet(tmp_path.resolve())
    assert stylesheet.read_text(encoding="utf-8").count("sdd-authored") > 0
    stylesheet.write_text("body {}\n", encoding="utf-8")
    assert not _place_stylesheet(tmp_path.resolve())
    assert stylesheet.read_text(encoding="utf-8") == "body {}\n"


def test_english_source_gets_english_labels_and_no_outline_without_h2(tmp_path: Path) -> None:
    source = "# The queue\n\nThe window is one of the limits.\n"
    body = '<h1 data-src="u1">The queue</h1><p data-src="u2">The window is one of the limits.</p>'
    page = _page(tmp_path, body, source=source)

    assert '<html lang="en">' in page and "Skip to content" in page
    assert not _nodes(page, "aside") and 'class="document-layout"' not in page


def test_headings_get_unique_ids_and_an_outline(tmp_path: Path) -> None:
    body = BODY + """
<h3>細部</h3><h2>背景</h2><h3>content</h3><h2>content</h2>
<p data-src="u6"><a href="#背景-1">上へ</a></p>"""
    page = _page(tmp_path, body)

    ids = [_attribute(node, "id") for level in (1, 2, 3) for node in _nodes(page, f"h{level}")]
    assert sorted(ids) == sorted(["保存の設計", "背景", "背景-1", "細部", "content-1", "content-2"])
    outline = _nodes(page, "aside")[0]
    hrefs = [_attribute(node, "href") for node in _nodes(page, "a")]
    assert _attribute(outline, "aria-labelledby") == "outline-label"
    assert all(f"#{identifier}" in hrefs for identifier in ids[1:])
    assert '<li><a href="#背景">背景</a><ol><li><a href="#細部">細部</a></li></ol></li>' in page


def test_a_models_heading_id_is_replaced_and_its_links_follow(tmp_path: Path) -> None:
    body = BODY.replace("<h2 ", '<h2 id="old" ') + '<p data-src="u6"><a href="#old">背景へ</a></p>'
    page = _page(tmp_path, body)

    assert 'id="old"' not in page and 'href="#old"' not in page
    assert '<a href="#背景">背景へ</a>' in page


def test_an_id_outside_a_heading_is_refused(tmp_path: Path) -> None:
    assembly = _assemble(tmp_path, BODY.replace('<p data-src="u6">', '<p id="content" data-src="u6">'))

    assert assembly.page is None
    assert "do not write ids" in assembly.errors[0]


def test_spec_h2_blocks_are_wrapped_but_written_sections_are_kept(tmp_path: Path) -> None:
    body = BODY.replace('<h1 data-src="u1">保存の設計</h1>', "") + (
        '<section class="sdd-summary"><h2 data-src="u1">保存の設計</h2></section>'
    )
    page = _page(tmp_path, body)

    sections = _nodes(page, "section")
    assert [[child.tag for child in section.children] for section in sections] == [
        ["h2", "p"],
        ["h2"],
    ]


def test_an_adr_article_leaves_the_title_outside(tmp_path: Path) -> None:
    page = _page(tmp_path, path="docs/adr/0001-sample.md")

    article = _nodes(page, "article")[0]
    assert article.parent.tag == "main" and article.children[0].tag == "p"
    assert _attribute(article, "class") == "decision-article"


def test_one_code_fence_around_the_output_is_removed(tmp_path: Path) -> None:
    assert _page(tmp_path, f"```html\n{BODY}\n```\n") == _page(tmp_path)


def test_a_figure_is_drawn_in_place_with_its_title_in_the_svg(tmp_path: Path) -> None:
    page = _page(tmp_path, BODY + "\n" + _flow())

    figures = _nodes(page, "figure")
    assert len(figures) == 2 and not _nodes(page, "figcaption")
    assert '<title id="sdd-flow1-title">保存の流れ</title>' in page
    assert '<title id="sdd-flow2-title">保存の流れ</title>' in page


def test_a_wrapped_label_is_read_as_one_text(tmp_path: Path) -> None:
    text = "受け取った内容を検査してから保存する and keep every word"
    flow = dict(FLOW, boxes=[FLOW["boxes"][0] | {"text": text}, FLOW["boxes"][1]])
    page = _page(tmp_path, BODY.replace(_flow(), _flow(flow)))

    assert page.count("<tspan") > 3
    segments = [segment for segment in read_segments(parse_html(page)) if segment.role == "figure"]
    assert [(sorted(s.units), s.text) for s in segments] == [
        ([3], text),
        ([4], "検査して保存する"),
        ([3, 4], "次"),
    ]


def test_an_item_shown_only_in_the_figure_fails_until_the_body_has_it(tmp_path: Path) -> None:
    """AC-09."""

    only_figure = BODY.replace(LIST + "\n", "")
    assembly = _assemble(tmp_path, only_figure)
    assert assembly.errors == ()
    result = _validate(tmp_path, assembly.page)
    assert result["decision"] == "deny"
    assert [v["code"] for v in result["violations"]] == ["authored-unit-missing"] * 2
    assert "u3" in result["message"] and "u4" in result["message"]

    _page(tmp_path, only_figure + "\n" + LIST)


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("", "empty"),
        ("```html\n\n```", "empty"),
        (BODY + "</main><p>x</p>", "</main> is not allowed"),
        (BODY + "</main >", "</main> is not allowed"),
        ("<main>" + BODY + "</main>", "<main> is not allowed"),
        ("<head></head>" + BODY, "<head> is not allowed"),
        (BODY + "<script>alert(1)</script>", "<script> is not allowed"),
        (BODY + "<SCRIPT src=x></SCRIPT>", "<script> is not allowed"),
        (BODY + "</body></html>", "</body> is not allowed"),
        (BODY + "<svg></svg>", "write a figure as <sdd-flow>"),
        (BODY + "<figure></figure>", "write a figure as <sdd-flow>"),
        ("<!DOCTYPE html>" + BODY, "unreadable markup"),
        (BODY + "<!-- note -->", "unreadable markup"),
        (BODY + "<p data-src=u2>a < b</p>", "unreadable markup"),
        (BODY + "</div>", "</div> closes no open element"),
        ("<div>" + BODY, "<div> is never closed"),
        (BODY + "<p/>", "not <p/>"),
        (BODY + "<div>" * 70 + "</div>" * 70, "nested too deeply"),
        (BODY + "<sdd-flow>{}", "never closed"),
        (BODY + '<sdd-flow id="x">{}</sdd-flow>', "<sdd-flow> is not allowed"),
        (BODY + f"<p>{_flow()}</p>", "cannot stand inside <p>"),
        (BODY + "<sdd-flow>{oops}</sdd-flow>", "Figure 2: the content is not valid JSON"),
        (BODY + "\ud800", "not valid Unicode"),
    ],
)
def test_output_that_is_not_allowed_content_is_refused(
    tmp_path: Path, body: str, reason: str
) -> None:
    assembly = _assemble(tmp_path, body)

    assert assembly.page is None
    assert any(reason in error for error in assembly.errors), assembly.errors
    "\n".join(assembly.errors).encode("utf-8")  # usable as feedback to the model


def test_every_bad_figure_is_reported(tmp_path: Path) -> None:
    assembly = _assemble(
        tmp_path,
        BODY + _flow(dict(FLOW, boxes=[], arrows=[])) + _flow(dict(FLOW, title="")),
    )

    assert [error.split(":")[0] for error in assembly.errors] == ["Figure 2", "Figure 3"]


def test_the_item_count_of_the_source_limits_box_numbers(tmp_path: Path) -> None:
    assert len(split_source(SOURCE).items) == 6
    flow = dict(FLOW, boxes=[FLOW["boxes"][0] | {"src": ["u7"]}, FLOW["boxes"][1]])
    assembly = _assemble(tmp_path, BODY.replace(_flow(), _flow(flow)))

    assert "names 'u7'" in assembly.errors[0]


def _outer_sections(page: str) -> list[list[str]]:
    """The ids of the h2 headings inside each section."""

    def headings(node) -> list[str]:
        found = [_attribute(node, "id")] if node.tag == "h2" else []
        for child in node.children:
            found.extend(headings(child))
        return found

    return [headings(node) for node in _nodes(page, "section")]


# The shape a real author wrote: an unnumbered h2 inside a classed div.
@pytest.mark.parametrize("tag", ["div", "article"])
def test_a_spec_h2_inside_a_top_level_block_gets_its_section(tmp_path: Path, tag: str) -> None:
    body = BODY.replace(
        '<h2 data-src="u5">背景</h2>\n<p data-src="u6">上限は 12 件。</p>',
        f'<{tag} class="sdd-summary"><h2>要点</h2><p data-src="u2">保存の流れ。</p></{tag}>\n'
        '<h2 data-src="u5">背景</h2>\n'
        f'<{tag} class="sdd-open"><h2>未決事項</h2><p data-src="u6">上限は 12 件。</p></{tag}>\n'
        '<p data-src="u6">上限は 12 件。</p>',
    )

    page = _page(tmp_path, body)

    assert _outer_sections(page) == [["要点"], ["背景"], ["未決事項"]]


def test_a_block_that_already_has_its_section_is_left_alone(tmp_path: Path) -> None:
    body = BODY.replace(
        '<h2 data-src="u5">背景</h2>\n<p data-src="u6">上限は 12 件。</p>',
        '<div class="sdd-note"><section><h2 data-src="u5">背景</h2>'
        '<p data-src="u6">上限は 12 件。</p></section></div>',
    )

    assert _page(tmp_path, body).count("<section>") == 1


def test_a_header_cell_without_a_scope_gets_the_one_its_place_gives(tmp_path: Path) -> None:
    body = BODY + (
        "<table><caption>一覧</caption><thead><tr><th>項目</th></tr></thead>"
        '<tbody><tr><th data-src="u6">上限は 12 件。</th></tr></tbody></table>'
    )

    page = _page(tmp_path, body)

    assert [_attribute(node, "scope") for node in _nodes(page, "th")] == ["col", "row"]


@pytest.mark.parametrize(
    ("path", "source", "label"),
    [
        ("docs/sdd/specs/2026-12-01-sample-roadmap.md", SOURCE, "設計ロードマップ"),
        (
            "docs/sdd/specs/2026-12-01-sample-roadmap.md",
            "# The queue\n\nThe window is one of the limits.\n",
            "Roadmap",
        ),
        ("docs/sdd/plans/2026-12-01-sample-roadmap.md", SOURCE, "実装計画"),
        ("docs/sdd/specs/roadmap-design.md", SOURCE, "設計仕様"),
    ],
)
def test_a_roadmap_is_labelled_as_one(tmp_path: Path, path: str, source: str, label: str) -> None:
    body = BODY
    if source is not SOURCE:
        body = '<h1 data-src="u1">The queue</h1><p data-src="u2">The window is one of the limits.</p>'

    page = _page(tmp_path, body, path=path, source=source)

    assert f'<p class="document-kind">{label}</p>' in page
