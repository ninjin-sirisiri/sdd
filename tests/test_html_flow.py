"""Flow figures: what the JSON may say and where everything is drawn (AC-08)."""

from __future__ import annotations

import json
import random
import re
import unicodedata
import xml.etree.ElementTree as ElementTree

import pytest

from sddlib.html_flow import (
    LINE_HEIGHT,
    MAX_ARROWS,
    FlowError,
    parse_flow,
    render_flow,
    text_width,
    wrap_text,
)


LONG = "確認する AI が欠落と意味の変化を報告し、問題があれば書く AI に一覧を渡してやり直させる"


def _data(boxes: list[str], arrows: list[tuple], title: str = "流れ") -> str:
    """Boxes ``b0``, ``b1``, ... with these texts; arrows ``(from, to[, text])``."""

    return json.dumps(
        {
            "title": title,
            "boxes": [
                {"id": f"b{i}", "text": text, "src": [f"u{i + 1}"]}
                for i, text in enumerate(boxes)
            ],
            "arrows": [
                {"from": f"b{a}", "to": f"b{b}"} | ({"text": label[0]} if label else {})
                for a, b, *label in arrows
            ],
        },
        ensure_ascii=False,
    )


def _names(count: int) -> list[str]:
    return [f"手順 {i} を処理する" for i in range(count)]


CASES = {
    "serial": (_names(3), [(0, 1), (1, 2, "合格")]),
    "branch": (_names(4), [(0, 1, "通る"), (0, 2, "落ちる"), (0, 3, "上限に到達")]),
    "merge": (_names(4), [(0, 3, "編集"), (1, 3, "人が依頼"), (2, 3, "指紋の不一致")]),
    "back": (_names(4), [(0, 1), (1, 2), (1, 0, "落ちたら書き直す"), (2, 3), (2, 0, "問題を渡す")]),
    "self": (_names(2), [(0, 0, "また編集された"), (0, 1, "20秒"), (1, 1, "再試行")]),
    "apart": (_names(5), [(0, 1), (2, 3, "10分まで")]),
    "twelve": (
        _names(12),
        [(0, 1), (0, 2, "分岐"), (0, 3), (1, 4), (2, 4), (3, 4, "合流"), (4, 5), (4, 6)]
        + [(5, 7), (6, 7), (7, 8), (8, 9), (9, 10), (10, 11), (11, 0, "最初へ")]
        + [(7, 7, "待つ"), (1, 8, "飛ばす"), (8, 1, "戻る")],
    ),
    "long": (
        [LONG, "internationalization_of_the_html_worker_identifier", LONG * 2, "WWWWMMMM " * 4],
        [(0, 1, LONG), (0, 2, "a longer english arrow label"), (1, 3), (2, 3, "短い"), (3, 0, LONG)],
    ),
    "one": (["単独"], []),
    # The labels of a real page whose words were cut in the middle.
    "words": (
        ["check_edit の判断", "指紋と今の Markdown の照合", "validate_html で検査",
         "検査せず今と同じ応答", "通す（permissionDecision は返さない）", "拒否"],
        [(0, 1, "通る"), (1, 2, "一致"), (1, 3, "不一致"), (2, 4, "通る"), (2, 5, "落ちる"),
         (0, 5, "permissionDecision")],
    ),
}

Rect = tuple[float, float, float, float]  # left, top, right, bottom


def _overlap(a: Rect, b: Rect) -> bool:
    return a[0] < b[2] - 0.5 and b[0] < a[2] - 0.5 and a[1] < b[3] - 0.5 and b[1] < a[3] - 0.5


def _segments(path: str) -> list[tuple[float, float, float, float]]:
    """Read a path of one ``M`` followed by ``V`` and ``H`` as straight parts."""

    result = []
    x = y = 0.0
    for command, value in re.findall(r"([MVH])([\d. ]+)", path):
        numbers = [float(part) for part in value.split()]
        if command == "M":
            x, y = numbers
        elif command == "V":
            result.append((x, y, x, numbers[0]))
            y = numbers[0]
        else:
            result.append((x, y, numbers[0], y))
            x = numbers[0]
    return result


