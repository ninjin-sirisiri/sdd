"""The automatic part of a page: embedding, checking, restyling, finishing."""

from __future__ import annotations

import json
import re
import time

import pytest

from gitutil import git
from sddlib import html_auto_state, html_finish, html_worker
from sddlib.html_docs import expected_headings, main as html_docs
from sddlib.html_finish import checked_css, css_problems, split_page
from sddlib.html_policy import (
    canonical_receipt_path,
    parse_digest_metadata,
    parse_html,
    resolve_target,
    validate_html,
)
from test_html_worker import (  # noqa: F401 - fixtures
    OLD_PAGE, PAGE, PROBLEM, SOURCE, SPEC, fake, repo, scratch, target,
)
from test_html_worker_hook import ask, html_docs_hook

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


# ---------------------------------------------------------------------------
# html-docs finish: where the working AI writes the body


@pytest.fixture
def manual(repo):
    html_auto_state.disable(repo)
    return repo


def hooked(root, event: str, tool: str, path: str, **tool_input) -> tuple[bool, str]:
    """Whether the edit hook allows a tool call, and what it says."""

    result = html_docs_hook.handle_payload({
        "hook_event_name": event, "cwd": str(root), "tool_name": tool,
        "tool_input": {"file_path": str(root / path), **tool_input},
    })["hookSpecificOutput"]
    denied = result.get("permissionDecision") == "deny"
    return not denied, result.get("permissionDecisionReason") or result["additionalContext"]


def save_body(root, body: str, path: str = PAGE) -> str:
    """Save as the AI does, through the hooks; returns what it is told after."""

    allowed, reason = hooked(root, "PreToolUse", "Write", path, content=body)
    assert allowed, reason
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(body, encoding="utf-8")
    return hooked(root, "PostToolUse", "Write", path, content=body)[1]


BODY = """\
<h1>保存の設計</h1>
<p>保存の流れを決める。</p>
<ul><li>受け取る。</li><li>検査して保存する。</li></ul>
<section><h2>背景</h2>
<p>上限は 12 件。</p></section>
"""


def finished(root, run, body: str = BODY) -> str:
    save_body(root, body)
    code, result = run("finish", SPEC)
    assert code == 0, result["message"]
    return (root / PAGE).read_text(encoding="utf-8")


DOCUMENTS = {
    "docs/sdd/specs/kinds.md": (
        "# A & B の設計\n\n本文です。\n\n## 目的\n\n一つ目。\n\n### `code` を使う？\n\n中身。\n\n## 目的\n\n二つ目。\n",
        "<h1>A &amp; B の設計</h1><p>本文です。</p><section><h2>目的</h2><p>一つ目。</p>"
        "<h3><code>code</code> を使う？</h3><p>中身。</p></section>"
        "<section><h2>目的</h2><p>二つ目。</p></section>",
    ),
    "docs/sdd/plans/kinds.md": (
        "# The plan\n\n## Constraints\n\nOne of the limits.\n\n## Task 1: Do it\n\nThe work.\n",
        "<h1>The plan</h1><section><h2>Constraints</h2><p>One of the limits.</p></section>"
        '<article data-task-number="1"><h2>Task 1: Do it</h2><p>The work.</p></article>',
    ),
    "docs/adr/0001-kinds.md": (
        "# Content\n\nWe use the queue.\n",
        "<article><h1>Content</h1><p>We use the queue.</p></article>",
    ),
    "CONTEXT.md": (
        "# 用語集\n\n## 注文\n\n**注文**\n\n客の依頼です。\n",
        "<h1>用語集</h1><section><h2>注文</h2><dl><dt>注文</dt><dd>客の依頼です。</dd></dl></section>",
    ),
}


