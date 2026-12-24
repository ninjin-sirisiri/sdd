"""Source items and static checks for the ``authored-v1`` contract.

An ``authored-v1`` companion may restructure its source freely.  What it may
not do is drop an item, lose an exact value, or show text that names no source
item.  This module provides:

* :func:`split_source`: the Markdown bytes split into numbered items ``u1``,
  ``u2``, ... with the exact values each item must keep.
* :data:`ALLOWED_TAGS`, :data:`ALLOWED_CLASSES`, :data:`ALLOWED_ATTRIBUTES`,
  :data:`SOURCE_TAGS`: the one list of what may appear in ``main``.
* :func:`read_segments`: the visible text of ``main`` with the items it names.
* :func:`validate_authored`: the ``authored-v1`` rules that
  :func:`sddlib.html_policy.validate_html` adds to its shared rules.
* :func:`assemble_page`: the author model's output turned into one complete
  companion, with figures drawn by :mod:`sddlib.html_flow`.

The body being checked comes from a model that has read the source document,
so every rule reads it as untrusted.  The checks are static and do not show
that the meaning is preserved.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass
import hashlib
import html
from html.entities import html5 as _NAMED_ENTITIES
import os
from pathlib import PurePosixPath
import re
import unicodedata

from sddlib.html_policy import (
    SHARED_CSS,
    HTMLDocument,
    HTMLNode,
    Target,
    _HTML_VOID_TAGS,
    _attr,
    _attrs,
    _class_names,
    _language_from_source,
    _node_text,
    _slugify,
    parse_html,
)
from sddlib.html_units import (
    AUTHORED_CONTRACT,
    SourceScanError,
    SourceUnit,
    _CHECKBOX_RE,
    _HEADING_RE,
    _LIST_ITEM_RE,
    _split_lines,
    _split_table_cells,
    scan_markdown,
)


CONTRACT = AUTHORED_CONTRACT

# One element may name at most this many items, so that all numbers cannot be
# piled onto one element.
MAX_UNITS_PER_ELEMENT = 12

_HEADING_TAGS = frozenset(f"h{level}" for level in range(1, 7))
_INLINE_TAGS = frozenset({"a", "br", "code", "em", "kbd", "mark", "span", "strong"})

# The one list of what ``main`` may contain.  Inside ``svg`` the element and
# attribute allowlist of :mod:`sddlib.html_svg` applies instead; the class list
# applies everywhere.
ALLOWED_TAGS = (
    _HEADING_TAGS
    | _INLINE_TAGS
    | frozenset(
        {
            "article",
            "blockquote",
            "caption",
            "dd",
            "div",
            "dl",
            "dt",
            "figcaption",
            "figure",
            "hr",
            "li",
            "ol",
            "p",
            "pre",
            "section",
            "svg",
            "table",
            "tbody",
            "td",
            "tfoot",
            "th",
            "thead",
            "tr",
            "ul",
        }
    )
)
ALLOWED_CLASSES = frozenset(
    {
        "avoid-terms",
        "decision-article",
        "metadata",
        "sdd-arrow",
        "sdd-data-table",
        "sdd-edge-label",
        "sdd-edge-line",
        "sdd-figure",
        "sdd-figure-plot",
        "sdd-figure-svg",
        "sdd-node-shape",
        "sdd-note",
        "sdd-open",
        "sdd-summary",
        "term-entry",
    }
)
_GLOBAL_ATTRIBUTES = frozenset({"class", "data-src", "id"})
ALLOWED_ATTRIBUTES: dict[str, frozenset[str]] = {
    "*": _GLOBAL_ATTRIBUTES,
    "a": frozenset({"href"}),
    "main": frozenset({"tabindex"}),
    "ol": frozenset({"start"}),
    "td": frozenset({"colspan", "rowspan"}),
    "th": frozenset({"colspan", "rowspan", "scope"}),
}
# Elements that may carry ``data-src``.  ``svg`` additionally allows it on ``g``.
SOURCE_TAGS = _HEADING_TAGS | (_INLINE_TAGS - {"br"}) | frozenset(
    {"blockquote", "dd", "dt", "figcaption", "li", "p", "pre", "td", "th", "tr"}
)
SVG_GROUP_ATTRIBUTES = frozenset({"data-src"})

_UNIT_ID_RE = re.compile(r"u([1-9][0-9]{0,8})")
_ACCEPTANCE_RE = re.compile(r"(?<![A-Za-z0-9_])AC-\d+(?![A-Za-z0-9_])")
_WORD = r"[A-Za-z_\d]+"
_VALUE_RE = re.compile(
    rf"(?<![A-Za-z_\d])[+\-−]?{_WORD}(?:[.,:/\-]{_WORD})*[%％]?"
)
_DIGIT_RE = re.compile(r"\d")
_BACKTICKS_RE = re.compile(r"`+")
_LINK_RE = re.compile(
    r"<(?P<autolink>(?:https?://|mailto:)[^ <>]+)>"
    r"|!?\[(?P<label>(?:[^\[\]]|\[[^\[\]]*\])*)\]\(\s*"
    r"(?:<(?P<angle>[^>\n]*)>|(?P<plain>(?:[^()\s]|\([^()\s]*\))+))"
    r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*\)"
)
_BARE_URL_RE = re.compile(r"https?://[A-Za-z0-9\-._~:/?#@!$&*+,;=%]+")
_FENCE_LINE_RE = re.compile(r"(?:`{3,}[^`]*|~{3,}.*)")
_DELIMITER_CELL_RE = re.compile(r":?-+:?")
# Characters that count as letters or symbols but are drawn as nothing.
_BLANK_CHARACTERS = frozenset("\u034f\u115f\u1160\u2800\u3164\uffa0")
_QUOTE_PREFIX_RE = re.compile(rb"^ {0,3}> ?")

# Every ``<`` in an authored document must open one of these.  Comments, CDATA
# and other constructs are read differently by browsers and by the parser used
# here, so they are refused rather than interpreted.
_MARKUP_RE = re.compile(
    r"<!(?i:doctype html)>"
    r"|</(?P<end>[A-Za-z][A-Za-z0-9-]*)[ \t\r\n]*>"
    r"|<(?P<start>[A-Za-z][A-Za-z0-9-]*)"
    r"(?:[ \t\r\n]+[^\s\"'<>/=]+"
    r"(?:[ \t\r\n]*=[ \t\r\n]*(?:\"[^\"<]*\"|'[^'<]*'|[^\s\"'=<>`]+))?)*"
    r"[ \t\r\n]*(?P<closed>/?)>"
)
_REFERENCE_RE = re.compile(r"&(?=[A-Za-z0-9#])(?:(#[0-9]+|#[xX][0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]*);)?")


# ---------------------------------------------------------------------------
# Source items


@dataclass(frozen=True)
class Inline:
    """One run of an item's inline Markdown: ``text``, ``code`` or ``link``."""

    kind: str
    value: str
    children: tuple["Inline", ...] = ()


