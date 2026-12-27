"""The local mockup server, the self-containment check, and where drafts are kept."""

import ast
import http.client
import json
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys
import time

import pytest

from gitutil import git, init_repo
from sddlib import design_mockup

ROOT = Path(__file__).resolve().parents[1]
COMMAND = ROOT / "scripts" / "design-mockup"
SECRET = "SECRET-MARKER-7f3a"
POLICY = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; sandbox"


def run(repo, *args):
    return subprocess.run(
        [sys.executable, str(COMMAND), *map(str, args)],
        cwd=repo, text=True, capture_output=True, timeout=20,
    )


def page(text):
    return f'<!DOCTYPE html><html lang="ja"><meta charset="utf-8"><title>x</title><p>{text}</p></html>'


def request(port, path, method="GET", host=None, headers=None, address="127.0.0.1"):
    connection = http.client.HTTPConnection(address, port, timeout=5)
    try:
        connection.putrequest(method, path, skip_host=True)
        connection.putheader("Host", host or f"127.0.0.1:{port}")
        for name, value in (headers or {}).items():
            connection.putheader(name, value)
        connection.endheaders()
        response = connection.getresponse()
        return response.status, response.headers, response.read().decode()
    finally:
        connection.close()


def version(port):
    return json.loads(request(port, "/version")[2])


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    path.mkdir()
    init_repo(path)
    return path


@pytest.fixture
def start(repo):
    processes = []

    def launch(topic="login", *options):
        process = subprocess.Popen(
            [sys.executable, str(COMMAND), "start", topic, *map(str, options)],
            cwd=repo, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        processes.append(process)
        line = process.stdout.readline()
        assert line, process.stderr.read()
        info = json.loads(line)
        info["port"] = int(info["url"].rsplit(":", 1)[1].rstrip("/"))
        info["directory"] = Path(info["directory"])
        info["process"] = process
        return info

    yield launch
    for process in processes:
        if process.poll() is None:
            process.kill()
        process.communicate(timeout=10)


# --- drafts -------------------------------------------------------------------


def test_prepared_drafts_stay_out_of_git_without_an_ignore_rule(repo):
    result = run(repo, "prepare", "login")
    assert result.returncode == 0, result.stderr
    directory = Path(result.stdout.strip())
    assert directory == repo / ".sdd" / "mockups" / "login"
    (directory / "a.html").write_text(page("A"), encoding="utf-8")
    (repo / "kept.txt").write_text("x", encoding="utf-8")
    git(repo, "add", "-A")
    assert git(repo, "ls-files").split() == ["kept.txt"]


@pytest.mark.parametrize("topic", ["..", "a/b", "../x", "A", "", "a--b", "-a", "a_b", "a\n"])
def test_a_topic_that_is_not_a_plain_name_is_refused(repo, topic):
    for command in ("prepare", "start", "stop"):
        assert run(repo, command, "--", topic).returncode == 2
    assert not (repo / ".sdd").exists()


@pytest.mark.parametrize("linked", [".sdd", ".sdd/mockups", ".sdd/mockups/login"])
def test_a_symlink_on_the_way_to_the_drafts_is_refused(repo, tmp_path, linked):
    outside = tmp_path / "outside"
    outside.mkdir()
    (repo / linked).parent.mkdir(parents=True, exist_ok=True)
    (repo / linked).symlink_to(outside)
    for command in ("prepare", "start", "stop"):
        result = run(repo, command, "login")
        assert result.returncode == 2 and "symbolic link" in result.stderr, command
    assert list(outside.iterdir()) == []


def test_outside_git_is_a_usage_error(tmp_path):
    result = run(tmp_path, "prepare", "login")
    assert result.returncode == 2 and "Git" in result.stderr


# --- serving ------------------------------------------------------------------


def test_a_new_mockup_replaces_the_old_one_at_the_same_url(start):
    server = start()
    port, directory = server["port"], server["directory"]
    assert version(port)["hasMockup"] is False
    assert request(port, "/mockup")[0] == 404
    (directory / "first.html").write_text(page("案その1"), encoding="utf-8")
    before = version(port)
    assert before["hasMockup"] is True
    status, headers, body = request(port, "/mockup")
    assert status == 200 and "案その1" in body
    assert headers["Content-Security-Policy"] == POLICY

    second = directory / "second.html"
    second.write_text(page("案その2"), encoding="utf-8")
    later = time.time_ns() + 1_000_000_000
    os.utime(second, ns=(later, later))
    assert version(port)["version"] != before["version"]
    assert "案その2" in request(port, "/mockup?v=x")[2]

    same = version(port)["version"]
    second.write_text(page("案その2を直した"), encoding="utf-8")
    assert version(port)["version"] != same
    assert start()["url"] == server["url"]


def test_the_page_polls_and_reloads_only_a_sandboxed_frame(start):
    status, headers, body = request(start()["port"], "/")
    assert status == 200
    assert 'fetch("/version"' in body and 'frame.src = "/mockup?v="' in body
    assert "setTimeout(poll, 1000)" in body
    assert "<iframe" in body and " sandbox " in body
    assert "表示を終了しました。会話に戻ってください" in body
    assert "NONCE" not in body
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]