@pytest.mark.parametrize("whole", [False, True], ids=["body-only", "whole-page"])
@pytest.mark.parametrize("path", DOCUMENTS)
def test_finish_adds_everything_around_the_body(manual, run, path, whole):
    markdown, body = DOCUMENTS[path]
    companion = path[:-3] + ".html"
    (manual / path).parent.mkdir(parents=True, exist_ok=True)
    (manual / path).write_text(markdown, encoding="utf-8")
    if whole:  # with a frame of its own, which must not appear twice
        body = (
            "<!DOCTYPE html><html><head><title>x</title></head><body>"
            '<a class="skip-link" href="#main">Skip</a><header><p>doc</p></header>'
            f'<nav aria-label="Contents"><a href="#x">x</a></nav>{body}</body></html>'
        )

    told = save_body(manual, body, companion)
    code, result = run("finish", path)

    assert "html-docs finish" in told and "automatically" in told
    assert code == 0, result["message"]
    page = (manual / companion).read_text(encoding="utf-8")
    nodes = parse_html(page).nodes
    tags = [node.tag for node in nodes]
    for tag in ("html", "head", "title", "body", "main", "header", "style"):
        assert tags.count(tag) == 1, tag
    assert "link" not in tags and page.count("skip-link") - page.count(".skip-link") == 1
    assert page.count('charset="utf-8"') == page.count('name="viewport"') == 1
    assert html_finish.pack_stylesheet().decode() in page
    ids = [dict(node.attrs)["id"] for node in nodes if re.fullmatch("h[1-6]", node.tag)]
    assert ids == [item["id"] for item in expected_headings(markdown)]
    outlined = [item for item in expected_headings(markdown) if item["level"] in (2, 3)]
    assert tags.count("aside") == (1 if outlined else 0)
    for item in outlined:
        assert f'<a href="#{item["id"]}">' in page
    code, result = run("check", "--paths", path, companion)
    assert code == 0 and result["warnings"] == []
    assert run("finish", path)[1]["changed"] is False
    assert (manual / companion).read_text(encoding="utf-8") == page


def test_a_stale_body_gets_no_digest_and_every_problem(manual, run):
    (manual / SPEC).write_text(SOURCE.replace("受け取る。", "受け付ける。").replace("## 背景", "## 前提"))
    save_body(manual, BODY)

    code, result = run("finish", SPEC)

    assert code == 1 and (manual / PAGE).read_text(encoding="utf-8") == BODY
    assert any("Heading 2 does not preserve" in problem for problem in result["problems"])
    assert any("source-text mismatch" in problem for problem in result["problems"])
    assert len(result["problems"]) == 2
    assert all(problem in result["message"] for problem in result["problems"])


def test_an_added_or_removed_heading_is_a_problem(manual, run):
    for body in (BODY + "<section><h2>余分</h2></section>", BODY.replace("<h2>背景</h2>", "")):
        save_body(manual, body)
        code, result = run("finish", SPEC)
        assert code == 1 and any("Heading count" in problem for problem in result["problems"])
        assert (manual / PAGE).read_text(encoding="utf-8") == body


def test_broken_markup_is_a_problem(manual, run):
    save_body(manual, BODY + "<p>")

    code, result = run("finish", SPEC)

    assert code == 1 and any("closing tag" in p or "unclosed" in p for p in result["problems"])
    assert (manual / PAGE).read_text(encoding="utf-8") == BODY + "<p>"


def test_a_page_with_main_keeps_its_body(manual, run):
    page = finished(manual, run)
    (manual / SPEC).write_text(SOURCE.replace("## 背景", "## 前提"))
    changed = page.replace('<h2 id="背景">背景</h2>', '<h2 class="own">前提</h2>')
    (manual / PAGE).write_text(changed, encoding="utf-8")

    assert run("finish", SPEC)[0] == 0

    new = (manual / PAGE).read_text(encoding="utf-8")
    assert '<h2 class="own" id="前提">前提</h2>' in new and '<a href="#前提">前提</a>' in new
    assert "背景" not in new and new.count("<aside") == new.count("<main") == 1
    # Without an outline, one is added.
    (manual / PAGE).write_text(re.sub(r"<aside.*?</aside>\n", "", new, flags=re.DOTALL).replace(
        "sdd-source-digest", "other"), encoding="utf-8")
    assert run("finish", SPEC)[0] == 0
    assert (manual / PAGE).read_text(encoding="utf-8").count('<a href="#前提">') == 1


def test_an_authored_page_keeps_its_ids_and_contract(repo, fake, run):
    page = create(repo)
    html_auto_state.disable(repo)
    write_css(repo, OWN_CSS)

    assert run("finish", SPEC)[0] == 0

    new = (repo / PAGE).read_text(encoding="utf-8")
    assert OWN_CSS in new and rest_of(new) == rest_of(page)


def test_a_body_can_be_saved_but_not_committed(manual, run):
    git(manual, "add", SPEC)
    save_body(manual, BODY.replace("12", "11"))
    allowed, reason = hooked(manual, "PreToolUse", "Edit", PAGE, old_string="11", new_string="12")
    assert allowed, reason
    (manual / PAGE).write_text(BODY, encoding="utf-8")
    git(manual, "add", PAGE)

    code, result = run("check", "--staged")
    assert code == 1 and "html-docs finish" in result["message"]

    assert run("finish", SPEC)[0] == 0
    git(manual, "add", PAGE)
    assert run("check", "--staged")[0] == 0
    (manual / SPEC).write_text(SOURCE + "\n追記。\n")  # now the page is older
    git(manual, "add", SPEC)
    assert "digest-mismatch" in codes(run("check", "--staged")[1])