@dataclass(frozen=True)
class Item:
    """One numbered source item and the exact values it must keep."""

    number: int
    kind: str  # heading, paragraph, list_item, code_block, term, table_row
    line: int
    spans: tuple[tuple[int, int], ...]
    text: str
    inline: tuple[Inline, ...] = ()
    codes: tuple[str, ...] = ()  # inline code values, acceptance IDs included
    numbers: tuple[str, ...] = ()
    acceptance_ids: tuple[str, ...] = ()
    links: tuple[str, ...] = ()
    code_block: str | None = None
    language: str | None = None
    level: int | None = None
    header: bool = False
    quoted: bool = False

    @property
    def id(self) -> str:
        return f"u{self.number}"


@dataclass(frozen=True)
class Excluded:
    """Source characters that belong to no item, and why."""

    line: int
    start: int
    end: int
    reason: str  # thematic_break, table_separator, quote_marker, empty_item
    text: str


@dataclass(frozen=True)
class Unsupported:
    """Source that cannot be split into items without losing something."""

    line: int
    reason: str
    text: str


@dataclass(frozen=True)
class SourceSplit:
    items: tuple[Item, ...]
    excluded: tuple[Excluded, ...]
    unsupported: tuple[Unsupported, ...]
    urls: tuple[str, ...]  # bare URLs in prose, which a companion may link


@dataclass
class _Draft:
    kind: str
    spans: list[tuple[int, int]]
    lines: list[str]
    cells: list[str] | None = None
    code_block: str | None = None
    language: str | None = None
    level: int | None = None
    header: bool = False
    quoted: bool = False


def _code_spans(text: str) -> tuple[str, list[str]]:
    """Replace each code span with ``\\x00<index>\\x00`` and return the values."""

    values: list[str] = []
    parts: list[str] = []
    done = index = 0
    while (opening := _BACKTICKS_RE.search(text, index)) is not None:
        index = opening.end()
        before = text[: opening.start()]
        if (len(before) - len(before.rstrip("\\"))) % 2:
            continue
        closing = next(
            (
                match
                for match in _BACKTICKS_RE.finditer(text, index)
                if len(match.group()) == len(opening.group())
            ),
            None,
        )
        if closing is None:
            continue
        value = text[index : closing.start()].replace("\n", " ")
        if len(value) >= 2 and value[0] == value[-1] == " " and value.strip():
            value = value[1:-1]
        parts.append(text[done : opening.start()])
        parts.append(f"\x00{len(values)}\x00")
        values.append(value)
        done = index = closing.end()
    parts.append(text[done:])
    return "".join(parts), values


def _plain(text: str) -> str:
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.DOTALL)
    text = re.sub(r"</?[A-Za-z][^<>]*>", " ", text)
    text = re.sub(r"\*\*|__|~~", "", text)
    text = re.sub(r"(?<!\w)[*_](?=\w)|(?<=\w)[*_](?!\w)", "", text)
    text = re.sub(r"\\([!-/:-@\[-`{-~])", r"\1", text)
    return html.unescape(text)


def _inline_runs(masked: str, codes: list[str]) -> Iterator[Inline]:
    for position, part in enumerate(re.split("\x00(\\d+)\x00", masked)):
        if position % 2:
            yield Inline("code", codes[int(part)])
        elif part:
            yield Inline("text", _plain(part))


def _inline(text: str) -> tuple[Inline, ...]:
    masked, codes = _code_spans(text)
    runs: list[Inline] = []
    done = 0
    for match in _LINK_RE.finditer(masked):
        runs.extend(_inline_runs(masked[done : match.start()], codes))
        done = match.end()
        if match.group("autolink"):
            destination = match.group("autolink")
            runs.append(Inline("link", destination, (Inline("text", destination),)))
            continue
        destination = match.group("angle")
        if destination is None:
            destination = match.group("plain")
        runs.append(
            Inline("link", destination, tuple(_inline_runs(match.group("label"), codes)))
        )
    runs.extend(_inline_runs(masked[done:], codes))
    return tuple(runs)


def _values(text: str) -> tuple[Iterator[re.Match[str]], Iterator[re.Match[str]]]:
    """Return the acceptance-ID matches and the number matches in one text."""

    masked = _ACCEPTANCE_RE.sub(lambda match: "\n" * len(match.group()), text)
    return (
        _ACCEPTANCE_RE.finditer(text),
        (match for match in _VALUE_RE.finditer(masked) if _DIGIT_RE.search(match.group())),
    )


def _finish_item(draft: _Draft, number: int, line: int) -> Item:
    if draft.cells is not None:
        groups = [_inline(cell.replace("\\|", "|")) for cell in draft.cells]
    elif draft.code_block is None:
        groups = [_inline("\n".join(draft.lines))]
    else:
        groups = []
    runs: list[Inline] = []
    for index, group in enumerate(groups):
        if index:
            runs.append(Inline("text", " | "))
        runs.extend(group)

    codes: list[str] = []
    links: list[str] = []
    prose: list[str] = []

    def collect(sequence: tuple[Inline, ...] | list[Inline]) -> None:
        for run in sequence:
            if run.kind == "text":
                prose.append(run.value)
            elif run.kind == "code":
                codes.append(run.value)
                prose.append("\n")
            else:
                links.append(run.value)
                if run.children != (Inline("text", run.value),):
                    collect(run.children)

    collect(runs)
    acceptance, numbers = _values("".join(prose))
    acceptance_ids = [match.group() for match in acceptance]
    acceptance_ids += [code for code in codes if _ACCEPTANCE_RE.fullmatch(code)]

    def unique(values: list[str]) -> tuple[str, ...]:
        return tuple(dict.fromkeys(values))

    if draft.code_block is not None:
        text = draft.code_block
    else:
        text = "\n".join(draft.lines)
    return Item(
        number=number,
        kind=draft.kind,
        line=line,
        spans=tuple(draft.spans),
        text=text,
        inline=tuple(runs),
        codes=unique([code for code in codes if code]),
        numbers=unique([match.group() for match in numbers]),
        acceptance_ids=unique(acceptance_ids),
        links=unique(links),
        code_block=draft.code_block,
        language=draft.language,
        level=draft.level,
        header=draft.header,
        quoted=draft.quoted,
    )


