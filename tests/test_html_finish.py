"""The automatic part of a page: embedding, checking, restyling, finishing."""

from __future__ import annotations

import re
import time

import pytest

from sddlib import html_finish, html_worker
from sddlib.html_docs import main as html_docs
from sddlib.html_finish import checked_css, css_problems, split_page
from sddlib.html_policy import parse_html, validate_html
from test_html_worker import (  # noqa: F401 - fixtures
    OLD_PAGE, PAGE, PROBLEM, SOURCE, SPEC, fake, repo, scratch, target,
)

CSS = "docs/sdd/assets/sdd.css"
MARK = "--marker-of-this-test"
OWN_CSS = f"/* <main> {MARK} */\nbody {{ font-family: Marker, serif; }}\n"


def write_css(root, text: str) -> None:
    (root / CSS).parent.mkdir(parents=True, exist_ok=True)
    (root / CSS).write_text(text, encoding="utf-8")


def create(root) -> str:
    outcome = html_worker.author(target(root))
    assert outcome.status == "saved", outcome.message
    return (root / PAGE).read_text(encoding="utf-8")


def result_of(root, page: str | None = None) -> dict:
    contents = None if page is None else {PAGE: page.encode()}
    return validate_html(root, SPEC, PAGE, file_contents=contents)


def codes(result: dict, key: str = "violations") -> set[str]:
    return {item["code"] for item in result[key]}


def as_linked(page: str) -> str:
    """The same page in the older form, which reads the CSS through a link."""

    digest = re.search(r'<meta name="sdd-source-digest"[^>]*>', page).group()
    split = split_page(page.encode())
    policy = html_finish._CSP.format(source="'self'")
    linked = (
        f'<meta http-equiv="Content-Security-Policy" content="{policy}">\n{digest}\n'
        '<link rel="stylesheet" href="../assets/sdd.css">\n'
    )
    return split.rest[: split.position] + linked + split.rest[split.position:]


# ---------------------------------------------------------------------------
# Pages that the HTML worker creates


def test_a_created_page_carries_the_css_of_the_repository(repo, fake):
    write_css(repo, OWN_CSS)

    page = create(repo)

    nodes = parse_html(page).nodes
    [style] = [node for node in nodes if node.tag == "style"]
    assert style.parent.tag == "head" and style.text_nodes == ["\n" + OWN_CSS]
    assert not [node for node in nodes if node.tag == "link"]
    assert (repo / CSS).read_text(encoding="utf-8") == OWN_CSS
    assert result_of(repo)["warnings"] == [] and result_of(repo)["decision"] == "allow"


def test_a_repository_without_css_gets_the_one_of_the_pack(repo, fake):
    page = create(repo)

    assert (repo / CSS).read_bytes() == html_finish.pack_stylesheet()
    assert html_finish.pack_stylesheet().decode() in page


def test_no_model_input_contains_the_css_or_the_notes(repo, fake):
    write_css(repo, OWN_CSS)
    fake.plan(checker=[{"problems": [PROBLEM]}])  # one more round
    calls = []
    assert MARK in create(repo)
    calls += fake.calls()
    (repo / SPEC).write_text(SOURCE + "\n追加の段落。\n")  # with a previous page
    fake.plan()
    assert MARK in create(repo)
    calls += fake.calls()

    assert len(calls) >= 6
    assert any("# 前回の問題" in call["stdin"] for call in calls)
    assert any("# 今の HTML" in call["stdin"] for call in calls)
    for call in calls:
        sent = call["stdin"] + " ".join(call["argv"])
        assert MARK not in sent and "sdd:auto-" not in sent and "font-family" not in sent