@pytest.mark.parametrize("meta", [
    '<meta name="sdd-source-digest" content="sha256:12">',
    ('<meta name="sdd-source-digest" content="sha256:' + "0" * 64 + '">') * 2,
])
def test_a_damaged_digest_cannot_be_saved(manual, meta):
    assert not hooked(manual, "PreToolUse", "Write", PAGE, content=meta + BODY)[0]


def test_the_working_ai_never_writes_html_with_auto_authoring(repo, fake, run):
    page = create(repo)
    (repo / SPEC).write_text(SOURCE + "\n追記。\n")
    for tool, tool_input in (
        ("Write", {"content": BODY}),
        ("Edit", {"old_string": "12", "new_string": "13"}),
        ("MultiEdit", {"edits": [{"old_string": "12", "new_string": "13"}]}),
    ):
        allowed, reason = hooked(repo, "PreToolUse", tool, PAGE, **tool_input)
        assert not allowed and "created automatically" in reason

    code, result = run("finish", SPEC)

    assert code == 2 and "created automatically" in result["message"]
    assert (repo / PAGE).read_text(encoding="utf-8") == page


def test_an_unreadable_setting_stops_finish(manual, run):
    save_body(manual, BODY)
    (manual / ".git/sdd-html-auto.json").write_text("{")

    code, result = run("finish", SPEC)

    assert code == 2 and "cannot be read" in result["message"]
    assert (manual / PAGE).read_text(encoding="utf-8") == BODY


def test_finish_reports_what_it_added(manual, run):
    save_body(manual, BODY)

    message = run("finish", SPEC)[1]["message"]

    for part in ("the CSS", "the source digest", "the security policy", "the heading ids",
                 "the outline", "automatically", "do not edit or remove"):
        assert part in message


REMOVED = {**DAMAGE, "no-digest": lambda p: re.sub(r'<meta name="sdd-source-digest"[^>]*>\n', "", p)}


@pytest.mark.parametrize("name", REMOVED)
def test_finish_repairs_the_automatic_part_once(manual, run, name):
    write_css(manual, OWN_CSS)
    page = finished(manual, run)
    damaged = REMOVED[name](page)
    assert damaged != page
    (manual / PAGE).write_text(damaged, encoding="utf-8")

    for changed in (True, False):
        assert run("finish", SPEC)[1]["changed"] is changed
        assert (manual / PAGE).read_text(encoding="utf-8") == page


LINES_CSS = ":root {\n  --a: 1;\n}\n\nbody {\n  font-family: Marker, serif;\n}\n"


def part_lines(page):
    lines = page.splitlines(keepends=True)
    first = next(i for i, line in enumerate(lines) if "sdd:auto-start" in line and "<!--" in line)
    last = next(i for i, line in enumerate(lines) if line.startswith("<!-- sdd:auto-end"))
    return lines, first, last + 1


def test_finish_restores_a_page_whatever_lines_of_the_automatic_part_are_lost(manual, run):
    write_css(manual, LINES_CSS)
    page = finished(manual, run)
    lines, first, last = part_lines(page)
    assert last - first > 15

    for start in range(first, last):
        for stop in range(start + 1, last + 1):
            (manual / PAGE).write_text("".join(lines[:start] + lines[stop:]), encoding="utf-8")
            result = html_finish.finish(resolve_target(manual, SPEC), html_finish.load_css(manual))
            assert result.changed, (lines[start:stop], result.problems)
            assert (manual / PAGE).read_text(encoding="utf-8") == page, lines[start:stop]


def test_restyle_restores_the_page_while_its_digest_is_left(repo, fake, run):
    write_css(repo, LINES_CSS)
    page = create(repo)
    lines, first, last = part_lines(page)
    digest = parse_digest_metadata(page.encode()).digest
    repaired = 0

    for start in range(first, last):
        for stop in range(start + 1, last + 1):
            damaged = "".join(lines[:start] + lines[stop:])
            (repo / PAGE).write_text(damaged, encoding="utf-8")
            if parse_digest_metadata(damaged.encode()).digest != digest:
                continue
            assert html_finish.restyle(resolve_target(repo, SPEC), html_finish.load_css(repo))
            assert (repo / PAGE).read_text(encoding="utf-8") == page, lines[start:stop]
            repaired += 1
    assert repaired > 50