def _code_content(unit: SourceUnit, data: bytes) -> str:
    content = str(unit.fields["content"]).replace("\r\n", "\n")
    if not unit.fields["fenced"]:
        return content
    first = data[unit.start : unit.end].split(b"\n", 1)[0]
    indent = len(first) - len(first.lstrip(b" "))
    if indent:
        content = re.sub(rf"(?m)^ {{1,{indent}}}", "", content)
    return content.removesuffix("\n")


Span = tuple[int, int]
_Problems = list[tuple[int, int, str]]  # start, end, reason
_Ignored = list[tuple[int, int, str]]


def _draft_blocks(data: bytes) -> tuple[list[_Draft], _Ignored, _Problems]:
    """Split one byte string into drafts, in its own coordinates."""

    scan = scan_markdown(data)
    lines = _split_lines(data)
    starts = [line.start for line in lines]
    drafts: list[_Draft] = []
    ignored: _Ignored = []
    problems: _Problems = [
        (item.start, item.end, item.reason) for item in scan.unsupported
    ]

    def lines_of(start: int, end: int):
        index = max(bisect_right(starts, start) - 1, 0)
        while index < len(lines) and lines[index].start < end:
            yield lines[index]
            index += 1

    children: dict[str, list[SourceUnit]] = {}
    rows: dict[str, dict[int, tuple[int, int, list[str]]]] = {}
    for unit in scan.units:
        if unit.kind in {"list", "code_block"} and unit.parent:
            children.setdefault(unit.parent, []).append(unit)
        elif unit.kind in {"table_header", "table_cell"} and unit.parent:
            line = lines[bisect_right(starts, unit.start) - 1]
            rows.setdefault(unit.parent, {}).setdefault(
                int(unit.fields["row"]), (line.start, line.end, [])  # type: ignore[call-overload]
            )[2].append(unit.text)

    def add_text(kind: str, spans: list[Span], content: list[str], **extra) -> None:
        if not "".join(content).strip():
            ignored.extend((start, end, "empty_item") for start, end in spans)
            return
        if kind in {"paragraph", "list_item", "term"}:
            for text in content:
                cells = _split_table_cells(text)
                if _FENCE_LINE_RE.fullmatch(text.strip()):
                    reason = "A code fence here is not read as a code block."
                elif "|" in text and all(
                    _DELIMITER_CELL_RE.fullmatch(cell[2]) for cell in cells
                ):
                    reason = (
                        "This table is not read as rows; put it on its own, with "
                        "--- under each header."
                    )
                else:
                    continue
                problems.append((spans[0][0], spans[-1][1], reason))
                break
        drafts.append(_Draft(kind, spans, content, **extra))

    for unit in scan.units:
        if unit.kind == "heading":
            match = _HEADING_RE.match(unit.text)
            assert match is not None
            add_text(
                "heading",
                [(unit.start, unit.end)],
                [match.group(3)],
                level=unit.fields["level"],
            )
        elif unit.kind in {"paragraph", "glossary_term", "glossary_avoid"}:
            add_text(
                "term" if unit.kind == "glossary_term" else "paragraph",
                [(unit.start, unit.end)],
                [line.text.strip() for line in lines_of(unit.start, unit.end)],
            )
        elif unit.kind == "list_item":
            nested = [(child.start, child.end) for child in children.get(unit.id, [])]
            spans: list[Span] = []
            content: list[str] = []
            previous_kept = False
            for line in lines_of(unit.start, unit.end):
                if any(start <= line.start < end for start, end in nested):
                    previous_kept = False
                    continue
                if not line.text.strip():
                    continue
                if previous_kept:
                    spans[-1] = (spans[-1][0], line.end)
                else:
                    spans.append((line.start, line.end))
                previous_kept = True
                if content:
                    content.append(line.text.strip())
                    continue
                match = _LIST_ITEM_RE.match(line.text)
                assert match is not None
                content.append(match.group(4))
            checkbox = _CHECKBOX_RE.match(content[0])
            if checkbox and not (content[0][checkbox.end() :] or content[1:]):
                content = [""]
            add_text("list_item", spans, content)
        elif unit.kind == "code_block":
            content_text = _code_content(unit, data)
            if unit.parent and not unit.fields["closed"]:
                problems.append(
                    (unit.start, unit.end, "A code block in a list item is not closed.")
                )
            if not content_text.strip():
                problems.append((unit.start, unit.end, "An empty code block."))
                continue
            drafts.append(
                _Draft(
                    "code_block",
                    [(unit.start, unit.end)],
                    [],
                    code_block=content_text,
                    language=unit.fields["language"],  # type: ignore[arg-type]
                )
            )
        elif unit.kind == "table":
            for row, (start, end, cells) in sorted(rows.get(unit.id, {}).items()):
                if not "".join(cells).strip():
                    ignored.append((start, end, "empty_item"))
                    continue
                drafts.append(
                    _Draft(
                        "table_row",
                        [(start, end)],
                        [data[start:end].decode("utf-8").strip()],
                        cells=cells,
                        header=row == 0,
                    )
                )
            separator = list(lines_of(unit.start, unit.end))[1]
            ignored.append((separator.start, separator.end, "table_separator"))
        elif unit.kind == "thematic_break":
            ignored.append((unit.start, unit.end, "thematic_break"))
        elif unit.kind == "block_quote":
            _draft_quote(data, list(lines_of(unit.start, unit.end)), drafts, ignored, problems)
    return drafts, ignored, problems


def _draft_quote(data, quoted_lines, drafts, ignored, problems) -> None:
    """Split the content of one block quote and map it back to ``data``."""

    pieces: list[bytes] = []
    inner_starts: list[int] = []
    outer_starts: list[int] = []
    offset = 0
    for line in quoted_lines:
        raw = data[line.start : line.end]
        prefix = _QUOTE_PREFIX_RE.match(raw)
        width = prefix.end() if prefix else 0
        ignored.append((line.start, line.start + width, "quote_marker"))
        inner_starts.append(offset)
        outer_starts.append(line.start + width)
        pieces.append(raw[width:])
        offset += len(pieces[-1]) + 1

    def outer(start: int, end: int) -> list[Span]:
        spans = []
        for piece, inner, origin in zip(pieces, inner_starts, outer_starts):
            left = max(start, inner)
            right = min(end, inner + len(piece))
            if left < right:
                spans.append((origin + left - inner, origin + right - inner))
        return spans

    inner_drafts, inner_ignored, inner_problems = _draft_blocks(b"\n".join(pieces))
    for draft in inner_drafts:
        draft.spans = [span for start, end in draft.spans for span in outer(start, end)]
        draft.quoted = True
        drafts.append(draft)
    for start, end, reason in inner_ignored:
        ignored.extend((left, right, reason) for left, right in outer(start, end))
    for start, end, reason in inner_problems:
        spans = outer(start, end)
        if spans:
            problems.append((spans[0][0], spans[-1][1], reason))