def test_the_notes_and_the_report_say_that_sdd_added_the_part(repo, fake, capsys, monkeypatch):
    monkeypatch.chdir(repo)

    assert html_docs(["author", SPEC]) == 0

    report = capsys.readouterr().out
    assert "automatically" in report and "do not edit or remove" in report
    page = (repo / PAGE).read_text(encoding="utf-8")
    assert page.count("<!-- sdd:auto-start") == page.count("<!-- sdd:auto-end") == 1
    note = page.split("<!-- sdd:auto-start")[1].split("-->")[0]
    for part in (
        "sdd inserted", "Do not edit or remove", "edit docs/sdd/assets/sdd.css",
        "html-docs restyle", "自動で挿入", "手で編集せず、消さないで", "見た目を変えるとき",
    ):
        assert part in note
    assert page.index("<!-- sdd:auto-start") < page.index("sdd-source-digest")
    assert page.index("Content-Security-Policy") < page.index("<style>")
    assert page.index("</style>") < page.index("<!-- sdd:auto-end") < page.index("</head>")


# ---------------------------------------------------------------------------
# The check


UNSAFE = {
    "hash": (lambda p: re.sub(r"sha256-.", lambda m: "sha256-" + ("B" if m[0][-1] == "A" else "A"), p, count=1), "csp"),
    "hash-case": (lambda p: re.sub(r"'sha256-[^']*'", lambda m: m[0].swapcase().replace("SHA", "sha"), p), "csp"),
    "css": (lambda p: p.replace("Marker", "Other"), "csp"),
    "self-too": (lambda p: p.replace("style-src ", "style-src 'self' "), "csp"),
    "unsafe-inline": (lambda p: p.replace("style-src ", "style-src 'unsafe-inline' "), "csp"),
    "attribute": (lambda p: p.replace("<main ", '<main style="color: red" '), "style-attribute"),
    "second-style": (lambda p: p.replace("</head>", "<style>\np {}\n</style>\n</head>"), "stylesheet-count"),
    "body-style": (lambda p: p.replace("</main>", "<style>p {}</style></main>"), "unsafe-tag"),
    "svg-style": (lambda p: p.replace("</main>", "<svg><style>p {}</style></svg></main>"), "svg-style"),
    "script": (lambda p: p.replace("</main>", "<script>1</script></main>"), "unsafe-tag"),
    "image": (lambda p: p.replace("</main>", '<img src="https://example.test/a.png" alt="a"></main>'), "network-resource"),
    "both": (lambda p: p.replace("</head>", '<link rel="stylesheet" href="../assets/sdd.css">\n</head>'), "stylesheet-count"),
    "neither": (lambda p: re.sub(r"<style>.*?</style>\n", "", p, flags=re.DOTALL), "stylesheet-count"),
    "style-type": (lambda p: p.replace("<style>", '<style media="print">'), "stylesheet-content"),
}


@pytest.mark.parametrize("name", UNSAFE)
def test_an_unsafe_change_to_an_embedded_page_is_refused(repo, fake, name):
    write_css(repo, OWN_CSS)
    page = create(repo)
    change, code = UNSAFE[name]
    changed = change(page)

    assert result_of(repo, page)["decision"] == "allow"
    assert changed != page
    assert code in codes(result_of(repo, changed))


def test_the_policy_must_come_before_the_css(repo, fake):
    page = create(repo)
    policy = re.search(r'<meta http-equiv="Content-Security-Policy"[^>]*>\n', page).group()

    late = page.replace(policy, "").replace("</head>", policy + "</head>")

    assert "csp" in codes(result_of(repo, late))


def test_embedded_css_that_reads_a_file_is_refused_with_a_matching_hash(repo, fake):
    page = create(repo)
    digest = re.search(r"sha256:[0-9a-f]{64}", page).group()

    unsafe = split_page(page.encode()).with_part(digest, "a { background: url(x.png); }\n")

    assert codes(result_of(repo, unsafe.decode())) == {"stylesheet-content"}


def test_an_older_linked_page_passes_and_names_the_command(repo, fake):
    result = result_of(repo, as_linked(create(repo)))

    assert result["decision"] == "allow"
    [warning] = result["warnings"]
    assert warning["code"] == "stylesheet-linked"
    assert f"html-docs restyle {SPEC}" in warning["message"]


def test_older_css_passes_and_names_the_command(repo, fake):
    create(repo)
    write_css(repo, "body { color: green; }\n")

    result = result_of(repo)

    assert result["decision"] == "allow"
    [warning] = result["warnings"]
    assert warning["code"] == "stylesheet-outdated"
    assert f"html-docs restyle {SPEC}" in warning["message"]
    (repo / CSS).unlink()
    assert result_of(repo)["warnings"] == []


