"""The automatic part of an HTML companion: what sdd adds, never an author.

A companion opened on its own cannot read ``docs/sdd/assets/sdd.css``, so the
page carries a copy.  The automatic part is one block at the end of ``head``:
the source digest, the Content-Security-Policy that allows only this copy, and
the CSS, between two notes that tell a later reader where it came from.  Text
between the other elements is never parsed and written back: everything outside
the automatic part keeps its exact bytes.
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from dataclasses import dataclass
import hashlib
import html
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import shlex
import uuid

from sddlib.html_policy import (
    SHARED_CSS,
    STRICT_CONTRACT,
    HTMLNode,
    Target,
    _ancestor,
    _attr,
    _AuthoredHTMLParser,
    _class_names,
    _descendants,
    _language_from_source,
    _node_text,
    _OUTLINE_EXCLUDED_TAGS,
    _OUTLINE_TAGS,
    _outline_name,
    parse_digest_metadata,
    parse_html,
    validate_html,
)
from sddlib.pack import pack_root


START_NOTE = """\
<!-- sdd:auto-start
sdd inserted everything from here to sdd:auto-end: the source digest, the security policy and the CSS.
Do not edit or remove it. To change the look, edit docs/sdd/assets/sdd.css and run html-docs restyle.
ここから sdd:auto-end までは、sdd が自動で挿入した部分です。手で編集せず、消さないでください。
見た目を変えるときは、docs/sdd/assets/sdd.css を編集して html-docs restyle を実行します。
-->"""
END_NOTE = "<!-- sdd:auto-end 自動で挿入した部分はここまで -->"
#: Said wherever a command reports that it wrote the automatic part.
AUTOMATIC = (
    "sdd added the CSS, the source digest and the security policy to the HTML "
    "automatically; this is expected, so do not edit or remove them."
)

_NOTE = re.compile(r"\s*sdd:auto-(?:start|end)\b")
_CSP = (
    "default-src 'none'; img-src 'self' data:; style-src {source}; base-uri 'none'; "
    "form-action 'none'; frame-ancestors 'none'; script-src 'none'; "
    "connect-src 'none'"
)


class StylesheetError(ValueError):
    """The shared CSS cannot be put into a page."""


class PageError(ValueError):
    """The automatic part of a page cannot be found or replaced."""


# ---------------------------------------------------------------------------
# The CSS

# Strings and unquoted URLs come first: a comment opener inside them is text.
_CSS_PIECE = re.compile(
    r""""(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|url\(\s*[^"'\s)][^)]*\)|(/\*.*?(?:\*/|\Z))""",
    re.DOTALL | re.IGNORECASE,
)
_CSS_ESCAPE = re.compile(r"\\(?:([0-9a-fA-F]{1,6})[ \t\n]?|([^\n]))")
_CSS_IMPORT = re.compile(r"@import\b", re.IGNORECASE)
_CSS_URL = re.compile(r"""\burl\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))""", re.IGNORECASE)
_CSS_IMAGE_SET = re.compile(r"image-set\(((?:[^()]|\([^()]*\))*)", re.IGNORECASE)
_CSS_END = re.compile(r"</style", re.IGNORECASE)


def _blank_comment(match: re.Match[str]) -> str:
    comment = match.group(1)
    return match.group() if comment is None else " " + "\n" * comment.count("\n")


def _decode_escape(match: re.Match[str]) -> str:
    if match.group(1):
        code = int(match.group(1), 16)
        # A decoded line break would move the line numbers of what follows.
        return chr(code) if 13 < code < 0x110000 else "\ufffd"
    return match.group(2)