@pytest.mark.parametrize("name", ["head", "no-head-end"])
def test_text_that_is_not_from_sdd_is_not_taken_for_a_leftover(repo, fake, run, name):
    page = create(repo)
    if name == "head":
        page = page.replace("<!-- sdd:auto-start", "Author text\n<!-- sdd:auto-start", 1)
    else:
        page = page.replace("</head>\n", "<p>Author text</p>\n", 1)

    assert html_finish.without_leftovers(page.encode()) == page.encode()


@pytest.mark.parametrize("arguments", [[], [SPEC, SPEC], [PAGE], ["README.md"]])
def test_finish_rejects_other_arguments(manual, run, arguments):
    assert run("finish", *arguments)[0] == 2


@pytest.mark.parametrize("name", BAD_CSS)
def test_finish_does_not_embed_bad_css(manual, run, name):
    css, line, reason = BAD_CSS[name]
    save_body(manual, BODY)
    write_css(manual, css)

    code, result = run("finish", SPEC)

    assert code == 2 and line in result["message"] and reason in result["message"]
    assert (manual / PAGE).read_text(encoding="utf-8") == BODY


@pytest.mark.parametrize("path", [SPEC, PAGE])
def test_finish_keeps_what_changed_meanwhile(manual, run, monkeypatch, path):
    save_body(manual, BODY)
    replace = html_finish.replace_page

    def meddle(companion, page, check):
        (manual / path).write_text("newer", encoding="utf-8")
        replace(companion, page, check)

    monkeypatch.setattr(html_finish, "replace_page", meddle)

    code, result = run("finish", SPEC)

    assert code == 1 and "changed meanwhile" in result["message"]
    assert (manual / PAGE).read_text(encoding="utf-8") == ("newer" if path == PAGE else BODY)
    assert not list((manual / PAGE).parent.glob(".*"))


def test_finish_keeps_the_page_when_it_cannot_be_replaced(manual, run, monkeypatch):
    save_body(manual, BODY)

    def broken(*_):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(html_finish.os, "replace", broken)

    code, result = run("finish", SPEC)

    assert code == 1 and "No space left" in result["message"]
    assert (manual / PAGE).read_text(encoding="utf-8") == BODY


# ---------------------------------------------------------------------------
# Pages that still link to their CSS


@pytest.mark.parametrize("auto", [True, False], ids=["auto", "manual"])
def test_a_changed_document_needs_the_embedded_form(repo, fake, run, auto):
    commit(repo)
    base = git(repo, "rev-parse", "HEAD").strip()
    linked = as_linked(create(repo))
    if not auto:
        html_auto_state.disable(repo)
    (repo / PAGE).write_text(linked, encoding="utf-8")
    code, result = run("check", "--paths", SPEC, PAGE)
    assert code == 0 and [w["code"] for w in result["warnings"]] == ["stylesheet-linked"]
    (repo / SPEC).write_text(SOURCE + "\n")
    old, new = digest_of(linked), html_finish.hashlib.sha256((SOURCE + "\n").encode()).hexdigest()
    (repo / PAGE).write_text(linked.replace(old, f"sha256:{new}"), encoding="utf-8")
    git(repo, "add", ".")

    code, result = run("check", "--staged")

    assert code == 1 and codes(result) == {"stylesheet-linked"}
    assert "html-docs restyle" in result["message"]
    assert ("html-docs finish" in result["message"]) is not auto
    git(repo, "commit", "-m", "by hand")
    assert codes(run("check", "--base", base)[1]) == {"stylesheet-linked"}


def test_an_unchanged_or_moved_linked_document_does_not_block(repo, fake, run):
    (repo / PAGE).write_text(as_linked(create(repo)), encoding="utf-8")
    commit(repo)
    base = git(repo, "rev-parse", "HEAD").strip()
    other = "docs/sdd/specs/other"
    (repo / f"{other}.md").write_text(SOURCE)
    assert html_worker.author(target(repo, f"{other}.md")).status == "saved"
    git(repo, "add", ".")
    assert run("check", "--staged")[0] == 0
    commit(repo)
    assert run("check", "--base", base)[0] == 0

    for suffix in (".md", ".html"):
        git(repo, "mv", SPEC[:-3] + suffix, f"docs/sdd/specs/moved{suffix}")
    assert run("check", "--staged")[0] == 0