def split_source(markdown: bytes | str) -> SourceSplit:
    """Split exact Markdown bytes into numbered items in document order.

    Every non-whitespace character ends up in an item, in ``excluded`` with a
    reason, or in ``unsupported``.
    """

    data = markdown.encode("utf-8") if isinstance(markdown, str) else markdown
    drafts, ignored, problems = _draft_blocks(data)
    line_starts = [line.start for line in _split_lines(data)]

    def line_of(offset: int) -> int:
        return max(bisect_right(line_starts, offset), 1)

    drafts.sort(key=lambda draft: draft.spans[0])
    items = tuple(
        _finish_item(draft, number, line_of(draft.spans[0][0]))
        for number, draft in enumerate(drafts, start=1)
    )

    excluded = [
        Excluded(line_of(start), start, end, reason, data[start:end].decode("utf-8"))
        for start, end, reason in sorted(set(ignored))
        if data[start:end].strip()
    ]
    covered = bytearray(len(data))
    for start, end in (
        [span for item in items for span in item.spans]
        + [(entry.start, entry.end) for entry in excluded]
        + [(start, end) for start, end, _reason in problems]
    ):
        covered[start:end] = b"\x01" * (end - start)
    for match in re.finditer(rb"[^\s\x01]+", bytes(
        0x01 if covered[index] else byte for index, byte in enumerate(data)
    )):
        problems.append(
            (match.start(), match.end(), "This content belongs to no source item.")
        )

    unsupported = tuple(
        Unsupported(line_of(start), reason, data[start:end].decode("utf-8", "replace"))
        for (start, reason), end in sorted(
            {(start, reason): end for start, end, reason in problems}.items()
        )
    )
    urls = tuple(
        dict.fromkeys(
            url
            for item in items
            for run in item.inline
            if run.kind == "text"
            for match in _BARE_URL_RE.finditer(run.value)
            for url in (match.group(), match.group().rstrip(".,;:!?"))
        )
    )
    return SourceSplit(items, tuple(excluded), unsupported, urls)


# ---------------------------------------------------------------------------
# Reading the companion


@dataclass(frozen=True)
class Segment:
    """A run of visible text in ``main``.

    ``units`` holds the item numbers of the nearest ``data-src`` element.
    ``role`` is ``heading``, ``caption``, ``column_header``, ``figure`` (SVG
    text), ``figure_title`` (SVG title or desc) or ``body``.
    """

    units: frozenset[int]
    role: str
    text: str


@dataclass(frozen=True)
class _Chunk:
    node: HTMLNode | None  # None marks a visual boundary
    text: str
    units: frozenset[int]
    role: str


def _numbers_of(value: str) -> list[int]:
    return [
        int(match.group(1))
        for token in value.split()
        if (match := _UNIT_ID_RE.fullmatch(token))
    ]


def _chain(node: HTMLNode) -> Iterator[HTMLNode]:
    current: HTMLNode | None = node
    while current is not None and current.tag != "#document":
        yield current
        current = current.parent


def _units_of(node: HTMLNode) -> frozenset[int]:
    for element in _chain(node):
        if values := _attrs(element, "data-src"):
            return frozenset(_numbers_of(values[0] or ""))
    return frozenset()


def _role(node: HTMLNode) -> str:
    chain = list(_chain(node))
    if any(element.tag == "svg" for element in chain):
        return "figure_title" if node.tag in {"title", "desc"} else "figure"
    for element in chain:
        if element.tag in _INLINE_TAGS:
            continue
        parent = element.parent.tag if element.parent else ""
        if element.tag in _HEADING_TAGS:
            return "heading"
        if element.tag == "caption" and parent == "table":
            return "caption"
        if (
            element.tag == "th"
            and (_attr(element, "scope") or "").casefold() in {"col", "colgroup"}
            and parent == "tr"
            and element.parent is not None
            and element.parent.parent is not None
            and element.parent.parent.tag == "thead"
            and element.parent.parent.parent is not None
            and element.parent.parent.parent.tag == "table"
        ):
            return "column_header"
        break
    return "body"


def _hidden_element(node: HTMLNode) -> bool:
    return bool(_attrs(node, "hidden")) or any(
        (value or "").strip().casefold() == "true"
        for value in _attrs(node, "aria-hidden")
    )


def _walk(node: HTMLNode) -> Iterator[_Chunk]:
    boundary = _Chunk(None, "\n", frozenset(), "body")
    if _hidden_element(node):
        return
    units = _units_of(node)
    role = _role(node)
    if node.tag == "br":
        yield _Chunk(node, "\n", units, role)
        return
    # The tspans of a wrapped figure label are one run of text.
    breaks = node.tag not in _INLINE_TAGS | {"tspan"} or node.tag in {"code", "kbd"}
    if breaks:
        yield boundary
    for entry in node.content:
        if isinstance(entry, str):
            yield _Chunk(node, entry, units, role)
        else:
            yield from _walk(entry)
    if breaks:
        yield boundary


def read_segments(document: HTMLDocument) -> tuple[Segment, ...]:
    """Return the visible text of ``main`` in document order."""

    segments: list[Segment] = []
    joined = False
    for main in (node for node in document.nodes if node.tag == "main"):
        for chunk in _walk(main):
            if chunk.node is None:
                joined = False
            elif joined and (segments[-1].units, segments[-1].role) == (chunk.units, chunk.role):
                segments[-1] = Segment(chunk.units, chunk.role, segments[-1].text + chunk.text)
            elif chunk.text.strip():
                segments.append(Segment(chunk.units, chunk.role, chunk.text))
                joined = True
            else:
                joined = False
    return tuple(segments)


# ---------------------------------------------------------------------------
# Checks


@dataclass(frozen=True)
class AuthoredIssue:
    code: str
    message: str


def _excerpt(text: str, limit: int = 60) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit] + "..."


