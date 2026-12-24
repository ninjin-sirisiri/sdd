"""Draw one flow figure of an ``authored-v1`` companion as a static SVG.

The author model names only a title, boxes and arrows.  :func:`parse_flow`
reads that JSON as untrusted data and :func:`render_flow` places everything:
the same input gives the same bytes, and all model text is escaped.

Boxes are laid out in rows from top to bottom, at most three side by side, so
the figure stays readable on a narrow screen.  Lines run only in the gaps
between rows, in the space between columns and in lanes outside the boxes, so
none passes behind a box.  Every arrow has its own horizontal track in a gap,
and its label sits on that track, so labels do not overlap boxes or each other.
Arrows to the next row go straight down; others use a lane on the right, and
arrows that go back use a lane on the left.

Sizes are in SVG user units, which are CSS pixels at the natural size.  Text
width is estimated, on the generous side, for the inherited 16px font.

Latin words and identifiers stay whole: a box widens for its longest word, up
to the widest box, and a row that would get too wide is split.  Only a longer
word breaks, at ``_ - / .`` or a camelCase joint where it has one.
"""

from __future__ import annotations

from dataclasses import dataclass
import html
import json
import math
import re
import unicodedata

from sddlib.html_authored import (
    MAX_UNITS_PER_ELEMENT,
    _BLANK_CHARACTERS,
    _UNIT_ID_RE,
)


MAX_BOXES = 12
MAX_ARROWS = 24  # beyond this the lanes are unreadable

FONT_SIZE = 16
LINE_HEIGHT = 22
_BOX_WIDTHS = {1: 240, 2: 160, 3: 112}  # by the number of columns
_MAX_BOX_WIDTH = 240  # how far a box widens for one word
_MAX_ROW_WIDTH = 440  # widened boxes beyond this go to the next row
_BOX_PADDING = 8
_COLUMN_GAP = 24
_LABEL_WIDTH = 112
_MARGIN = 8
_SELF_OFFSET = 12  # a self arrow's distance from its box
_LANE_OFFSET = 24  # the first lane's distance from the columns
_LANE_STEP = 12
_GAP_TOP = 10
_GAP_BOTTOM = 14  # room for the arrowhead
_COMPONENT_GAP = 24  # between flows that are not connected

# Punctuation that must not start a line, and that must not end one.
_CLOSING = "、。，．・：；？！）」』】］｝〉》”’,.:;?!)]}"
_NO_LINE_START = frozenset(
    _CLOSING + "ー…‥〜～％々ゝゞぁぃぅぇぉっゃゅょゎゕゖァィゥェォッャュョヮヵヶ"
)
_NO_LINE_END = frozenset("（「『【［｛〈《“‘([{")
_JOINTS = "_-/."  # where an identifier wider than any box may break
_PARTICLES = frozenset("のをはがでにともへや")
_BALANCE = 3.0  # how much uneven lines weigh against a worse break
_SPACE_RE = re.compile(r"[ \t\r\n\f\v]+")