def test_every_response_is_uncached_and_unsniffed(start):
    port = start()["port"]
    for path in ("/", "/mockup", "/version", "/none"):
        headers = request(port, path)[1]
        assert headers["Cache-Control"] == "no-store"
        assert headers["X-Content-Type-Options"] == "nosniff"


def test_only_this_computer_can_connect(start, repo):
    port = start()["port"]
    server = design_mockup.MockupServer(repo, 60)
    try:
        assert server.server_address[0] == "127.0.0.1"
    finally:
        server.server_close()
    for host in (f"evil.example:{port}", "127.0.0.1", f"127.0.0.1:{port + 1}", "evil.example"):
        for path in ("/", "/mockup", "/version"):
            assert request(port, path, host=host)[0] == 403
        assert request(port, "/stop", "POST", host=host)[0] == 403
    assert request(port, "/", host=f"localhost:{port}")[0] == 200


def test_another_address_of_this_machine_refuses_the_connection(start):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))  # chooses a source address; sends nothing
        except OSError:
            pytest.skip("no non-loopback IPv4 address")
        address = probe.getsockname()[0]
    if address.startswith("127.") or address == "0.0.0.0":
        pytest.skip("no non-loopback IPv4 address")
    port = start()["port"]
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection((address, port), timeout=5)


def test_nothing_but_the_mockup_is_returned(start, repo):
    server = start()
    port, directory = server["port"], server["directory"]
    (repo / "README.md").write_text(SECRET, encoding="utf-8")
    (directory / "notes.txt").write_text(SECRET, encoding="utf-8")
    (directory / "sub").mkdir()
    (directory / "sub" / "deep.html").write_text(SECRET, encoding="utf-8")
    (directory / "link.html").symlink_to(repo / "README.md")
    token = json.loads((directory / "server.json").read_text())["token"]
    paths = [
        "/", "/mockup", "/version", "/server.json", "/notes.txt", "/link.html", "/sub/deep.html",
        "/sub/", "/../../README.md", "/../../../README.md", "/%2e%2e/%2e%2e/README.md",
        "/%2e%2e/%2e%2e/%2e%2e/README.md", "/mockup/../notes.txt", "//README.md",
        str(repo / "README.md"), "/mockup?file=notes.txt",
    ]

    def leaks():
        for path in paths:
            body = request(port, path)[2]
            assert SECRET not in body and token not in body, path

    leaks()
    assert request(port, "/mockup")[0] == 404
    (directory / "a.html").write_text(page("A"), encoding="utf-8")
    leaks()
    assert "<p>A</p>" in request(port, "/mockup")[2]


def test_two_topics_get_their_own_free_ports(start, repo):
    first, second = start("login"), start("search")
    assert first["port"] != second["port"]
    assert version(first["port"]) and version(second["port"])
    help_text = run(repo, "start", "--help").stdout
    assert "--idle-seconds" in help_text and "--port" not in help_text


# --- stopping -----------------------------------------------------------------


def test_stop_ends_the_process_and_removes_its_state(start, repo):
    server = start()
    state = server["directory"] / "server.json"
    assert stat.S_IMODE(state.stat().st_mode) == 0o600
    assert request(server["port"], "/stop", "POST")[0] == 403
    assert request(server["port"], "/stop", "POST", headers={"X-Mockup-Token": "no"})[0] == 403
    result = run(repo, "stop", "login")
    assert result.returncode == 0 and "stopped" in result.stdout
    assert server["process"].wait(timeout=5) == 0
    assert not state.exists()
    again = run(repo, "stop", "login")
    assert again.returncode == 0 and "not running" in again.stdout


def test_a_terminated_server_removes_its_state(start):
    server = start()
    server["process"].terminate()
    assert server["process"].wait(timeout=5) == 0
    assert not (server["directory"] / "server.json").exists()


def test_a_stale_state_file_does_not_block_a_new_server(start, repo):
    server = start()
    server["process"].kill()
    server["process"].wait(timeout=5)
    assert (server["directory"] / "server.json").exists()
    assert version(start()["port"])
    assert run(repo, "stop", "login").returncode == 0


def test_an_unrelated_server_on_the_recorded_port_is_left_alone(start, repo):
    other = start("other")
    directory = Path(run(repo, "prepare", "login").stdout.strip())
    (directory / "server.json").write_text(
        json.dumps({"port": other["port"], "token": "t", "instance": "gone"}), encoding="utf-8"
    )
    assert "not running" in run(repo, "stop", "login").stdout
    assert other["process"].poll() is None


def exits_within(process, seconds):
    try:
        return process.wait(timeout=seconds) == 0
    except subprocess.TimeoutExpired:
        return False


def test_the_default_idle_limit_is_thirty_minutes():
    assert design_mockup.IDLE_SECONDS == 1800
    assert design_mockup._parser().parse_args(["start", "x"]).idle_seconds == 1800


def test_an_unused_server_stops_by_itself(start):
    server = start("login", "--idle-seconds", "1")
    assert exits_within(server["process"], 5)
    assert not (server["directory"] / "server.json").exists()