def _element_text(node: HTMLNode) -> tuple[str, frozenset[int]]:
    """Return an element's visible text and the items that own all of it."""

    chunks = [chunk for chunk in _walk(node) if chunk.node is not None and chunk.text]
    if not chunks:
        return "", frozenset()
    units = frozenset.intersection(*(chunk.units for chunk in chunks))
    return "".join(chunk.text for chunk in chunks), units


def _markup_issues(text: str, source: str) -> Iterator[AuthoredIssue]:
    def where(offset: int) -> str:
        before = re.findall(r"data-src\s*=\s*[\"']([^\"']*)", text[:offset])
        near = f", after {before[-1].split()[0]}" if before and before[-1].split() else ""
        return f"line {text.count(chr(10), 0, offset) + 1}{near}"

    position = svg_depth = 0
    while (position := text.find("<", position)) >= 0:
        match = _MARKUP_RE.match(text, position)
        if match is None:
            yield AuthoredIssue(
                "authored-markup",
                f"Unreadable markup at {where(position)}: "
                f"{_excerpt(text[position:position + 30])!r}. Comments are not "
                "allowed; write < in text as &lt;.",
            )
            position += 1
            continue
        start = (match.group("start") or "").lower()
        if start == "svg" and not match.group("closed"):
            svg_depth += 1
        elif (match.group("end") or "").lower() == "svg":
            svg_depth -= 1
        elif (
            match.group("closed")
            and start not in _HTML_VOID_TAGS
            and start != "svg"
            and svg_depth <= 0
        ):
            yield AuthoredIssue(
                "authored-markup",
                f"<{start}/> at {where(position)} does not close in a browser; "
                f"write <{start}></{start}>.",
            )
        position = match.end()

    for match in _REFERENCE_RE.finditer(text):
        name = match.group(1)
        if name is None or not (name.startswith("#") or f"{name};" in _NAMED_ENTITIES):
            yield AuthoredIssue(
                "authored-markup",
                f"Incomplete character reference at {where(match.start())}: "
                f"{_excerpt(text[match.start():match.start() + 12])!r}; write & as &amp;.",
            )

    known = set(source)
    for match in re.finditer(r"[^\t\n\r -~]", text + html.unescape(text)):
        character = match.group()
        if (
            unicodedata.category(character) in {"Cc", "Cf"}
            or character in _BLANK_CHARACTERS
        ) and character not in known:
            yield AuthoredIssue(
                "authored-invisible-char",
                f"Invisible character U+{ord(character):04X} is not in the source; "
                "remove it.",
            )
            break


def _element_issues(
    document: HTMLDocument, main: HTMLNode, known: int
) -> Iterator[AuthoredIssue]:
    inside: set[int] = set()
    pending = [main]
    while pending:
        node = pending.pop()
        inside.add(id(node))
        pending.extend(node.children)

    last = 0
    for node in document.nodes:
        in_main = id(node) in inside
        numbers = _numbers_of(_attr(node, "data-src") or "") if in_main else []
        owned = sorted(_units_of(node))
        if owned:
            where = f"in u{owned[0]}"
        else:
            where = f"after u{last}" if last else "before the first item"
        if numbers:
            last = max(numbers)

        names = [name for name, _value in node.attrs]
        for name in sorted({name for name in names if names.count(name) > 1}):
            yield AuthoredIssue(
                "authored-attribute",
                f"Attribute {name} is repeated on <{node.tag}> {where}.",
            )

        in_svg = any(element.tag == "svg" for element in _chain(node))
        if in_main:
            for name in sorted(_class_names(node) - ALLOWED_CLASSES):
                yield AuthoredIssue(
                    "authored-class",
                    f"Class {name!r} on <{node.tag}> {where} is not allowed.",
                )
            if not in_svg:
                if node is not main and node.tag not in ALLOWED_TAGS:
                    yield AuthoredIssue(
                        "authored-tag", f"Tag <{node.tag}> {where} is not allowed."
                    )
                else:
                    allowed = _GLOBAL_ATTRIBUTES | ALLOWED_ATTRIBUTES.get(node.tag, frozenset())
                    for name in sorted(set(names) - allowed):
                        yield AuthoredIssue(
                            "authored-attribute",
                            f"Attribute {name} on <{node.tag}> {where} is not allowed.",
                        )

        if "data-src" not in names:
            continue
        value = _attr(node, "data-src") or ""
        tokens = value.split()
        shown = _excerpt(value, 40)
        allowed_here = node.tag == "g" if in_svg else node.tag in SOURCE_TAGS
        if not in_main or not allowed_here:
            yield AuthoredIssue(
                "authored-source-element",
                f'data-src="{shown}" is not allowed on <{node.tag}>'
                f"{'' if in_main else ' outside main'}; put each number on the "
                "element that holds that item's text.",
            )
        if not tokens:
            yield AuthoredIssue(
                "authored-source-empty", f"<{node.tag}> {where} has an empty data-src."
            )
        for token in tokens:
            match = _UNIT_ID_RE.fullmatch(token)
            if match is None or int(match.group(1)) > known:
                yield AuthoredIssue(
                    "authored-source-unknown",
                    f"data-src on <{node.tag}> names {_excerpt(token, 20)!r}; the "
                    f"source items are u1 to u{known}, separated by spaces.",
                )
        if len(set(tokens)) > MAX_UNITS_PER_ELEMENT:
            yield AuthoredIssue(
                "authored-source-overload",
                f"<{node.tag}> starting at {tokens[0]} names {len(set(tokens))} "
                f"items; at most {MAX_UNITS_PER_ELEMENT} are allowed per element.",
            )


def _in_code(node: HTMLNode | None) -> bool:
    return node is not None and any(
        element.tag in {"code", "pre"} for element in _chain(node)
    )


