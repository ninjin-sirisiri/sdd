from __future__ import annotations

import hashlib
from pathlib import Path
import re

import pytest

from sddlib.html_authored import (
    ALLOWED_CLASSES,
    ALLOWED_TAGS,
    CONTRACT,
    MAX_UNITS_PER_ELEMENT,
    read_segments,
    split_source,
)
from sddlib.html_policy import parse_html, resolve_target, validate_html


REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCE_PATH = "docs/sdd/specs/sample.md"
HTML_PATH = "docs/sdd/specs/sample.html"

SOURCE = """\
# Queue design

The window is 750 ms and `FIFO` is required.

- Keep at most 12 items, see [the plan](../plans/plan.md).
  - Drop the oldest after 3 retries.
- `AC-06`: the check rejects AC-07 too.

```python
def keep(items):
    return items[:12]
```

---

| Model | Limit |
| --- | --- |
| `sonnet` | 2 USD |

> Do not retry.
"""

# u1 heading, u2 paragraph, u3 list item, u4 nested item, u5 list item,
# u6 code block, u7 table header row, u8 table row, u9 quoted paragraph.
BODY = """\
<section class="sdd-summary">
<h2 id="summary">Summary</h2>
<p data-src="u2">The window is <strong>750</strong> ms and <code>FIFO</code> is required.</p>
<p data-src="u9">Do not retry.</p>
</section>
<section>
<h2 id="design" data-src="u1">Queue design</h2>
<ul>
<li data-src="u3">Keep at most 12 items, see <a href="../plans/plan.md">the plan</a>.
<ul><li data-src="u4">Drop the oldest after 3 retries.</li></ul></li>
<li data-src="u5"><code>AC-06</code>: the check rejects AC-07 too.</li>
</ul>
<pre data-src="u6"><code class="metadata">def keep(items):
    return items[:12]
</code></pre>
<table>
<caption>Limits</caption>
<thead><tr data-src="u7"><th scope="col">Model</th><th scope="col">Limit</th></tr></thead>
<tbody><tr data-src="u8"><td><code>sonnet</code></td><td>2 USD</td></tr></tbody>
</table>
<figure class="sdd-figure">
<svg class="sdd-figure-svg" viewBox="0 0 10 10" role="img"><title>Flow</title>
<g data-src="u2"><rect class="sdd-node-shape" x="0" y="0" width="5" height="5"/><text x="1" y="1">750 ms</text></g></svg>
</figure>
</section>
"""