def _bounds(text: ElementTree.Element) -> Rect:
    spans = text.findall("tspan")
    return (
        min(float(s.get("x")) - text_width(s.text) / 2 for s in spans),
        min(float(s.get("y")) - LINE_HEIGHT / 2 for s in spans),
        max(float(s.get("x")) + text_width(s.text) / 2 for s in spans),
        max(float(s.get("y")) + LINE_HEIGHT / 2 for s in spans),
    )


def _check_drawing(data: str) -> None:
    flow = parse_flow(data, 24)
    svg = ElementTree.fromstring(render_flow(flow, "f"))
    width, height = map(float, svg.get("viewBox").split()[2:])
    assert (svg.get("width"), svg.get("height")) == tuple(svg.get("viewBox").split()[2:])

    boxes: list[Rect] = []
    box_texts: list[tuple[Rect, str]] = []
    labels: list[tuple[Rect, str]] = []
    for group in svg.findall("g"):
        rect = group.find("rect")
        if rect is not None:
            x, y = float(rect.get("x")), float(rect.get("y"))
            boxes.append((x, y, x + float(rect.get("width")), y + float(rect.get("height"))))
        for text in group.findall("text"):
            assert group.get("data-src")
            entry = (_bounds(text), "".join(span.text for span in text.findall("tspan")))
            (labels if rect is None else box_texts).append(entry)
    paths = [_segments(path.get("d")) for group in svg.findall("g") for path in group.findall("path")]

    # Every box and arrow is there, with its whole text.
    assert len(boxes) == len(flow.boxes)
    assert len(paths) == len(flow.arrows)
    assert [text for _bounds_, text in box_texts] == [box.text for box in flow.boxes]
    assert sorted(text for _bounds_, text in labels) == sorted(a.text for a in flow.arrows if a.text)

    for index, box in enumerate(boxes):
        assert box[0] >= 0 and box[1] >= 0 and box[2] <= width and box[3] <= height
        assert not any(_overlap(box, other) for other in boxes[index + 1 :])
        inner = box_texts[index][0]
        assert box[0] <= inner[0] and inner[2] <= box[2] and box[1] <= inner[1] and inner[3] <= box[3]
    texts = [bounds for bounds, _text in box_texts + labels]
    for index, bounds in enumerate(texts):
        assert bounds[0] >= -0.5 and bounds[1] >= 0 and bounds[2] <= width + 0.5 and bounds[3] <= height
        assert not any(_overlap(bounds, other) for other in texts[index + 1 :])
    for bounds, text in labels:
        assert not any(_overlap(bounds, box) for box in boxes), text

    for arrow, parts in zip(flow.arrows, paths):
        source, target = boxes[arrow.source], boxes[arrow.target]
        # From the foot of its box to the head (a self arrow: the side) of the other.
        assert source[0] < parts[0][0] < source[2] and parts[0][1] == pytest.approx(source[3])
        end_x, end_y = parts[-1][2:]
        if arrow.source == arrow.target:
            assert end_x == pytest.approx(target[2]) and target[1] < end_y < target[3]
        else:
            assert target[0] < end_x < target[2] and end_y == pytest.approx(target[1])
            assert end_y - parts[-1][1] >= 9  # the arrowhead fits
        for x1, y1, x2, y2 in parts:
            assert 0 <= min(x1, x2) and max(x1, x2) <= width
            assert 0 <= min(y1, y2) and max(y1, y2) <= height
            # No line passes behind a box.
            across, along = (0.6, 0) if x1 == x2 else (0, 0.6)  # thicken, not lengthen
            line = (min(x1, x2) - across, min(y1, y2) - along, max(x1, x2) + across, max(y1, y2) + along)
            assert not any(_overlap(line, box) for box in boxes), (arrow, line)

    # No two arrows are drawn on top of one another.
    for index, first in enumerate(paths):
        for second in paths[index + 1 :]:
            for a in first:
                for b in second:
                    for fixed, free in ((0, 1), (1, 0)):
                        if a[fixed] == a[fixed + 2] and b[fixed] == b[fixed + 2] and abs(a[fixed] - b[fixed]) < 2:
                            shared = min(max(a[free], a[free + 2]), max(b[free], b[free + 2])) - max(
                                min(a[free], a[free + 2]), min(b[free], b[free + 2])
                            )
                            assert shared <= 1, (a, b)


@pytest.mark.parametrize("name", CASES)
def test_nothing_overlaps_or_leaves_the_drawing(name: str) -> None:
    _check_drawing(_data(*CASES[name]))