def _item_issues(
    main: HTMLNode, split: SourceSplit, chunks: list[_Chunk]
) -> Iterator[AuthoredIssue]:
    html_chunks = [chunk for chunk in chunks if chunk.role not in {"figure", "figure_title"}]
    present: dict[int, str] = {}
    for chunk in html_chunks:
        if chunk.node is None:
            continue
        for number in chunk.units:
            present[number] = present.get(number, "") + chunk.text.strip()

    # The whole visible text is tokenised at once, so that a value cannot be
    # found as a fragment of a longer one that crosses element boundaries.
    spans: list[tuple[int, frozenset[int]]] = []
    offset = 0
    for chunk in html_chunks:
        if chunk.text:
            spans.append((offset, chunk.units))
            offset += len(chunk.text)
    starts = [start for start, _units in spans]

    def by_unit(matches: Iterator[re.Match[str]]) -> dict[int, set[str]]:
        found: dict[int, set[str]] = {}
        for match in matches:
            index = bisect_right(starts, match.start()) - 1
            units = spans[index][1]
            index += 1
            while index < len(spans) and spans[index][0] < match.end():
                units &= spans[index][1]
                index += 1
            for number in units:
                found.setdefault(number, set()).add(match.group())
        return found

    found_ids = by_unit(_values("".join(chunk.text for chunk in html_chunks))[0])
    # A number inside code counts only when the code is that number and nothing
    # else (checked with ``codes`` below), as in the source.
    found_numbers = by_unit(
        _values(
            "".join(
                "\n" * len(chunk.text) if _in_code(chunk.node) else chunk.text
                for chunk in html_chunks
            )
        )[1]
    )

    codes: dict[int, set[str]] = {}
    blocks: dict[int, list[str]] = {}
    links: dict[int, set[str]] = {}
    pending = [main]
    while pending:
        node = pending.pop()
        if _hidden_element(node) or node.tag == "svg":
            continue
        pending.extend(reversed(node.children))
        if node.tag not in {"a", "code", "pre"}:
            continue
        text, units = _element_text(node)
        text = text.replace("\r\n", "\n")
        for number in units:
            if node.tag == "a":
                if text.strip():
                    links.setdefault(number, set()).add(_attr(node, "href") or "")
                continue
            codes.setdefault(number, set()).add(text.replace("\n", " "))
            if node.tag == "pre":
                first = node.content[0] if node.content else None
                if isinstance(first, str) and first.startswith(("\n", "\r\n")):
                    text = text.removeprefix("\n")
                blocks.setdefault(number, []).append(text.removesuffix("\n"))

    for item in split.items:
        label = f"{item.id} ({item.kind.replace('_', ' ')}, source line {item.line})"
        owned = present.get(item.number, "")
        wants_words = any(
            character.isalnum() for character in _CHECKBOX_RE.sub("", item.text)
        )
        if not owned or (wants_words and not any(c.isalnum() for c in owned)):
            yield AuthoredIssue(
                "authored-unit-missing",
                f"{label} has no visible text: {_excerpt(item.text)!r}. Show it in "
                f'an element with data-src="{item.id}".',
            )
            continue
        if item.code_block is not None and item.code_block not in blocks.get(item.number, []):
            yield AuthoredIssue(
                "authored-code-block-mismatch",
                f"{label}: no <pre> of {item.id} holds the code block unchanged "
                f"(it starts {_excerpt(item.code_block, 40)!r}). Keep every space "
                "and line.",
            )
        shown = codes.get(item.number, set())
        for code in item.codes:
            if code not in shown:
                kind, noun = (
                    ("acceptance-id", "the acceptance ID")
                    if _ACCEPTANCE_RE.fullmatch(code)
                    else ("code", "the code")
                )
                yield AuthoredIssue(
                    f"authored-{kind}-missing",
                    f"{label}: show {noun} {code!r} as <code>...</code>, exactly, "
                    f"in an element of {item.id}.",
                )
        for value in item.acceptance_ids:
            if value not in item.codes and value not in found_ids.get(item.number, set()):
                yield AuthoredIssue(
                    "authored-acceptance-id-missing",
                    f"{label}: the acceptance ID {value} is missing from {item.id}.",
                )
        for value in item.numbers:
            if value not in found_numbers.get(item.number, set()) | shown:
                yield AuthoredIssue(
                    "authored-number-missing",
                    f"{label}: the value {value!r} is missing from {item.id}; write "
                    "it as in the source.",
                )
        for destination in item.links:
            if destination not in links.get(item.number, set()):
                yield AuthoredIssue(
                    "authored-link-missing",
                    f"{label}: {item.id} needs a link with href={destination!r}.",
                )


def validate_authored(
    document: HTMLDocument,
    html_bytes: bytes,
    source_bytes: bytes,
) -> tuple[AuthoredIssue, ...]:
    """Apply the ``authored-v1`` rules to one companion with one ``main``."""

    try:
        split = split_source(source_bytes)
        source = source_bytes.decode("utf-8")
    except (SourceScanError, UnicodeDecodeError) as exc:
        return (AuthoredIssue("authored-source-unsupported", str(exc)),)
    issues = [
        AuthoredIssue(
            "authored-source-unsupported",
            f"Source line {entry.line} cannot be split into items: {entry.reason} "
            f"({_excerpt(entry.text)!r})",
        )
        for entry in split.unsupported
    ]
    issues.extend(_markup_issues(html_bytes.decode("utf-8", "replace"), source))
    for node in document.nodes:
        if (
            node.tag == "meta"
            and (_attr(node, "name") or "").strip().casefold() == "sdd-html-contract"
            and (node.parent is None or node.parent.tag != "head")
        ):
            issues.append(
                AuthoredIssue(
                    "authored-contract-placement",
                    "The sdd-html-contract declaration must be directly in head.",
                )
            )

    mains = [node for node in document.nodes if node.tag == "main"]
    if len(mains) != 1:
        return tuple(issues)
    main = mains[0]
    issues.extend(_element_issues(document, main, len(split.items)))

    chunks = list(_walk(main))
    last = 0
    for chunk in chunks:
        if chunk.units:
            last = max(chunk.units)
        elif chunk.text.strip() and chunk.role in {"body", "figure"}:
            where = f"after u{last}" if last else "before u1"
            issues.append(
                AuthoredIssue(
                    "authored-unsourced-text",
                    f"Text {where} names no source item: {_excerpt(chunk.text)!r}. "
                    "Put data-src on its element; only headings, table captions "
                    "and column headers in thead may go without.",
                )
            )
    issues.extend(_item_issues(main, split, chunks))

    allowed = set(split.urls)
    allowed.update(destination for item in split.items for destination in item.links)
    pending = [main]
    while pending:
        node = pending.pop()
        pending.extend(reversed(node.children))
        href = _attr(node, "href")
        if node.tag == "a" and href is not None and not href.startswith("#"):
            if href not in allowed:
                owned = sorted(_units_of(node))
                where = f"in u{owned[0]}" if owned else "without an item"
                issues.append(
                    AuthoredIssue(
                        "authored-link-unknown",
                        f"The link {_excerpt(href)!r} {where} is not in the source; "
                        "remove it.",
                    )
                )
    return tuple(issues)