CSP = (
    "default-src 'none'; img-src 'self' data:; style-src 'self'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


def _page(body: str, source: str = SOURCE) -> str:
    digest = hashlib.sha256(source.encode()).hexdigest()
    return f"""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="sdd-source-digest" content="sha256:{digest}">
<meta name="sdd-html-contract" content="authored-v1">
<title>Queue design</title>
<link rel="stylesheet" href="../assets/sdd.css">
</head>
<body>
<a class="skip-link" href="#content">Skip</a>
<header data-document-kind="spec">spec</header>
<aside aria-label="Outline"><details open><summary>Outline</summary>
<nav aria-label="Outline"><a href="#summary">Summary</a><a href="#design">Queue design</a></nav>
</details></aside>
<main id="content" tabindex="-1">
{body}</main>
</body>
</html>
"""


def _validate(root: Path, page: str, source: str = SOURCE) -> dict:
    return validate_html(
        root,
        SOURCE_PATH,
        file_contents={SOURCE_PATH: source.encode(), HTML_PATH: page.encode()},
        authoritative_contents=True,
    )


def _codes(result: dict) -> set[str]:
    return {item["code"] for item in result["violations"]}


def _replace(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, old
    return text.replace(old, new)


def _messages(result: dict) -> str:
    return "\n".join(item["message"] for item in result["violations"])


def test_split_numbers_items_in_document_order_with_their_own_text() -> None:
    split = split_source(SOURCE)

    assert [(item.id, item.kind) for item in split.items] == [
        ("u1", "heading"),
        ("u2", "paragraph"),
        ("u3", "list_item"),
        ("u4", "list_item"),
        ("u5", "list_item"),
        ("u6", "code_block"),
        ("u7", "table_row"),
        ("u8", "table_row"),
        ("u9", "paragraph"),
    ]
    items = {item.id: item for item in split.items}
    assert "retries" not in items["u3"].text
    assert items["u3"].numbers == ("12",)
    assert items["u3"].links == ("../plans/plan.md",)
    assert items["u4"].numbers == ("3",)
    assert items["u5"].codes == ("AC-06",)
    assert items["u5"].acceptance_ids == ("AC-07", "AC-06")
    assert items["u6"].code_block == "def keep(items):\n    return items[:12]"
    assert items["u6"].language == "python"
    assert items["u7"].header and not items["u8"].header
    assert items["u8"].codes == ("sonnet",)
    assert items["u9"].quoted
    assert [entry.reason for entry in split.excluded] == [
        "thematic_break",
        "table_separator",
        "quote_marker",
    ]
    assert not split.unsupported


def test_split_keeps_continuations_nested_code_quotes_and_terms() -> None:
    source = (
        "1. first\n\n   ```sh\n   run 7\n     indented\n   ```\n\n   after 8\n2. second\n\n"
        "> - quoted item\n>\n> ```\n> x\n> ```\n\n"
        "**Order**:\nA request.\n\n_Avoid_: purchase\n"
    )
    split = split_source(source)

    assert not split.unsupported
    assert [(item.kind, item.text, item.quoted) for item in split.items] == [
        ("list_item", "first\nafter 8", False),
        ("code_block", "run 7\n  indented", False),
        ("list_item", "second", False),
        ("list_item", "quoted item", True),
        ("code_block", "x", True),
        ("term", "**Order**:\nA request.", False),
        ("paragraph", "_Avoid_: purchase", False),
    ]
    assert split.items[0].numbers == ("8",)  # the list number is not a value


@pytest.mark.parametrize(
    "source",
    [
        "Title\n=====\n",
        "See [a][b].\n\n[b]: https://example.com\n",
        "- item\n\n  | a |\n  | --- |\n",
        "| a |\n| - |\n",
        "- ```sh\n  x\n  ```\n",
        "Text\n| a | b |\n| --- | --- |\n",
    ],
)
def test_split_reports_what_it_cannot_split(source: str) -> None:
    assert split_source(source).unsupported


def test_unsupported_source_is_refused_with_its_line(tmp_path: Path) -> None:
    source = SOURCE + "\nSee [a][b].\n"
    result = _validate(tmp_path, _page(BODY, source), source)

    assert "authored-source-unsupported" in _codes(result)
    assert "Source line 22" in _messages(result)


def test_every_target_document_splits_completely() -> None:
    documents = [
        path
        for pattern in (
            "CONTEXT.md",
            "docs/adr/*.md",
            "docs/sdd/specs/*.md",
            "docs/sdd/plans/*.md",
        )
        for path in sorted(REPO_ROOT.glob(pattern))
    ]
    assert documents
    for path in documents:
        assert resolve_target(REPO_ROOT, path) is not None
        data = path.read_bytes()
        split = split_source(data)
        assert not split.unsupported, (path, split.unsupported)
        rest = bytearray(data)
        for item in split.items:
            for start, end in item.spans:
                rest[start:end] = b" " * (end - start)
        left = "".join(rest.decode().split())
        assert not any(character.isalnum() for character in left), path
        assert sorted(left) == sorted(
            "".join("".join(entry.text.split()) for entry in split.excluded)
        ), path


def test_valid_companion_passes(tmp_path: Path) -> None:
    result = _validate(tmp_path, _page(BODY))

    assert result["decision"] == "allow", _messages(result)
    assert result["contract"] == CONTRACT


def _insert(snippet: str, before: str = "</section>\n<section>"):
    return lambda body: _replace(body, before, snippet + before)


def _swap(old: str, new: str):
    return lambda body: _replace(body, old, new)


_QUOTE = '<p data-src="u9">Do not retry.</p>'

# name, mutation of the body, expected codes, text the message must contain
MUTATIONS = [
    # AC-06: one defect, one code
    ("missing-unit", _swap(_QUOTE, ""), {"authored-unit-missing"}, "u9"),
    ("unknown-number", _swap('data-src="u9"', 'data-src="u9 u99"'), {"authored-source-unknown"}, "u99"),
    ("zero-padded-number", _swap('data-src="u9"', 'data-src="u9 u09"'), {"authored-source-unknown"}, "u09"),
    ("empty-number", _insert('<p data-src=""></p>'), {"authored-source-empty"}, "after u9"),
    ("code", _swap("<code>FIFO</code>", "FIFO"), {"authored-code-missing"}, "u2"),
    ("number", _swap(" after 3 retries", " after retries"), {"authored-number-missing"}, "u4"),
    ("acceptance-id-plain", _swap(" AC-07 too", " it too"), {"authored-acceptance-id-missing"}, "u5"),
    ("acceptance-id-code", _swap("<code>AC-06</code>", "AC-06"), {"authored-acceptance-id-missing"}, "u5"),
    ("link", _swap('<a href="../plans/plan.md">the plan</a>', "the plan"), {"authored-link-missing"}, "u3"),
    ("tag", _swap("Do not retry.", "Do <del>not</del> retry."), {"authored-tag"}, "u9"),
    ("class", _swap('data-src="u9"', 'data-src="u9" class="skip-link"'), {"authored-class"}, "u9"),
    ("attribute", _swap('data-src="u9"', 'data-src="u9" title="7"'), {"authored-attribute"}, "u9"),
    # a value in the wrong place
    (
        "number-moved",
        lambda body: _replace(_replace(body, "after 3 retries", "after retries"), "not retry.", "not retry 3."),
        {"authored-number-missing"},
        "u4",
    ),
    (
        "code-moved",
        lambda body: _replace(_replace(body, "<code>FIFO</code>", "it"), "not retry.", "not retry <code>FIFO</code>."),
        {"authored-code-missing"},
        "u2",
    ),
    (
        "link-on-another-unit",
        lambda body: _replace(
            _replace(body, '<a href="../plans/plan.md">the plan</a>', "the plan"),
            "not retry.",
            'not <a href="../plans/plan.md">retry</a>.',
        ),
        {"authored-link-missing"},
        "u3",
    ),
    ("link-without-text", _swap('>the plan</a>', "></a>the plan"), {"authored-link-missing"}, "u3"),
    ("value-in-attribute", _swap("after 3 retries.", 'after <span class="3">some</span> retries.'), {"authored-class", "authored-number-missing"}, "u4"),
    # a value that is only part of another one
    ("longer-number", _swap("<strong>750</strong>", "1750"), {"authored-number-missing"}, "'750'"),
    ("decimal-number", _swap("<strong>750</strong>", "750.5"), {"authored-number-missing"}, "'750'"),
    ("negated-number", _swap("<strong>750</strong>", "-750"), {"authored-number-missing"}, "'750'"),
    ("percent-number", _swap("<strong>750</strong>", "750%"), {"authored-number-missing"}, "'750'"),
    (
        "number-split-over-units",
        _swap("<strong>750</strong>", '750<span data-src="u9">.5</span>'),
        {"authored-number-missing"},
        "'750'",
    ),
    ("number-split-by-inline", _swap("<strong>750</strong>", "7<strong>50</strong>0"), {"authored-number-missing"}, "'750'"),
    (
        "number-only-inside-code",
        _swap("at most 12 items", "at most <code>max=12</code> items"),
        {"authored-number-missing"},
        "'12'",
    ),
    ("longer-code", _swap("<code>FIFO</code>", "<code>LIFO FIFO</code>"), {"authored-code-missing"}, "u2"),
    ("split-code", _swap("<code>FIFO</code>", "<code>FI<br>FO</code>"), {"authored-code-missing"}, "u2"),
    ("longer-id", _swap(" AC-07 too", " AC-070 too"), {"authored-acceptance-id-missing"}, "u5"),
    # numbers on elements that do not hold the item's visible text
    (
        "text-of-nested-unit",
        _swap(_QUOTE, '<p data-src="u9"><span data-src="u2">Do not retry.</span></p>'),
        {"authored-unit-missing"},
        "u9",
    ),
    ("punctuation-only", _swap(_QUOTE, '<p data-src="u9">.</p><p data-src="u2">Do not retry.</p>'), {"authored-unit-missing"}, "u9"),
    ("hidden-only", _swap('data-src="u9"', 'data-src="u9" hidden'), {"authored-unit-missing", "authored-attribute"}, "u9"),
    ("aria-hidden-only", _swap('data-src="u9"', 'data-src="u9" aria-hidden="true"'), {"authored-unit-missing", "authored-attribute"}, "u9"),
    (
        "svg-only",
        lambda body: _replace(_replace(body, _QUOTE, ""), '<g data-src="u2">', '<g data-src="u2 u9">'),
        {"authored-unit-missing"},
        "u9",
    ),
    ("svg-unknown-number", _swap('<g data-src="u2">', '<g data-src="u2 u99">'), {"authored-source-unknown"}, "u99"),
    ("svg-unnumbered-text", _swap('<g data-src="u2">', "<g>"), {"authored-unsourced-text"}, "750 ms"),
    ("number-on-section", _swap("<section>", '<section data-src="u9">'), {"authored-source-element"}, "section"),
    ("number-on-table", _swap("<table>", '<table data-src="u8">'), {"authored-source-element"}, "table"),
    ("number-on-svg-text", _swap("<text ", '<text data-src="u2" '), {"svg-attribute", "authored-source-element"}, "text"),
    # text that names no item
    ("unnumbered-paragraph", _insert("<p>The limit is 7 USD.</p>"), {"authored-unsourced-text"}, "after u9"),
    ("unnumbered-loose-text", _insert("Approved."), {"authored-unsourced-text"}, "after u9"),
    ("unnumbered-symbol-cell", _swap("<td>2 USD</td></tr>", "<td>2 USD</td></tr><tr><td>&#10003;</td></tr>"), {"authored-unsourced-text"}, "after u8"),
    ("block-inside-heading", _swap("Summary</h2>", "<p>Approved.</p></h2>"), {"authored-unsourced-text"}, "Approved."),
    ("body-row-as-column-header", _swap("</tbody>", '<tr><th scope="col">Approved</th></tr></tbody>'), {"authored-unsourced-text"}, "Approved"),
    ("row-header", _swap("</tbody>", '<tr><th scope="row">Approved</th></tr></tbody>'), {"authored-unsourced-text"}, "Approved"),
    ("caption-outside-table", _insert("<caption>Approved.</caption>"), {"authored-unsourced-text"}, "Approved."),
    # the code block
    ("code-block-space", _swap("    return", "   return"), {"authored-code-block-mismatch"}, "u6"),
    ("code-block-tab", _swap("    return", "\treturn"), {"authored-code-block-mismatch"}, "u6"),
    ("code-block-blank-line", _swap("items):\n", "items):\n\n"), {"authored-code-block-mismatch"}, "u6"),
    ("code-block-extra-text", _swap("[:12]\n", "[:12]\nboom()\n"), {"authored-code-block-mismatch"}, "u6"),
    # links that are not in the source
    ("added-link", _swap("Do not retry.", 'Do not <a href="https://example.com/?q=1">retry</a>.'), {"authored-link-unknown"}, "u9"),
    # markup that a browser would read differently
    ("repeated-data-src", _swap('data-src="u9"', 'data-src="u9" data-src="u2"'), {"authored-attribute"}, "repeated"),
    ("comment", _insert("<!-- note -->"), {"authored-markup"}, "after u9"),
    ("empty-comment-trick", _insert("<!--> Approved. -->"), {"authored-markup", "authored-unsourced-text"}, "after u9"),
    ("bogus-end-tag", _insert("</ Approved>"), {"authored-markup"}, "&lt;"),
    ("self-closing", _insert("<p/>"), {"authored-markup"}, "<p></p>"),
    ("bare-reference", _swap("Do not retry.", "Do not retry &copy now."), {"authored-markup"}, "&amp;"),
    ("zero-width", _swap("Do not retry.", "Do not re&#8203;try."), {"authored-invisible-char"}, "U+200B"),
    ("bidi-override", _swap("Do not retry.", "Do not \u202eretry."), {"authored-invisible-char"}, "U+202E"),
    ("blank-letter", _swap("Do not retry.", "\u3164"), {"authored-invisible-char"}, "U+3164"),
    ("unclosed", _insert("<div>"), {"malformed-html"}, "unbalanced"),
    ("second-main", _insert('</section></main><p>x</p><main><section>'), {"main"}, "main"),
    ("second-contract", _insert('<meta name="sdd-html-contract" content="authored-v1">'), {"contract-duplicate"}, "more than once"),
]


@pytest.mark.parametrize(
    "mutate, expected, needle",
    [entry[1:] for entry in MUTATIONS],
    ids=[entry[0] for entry in MUTATIONS],
)
def test_defective_companion_is_refused(tmp_path: Path, mutate, expected, needle) -> None:
    result = _validate(tmp_path, _page(mutate(BODY)))

    assert result["decision"] == "deny"
    if expected <= {"contract-duplicate", "main", "malformed-html"}:
        assert expected <= _codes(result), _messages(result)
    else:
        assert _codes(result) == expected, _messages(result)
    assert needle in _messages(result)


def test_all_numbers_on_one_element_are_refused(tmp_path: Path) -> None:
    every = " ".join(f"u{number}" for number in range(1, 10))
    stripped = re.sub(r' data-src="[^"]*"', "", BODY)

    on_main = _page(stripped).replace('tabindex="-1"', f'tabindex="-1" data-src="{every}"')
    assert "authored-source-element" in _codes(_validate(tmp_path, on_main))

    on_one = _page(_replace(stripped, "<p>Do not", f'<p data-src="{every}">Do not'))
    assert {"authored-unsourced-text", "authored-code-missing"} <= _codes(
        _validate(tmp_path, on_one)
    )


def test_one_element_may_not_name_more_items_than_the_limit(tmp_path: Path) -> None:
    count = MAX_UNITS_PER_ELEMENT + 1
    source = "".join(f"word{'x' * index}\n\n" for index in range(count))
    every = " ".join(f"u{number}" for number in range(1, count + 1))
    body = f'<section><h2 id="summary">a</h2><h2 id="design">b</h2><p data-src="{every}">all</p></section>\n'

    result = _validate(tmp_path, _page(body, source), source)

    assert _codes(result) == {"authored-source-overload"}, _messages(result)


def test_contract_must_be_declared_in_head(tmp_path: Path) -> None:
    meta = '<meta name="sdd-html-contract" content="authored-v1">\n'
    page = _replace(_page(BODY), meta, "")
    page = _replace(page, "</header>", meta + "</header>")

    assert "authored-contract-placement" in _codes(_validate(tmp_path, page))


def test_unknown_contract_is_still_refused(tmp_path: Path) -> None:
    page = _replace(_page(BODY), 'content="authored-v1"', 'content="authored-v2"')

    assert "contract-unknown" in _codes(_validate(tmp_path, page))


def test_svg_group_numbers_stay_refused_outside_authored_v1(tmp_path: Path) -> None:
    page = _replace(_page(BODY), 'content="authored-v1"', 'content="strict"')

    result = _validate(tmp_path, page)

    assert "svg-attribute" in _codes(result)
    assert not any(code.startswith("authored-") for code in _codes(result))


@pytest.mark.parametrize(
    "old, new, code",
    [
        ('lang="en"', 'lang="ja"', "language"),
        ("style-src 'self'", "style-src *", "csp"),
        ('id="design"', 'id="summary"', "fragment-id"),
        ('<a href="#design">Queue design</a>', "", "outline-links"),
        ("<caption>Limits</caption>", "", "table-caption"),
        ('<th scope="col">Model</th>', "<th>Model</th>", "table-header-scope"),
        ("sha256:", "sha256:0", "digest-metadata"),
    ],
)
def test_shared_rules_still_apply(tmp_path: Path, old: str, new: str, code: str) -> None:
    page = _page(BODY)
    assert old in page

    assert code in _codes(_validate(tmp_path, page.replace(old, new, 1)))


def test_authored_body_may_add_headings_and_escape_text(tmp_path: Path) -> None:
    source = 'The rule: write `<a & "b">` for this when x<5 && y>2 is the case.\n'
    body = (
        '<section><h2 id="summary">New heading</h2><h2 id="design">Another</h2>'
        '<div><p data-src="u1">The rule: write <code>&lt;a &amp; "b"&gt;</code> for this when '
        "x&lt;5 &amp;&amp; y&gt;2 is the case. A & B.</p></div></section>\n"
    )

    result = _validate(tmp_path, _page(body, source), source)

    assert result["decision"] == "allow", _messages(result)


def test_segments_pair_visible_text_with_items() -> None:
    segments = read_segments(parse_html(_page(BODY)))

    assert ("caption", frozenset(), "Limits") in [
        (s.role, s.units, s.text) for s in segments
    ]
    assert [s.text for s in segments if s.role == "column_header"] == ["Model", "Limit"]
    assert "Drop the oldest after 3 retries." in [
        s.text for s in segments if s.units == {4}
    ]
    assert [s.role for s in segments if s.text == "750 ms"] == ["figure"]


def test_tag_and_class_lists_exclude_hiding_and_outline_elements() -> None:
    assert not ALLOWED_TAGS & {"aside", "nav", "header", "details", "template", "sup", "sub", "del", "s", "img"}
    assert "skip-link" not in ALLOWED_CLASSES