def test_an_open_page_that_only_polls_does_not_keep_the_server_running(start):
    server = start("login", "--idle-seconds", "1.5")
    deadline = time.monotonic() + 6
    while server["process"].poll() is None and time.monotonic() < deadline:
        try:
            version(server["port"])
        except (OSError, http.client.HTTPException):
            break
        time.sleep(0.1)
    assert exits_within(server["process"], 1)


@pytest.mark.parametrize("use", ["view", "save"])
def test_viewing_or_saving_a_mockup_extends_the_time(start, use):
    server = start("login", "--idle-seconds", "1.5")
    started = time.monotonic()
    count = 0
    while time.monotonic() - started < 3:
        if use == "view":
            request(server["port"], "/mockup")
        else:
            count += 1
            (server["directory"] / "a.html").write_text(page("x" * count), encoding="utf-8")
        assert server["process"].poll() is None
        time.sleep(0.2)
    assert exits_within(server["process"], 5)


@pytest.mark.parametrize("value", ["0", "-1", "inf", "nan", "x"])
def test_an_idle_limit_that_never_ends_is_refused(repo, value):
    assert run(repo, "start", "login", f"--idle-seconds={value}").returncode == 2


# --- self-contained mockups ---------------------------------------------------

SELF_CONTAINED = """<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><title>x</title>
<link rel="icon" href="data:,">
<style>.a { background: url("data:image/png;base64,AA=="); fill: url(#g) }</style></head>
<body><a href="#b">B</a><img src="data:image/png;base64,AA==" srcset="data:image/png;base64,AA== 2x" alt="url(x.png)">
<svg><linearGradient id="g"/><use href="#g"/><rect fill="url(#g)"/></svg>
<form><input><button>https://example.com/ @import</button></form></body></html>"""


def test_a_self_contained_mockup_passes(tmp_path):
    path = tmp_path / "a.html"
    path.write_text(SELF_CONTAINED, encoding="utf-8")
    result = run(tmp_path, "check", path)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "fragment",
    [
        '<img src="https://example.com/a.png">',
        '<img src="//example.com/a.png">',
        '<img src="a.png">',
        '<img src="/a.png">',
        '<img srcset="data:image/png;base64,AA== 1x,https://example.com/a.png 2x">',
        '<img srcset="data:image/png;base64,AA==, a.png 2x">',
        '<video poster="a.png"></video>',
        '<video src="a.mp4"></video>',
        '<link rel="stylesheet" href="a.css">',
        '<link rel="stylesheet" href="data:text/css,@import%20url(//example.com)">',
        '<link rel="preload" href="https://example.com/a.woff2">',
        '<object data="a.svg"></object>',
        '<embed src="data:text/html,x">',
        '<svg><image href="a.png"/></svg>',
        '<svg><use xlink:href="a.svg#x"/></svg>',
        '<svg><rect fill="url(a.svg#x)"/></svg>',
        '<svg><style>.a{fill:&#117;rl(a.svg)}</style></svg>',
        '<svg><set attributeName="href" to="https://example.com/a.png"/></svg>',
        "<style>.a{background:url(a.png)}</style>",
        "<style>.a{background:URL( 'https://example.com/a.png' )}</style>",
        "<style>.a{background:\\75 rl(a.png)}</style>",
        '<style>.a{background:image-set("a.png" 1x)}</style>',
        '<style>@import "a.css";</style>',
        "<style>.a{background:url(a.png)}",
        '<p style="background:url(a.png)">x</p>',
        '<meta http-equiv="Refresh" content="0;url=https://example.com/">',
        '<iframe srcdoc="x"></iframe>',
        '<base href="https://example.com/">',
        '<form action="https://example.com/"></form>',
        '<button formaction="/x">x</button>',
        '<a href="https://example.com/">x</a>',
        '<a href="javascript:alert(1)">x</a>',
        "<script>1</script>",
        '<p onclick="x()">x</p>',
    ],
)
def test_an_outside_reference_or_script_fails(tmp_path, fragment):
    path = tmp_path / "a.html"
    path.write_text(page("x").replace("</html>", "\n" + fragment + "</html>"), encoding="utf-8")
    result = run(tmp_path, "check", path)
    assert result.returncode == 1, fragment
    assert f"{path}:2:" in result.stderr


def test_check_refuses_what_is_not_readable_html(tmp_path):
    assert run(tmp_path, "check", tmp_path / "missing.html").returncode == 2
    (tmp_path / "text.html").write_text("plain", encoding="utf-8")
    assert run(tmp_path, "check", tmp_path / "text.html").returncode == 1


def test_only_the_standard_library_is_used():
    source = (ROOT / "scripts" / "sddlib" / "design_mockup.py").read_text(encoding="utf-8")
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            names.add(node.module.split(".")[0])
    assert names - set(sys.stdlib_module_names) == {"sddlib"}
    result = subprocess.run(
        [sys.executable, "-S", str(COMMAND), "--help"], capture_output=True, timeout=20
    )
    assert result.returncode == 0