# ---------------------------------------------------------------------------
# Assembly

# What the author model may write.  Figures come from ``<sdd-flow>`` only.
_MODEL_TAGS = ALLOWED_TAGS - {"figcaption", "figure", "svg"}
_FLOW_PARENTS = frozenset(
    {None, "article", "blockquote", "dd", "div", "li", "section", "td"}
)
_MAX_DEPTH = 64
_FENCED_OUTPUT_RE = re.compile(
    r"```[ \t]*(?:html)?[ \t]*\r?\n(.*?)\r?\n```", re.DOTALL | re.IGNORECASE
)
_FLOW_RE = re.compile(r"<sdd-flow>(.*?)</sdd-flow>", re.DOTALL)

_CSP = (
    "default-src 'none'; img-src 'self' data:; style-src 'self'; base-uri 'none'; "
    "form-action 'none'; frame-ancestors 'none'; script-src 'none'; "
    "connect-src 'none'"
)
# Target kind: the label checked by the validator, then the shown name.
_KINDS = {
    "context": ("glossary", "用語集", "Glossary"),
    "adr": ("adr", "ADR", "ADR"),
    "spec": ("spec", "設計仕様", "Specification"),
    "plan": ("plan", "実装計画", "Implementation plan"),
}
_WORDS = {
    "ja": ("本文へ移動", "この文書の構成", "文書内の目次"),
    "en": ("Skip to content", "Contents", "Table of contents"),
}


@dataclass(frozen=True)
class Assembly:
    """One assembled page, or the reasons there is none."""

    page: bytes | None
    errors: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Element:
    """One element of the model's output, by its offsets."""

    tag: str
    start: int
    tag_end: int  # where the start tag ends
    depth: int


def _scan_body(
    body: str,
) -> tuple[list[_Element], list[tuple[int, int, str]], list[str]]:
    """Read the model's markup strictly: elements, flow blocks and problems."""

    elements: list[_Element] = []
    flows: list[tuple[int, int, str]] = []
    problems: list[str] = []
    stack: list[str] = []

    def problem(offset: int, message: str) -> None:
        problems.append(f"Line {body.count(chr(10), 0, offset) + 1}: {message}")

    position = 0
    while (position := body.find("<", position)) >= 0 and len(problems) < 10:
        if body.startswith("<sdd-flow>", position):
            match = _FLOW_RE.match(body, position)
            if match is None:
                problem(position, "<sdd-flow> is never closed.")
                break
            if (stack[-1] if stack else None) not in _FLOW_PARENTS:
                problem(
                    position,
                    f"<sdd-flow> cannot stand inside <{stack[-1]}>; put it between "
                    "blocks.",
                )
            flows.append((position, match.end(), match.group(1)))
            if not stack:
                elements.append(_Element("sdd-flow", position, position, 0))
            position = match.end()
            continue
        match = _MARKUP_RE.match(body, position)
        name = match and (match.group("start") or match.group("end"))
        if match is None or name is None:
            problem(
                position,
                f"unreadable markup {_excerpt(body[position:position + 30])!r}. "
                "Comments and doctypes are not allowed; write < in text as &lt;.",
            )
            position += 1
            continue
        position, offset = match.end(), position
        name = name.lower()
        if name not in _MODEL_TAGS:
            if name in {"figcaption", "figure", "svg"}:
                advice = "write a figure as <sdd-flow>{JSON}</sdd-flow>."
            else:
                advice = "return only the content of main."
            slash = "/" if match.group("end") else ""
            problem(offset, f"<{slash}{name}> is not allowed; {advice}")
        elif match.group("end"):
            if stack and stack[-1] == name:
                stack.pop()
            else:
                problem(offset, f"</{name}> closes no open element.")
        else:
            elements.append(_Element(name, offset, match.end(), len(stack)))
            if name in _HTML_VOID_TAGS:
                continue
            if match.group("closed"):
                problem(offset, f"write <{name}></{name}>, not <{name}/>.")
                continue
            stack.append(name)
            if len(stack) > _MAX_DEPTH:
                problem(offset, "elements are nested too deeply.")
                break
    if not problems:
        problems.extend(f"<{name}> is never closed." for name in reversed(stack))
    return elements, flows, problems


def _start_tag(node: HTMLNode, **changes: str) -> str:
    values = dict(node.attrs)
    values.update(changes)
    attributes = "".join(
        f" {name}" if value is None else f' {name}="{html.escape(value)}"'
        for name, value in values.items()
    )
    return f"<{node.tag}{attributes}>"


def _wrappers(kind: str, elements: list[_Element], body: str) -> list[tuple[int, int, str]]:
    """Return the ``section`` and ``article`` insertions the kind needs."""

    top = [element for element in elements if element.depth == 0]
    edits: list[tuple[int, int, str]] = []
    if kind == "spec":
        # Each top-level h2, or block holding an h2 outside any section, opens a
        # section that runs to the next one or to the model's own section.
        holding: set[int] = set()  # where such blocks start
        open_tags: list[str] = []
        block = 0
        for element in elements:
            del open_tags[element.depth :]
            open_tags.append(element.tag)
            if element.depth == 0:
                block = element.start
            elif element.tag == "h2" and "section" not in open_tags:
                holding.add(block)
        opened = False
        for element in top:
            opens = element.tag == "h2" or element.start in holding
            if not opens and element.tag not in {"article", "section"}:
                continue
            text = "</section>\n" if opened else ""
            opened = opens
            if opened:
                text += "<section>\n"
            if text:
                edits.append((element.start, element.start, text))
        if opened:
            edits.append((len(body), len(body), "\n</section>"))
    elif kind == "adr" and all(element.tag != "article" for element in elements):
        start = 0
        if len(top) > 1 and top[0].tag == "h1":
            start = top[1].start
        edits.append((start, start, '<article class="decision-article">\n'))
        edits.append((len(body), len(body), "\n</article>"))
    return edits


def _source_title(split: SourceSplit, fallback: str) -> str:
    def plain(runs: tuple[Inline, ...]) -> str:
        return "".join(
            plain(run.children) if run.kind == "link" else run.value for run in runs
        )

    headings = [item for item in split.items if item.kind == "heading"]
    headings.sort(key=lambda item: item.level != 1)
    title = " ".join(plain(headings[0].inline).split()) if headings else ""
    return title or fallback


