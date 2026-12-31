"""The automatic part of a page: embedding, checking, restyling, finishing."""

from __future__ import annotations

import json
import re
import time

import pytest

from gitutil import git
from sddlib import html_auto_state, html_finish, html_worker
from sddlib.html_docs import main as html_docs
from sddlib.html_finish import checked_css, css_problems, split_page
from sddlib.html_policy import canonical_receipt_path, parse_html, validate_html
from test_html_worker import (  # noqa: F401 - fixtures
    OLD_PAGE, PAGE, PROBLEM, SOURCE, SPEC, fake, repo, scratch, target,
)
from test_html_worker_hook import ask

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


# ---------------------------------------------------------------------------
# html-docs restyle


@pytest.fixture
def run(repo, capsys, monkeypatch):
    """Run ``html-docs`` in the repository: its exit code and its JSON."""

    monkeypatch.chdir(repo)

    def call(*arguments: str) -> tuple[int, dict]:
        capsys.readouterr()
        code = html_docs(list(arguments))
        return code, json.loads(capsys.readouterr().out)

    return call


def commit(root, *paths: str) -> None:
    git(root, "add", *(paths or (".",)))
    git(root, "commit", "-m", "change")


def digest_of(page: str) -> str:
    return re.search(r'sdd-source-digest" content="([^"]*)"', page)[1]


def rest_of(page: str) -> str:
    return split_page(page.encode()).rest


@pytest.mark.parametrize("form", ["linked", "older-css"])
def test_restyle_changes_only_the_css_and_the_policy(repo, fake, run, form):
    old = create(repo)
    if form == "linked":
        old = as_linked(old)
        (repo / PAGE).write_text(old, encoding="utf-8")
    write_css(repo, OWN_CSS)
    fake.plan()

    code, result = run("restyle", SPEC)

    new = (repo / PAGE).read_text(encoding="utf-8")
    assert code == 0 and result["changed"] == [PAGE] and "automatically" in result["message"]
    assert OWN_CSS in new and "<link" not in new
    assert rest_of(new) == rest_of(old) and digest_of(new) == digest_of(old)
    assert fake.calls() == []
    assert result_of(repo)["decision"] == "allow" and result_of(repo)["warnings"] == []
    assert run("restyle", "--all")[1]["unchanged"] == [PAGE]


def test_a_page_older_than_its_markdown_stays_older(repo, fake, run, monkeypatch):
    old = create(repo)
    monkeypatch.delenv("CLAUDECODE")
    (repo / SPEC).write_text(SOURCE + "\n追記。\n")
    write_css(repo, OWN_CSS)

    assert run("restyle", "--all")[0] == 0

    assert digest_of((repo / PAGE).read_text(encoding="utf-8")) == digest_of(old)
    code, result = run("check", "--paths", SPEC, PAGE)
    assert code == 1 and "digest-mismatch" in codes(result)


def test_restyle_works_where_auto_authoring_is_disabled(repo, fake, run):
    create(repo)
    html_auto_state.disable(repo)
    write_css(repo, OWN_CSS)

    assert run("restyle", "--all")[1]["changed"] == [PAGE]


def test_restyle_all_leaves_what_it_cannot_change_and_goes_on(repo, fake, run):
    page = create(repo)
    folder = repo / "docs/sdd/specs"
    pages = {
        "a-good": page.encode(),
        "b-receipt": page.encode(),
        "c-no-digest": re.sub(r'<meta name="sdd-source-digest"[^>]*>\n', "", page).encode(),
        "d-two-digests": page.replace("<title>", f'<meta name="sdd-source-digest" content="{digest_of(page)}"><title>').encode(),
        "e-bytes": b"\xff" + page.encode(),
        "f-good": page.encode(),
    }
    for name, content in pages.items():
        (folder / f"{name}.html").write_bytes(content)
    receipt = repo / canonical_receipt_path("docs/sdd/specs/b-receipt.md")
    receipt.parent.mkdir(parents=True)
    receipt.write_text("{}")
    write_css(repo, OWN_CSS)

    code, result = run("restyle", "--all")

    assert code == 1 and result["decision"] == "deny"
    assert result["changed"] == [f"docs/sdd/specs/{n}.html" for n in ("a-good", "f-good", "sample")]
    assert [item["path"] for item in result["excluded"]] == ["docs/sdd/specs/b-receipt.html"]
    assert [item["path"] for item in result["failed"]] == [
        f"docs/sdd/specs/{n}.html" for n in ("c-no-digest", "d-two-digests", "e-bytes")
    ]
    for item in result["excluded"] + result["failed"]:
        assert item["path"] in result["message"] and item["reason"] in result["message"]
        name = item["path"].split("/")[-1][:-5]
        assert (folder / f"{name}.html").read_bytes() == pages[name]
    for name in ("c-no-digest", "d-two-digests", "e-bytes"):
        (folder / f"{name}.html").unlink()
    code, result = run("restyle", "--all")
    assert code == 0 and [item["path"] for item in result["excluded"]] == ["docs/sdd/specs/b-receipt.html"]