def test_random_graphs_draw_without_overlap() -> None:
    words = ["編集", "機械の検査を行う", "a", "HTML worker", LONG, "internationalization_identifier", "WWWW"]
    for seed in range(300):
        rng = random.Random(seed)
        count = rng.randint(1, 12)
        pairs = [(a, b) for a in range(count) for b in range(count)]
        chosen = rng.sample(pairs, min(len(pairs), rng.randint(0, rng.choice([6, 14, MAX_ARROWS]))))
        arrows = [(a, b, rng.choice(words)) if rng.random() < 0.6 else (a, b) for a, b in chosen]
        _check_drawing(_data([rng.choice(words) for _ in range(count)], arrows))


def test_the_same_input_gives_the_same_svg() -> None:
    data = _data(*CASES["twelve"])

    assert render_flow(parse_flow(data, 24), "f") == render_flow(parse_flow(data, 24), "f")


def test_wrapping_keeps_the_text_and_line_rules() -> None:
    for text in (LONG, "a longer english arrow label", "x" * 80, "（括弧）と「引用」。" * 4):
        lines = wrap_text(text, 96)
        assert "".join(lines) == text
        assert all(text_width(line) <= 96 for line in lines)
        assert not any(line.startswith(("、", "。", "）", "」")) for line in lines)
        assert not any(line.endswith(("（", "「")) for line in lines)


def test_model_text_is_escaped() -> None:
    hostile = '</text><script>alert("1")</script> & <g>'
    svg = render_flow(parse_flow(_data([hostile, "b"], [(0, 1, hostile)], hostile), 2), "f")

    assert "<script" not in svg and "<g>a" not in svg
    parsed = ElementTree.fromstring(svg)
    assert parsed.find("title").text == hostile
    assert parsed.find("desc").text == f"{hostile} → b ({hostile})"


def _figure(**changes: object) -> str:
    figure: dict[str, object] = {
        "title": "t",
        "boxes": [{"id": "a", "text": "A", "src": ["u1"]}, {"id": "b", "text": "B", "src": ["u2"]}],
        "arrows": [{"from": "a", "to": "b"}],
    }
    return json.dumps(figure | changes)


def _box(number: int, **changes: object) -> dict[str, object]:
    return {"id": f"b{number}", "text": "x", "src": ["u1"]} | changes


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        ("not json", "not valid JSON"),
        ("[" * 100_000, "nested too deeply"),
        ('{"title": "a", "title": "b"}', "repeated key 'title'"),
        ("[]", "must be a JSON object"),
        (_figure(extra=1), "unknown key(s) 'extra'"),
        (_figure(title=" \u200b"), "title is empty"),
        (_figure(boxes=[], arrows=[]), "has 0 boxes"),
        (_figure(boxes=[_box(i) for i in range(13)], arrows=[]), "has 13 boxes"),
        (_figure(boxes=[_box(1, shape="round")], arrows=[]), "box 1 has unknown key(s) 'shape'"),
        (_figure(boxes=[_box(1), _box(1)], arrows=[]), "'b1' is used twice"),
        (_figure(boxes=[_box(1, text="")], arrows=[]), "box 1: text is empty"),
        (_figure(boxes=[_box(1, text="a\u0007")], arrows=[]), "control character"),
        (_figure(boxes=[_box(1, text="\ud800")], arrows=[]), "control character"),
        (_figure(boxes=[_box(1, src=[])], arrows=[]), "non-empty list"),
        (_figure(boxes=[_box(1, src="u1")], arrows=[]), "non-empty list"),
        (_figure(boxes=[_box(1, src=["u3"])], arrows=[]), "names 'u3'"),
        (_figure(boxes=[_box(1, src=[[["u1"]]])], arrows=[]), "names list"),
        (_figure(arrows=[{"from": "a", "to": "z"}]), "'to' names no box: 'z'"),
        (_figure(arrows=[{"from": "a", "to": "b", "text": " "}]), "arrow 1: text is empty"),
        (_figure(arrows=[{"from": "a", "to": "b", "style": "x"}]), "unknown key(s) 'style'"),
        (_figure(arrows=[{"from": "a", "to": "b"}] * 2), "repeats an earlier arrow"),
        (_figure(arrows=[{"from": "a", "to": "a"}] * (MAX_ARROWS + 1)), "25 arrows"),
    ],
)
def test_a_bad_figure_is_refused_with_its_reason(data: str, reason: str) -> None:
    with pytest.raises(FlowError) as caught:
        parse_flow(data, 2)

    assert reason in str(caught.value)


