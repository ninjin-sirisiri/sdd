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
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import uuid

from sddlib.html_policy import SHARED_CSS, Target, parse_digest_metadata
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
    styled = split_page(page).with_part(metadata.digest, css)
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