def css_problems(css: str) -> tuple[str, ...]:
    """Why this CSS would not work, or not be safe, inside a lone page."""

    found: list[tuple[int, str]] = [
        (css.count("\n", 0, match.start()) + 1, "`</style` would end the style element")
        for match in _CSS_END.finditer(css)
    ]
    text = _CSS_ESCAPE.sub(_decode_escape, _CSS_PIECE.sub(_blank_comment, css))

    def line(at: int) -> int:
        return text.count("\n", 0, at) + 1

    found.extend(
        (line(match.start()), "@import reads another file")
        for match in _CSS_IMPORT.finditer(text)
    )

    def refuse(at: int, form: str, reference: str) -> None:
        reference = reference.strip()
        if not reference.casefold().startswith("data:"):
            found.append(
                (line(at), f"{form}({reference[:80]}) reads something other than a data: URL")
            )

    for match in _CSS_URL.finditer(text):
        refuse(match.start(), "url", next(g for g in match.groups() if g is not None))
    for match in _CSS_IMAGE_SET.finditer(text):
        plain = re.sub(r"(?:url|type)\([^)]*\)", "", match.group(1), flags=re.IGNORECASE)
        for quoted in re.findall(r"""["']([^"']*)["']""", plain):
            refuse(match.start(), "image-set", quoted)
    return tuple(f"line {number}: {reason}" for number, reason in sorted(set(found)))


def normal_css(css: str) -> str:
    """The text a browser reads: LF line ends, no NUL, one final line end."""

    css = css.replace("\r\n", "\n").replace("\r", "\n").replace("\0", "\ufffd")
    return css.strip("\n") + "\n"


def checked_css(data: bytes, name: str = SHARED_CSS) -> str:
    try:
        css = normal_css(data.decode("utf-8-sig"))
    except UnicodeDecodeError as exc:
        raise StylesheetError(f"{name} cannot be embedded: it is not UTF-8") from exc
    if problems := css_problems(css):
        raise StylesheetError(f"{name} cannot be embedded: " + "; ".join(problems))
    return css


def pack_stylesheet() -> bytes:
    return (pack_root() / "assets" / "sdd.css").read_bytes()


def _stylesheet_path(root: Path) -> Path:
    path = root / SHARED_CSS
    if not path.resolve(strict=False).is_relative_to(root):
        raise StylesheetError(f"{SHARED_CSS} resolves outside the repository")
    return path


def load_css(root: Path) -> str:
    """The repository's CSS, or the pack's while the repository has none."""

    path = _stylesheet_path(root)
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        data = pack_stylesheet()
    except OSError as exc:
        raise StylesheetError(
            f"{SHARED_CSS} cannot be read: {exc.strerror or type(exc).__name__}"
        ) from exc
    return checked_css(data)


def place_stylesheet(root: Path) -> bool:
    """Copy the pack stylesheet if the repository has none; never overwrite."""

    path = _stylesheet_path(root)
    content = pack_stylesheet()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as handle:
            handle.write(content)
    except FileExistsError:
        if not path.is_file():
            raise StylesheetError(f"{SHARED_CSS} exists and is not a file") from None
        return False
    return True


def style_source(content: str) -> str:
    """The CSP source that allows a ``style`` element with this exact content."""

    content = content.replace("\r\n", "\n").replace("\r", "\n")
    digest = hashlib.sha256(content.encode("utf-8")).digest()
    return f"'sha256-{base64.b64encode(digest).decode('ascii')}'"


# ---------------------------------------------------------------------------
# The block in a page


def automatic_part(digest: str, css: str) -> str:
    """The whole block; ``digest`` is ``sha256:<hex>`` and ``css`` is checked."""

    content = "\n" + css
    policy = _CSP.format(source=style_source(content))
    return (
        f"{START_NOTE}\n"
        f'<meta name="sdd-source-digest" content="{digest}">\n'
        f'<meta http-equiv="Content-Security-Policy" content="{policy}">\n'
        f"<style>{content}</style>\n"
        f"{END_NOTE}"
    )


@dataclass(frozen=True, slots=True)
class Page:
    """A page without its automatic part, and where that part belongs."""

    rest: str
    position: int

    def with_part(self, digest: str, css: str) -> bytes:
        part = automatic_part(digest, css)
        return f"{self.rest[:self.position]}{part}\n{self.rest[self.position:]}".encode("utf-8")