def test_a_box_or_labelled_arrow_may_not_name_more_than_twelve_items() -> None:
    wide = [_box(1, src=[f"u{i}" for i in range(1, 14)])]
    with pytest.raises(FlowError, match="names 13 items"):
        parse_flow(_figure(boxes=wide, arrows=[]), 20)

    two = [_box(1, src=[f"u{i}" for i in range(1, 8)]), _box(2, src=[f"u{i}" for i in range(8, 15)])]
    arrow = {"from": "b1", "to": "b2"}
    parse_flow(_figure(boxes=two, arrows=[arrow]), 20)  # no label, so nothing to source
    with pytest.raises(FlowError, match="14 items together"):
        parse_flow(_figure(boxes=two, arrows=[arrow | {"text": "次"}]), 20)


def _lines(data: str) -> list[tuple[str, list[str]]]:
    """``(whole text, drawn lines)`` of every box and label."""

    svg = ElementTree.fromstring(render_flow(parse_flow(data, 24), "f"))
    return [
        ("".join(spans), spans)
        for spans in ([span.text for span in text] for text in svg.iter("text"))
    ]


def _cuts(lines: list[str]) -> list[tuple[str, str]]:
    """The text before and after every line break."""

    return [("".join(lines[:i]), "".join(lines[i:])) for i in range(1, len(lines))]


def _in_word(before: str, after: str) -> bool:
    def narrow(character: str) -> bool:
        return character != " " and unicodedata.east_asian_width(character) not in "WF"

    return narrow(before[-1]) and narrow(after[0])


@pytest.mark.parametrize("name", ["words", "serial", "branch"])
def test_latin_words_and_identifiers_stay_whole(name: str) -> None:
    boxes, arrows = CASES["words"]
    if name != "words":  # one column, and three side by side
        arrows = [(0, i) for i in range(1, 4)] if name == "branch" else [(0, 1), (1, 2)]
        boxes = [boxes[i] for i in (0, 1, 2, 4)][: 4 if name == "branch" else 3]
    for text, lines in _lines(_data(boxes, arrows)):
        assert not [cut for cut in _cuts(lines) if _in_word(*cut)], lines


@pytest.mark.parametrize(
    "word",
    [
        "docs/sdd/specs/2026-12-23-html-save-check-design.md",
        "skills/sdd-design/references/target-companions.md",
        "thePermissionDecisionReasonOfTheHtmlDocsHook",
        "save_open_item_after_ask_and_agent_decisions_section",
    ],
)
def test_a_word_wider_than_the_widest_box_breaks_at_its_joints(word: str) -> None:
    ((_text, lines),) = _lines(_data([f"結果は {word} に残す"], []))

    assert len(lines) > 2
    for before, after in _cuts(lines):
        if _in_word(before, after):
            assert before[-1] in "_-/." or (before[-1].islower() and after[0].isupper()), lines
    _check_drawing(_data([word, "b"], [(0, 1, word)]))


def test_no_line_starts_or_ends_where_japanese_forbids() -> None:
    rng = random.Random(1)
    words = ["指紋。", "（確認）", "（ 検査", "「形式」、", "あっ", "キャー", "一ヵ所", "の", "する",
             "Markdown", "permissionDecision）", "（check_edit", " ", "時々…"]
    for _ in range(400):
        text = " ".join("".join(rng.choice(words) for _ in range(rng.randint(2, 14))).split())
        for width in (96, 112, 144, 224):
            lines = wrap_text(text, width)
            assert "".join(lines) == text
            assert all(text_width(line) <= width for line in lines)
            for before, after in _cuts(lines):
                assert after[0] not in "）」。、っャー…ヵ々", (width, lines)
                assert before.rstrip(" ")[-1] not in "（「", (width, lines)


def test_a_compound_is_not_split_when_a_line_can_end_at_a_mark_or_particle() -> None:
    assert wrap_text("指紋の有無・重複・形式の確認", 144) == ["指紋の有無・", "重複・形式の確認"]
    assert wrap_text("一致しない（検査しない）", 112) == ["一致しない", "（検査しない）"]