def test_a_checkout_with_crlf_line_ends_still_matches(repo, fake):
    page = create(repo).replace("\n", "\r\n")
    write_css(repo, html_finish.pack_stylesheet().decode().replace("\n", "\r\n"))

    result = result_of(repo, page)

    assert result["decision"] == "allow" and result["warnings"] == []


# ---------------------------------------------------------------------------
# The CSS that can be embedded


BAD_CSS = {
    "import": ('p {}\n@import "a.css";\n', "line 2", "@import"),
    "escaped-import": ("@\\69mport 'a.css';\n", "line 1", "@import"),
    "remote": ("p {}\n\np { background: URL( 'https://example.test/a.png' ) }\n", "line 3", "example.test"),
    "relative": ("p { background: url(../a.png) }\n", "line 1", "../a.png"),
    "escaped-url": ("p { background: \\75 rl(a.png) }\n", "line 1", "a.png"),
    "fragment": ("p { mask: url(#a) }\n", "line 1", "#a"),
    "image-set": ("p { background: image-set('a.png' 1x) }\n", "line 1", "a.png"),
    "after-comment-text": ('a::after { content: "/*" }\np { background: url(a.png) } /* */\n', "line 2", "a.png"),
    "style-end": ("/* a\n</STYLE> */\n", "line 2", "</style"),
}


@pytest.mark.parametrize("name", BAD_CSS)
def test_css_that_cannot_be_embedded_stops_creation_before_any_model(repo, fake, name):
    css, line, reason = BAD_CSS[name]
    (repo / PAGE).write_bytes(OLD_PAGE)
    write_css(repo, css)

    outcome = html_worker.author(target(repo))

    assert outcome.status == "failed" and outcome.reason == "stylesheet"
    assert CSS in outcome.message and line in outcome.message and reason in outcome.message
    assert (repo / PAGE).read_bytes() == OLD_PAGE and fake.calls() == []
    # Correcting the CSS is enough: the Markdown does not have to change.
    write_css(repo, OWN_CSS)
    assert html_worker.ensure(target(repo), time.monotonic() + 20).status == "saved"


def test_css_that_is_not_text_is_refused(repo, fake):
    write_css(repo, "")
    (repo / CSS).write_bytes(b"\xff\xfe")

    assert "not UTF-8" in html_worker.author(target(repo)).message


@pytest.mark.parametrize(
    "css",
    [
        "p { background: url(data:image/png;base64,AAAA) }\n",
        'p { background: url( "data:image/svg+xml,%3Csvg/%3E" ) }\n',
        "/* url(a.png) @import */\np {}\n",
        "p { background: image-set(url(data:,a) type('image/png') 1x) }\n",
        '@font-face { src: local("a") }\n',
    ],
)
def test_self_contained_css_is_embedded(repo, fake, css):
    assert css_problems(css) == ()
    write_css(repo, css)

    assert css in create(repo)
    assert result_of(repo)["decision"] == "allow"


def test_css_is_read_as_a_browser_reads_it():
    assert checked_css(b"\xef\xbb\xbfp {}\r\nq {}\r") == "p {}\nq {}\n"


# ---------------------------------------------------------------------------
# Taking the part out


def test_only_the_automatic_part_is_taken_out(repo, fake):
    page = create(repo)
    linked = as_linked(page)

    assert split_page(page.encode()) == split_page(linked.encode())
    rest = split_page(page.encode()).rest
    assert "<style" not in rest and "sdd-source-digest" not in rest and "sdd:auto" not in rest
    assert rest.split("<body")[1] == page.split("<body")[1]
    # Look-alikes in the body are content.
    odd = page.replace("</main>", "<!-- sdd:auto-start --><style>x</style></main>")
    assert "<!-- sdd:auto-start --><style>x</style></main>" in split_page(odd.encode()).rest


@pytest.mark.parametrize("page", [b"\xff", b"<p>no head</p>", b"<head><style>p {}"])
def test_a_page_without_a_readable_head_is_an_error(page):
    with pytest.raises(html_finish.PageError):
        split_page(page)