class _HeadParser(HTMLParser):
    """Finds the spans of the automatic elements inside ``head``."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.text = text
        self.lines = [0, *(match.end() for match in re.finditer("\n", text))]
        self.spans: list[tuple[int, int]] = []
        self.end: int | None = None
        self._in_head = False
        self._style: int | None = None
        self.feed(text)
        self.close()

    def _at(self) -> int:
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "head" and self.end is None:
            self._in_head = True
        elif tag == "body" and self._in_head:
            self._leave()
        if not self._in_head:
            return
        values = {name: (value or "").casefold() for name, value in reversed(attrs)}
        if tag == "style":
            self._style = self._at()
        elif (
            tag == "meta"
            and (
                values.get("name") == "sdd-source-digest"
                or values.get("http-equiv") == "content-security-policy"
            )
        ) or (tag == "link" and "stylesheet" in values.get("rel", "").split()):
            start = self._at()
            self.spans.append((start, start + len(self.get_starttag_text() or "")))

    def handle_endtag(self, tag: str) -> None:
        if tag == "style" and self._style is not None:
            self.spans.append((self._style, self.text.index(">", self._at()) + 1))
            self._style = None
        elif tag == "head" and self._in_head:
            self._leave()

    def handle_comment(self, data: str) -> None:
        if self._in_head and _NOTE.match(data):
            start = self._at()
            end = self.text.find("-->", start)
            self.spans.append((start, len(self.text) if end < 0 else end + 3))

    def _leave(self) -> None:
        self._in_head = False
        self.end = self._at()


def split_page(page: bytes) -> Page:
    """Take the automatic part out, whether it is the block or a shared link."""

    try:
        text = page.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PageError("the HTML is not UTF-8") from exc
    parser = _HeadParser(text)
    if parser.end is None:
        raise PageError("the HTML has no complete head element")
    rest: list[str] = []
    done = 0
    for start, stop in [*parser.spans, (parser.end, parser.end)]:
        rest.append(text[done:start])
        done = stop
        if start != parser.end:  # the line end after an element goes with it
            while done < parser.end and text[done] in " \t\r\n":
                done += 1
    position = sum(map(len, rest))
    rest.append(text[done:])
    return Page("".join(rest), position)


_NOTE_LINES = frozenset(
    line.strip() for line in f"{START_NOTE}\n{END_NOTE}".splitlines() if line.strip()
)
_OPEN_NOTE = re.compile(r"<!--\s*sdd:auto-(?:start|end)\b(?:(?!-->).)*?(?=</head\b)", re.DOTALL)
_IN_HEAD = frozenset({"head", "meta", "link", "title", "style", "script", "base", "noscript", "template"})


class _LeftoverParser(_HeadParser):
    """Also finds what a partly deleted automatic part left as loose text."""

    def __init__(self, text: str) -> None:
        self.loose: list[tuple[int, int, bool]] = []
        self._title = False
        self._foreign = False
        super().__init__(text)

    def _loose(self, start: int, stop: int, *, ours: bool) -> None:
        text = self.text[start:stop]
        if self._in_head and not self._foreign and text.strip():
            start += len(text) - len(text.lstrip())  # the line end before it stays
            self.loose.append((start, stop, ours))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        super().handle_starttag(tag, attrs)
        self._title = tag in {"title", "script", "noscript", "template"}
        # A browser ends the head here, so what follows is the author's text.
        self._foreign = self._foreign or (self._in_head and tag not in _IN_HEAD)

    def handle_endtag(self, tag: str) -> None:
        if tag == "style" and self._style is None:
            start = self._at()
            if self.loose and not self.text[self.loose[-1][1]:start].strip():
                self.loose[-1] = (*self.loose[-1][:2], True)  # CSS that lost its <style>
            self._loose(start, self.text.index(">", start) + 1, ours=True)
        self._title = False
        super().handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if self._style is None and not self._title:
            start = self._at()
            stop = self.text.find("<", start + 1)
            stop = len(self.text) if stop < 0 else stop
            lines = {line.strip() for line in self.text[start:stop].splitlines()} - {""}
            self._loose(start, stop, ours=lines <= _NOTE_LINES)


def without_leftovers(page: bytes) -> bytes:
    """The page without the pieces of a partly deleted automatic part.

    ``split_page`` takes out whole elements and notes.  When only some lines of
    the part were deleted, the rest is loose text in ``head``, or a ``style`` or
    a note that never ends.  Text that is not certainly from sdd is kept.
    """

    try:
        text = page.decode("utf-8")
    except UnicodeDecodeError:
        return page
    for note in reversed(list(_OPEN_NOTE.finditer(text))):  # it lost its -->
        text = text[: note.start()] + text[note.end() :]
    parser = _LeftoverParser(text)
    if parser.end is None and parser._style is not None:  # it lost its </style>
        start = parser._style
        ends = [at for mark in ("<!-- sdd:auto-end", "</head") if (at := text.find(mark, start)) >= 0]
        if not ends:
            return page
        text = text[:start] + text[min(ends):]
        parser = _LeftoverParser(text)
    if parser.end is None:
        return page
    first = min((start for start, _stop in parser.spans), default=0)
    last = max((stop for _start, stop in parser.spans), default=0)
    pieces: list[str] = []
    done = 0
    for start, stop, ours in parser.loose:
        if start >= done and (ours or first < start < last):
            pieces.append(text[done:start])
            done = stop
    return "".join((*pieces, text[done:])).encode("utf-8")


def only_automatic_changed(before: bytes | None, after: bytes | None) -> bool:
    """Whether two versions of a page differ in nothing an author wrote.

    The digest counts as authored: it says which Markdown the text belongs to.
    """

    if before is None or after is None:
        return False
    old, new = parse_digest_metadata(before), parse_digest_metadata(after)
    if not (old.is_valid and new.is_valid and old.digest == new.digest):
        return False
    try:
        return split_page(before).rest == split_page(after).rest
    except PageError:
        return False


def blank_automatic(text: str) -> str:
    """The page with its CSS and notes emptied, on the same line numbers."""

    pieces: list[str] = []
    done = 0
    for start, stop in _HeadParser(text).spans:
        part = text[start:stop]
        if part.startswith("<!--") or part[:6].casefold() == "<style":
            pieces.extend((text[done:start], "\n" * part.count("\n")))
            done = stop
    return "".join((*pieces, text[done:]))


def replace_page(companion: Path, page: bytes, check: Callable[[], None]) -> None:
    """Replace a companion at once, from a temporary file beside it.

    ``check`` runs last and raises when the page must not be replaced any more.
    """

    prefix = f".{companion.name}.sdd-"
    temporary = companion.parent / f"{prefix}{uuid.uuid4().hex}.tmp"
    try:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(page)
        try:
            os.chmod(temporary, companion.stat().st_mode & 0o777)
        except FileNotFoundError:
            pass
        check()
        os.replace(temporary, companion)
    finally:
        temporary.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Restyling


def restyle(target: Target, css: str) -> bool:
    """Give one page the current CSS; its text and its digest stay as they are.

    Returns whether the file changed.  A page that is older than its Markdown
    stays older: the digest it had is the digest it gets.
    """

    companion = target.companion_path
    try:
        page = companion.read_bytes()
    except OSError as exc:
        raise PageError(f"the HTML cannot be read: {exc.strerror or type(exc).__name__}") from exc
    metadata = parse_digest_metadata(page)
    if not metadata.is_valid or metadata.digest is None:
        raise PageError(f"its source digest metadata is {metadata.status.value}")
    styled = split_page(without_leftovers(page)).with_part(metadata.digest, css)
    if styled == page:
        return False

    def check() -> None:
        if companion.read_bytes() != page:
            raise PageError("the HTML changed meanwhile; run the command again")

    try:
        replace_page(companion, styled, check)
    except OSError as exc:
        raise PageError(f"the HTML cannot be saved: {exc.strerror or type(exc).__name__}") from exc
    return True


# ---------------------------------------------------------------------------
# Finishing


def finish_command(source_relative: str) -> str:
    """The command that checks a saved body and adds everything else."""

    return shlex.join(
        ["python3", str(pack_root() / "scripts" / "html-docs"), "finish", source_relative]
    )


@dataclass(frozen=True, slots=True)
class Finished:
    """``problems`` say why nothing was saved; ``added`` what sdd wrote."""

    changed: bool
    problems: tuple[str, ...] = ()
    added: tuple[str, ...] = ()


class _Markup(_AuthoredHTMLParser):
    """The nodes ``validate_html`` sees, with their places in the text."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.text = text
        self.lines = [0, *(match.end() for match in re.finditer("\n", text))]
        self.doctypes: list[tuple[int, int]] = []
        #: node id -> [start, end of start tag, start of end tag, end]
        self.places: dict[int, list[int]] = {}
        self.feed(text)
        self.close()

    def _at(self) -> int:
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def _start(self, tag: str, attrs: list[tuple[str, str | None]], push: bool) -> None:
        super()._start(tag, attrs, push)
        start = self._at()
        stop = start + len(self.get_starttag_text() or "")
        node = self.nodes[-1]
        opened = self.stack[-1] is node
        self.places[id(node)] = [start, stop] + ([len(self.text)] * 2 if opened else [stop, stop])

    def handle_endtag(self, tag: str) -> None:
        before = list(self.stack)
        super().handle_endtag(tag)
        at = self._at()
        for node in before[len(self.stack):]:
            own = node.tag == tag.lower()
            stop = self.text.find(">", at) + 1 or len(self.text)
            self.places[id(node)][2:] = [at, stop if own else at]

    def handle_decl(self, decl: str) -> None:
        super().handle_decl(decl)
        start = self._at()
        self.doctypes.append((start, self.text.find(">", start) + 1))