@pytest.mark.parametrize("arguments", [[], ["--all", SPEC], ["--other"], ["README.md"]])
def test_restyle_rejects_other_arguments(repo, fake, run, arguments):
    assert run("restyle", *arguments)[0] == 2


@pytest.mark.parametrize("name", BAD_CSS)
def test_css_that_cannot_be_embedded_changes_no_page(repo, fake, run, name):
    page = create(repo)
    css, line, reason = BAD_CSS[name]
    write_css(repo, css)

    code, result = run("restyle", "--all")

    assert code == 2 and line in result["message"] and reason in result["message"]
    assert (repo / PAGE).read_text(encoding="utf-8") == page


DAMAGE = {
    "no-style": lambda p: re.sub(r"<style>.*?</style>\n", "", p, flags=re.DOTALL),
    "other-css": lambda p: p.replace("Marker", "Other"),
    "no-start": lambda p: re.sub(r"<!-- sdd:auto-start.*?-->\n", "", p, flags=re.DOTALL),
    "no-end": lambda p: re.sub(r"<!-- sdd:auto-end.*?-->\n", "", p),
    "no-policy": lambda p: re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>\n', "", p),
    "twice": lambda p: p.replace("</head>", "<style>p {}</style></head>"),
}


@pytest.mark.parametrize("name", DAMAGE)
def test_restyle_repairs_the_automatic_part_once(repo, fake, run, name):
    write_css(repo, OWN_CSS)
    page = create(repo)
    damaged = DAMAGE[name](page)
    assert damaged != page
    (repo / PAGE).write_text(damaged, encoding="utf-8")

    assert run("restyle", SPEC)[1]["changed"] == [PAGE]
    assert (repo / PAGE).read_text(encoding="utf-8") == page
    assert run("restyle", SPEC)[1]["unchanged"] == [PAGE]
    assert (repo / PAGE).read_text(encoding="utf-8") == page


def test_a_page_changed_meanwhile_is_kept(repo, fake, run, monkeypatch):
    create(repo)
    write_css(repo, OWN_CSS)
    replace = html_finish.replace_page

    def meddle(companion, page, check):
        companion.write_text("newer", encoding="utf-8")
        replace(companion, page, check)

    monkeypatch.setattr(html_finish, "replace_page", meddle)

    code, result = run("restyle", SPEC)

    assert code == 1 and "changed meanwhile" in result["failed"][0]["reason"]
    assert (repo / PAGE).read_text(encoding="utf-8") == "newer"
    assert not list((repo / PAGE).parent.glob("*.tmp")) and not list((repo / PAGE).parent.glob(".*"))


def test_a_failed_replacement_keeps_the_page(repo, fake, run, monkeypatch):
    page = create(repo)
    write_css(repo, OWN_CSS)

    def broken(*_):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(html_finish.os, "replace", broken)

    code, result = run("restyle", SPEC)

    assert code == 1 and "No space left" in result["failed"][0]["reason"]
    assert (repo / PAGE).read_text(encoding="utf-8") == page
    assert not list((repo / PAGE).parent.glob(".*"))


# ---------------------------------------------------------------------------
# Commits