def _outline(headings: list[tuple[int, str, str]]) -> str:
    """Return the nested list of ``(level, id, text)`` for h2 and h3."""

    groups: list[tuple[str, list[str]]] = []
    for level, identifier, text in headings:
        link = f'<a href="#{html.escape(identifier)}">{html.escape(text)}</a>'
        if level == 3 and groups:
            groups[-1][1].append(f"<li>{link}</li>")
        else:
            groups.append((link, []))
    return "<ol>\n" + "".join(
        f"<li>{link}" + (f"<ol>{''.join(nested)}</ol>" if nested else "") + "</li>\n"
        for link, nested in groups
    ) + "</ol>"


def assemble_page(markdown: bytes, target: Target, output: str) -> Assembly:
    """Build the companion of ``target`` from the author model's ``output``.

    ``output`` is the content of ``main`` with ``<sdd-flow>{JSON}</sdd-flow>``
    where a figure goes; one code fence around the whole output is removed.  It
    is read as untrusted: anything that is not allowed content is an error and
    is not repaired.  Nothing is written.  The result still has to pass
    :func:`sddlib.html_policy.validate_html`.

    The assembler owns ids.  It gives every heading one (a model's own heading
    id is replaced, and links to it follow) and refuses ids elsewhere.  It puts
    spec ``h2`` blocks, also those inside another block, in ``section`` and an
    ADR body in ``article``, and gives a ``th`` without ``scope`` the one its
    place says.
    """

    from sddlib.html_flow import FlowError, parse_flow, render_flow

    try:
        source = markdown.decode("utf-8")
        split = split_source(markdown)
    except (SourceScanError, UnicodeDecodeError) as exc:
        return Assembly(None, (f"The Markdown source cannot be read: {exc}",))
    try:
        output.encode("utf-8")
    except UnicodeEncodeError:
        return Assembly(None, ("The output is not valid Unicode.",))
    body = output.strip()
    if fenced := _FENCED_OUTPUT_RE.fullmatch(body):
        body = fenced.group(1).strip()
    if not body:
        return Assembly(None, ("The output is empty.",))

    elements, flows, problems = _scan_body(body)
    drawn = []
    for number, (start, end, data) in enumerate(flows, start=1):
        try:
            drawn.append((start, end, parse_flow(data, len(split.items))))
        except FlowError as exc:
            problems.extend(f"Figure {number}: {reason}." for reason in exc.reasons)
    if problems:
        return Assembly(None, tuple(problems))

    # With the structure checked, the parsed nodes follow the scanned elements.
    nodes = parse_html(_FLOW_RE.sub("", body)).nodes
    starts = [element for element in elements if element.tag != "sdd-flow"]
    if [node.tag for node in nodes] != [element.tag for element in starts]:
        return Assembly(None, ("The markup cannot be read.",))

    edits = _wrappers(target.kind, elements, body)
    taken = {"content", "outline-label"}
    taken.update(
        f"sdd-flow{number}-{part}"
        for number in range(1, len(drawn) + 1)
        for part in ("title", "desc", "arrow")
    )
    used: dict[str, int] = {}
    renamed: dict[str, str] = {}
    headings: list[tuple[int, str, str]] = []
    links: list[tuple[_Element, HTMLNode]] = []
    for element, node in zip(starts, nodes):
        own = _attr(node, "id")
        if node.tag in _HEADING_TAGS:
            text = " ".join(_node_text(node).split())
            identifier = _slugify(text, used)
            while identifier in taken:
                identifier = _slugify(text, used)
            taken.add(identifier)
            if own:
                renamed.setdefault(f"#{own}", f"#{identifier}")
            edits.append((element.start, element.tag_end, _start_tag(node, id=identifier)))
            if node.tag in {"h2", "h3"}:
                headings.append((int(node.tag[1]), identifier, text))
        elif own is not None:
            problems.append(
                f"<{node.tag} id={_excerpt(own, 30)!r}>: do not write ids; the "
                "assembler gives headings theirs."
            )
        elif node.tag == "a":
            links.append((element, node))
        elif node.tag == "th" and "scope" not in dict(node.attrs):
            # Where the cell stands says which header it is.
            scope = "col" if any(e.tag == "thead" for e in _chain(node)) else "row"
            edits.append(
                (element.start, element.tag_end, _start_tag(node, scope=scope))
            )
    if problems:
        return Assembly(None, tuple(problems[:10]))
    for element, node in links:
        if (href := _attr(node, "href")) in renamed:
            edits.append(
                (element.start, element.tag_end, _start_tag(node, href=renamed[href]))
            )
    for number, (start, end, flow) in enumerate(drawn, start=1):
        svg = render_flow(flow, f"sdd-flow{number}")
        edits.append((start, end, f'<figure class="sdd-figure">\n{svg}\n</figure>'))

    parts: list[str] = []
    done = 0
    for start, end, text in sorted(edits, key=lambda edit: edit[:2]):
        parts.extend((body[done:start], text))
        done = end
    parts.append(body[done:])
    content = "".join(parts)

    language = _language_from_source(source) or "en"
    skip, outline_name, navigation = _WORDS["ja" if language == "ja" else "en"]
    kind, japanese, english = _KINDS[target.kind]
    if target.kind == "spec" and target.source_relative.endswith("-roadmap.md"):
        japanese, english = "設計ロードマップ", "Roadmap"
    title = _source_title(split, PurePosixPath(target.source_relative).stem)
    stylesheet = os.path.relpath(
        SHARED_CSS, PurePosixPath(target.companion_relative).parent
    ).replace(os.sep, "/")
    main = f'<main id="content" tabindex="-1">\n{content}\n</main>'
    if headings:
        main = (
            '<div class="document-layout">\n'
            '<aside class="document-outline" aria-labelledby="outline-label">\n'
            f'<details open>\n<summary id="outline-label">{outline_name}</summary>\n'
            f'<nav aria-label="{navigation}">\n{_outline(headings)}\n</nav>\n'
            f"</details>\n</aside>\n{main}\n</div>"
        )
    page = f"""\
<!DOCTYPE html>
<html lang="{language}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{_CSP}">
<meta name="sdd-source-digest" content="sha256:{hashlib.sha256(markdown).hexdigest()}">
<meta name="sdd-html-contract" content="{CONTRACT}">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="{html.escape(stylesheet)}">
</head>
<body class="sdd-authored" data-document-kind="{kind}">
<a class="skip-link" href="#content">{skip}</a>
<header class="document-header" data-document-kind="{kind}">
<p class="document-kind">{japanese if language == "ja" else english}</p>
</header>
{main}
</body>
</html>
"""
    return Assembly(page.encode("utf-8"))