def _is_outline(node: HTMLNode) -> bool:
    """A table of contents: links into the page and no content of its own."""

    if node.tag not in _OUTLINE_TAGS or _ancestor(node, _OUTLINE_TAGS) is not None:
        return False
    inside = list(_descendants(node))
    if any(re.fullmatch("h[1-6]|p|table|pre", child.tag) for child in inside):
        return False
    links = [_attr(child, "href") or "" for child in inside if child.tag == "a"]
    return all(link.startswith("#") for link in links) and bool(
        links or not _node_text(node).strip()
    )


def _complete_head(markup: _Markup, language: str) -> bool:
    def count(tag: str, name: str = "", value: str = "") -> int:
        return sum(
            node.tag == tag
            and _ancestor(node, {"svg"}) is None
            and (not name or (_attr(node, name) or "").casefold() == value)
            for node in markup.nodes
        )

    pages = [node for node in markup.nodes if node.tag == "html"]
    return (
        len(pages) == 1
        and (_attr(pages[0], "lang") or "").split("-")[0].casefold() == language
        and count("head") == count("body") == count("title") == 1
        and count("meta", "charset", "utf-8") == 1
        and count("meta", "name", "viewport") == 1
    )


def finished_page(target: Target, source: bytes, page: bytes, css: str) -> bytes:
    """Everything around the author's body, and the ids and outline in it.

    Nothing is judged here: the result still has to pass ``validate_html``.
    """

    from sddlib.html_authored import (
        _KINDS, _WORDS, _outline, _source_title, _start_tag, split_source, SourceScanError,
    )
    from sddlib.html_docs import expected_headings
    from sddlib.html_semantic import detect_contract

    digest = f"sha256:{hashlib.sha256(source).hexdigest()}"
    try:
        markdown = source.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PageError(f"{target.source_relative} is not UTF-8") from exc
    try:
        text = page.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PageError("the HTML is not UTF-8") from exc
    if detect_contract(parse_html(text)).contract != STRICT_CONTRACT:
        return split_page(page).with_part(digest, css)
    try:
        markup = _Markup(text)
    except (ValueError, AssertionError) as exc:
        raise PageError(f"the HTML cannot be read: {exc}") from exc

    places = markup.places
    main = next((node for node in markup.nodes if node.tag == "main"), None)
    body = next((node for node in markup.nodes if node.tag == "body"), None)
    edits: list[tuple[int, int, str]] = []

    # Headings get the ids that the Markdown gives them.  Where the headings
    # differ, the check says so, and nothing is saved.
    expected = [str(item["id"]) for item in expected_headings(markdown)]
    taken = set(expected)
    outline: list[tuple[int, str, str]] = []
    headings = [
        node
        for node in (markup.nodes if main is None else _descendants(main))
        if re.fullmatch("h[1-6]", node.tag)
        and _ancestor(node, _OUTLINE_EXCLUDED_TAGS | {"head"}) is None
    ]
    for index, node in enumerate(headings):
        identifier = expected[index] if index < len(expected) else f"sdd-extra-heading-{index}"
        taken.add(identifier)
        if [value for name, value in node.attrs if name == "id"] != [identifier]:
            start, stop = places[id(node)][:2]
            edits.append((start, stop, _start_tag(node, id=identifier)))
        if node.tag in {"h2", "h3"}:
            outline.append((int(node.tag[1]), identifier, " ".join(_node_text(node).split())))
    changing = {id(node) for node in headings}
    taken.update(
        value
        for node in markup.nodes
        if id(node) not in changing
        for name, value in node.attrs
        if name == "id" and value and main is not None
    )

    language = _language_from_source(markdown) or "en"
    skip, outline_name, navigation = _WORDS["ja" if language == "ja" else "en"]

    def free(name: str) -> str:
        while name in taken:
            name = f"sdd-{name}"
        return name

    label = free("outline-label")
    contents = (
        f'<aside class="document-outline" aria-labelledby="{label}">\n'
        f'<details open>\n<summary id="{label}">{outline_name}</summary>\n'
        f'<nav aria-label="{navigation}">\n{_outline(outline)}\n</nav>\n'
        "</details>\n</aside>"
    )

    def drop(node: HTMLNode) -> None:
        start, stop = places[id(node)][0], places[id(node)][3]
        while stop < len(text) and text[stop] in " \t\r\n":
            stop += 1
        edits.append((start, stop, ""))

    outlines = [node for node in markup.nodes if _is_outline(node)]
    if main is None:
        for node in outlines:
            drop(node)
        for node in markup.nodes:
            top = node.parent is None or node.parent.tag in {"#document", "html", "body"}
            if top and (
                (node.tag == "a" and "skip-link" in _class_names(node))
                or (
                    node.tag == "header"
                    and not any(re.fullmatch("h[1-6]", x.tag) for x in _descendants(node))
                )
            ):
                drop(node)
    else:
        wanted = {f"#{identifier}" for _level, identifier, _text in outline}
        fragments = {f"#{value}" for value in taken}
        document = parse_html(text)
        kept = False
        for node in outlines:
            links = {_attr(x, "href") for x in _descendants(node) if x.tag == "a"}
            folds = _ancestor(node, {"details"}) or any(
                x.tag == "details" for x in _descendants(node)
            )
            if kept:
                continue
            kept = True
            if wanted and wanted <= links <= fragments and folds and _outline_name(node, document):
                continue
            if wanted:
                edits.append((places[id(node)][0], places[id(node)][3], contents))
            else:
                drop(node)
        if wanted and not kept:
            start, stop = places[id(main)][0], places[id(main)][3]
            edits.append((start, start, f'<div class="document-layout">\n{contents}\n'))
            edits.append((stop, stop, "\n</div>"))

    def edited(start: int, stop: int) -> str:
        parts, done = [], start
        for first, last, new in sorted(edits, key=lambda edit: edit[:2]):
            if first < done or last > stop:
                continue
            parts.extend((text[done:first], new))
            done = last
        return "".join((*parts, text[done:stop]))

    metadata = parse_digest_metadata(page)
    if main is not None and metadata.digest == digest and _complete_head(markup, language):
        return split_page(edited(0, len(text)).encode("utf-8")).with_part(digest, css)

    if body is None:  # a fragment, perhaps with some of the frame around it
        edits.extend((*span, "") for span in markup.doctypes)
        for node in markup.nodes:
            start, inner, close, stop = places[id(node)]
            if node.tag == "head":
                edits.append((start, stop, ""))
            elif node.tag == "html":
                edits.extend(((start, inner, ""), (close, stop, "")))
        inside = edited(0, len(text)).strip()
    else:
        inside = edited(places[id(body)][1], places[id(body)][2]).strip("\r\n")
    if main is not None:
        opening = "<body>" if body is None else text[slice(*places[id(body)][:2])]
        framed = f"{opening}\n{inside}\n</body>"
    else:
        kind, japanese, english = _KINDS[target.kind]
        if target.kind == "spec" and target.source_relative.endswith("-roadmap.md"):
            japanese, english = "設計ロードマップ", "Roadmap"
        # An id the author wrote stays; the frame's own must differ from it.
        taken.update(parse_html(inside).fragments)
        content = free("content")
        framed = f'<main id="{content}" tabindex="-1">\n{inside}\n</main>'
        if outline:
            framed = f'<div class="document-layout">\n{contents}\n{framed}\n</div>'
        framed = (
            f'<body data-document-kind="{kind}">\n'
            f'<a class="skip-link" href="#{content}">{skip}</a>\n'
            f'<header class="document-header" data-document-kind="{kind}">\n'
            f'<p class="document-kind">{japanese if language == "ja" else english}</p>\n'
            f"</header>\n{framed}\n</body>"
        )

    fallback = target.source_path.stem
    try:
        title = _source_title(split_source(source), fallback)
    except SourceScanError:
        title = fallback
    return f"""\
<!DOCTYPE html>
<html lang="{language}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
{automatic_part(digest, css)}
</head>
{framed}
</html>
""".encode("utf-8")