def test_older_css_does_not_stop_a_commit(repo, fake, run):
    commit(repo)
    base = git(repo, "rev-parse", "HEAD").strip()
    create(repo)
    (repo / SPEC).write_text(SOURCE + "\n追記。\n")
    create(repo)
    write_css(repo, OWN_CSS)
    git(repo, "add", SPEC, PAGE, CSS)

    assert run("check", "--staged")[0] == 0
    assert ask(repo) is None
    commit(repo, SPEC, PAGE, CSS)
    assert run("check", "--base", base)[0] == 0
    code, result = run("check", "--paths", SPEC, PAGE)
    assert code == 0 and "html-docs restyle" in result["warnings"][0]["message"]


@pytest.mark.parametrize("form", ["linked", "older-css"])
def test_a_restyled_page_can_be_committed_alone(repo, fake, run, form):
    page = create(repo)
    if form == "linked":
        (repo / PAGE).write_text(as_linked(page), encoding="utf-8")
    commit(repo)
    base = git(repo, "rev-parse", "HEAD").strip()
    write_css(repo, OWN_CSS)
    run("restyle", "--all")
    git(repo, "add", PAGE)

    assert run("check", "--staged")[0] == 0
    assert ask(repo) is None
    commit(repo, PAGE)
    assert run("check", "--base", base)[0] == 0


AUTHORED = {
    "text": lambda p: p.replace("受け取る", "受け取り", 1),
    "title": lambda p: p.replace("<title>保存", "<title>別の", 1),
    "digest": lambda p: p.replace(digest_of(p), "sha256:" + "0" * 64),
}


@pytest.mark.parametrize("name", AUTHORED)
def test_an_authored_change_cannot_be_committed_alone(repo, fake, run, name):
    create(repo)
    commit(repo)
    base = git(repo, "rev-parse", "HEAD").strip()
    write_css(repo, OWN_CSS)
    run("restyle", "--all")
    page = (repo / PAGE).read_text(encoding="utf-8")
    assert AUTHORED[name](page) != page
    (repo / PAGE).write_text(AUTHORED[name](page), encoding="utf-8")
    git(repo, "add", PAGE)

    code, result = run("check", "--staged")
    assert code == 1 and "html-only" in codes(result)
    assert "restore --staged" in ask(repo)
    git(repo, "commit", "-m", "by hand")
    assert "html-only" in codes(run("check", "--base", base)[1])


def test_an_unsafe_automatic_part_or_a_receipt_keeps_the_old_rule(repo, fake, run):
    write_css(repo, OWN_CSS)
    page = create(repo)
    commit(repo)
    (repo / PAGE).write_text(page.replace("Marker", "Other"), encoding="utf-8")
    git(repo, "add", PAGE)
    assert "csp" in codes(run("check", "--staged")[1])

    write_css(repo, "p {}\n")
    run("restyle", "--all")
    receipt = repo / canonical_receipt_path(SPEC)
    receipt.parent.mkdir(parents=True)
    receipt.write_text("{}")
    git(repo, "add", PAGE, str(receipt))
    assert "html-only" in codes(run("check", "--staged")[1])


def test_the_first_page_still_needs_its_markdown(repo, fake, run):
    commit(repo, SPEC)
    create(repo)
    git(repo, "add", PAGE)

    assert "html-only" in codes(run("check", "--staged")[1])


def test_the_hook_does_not_ask_to_unstage_a_restyled_page(repo, fake, run):
    """Another document stops the commit; the restyled page is not the reason."""

    other = "docs/sdd/specs/other"
    (repo / f"{other}.md").write_text(SOURCE)
    create(repo)
    assert html_worker.author(target(repo, f"{other}.md")).status == "saved"
    commit(repo)
    write_css(repo, OWN_CSS)
    run("restyle", "--all")
    page = (repo / f"{other}.html").read_text(encoding="utf-8")
    (repo / f"{other}.html").write_text(AUTHORED["text"](page), encoding="utf-8")
    git(repo, "add", ".")

    [line] = [line for line in ask(repo).splitlines() if "restore --staged" in line]
    assert f"{other}.html" in line and PAGE not in line