class FlowError(ValueError):
    """A flow figure that cannot be drawn; ``reasons`` says why."""

    def __init__(self, reasons: list[str]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = tuple(reasons)


@dataclass(frozen=True)
class Box:
    id: str
    text: str
    units: tuple[int, ...]


@dataclass(frozen=True)
class Arrow:
    source: int  # index into Flow.boxes
    target: int
    text: str  # empty when the arrow has no label


@dataclass(frozen=True)
class Flow:
    title: str
    boxes: tuple[Box, ...]
    arrows: tuple[Arrow, ...]


# ---------------------------------------------------------------------------
# Reading the JSON


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        names = [name for name, _value in pairs]
        repeated = sorted({name for name in names if names.count(name) > 1})
        raise ValueError(f"repeated key {repeated[0]!r}")
    return result


def _shown(value: object) -> str:
    """Quote a wrong value for a message, without walking a nested one."""

    return repr(value[:40]) if isinstance(value, str) else type(value).__name__


def _clean(value: object, what: str, reasons: list[str]) -> str:
    """Return one line of visible text, or ``""`` after recording why not."""

    if not isinstance(value, str):
        reasons.append(f"{what} must be a string")
        return ""
    text = _SPACE_RE.sub(" ", value).strip(" ")
    if any(unicodedata.category(character) in {"Cc", "Cs"} for character in text):
        reasons.append(f"{what} contains a control character")
        return ""
    if not any(
        unicodedata.category(character)[0] not in "CMZ"
        and character not in _BLANK_CHARACTERS
        for character in text
    ):
        reasons.append(f"{what} is empty")
        return ""
    return text


def _object(
    value: object, what: str, required: set[str], optional: set[str], reasons: list[str]
) -> dict[str, object] | None:
    if not isinstance(value, dict):
        reasons.append(f"{what} must be a JSON object")
        return None
    unknown = sorted(set(value) - required - optional)
    if unknown:
        reasons.append(f"{what} has unknown key(s) {', '.join(map(repr, unknown))}")
    missing = sorted(required - set(value))
    if missing:
        reasons.append(f"{what} is missing key(s) {', '.join(map(repr, missing))}")
    return None if unknown or missing else value


def _units(value: object, what: str, known: int, reasons: list[str]) -> tuple[int, ...]:
    if not isinstance(value, list) or not value:
        reasons.append(f'{what} must be a non-empty list such as ["u3"]')
        return ()
    numbers: list[int] = []
    for token in value:
        match = _UNIT_ID_RE.fullmatch(token) if isinstance(token, str) else None
        if match is None or int(match.group(1)) > known:
            reasons.append(
                f"{what} names {_shown(token)}; the source items are u1 to u{known}"
            )
            continue
        numbers.append(int(match.group(1)))
    units = tuple(dict.fromkeys(numbers))
    if len(units) > MAX_UNITS_PER_ELEMENT:
        reasons.append(
            f"{what} names {len(units)} items; at most {MAX_UNITS_PER_ELEMENT} are "
            "allowed for one box"
        )
    return units


def parse_flow(data: str, known: int) -> Flow:
    """Read ``{"title", "boxes", "arrows"}``; ``known`` is the item count."""

    try:
        value = json.loads(data, object_pairs_hook=_unique_keys)
    except RecursionError:
        raise FlowError(["the JSON is nested too deeply"]) from None
    except ValueError as exc:
        raise FlowError([f"the content is not valid JSON: {exc}"]) from None

    reasons: list[str] = []
    top = _object(value, "the figure", {"title", "boxes", "arrows"}, set(), reasons)
    if top is None:
        raise FlowError(reasons)
    title = _clean(top["title"], "title", reasons)
    raw_boxes, raw_arrows = top["boxes"], top["arrows"]
    if not isinstance(raw_boxes, list) or not isinstance(raw_arrows, list):
        raise FlowError(reasons + ["boxes and arrows must be lists"])
    if not 1 <= len(raw_boxes) <= MAX_BOXES:
        reasons.append(
            f"the figure has {len(raw_boxes)} boxes; it needs 1 to {MAX_BOXES}. "
            "Make it smaller or leave it out"
        )
    if len(raw_arrows) > MAX_ARROWS:
        reasons.append(
            f"the figure has {len(raw_arrows)} arrows; at most {MAX_ARROWS} are allowed"
        )
    if reasons:
        raise FlowError(reasons)

    boxes: list[Box] = []
    index: dict[str, int] = {}
    for position, entry in enumerate(raw_boxes, start=1):
        what = f"box {position}"
        box = _object(entry, what, {"id", "text", "src"}, set(), reasons)
        if box is None:
            continue
        identifier = box["id"]
        if not isinstance(identifier, str) or not identifier:
            reasons.append(f"{what}: id must be a non-empty string")
            continue
        if identifier in index:
            reasons.append(f"{what}: the id {_shown(identifier)} is used twice")
        index[identifier] = len(boxes)
        boxes.append(
            Box(
                identifier,
                _clean(box["text"], f"{what}: text", reasons),
                _units(box["src"], f"{what}: src", known, reasons),
            )
        )

    arrows: list[Arrow] = []
    seen: set[tuple[int, int]] = set()
    broken_boxes = len(boxes) != len(raw_boxes)
    for position, entry in enumerate(raw_arrows, start=1):
        what = f"arrow {position}"
        arrow = _object(entry, what, {"from", "to"}, {"text"}, reasons)
        if arrow is None:
            continue
        ends = []
        for key in ("from", "to"):
            name = arrow[key]
            if not isinstance(name, str) or name not in index:
                if not broken_boxes:
                    reasons.append(f"{what}: {key!r} names no box: {_shown(name)}")
                continue
            ends.append(index[name])
        text = _clean(arrow["text"], f"{what}: text", reasons) if "text" in arrow else ""
        if len(ends) != 2:
            continue
        if (ends[0], ends[1]) in seen:
            reasons.append(f"{what}: repeats an earlier arrow; make them one")
        seen.add((ends[0], ends[1]))
        if text and boxes:
            named = set(boxes[ends[0]].units) | set(boxes[ends[1]].units)
            if len(named) > MAX_UNITS_PER_ELEMENT:
                reasons.append(
                    f"{what}: its two boxes name {len(named)} items together; a "
                    f"labelled arrow may carry at most {MAX_UNITS_PER_ELEMENT}"
                )
        arrows.append(Arrow(ends[0], ends[1], text))

    if reasons:
        raise FlowError(reasons)
    return Flow(title, tuple(boxes), tuple(arrows))


# ---------------------------------------------------------------------------
# Text


def _character_width(character: str) -> float:
    """Estimate one character's width in ems."""

    if unicodedata.category(character) in {"Mn", "Me", "Cf"}:
        return 0.0
    if unicodedata.east_asian_width(character) in {"W", "F", "A"}:
        return 1.2 if unicodedata.category(character) == "So" else 1.0
    if character in "MW@%mw":
        return 1.0
    if character.isupper():
        return 0.78
    if character in " .,:;'!|ijlI":
        return 0.4
    return 0.65


def text_width(text: str) -> float:
    """Estimate the width of one line, ignoring a trailing space."""

    return FONT_SIZE * sum(map(_character_width, text.rstrip(" ")))


def _pieces(text: str) -> list[str]:
    """Split into words, which stay whole, and single wide characters."""

    pieces: list[str] = []
    glue = False
    for character in text:
        wide = unicodedata.east_asian_width(character) in {"W", "F"}
        previous = pieces[-1][-1] if pieces else ""
        if previous and (
            glue
            or character in _NO_LINE_START
            or character == " "
            or unicodedata.category(character).startswith("M")
            or (
                not wide
                and previous != " "
                and unicodedata.east_asian_width(previous) not in {"W", "F"}
            )
        ):
            pieces[-1] += character
        else:
            pieces.append(character)
        glue = character in _NO_LINE_END or (glue and character == " ")
    return pieces


def _longest_piece(text: str) -> float:
    return max(map(text_width, _pieces(text)), default=0)


def _is_joint(word: str, at: int) -> bool:
    """Whether a long identifier may break before ``word[at]``."""

    before, after = word[at - 1], word[at]
    if after in _NO_LINE_START or before in _NO_LINE_END:
        return False
    if before in _JOINTS:  # not inside a leading ``--`` or ``./``
        return after not in _JOINTS and any(map(str.isalnum, word[: at - 1]))
    return after.isupper() and (
        before.islower() or (before.isupper() and word[at + 1 : at + 2].islower())
    )


def _cut(part: str, width: float) -> list[str]:
    """Cut what has no joint, keeping the line rules where any place allows."""

    result = []
    while text_width(part) > width:
        fits = 1
        while fits < len(part) - 1 and text_width(part[: fits + 1]) <= width:
            fits += 1
        at = next(
            (
                i
                for i in range(fits, 0, -1)
                if part[i] not in _NO_LINE_START and part[i - 1] not in _NO_LINE_END
            ),
            fits,
        )
        result.append(part[:at])
        part = part[at:]
    return result + [part]


def _units_to_place(text: str, width: float) -> list[str]:
    """The pieces, a piece wider than a line split at its joints."""

    units: list[str] = []
    for piece in _pieces(text):
        if text_width(piece) <= width:
            units.append(piece)
            continue
        joints = [at for at in range(1, len(piece)) if _is_joint(piece, at)]
        for start, end in zip([0, *joints], [*joints, len(piece)]):
            units.extend(_cut(piece[start:end], width))
    return units


def _script(character: str) -> str:
    name = unicodedata.name(character, "")
    if name.startswith("HIRAGANA"):
        return "hiragana"
    if name.startswith("KATAKANA"):
        return "katakana"
    if name.startswith("CJK") or character == "々":
        return "kanji"
    return "other"


def _break_penalty(before: str, after: str) -> float:
    """How bad it is to end a line between these two characters."""

    if before == " " or before in _CLOSING or after in _NO_LINE_END:
        return 0
    first, second = _script(before), _script(after)
    if first == second:
        if first == "hiragana":
            return 1 if before in _PARTICLES else 3
        return 1 if first == "other" else 4  # inside a compound
    if second == "hiragana":  # a particle, else the end of an inflected word
        return 1 if after in _PARTICLES else 3
    return 0 if first == "hiragana" else 1


def wrap_text(text: str, width: float) -> list[str]:
    """Break one line of text to ``width``.

    It uses as few lines as it can, then prefers to end them at marks, particles
    and word edges, and to keep them even.  The lines joined give ``text``
    back: a space stays at the end of its line.
    """

    units = _units_to_place(text, width)
    if not units:
        return [""]
    best: list[tuple[int, float, int]] = [(0, 0.0, 0)]  # lines, cost, line start
    for end in range(1, len(units) + 1):
        choices = []
        for start in range(end - 1, -1, -1):
            size = text_width("".join(units[start:end]))
            if size > width and start < end - 1:
                break
            cost = best[start][1] + _BALANCE * (max(width - size, 0) / width) ** 2
            if start:
                cost += _break_penalty(units[start - 1][-1], units[start][0])
            choices.append((best[start][0] + 1, cost, start))
        best.append(min(choices))
    lines: list[str] = []
    end = len(units)
    while end:
        start = best[end][2]
        lines.append("".join(units[start:end]))
        end = start
    return lines[::-1]


# ---------------------------------------------------------------------------
# Layout


@dataclass
class _Box:
    lines: list[str]
    row: int = 0
    x: float = 0
    y: float = 0
    width: float = 0
    height: float = 0

    @property
    def center(self) -> float:
        return self.x + self.width / 2


@dataclass
class _Route:
    """One arrow's path: an out track, and for a lane a second track."""

    arrow: Arrow
    kind: str  # "next", "lane" or "self"
    lines: list[str]  # label lines
    side: int = 1  # lane: 1 right, -1 left
    lane: int = 0
    out_x: float = 0
    in_x: float = 0
    lane_x: float = 0
    out_y: float = 0  # the y of the first horizontal track
    in_y: float = 0

    @property
    def label_width(self) -> float:
        return max((text_width(line) for line in self.lines), default=0)


def _layers(flow: Flow) -> list[list[list[int]]]:
    """Return, per unconnected flow, the box indexes of each layer."""

    count = len(flow.boxes)
    successors: list[list[int]] = [[] for _ in range(count)]
    predecessors: list[list[int]] = [[] for _ in range(count)]
    neighbours: list[set[int]] = [set() for _ in range(count)]
    for arrow in flow.arrows:
        if arrow.source != arrow.target:
            successors[arrow.source].append(arrow.target)
            predecessors[arrow.target].append(arrow.source)
            neighbours[arrow.source].add(arrow.target)
            neighbours[arrow.target].add(arrow.source)

    components: list[list[int]] = []
    placed: set[int] = set()
    for start in range(count):
        if start in placed:
            continue
        members, pending = {start}, [start]
        while pending:
            for other in neighbours[pending.pop()] - members:
                members.add(other)
                pending.append(other)
        placed |= members
        components.append(sorted(members))

    # An arrow that closes a cycle goes back; the rest give the layers.
    back: set[tuple[int, int]] = set()
    state = [0] * count  # 0 unseen, 1 on the path, 2 done
    order: list[int] = []

    def visit(box: int) -> None:
        state[box] = 1
        for target in successors[box]:
            if state[target] == 1:
                back.add((box, target))
            elif state[target] == 0:
                visit(target)
        state[box] = 2
        order.append(box)

    for box in sorted(range(count), key=lambda box: (bool(predecessors[box]), box)):
        if state[box] == 0:
            visit(box)

    layer = [0] * count
    for box in reversed(order):
        for target in successors[box]:
            if (box, target) not in back:
                layer[target] = max(layer[target], layer[box] + 1)

    result = []
    for members in components:
        layers = [
            [box for box in members if layer[box] == level]
            for level in range(max(layer[box] for box in members) + 1)
        ]
        position: dict[int, float] = {}
        for entries in layers:
            # Sort by the average position of what points here.
            def weight(box: int) -> tuple[float, int]:
                above = [position[p] for p in predecessors[box] if p in position]
                return (sum(above) / len(above) if above else 0.0, box)

            entries.sort(key=weight)
            for index, box in enumerate(entries):
                position[box] = index - (len(entries) - 1) / 2
        result.append(layers)
    return result


def _place_ports(boxes: list[_Box], routes: list[_Route]) -> None:
    """Spread the line ends along the top and bottom of each box."""

    far = 1e6

    def spread(box: _Box, ends: list[tuple[float, int, _Route]], attribute: str) -> None:
        for position, (_key, _order, route) in enumerate(sorted(ends, key=lambda e: e[:2])):
            setattr(route, attribute, box.x + box.width * (position + 1) / (len(ends) + 1))

    for index, box in enumerate(boxes):
        leaving, arriving = [], []
        for order, route in enumerate(routes):
            arrow = route.arrow
            if arrow.source == index:
                if route.kind == "self":
                    key = far * 2
                elif route.kind == "lane":
                    key = far * route.side + route.lane  # lanes must not cross
                else:
                    key = boxes[arrow.target].center
                leaving.append((key, order, route))
            if arrow.target == index and route.kind != "self":
                if route.kind == "lane":
                    key = far * route.side + route.lane
                else:
                    key = boxes[arrow.source].center
                arriving.append((key, order, route))
        spread(box, leaving, "out_x")
        spread(box, arriving, "in_x")

    # A line into a box must not run along another line out of the row above.
    taken: dict[int, list[float]] = {}
    for route in routes:
        taken.setdefault(boxes[route.arrow.source].row, []).append(route.out_x)
    for route in routes:
        if route.kind == "self":
            continue
        box = boxes[route.arrow.target]
        row = box.row - 1
        others = list(taken.get(row, []))
        if boxes[route.arrow.source].row == row:
            others.remove(route.out_x)
        others += [
            other.in_x
            for other in routes
            if other is not route and other.arrow.target == route.arrow.target
        ]
        for _attempt in range(int(box.width) // 6):
            if all(abs(route.in_x - x) >= 5 for x in others):
                break
            route.in_x += 6
            if route.in_x > box.x + box.width - 6:
                route.in_x = box.x + 6


def _assign_lanes(boxes: list[_Box], routes: list[_Route]) -> dict[int, int]:
    """Give each lane arrow a lane; return the number of lanes on each side."""

    used: dict[int, list[list[tuple[int, int]]]] = {1: [], -1: []}

    def span(route: _Route) -> tuple[int, int]:
        ends = (boxes[route.arrow.source].row, boxes[route.arrow.target].row - 1)
        return min(ends), max(ends)

    lanes = [route for route in routes if route.kind == "lane"]
    for route in sorted(lanes, key=lambda r: (span(r)[1] - span(r)[0], span(r))):
        low, high = span(route)
        side = used[route.side]
        lane = next(
            (
                number
                for number, spans in enumerate(side)
                if all(high < other_low or low > other_high for other_low, other_high in spans)
            ),
            len(side),
        )
        if lane == len(side):
            side.append([])
        side[lane].append((low, high))
        route.lane = lane
    return {side: len(entries) for side, entries in used.items()}


@dataclass(frozen=True)
class _Label:
    route: _Route
    x: float  # left edge
    y: float  # top edge


@dataclass(frozen=True)
class _Layout:
    width: float
    height: float
    boxes: list[_Box]
    routes: list[_Route]
    labels: list[_Label]


def _layout(flow: Flow) -> _Layout:
    components = _layers(flow)
    columns = min(3, max(len(entries) for layers in components for entries in layers))
    widths = [
        min(
            max(_BOX_WIDTHS[columns], math.ceil(_longest_piece(box.text)) + 2 * _BOX_PADDING),
            _MAX_BOX_WIDTH,
        )
        for box in flow.boxes
    ]

    def row_width(row: list[int]) -> int:
        return sum(widths[i] for i in row) + (len(row) - 1) * _COLUMN_GAP

    rows: list[list[int]] = []
    starts: set[int] = set()  # rows that begin another unconnected flow
    for layers in components:
        starts.add(len(rows))
        for entries in layers:
            row: list[int] = []
            for index in entries:
                if row and (len(row) == 3 or row_width(row + [index]) > _MAX_ROW_WIDTH):
                    rows.append(row)
                    row = []
                row.append(index)
            rows.append(row)

    grid = max(map(row_width, rows))
    boxes = [
        _Box(wrap_text(box.text, width - 2 * _BOX_PADDING), width=width)
        for box, width in zip(flow.boxes, widths)
    ]
    for number, row in enumerate(rows):
        height = max(len(boxes[i].lines) for i in row) * LINE_HEIGHT + 2 * _BOX_PADDING + 4
        x = (grid - row_width(row)) / 2
        for index in row:
            box = boxes[index]
            box.row, box.height, box.x = number, height, x
            x += box.width + _COLUMN_GAP

    routes = []
    for arrow in flow.arrows:
        source, target = boxes[arrow.source], boxes[arrow.target]
        if arrow.source == arrow.target:
            kind = "self"
        else:
            kind = "next" if target.row == source.row + 1 else "lane"
        side = 1 if target.row > source.row else -1
        routes.append(_Route(arrow, kind, [], side))

    lanes = _assign_lanes(boxes, routes)
    left = _MARGIN + (_LANE_OFFSET + (lanes[-1] - 1) * _LANE_STEP if lanes[-1] else 0)
    extra = _LANE_OFFSET + (lanes[1] - 1) * _LANE_STEP if lanes[1] else 0
    if any(
        route.kind == "self"
        and boxes[route.arrow.source].x + boxes[route.arrow.source].width >= grid
        for route in routes
    ):
        extra = max(extra, _SELF_OFFSET)
    total = left + grid + extra + _MARGIN
    for box in boxes:
        box.x += left
    for route in routes:
        offset = _LANE_OFFSET + route.lane * _LANE_STEP
        route.lane_x = left + grid + offset if route.side > 0 else left - offset
    _place_ports(boxes, routes)
    for route in routes:
        if not route.arrow.text:
            continue
        limit = _LABEL_WIDTH
        if route.kind == "self":  # keep it inside the loop, where nothing crosses
            source = boxes[route.arrow.source]
            span = source.x + source.width + _SELF_OFFSET - route.out_x
            limit = max(4 * FONT_SIZE, min(limit, span - 12))
        word = min(_longest_piece(route.arrow.text), _MAX_BOX_WIDTH - 2 * _BOX_PADDING)
        route.lines = wrap_text(route.arrow.text, max(limit, word))

    # A label widened for a word may need a wider drawing: keep it centred.
    needed = max((route.label_width for route in routes), default=0) + 2 * _MARGIN
    if needed > total:
        shift, total = (needed - total) / 2, needed
        for box in boxes:
            box.x += shift
        for route in routes:
            route.out_x += shift
            route.in_x += shift
            route.lane_x += shift

    # Stack the rows, giving each arrow its own track in a gap.  Gap ``g`` lies
    # under row ``g``; gap -1 is above the first row.
    # Within a gap the tracks are ordered so that neighbouring lines do not
    # cross: lines into lanes nest, and a fan opens from the outside in.
    tracks: dict[int, list[tuple[tuple[float, ...], _Route, str]]] = {}
    for order, route in enumerate(routes):
        source = boxes[route.arrow.source].row
        if route.kind == "self":
            key = (0, 0, order)
        elif route.kind == "lane":
            key = (1, -route.side * route.lane, order)
        else:
            key = (2, route.out_x if route.in_x < route.out_x else -route.out_x, order)
        tracks.setdefault(source, []).append((key, route, "out_y"))
        if route.kind == "lane":
            gap = boxes[route.arrow.target].row - 1
            tracks.setdefault(gap, []).append(
                ((3, route.side * route.lane, order), route, "in_y")
            )

    placed: list[tuple[_Route, float]] = []
    y = float(_MARGIN)
    for gap in range(-1, len(rows)):
        if gap >= 0:
            for index in rows[gap]:
                boxes[index].y = y
            y += boxes[rows[gap][0]].height
        entries = sorted(tracks.get(gap, []), key=lambda entry: entry[0])
        separated = gap + 1 in starts and 0 <= gap < len(rows) - 1
        if not entries:
            if 0 <= gap < len(rows) - 1:
                y += _COMPONENT_GAP if separated else _GAP_TOP + _GAP_BOTTOM
            continue
        y += _GAP_TOP
        for _key, route, attribute in entries:
            label = len(route.lines) * LINE_HEIGHT if attribute == "out_y" else 0
            if label:
                placed.append((route, y))
            setattr(route, attribute, y + label + 4)
            y += label + 8
        y += _GAP_BOTTOM + (_COMPONENT_GAP if separated else 0)

    labels = _place_labels(boxes, routes, placed, total)
    return _Layout(total, y + _MARGIN, boxes, routes, labels)


def _verticals(boxes: list[_Box], route: _Route) -> list[tuple[float, float, float]]:
    """Return the vertical parts of one path as ``(x, top, bottom)``."""

    source, target = boxes[route.arrow.source], boxes[route.arrow.target]
    bottom = source.y + source.height
    if route.kind == "self":
        x = source.x + source.width + _SELF_OFFSET
        return [(route.out_x, bottom, route.out_y), (x, source.y + source.height / 2, route.out_y)]
    if route.kind == "next":
        return [(route.out_x, bottom, route.out_y), (route.in_x, route.out_y, target.y)]
    low, high = sorted((route.out_y, route.in_y))
    return [
        (route.out_x, bottom, route.out_y),
        (route.lane_x, low, high),
        (route.in_x, route.in_y, target.y),
    ]


def _place_labels(
    boxes: list[_Box],
    routes: list[_Route],
    placed: list[tuple[_Route, float]],
    total: float,
) -> list[_Label]:
    """Put each label beside its line, where it covers the fewest other lines."""

    lines = [part for route in routes for part in _verticals(boxes, route)]
    labels = []
    for route, top in placed:
        width = route.label_width
        bottom = top + len(route.lines) * LINE_HEIGHT
        if route.kind == "self":
            other = boxes[route.arrow.source].x + boxes[route.arrow.source].width + _SELF_OFFSET
        elif route.kind == "lane":
            other = route.lane_x
        else:
            other = route.in_x
        low, high = sorted((route.out_x, other))
        limit = total - _MARGIN - width
        # In the middle of the line, else beside any line that is near it.
        candidates = [(low + high - width) / 2] if high - low >= width + 12 else []
        for line_x, _top, _bottom in lines:
            candidates += [line_x + 6, line_x - 6 - width]
        candidates += [route.out_x + 6, route.out_x - 6 - width]
        candidates = [min(max(x, _MARGIN), limit) for x in candidates]
        candidates = [
            x for x in candidates if x <= high + 6 and x + width >= low - 6
        ] or [min(max(route.out_x + 6, _MARGIN), limit)]

        def cost(x: float) -> tuple[int, float]:
            crossed = sum(
                1
                for line_x, line_top, line_bottom in lines
                if x - 2 < line_x < x + width + 2 and line_top < bottom and line_bottom > top
            )
            return crossed, abs(x + width / 2 - (low + high) / 2)

        labels.append(_Label(route, min(candidates, key=cost), top))
    return labels


# ---------------------------------------------------------------------------
# SVG


def _number(value: float) -> str:
    return f"{value:.1f}".removesuffix(".0")


def _text(lines: list[str], x: float, top: float, css: str = "") -> str:
    # A trailing space takes part in centring, so move such a line back.
    spans = "".join(
        f'<tspan x="{_number(x + (2 if line.endswith(" ") else 0))}" '
        f'y="{_number(top + LINE_HEIGHT * (i + 0.5))}">{html.escape(line)}</tspan>'
        for i, line in enumerate(lines)
    )
    attribute = f' class="{css}"' if css else ""
    return f'<text{attribute} text-anchor="middle" dominant-baseline="central">{spans}</text>'


def _path(boxes: list[_Box], route: _Route) -> str:
    source, target = boxes[route.arrow.source], boxes[route.arrow.target]
    n = _number
    start = f"M{n(route.out_x)} {n(source.y + source.height)}"
    if route.kind == "self":
        right = source.x + source.width
        return (
            f"{start} V{n(route.out_y)} H{n(right + _SELF_OFFSET)} "
            f"V{n(source.y + source.height / 2)} H{n(right)}"
        )
    if route.kind == "next":
        if n(route.out_x) == n(route.in_x):
            return f"{start} V{n(target.y)}"
        return f"{start} V{n(route.out_y)} H{n(route.in_x)} V{n(target.y)}"
    return (
        f"{start} V{n(route.out_y)} H{n(route.lane_x)} V{n(route.in_y)} "
        f"H{n(route.in_x)} V{n(target.y)}"
    )


def render_flow(flow: Flow, prefix: str) -> str:
    """Return the ``<svg>`` of one flow; ``prefix`` keeps its ids unique."""

    layout = _layout(flow)
    n = _number
    title = html.escape(flow.title)
    linked = {end for arrow in flow.arrows for end in (arrow.source, arrow.target)}
    described = [
        f"{flow.boxes[arrow.source].text} → {flow.boxes[arrow.target].text}"
        + (f" ({arrow.text})" if arrow.text else "")
        for arrow in flow.arrows
    ] + [box.text for index, box in enumerate(flow.boxes) if index not in linked]
    width, height = n(layout.width), n(layout.height)
    parts = [
        f'<svg class="sdd-figure-svg" role="img" '
        f'aria-labelledby="{prefix}-title {prefix}-desc" '
        f'viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        f'<title id="{prefix}-title">{title}</title>',
        f'<desc id="{prefix}-desc">{html.escape("; ".join(described))}</desc>',
        f'<defs><marker id="{prefix}-arrow" markerWidth="9" markerHeight="9" refX="9" '
        'refY="4.5" orient="auto" markerUnits="userSpaceOnUse">'
        '<path class="sdd-arrow" d="M0,0 L9,4.5 L0,9 z"/></marker></defs>',
    ]
    if layout.routes:
        parts.append("<g>")
        parts.extend(
            f'<path class="sdd-edge-line" d="{_path(layout.boxes, route)}" '
            f'marker-end="url(#{prefix}-arrow)"/>'
            for route in layout.routes
        )
        parts.append("</g>")
    for box, placed in zip(flow.boxes, layout.boxes):
        units = " ".join(f"u{number}" for number in box.units)
        top = placed.y + (placed.height - len(placed.lines) * LINE_HEIGHT) / 2
        parts.append(
            f'<g data-src="{units}"><rect class="sdd-node-shape" x="{n(placed.x)}" '
            f'y="{n(placed.y)}" width="{n(placed.width)}" height="{n(placed.height)}" '
            f'rx="6"/>{_text(placed.lines, placed.center, top)}</g>'
        )
    # Labels come last so that they are drawn over any line they cross.
    for label in layout.labels:
        route = label.route
        named = sorted(
            set(flow.boxes[route.arrow.source].units)
            | set(flow.boxes[route.arrow.target].units)
        )
        units = " ".join(f"u{number}" for number in named)
        center = label.x + route.label_width / 2
        parts.append(
            f'<g data-src="{units}">'
            f'{_text(route.lines, center, label.y, "sdd-edge-label")}</g>'
        )
    parts.append("</svg>")
    return "\n".join(parts)