def finish(target: Target, css: str) -> Finished:
    """Check the saved body against the current Markdown, then add the rest.

    The digest says that the page holds this Markdown, so it is given only to a
    page that passes the check.  Otherwise the file keeps its exact bytes.
    """

    def read(path: Path, name: str) -> bytes:
        try:
            return path.read_bytes()
        except OSError as exc:
            raise PageError(
                f"{name} cannot be read: {exc.strerror or type(exc).__name__}"
            ) from exc

    source = read(target.source_path, target.source_relative)
    page = read(target.companion_path, target.companion_relative)
    finished = finished_page(target, source, without_leftovers(page), css)
    result = validate_html(
        target.repository_root,
        target.source_relative,
        target.companion_relative,
        file_contents={target.source_relative: source, target.companion_relative: finished},
    )
    violations: list[dict[str, str]] = result["violations"]  # type: ignore[assignment]
    if violations:
        return Finished(False, tuple(dict.fromkeys(item["message"] for item in violations)))
    added = ("the CSS", "the source digest", "the security policy")
    if result["contract"] == STRICT_CONTRACT:
        added += ("the heading ids", "the outline")
    if finished == page:
        return Finished(False, added=added)

    def check() -> None:
        if read(target.source_path, target.source_relative) != source:
            raise PageError(f"{target.source_relative} changed meanwhile; run the command again")
        if read(target.companion_path, target.companion_relative) != page:
            raise PageError("the HTML changed meanwhile; run the command again")

    try:
        place_stylesheet(target.repository_root)
        replace_page(target.companion_path, finished, check)
    except OSError as exc:
        raise PageError(f"the HTML cannot be saved: {exc.strerror or type(exc).__name__}") from exc
    return Finished(True, added=added)
