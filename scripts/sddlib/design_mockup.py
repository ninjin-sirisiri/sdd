"""Show design mockups to the person while a design is being discussed.

Mockups under discussion live in ``<checkout>/.sdd/mockups/<topic>/``, which Git
never sees. ``start`` serves the newest one to browsers on this computer only.

Exit codes: 0 done, 1 the mockup is not self-contained, 2 usage or state.
"""

from __future__ import annotations

import argparse
from html import unescape
from html.parser import HTMLParser
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socketserver
import stat
import subprocess
import sys
import threading
import time

from sddlib.cli import system_exit_code

HOST = "127.0.0.1"
IDLE_SECONDS = 1800
STATE_NAME = "server.json"
TOKEN_HEADER = "X-Mockup-Token"
TOPIC = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

MOCKUP_POLICY = (
    "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; sandbox"
)

SHELL = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>画面案</title>
<style>
html, body { margin: 0; height: 100%; }
body { font-family: system-ui, sans-serif; }
iframe { display: block; width: 100%; height: 100%; border: 0; }
p { margin: 0; padding: 2rem; text-align: center; }
[hidden] { display: none; }
</style>
</head>
<body>
<p id="message" role="status">画面案を待っています。</p>
<iframe id="mockup" title="画面案" sandbox hidden></iframe>
<script nonce="NONCE">
const frame = document.getElementById("mockup");
const message = document.getElementById("message");
let shown = null;
let failures = 0;
function say(text) {
  message.textContent = text;
  message.hidden = false;
  frame.hidden = true;
}
async function poll() {
  try {
    const response = await fetch("/version", { cache: "no-store" });
    if (!response.ok) throw new Error(String(response.status));
    const state = await response.json();
    failures = 0;
    if (!state.hasMockup) {
      shown = null;
      say("画面案を待っています。");
    } else if (state.version !== shown) {
      shown = state.version;
      frame.src = "/mockup?v=" + encodeURIComponent(shown);
      frame.hidden = false;
      message.hidden = true;
    }
  } catch (error) {
    failures += 1;
    if (failures >= 3) {
      say("表示を終了しました。会話に戻ってください");
      return;
    }
  }
  setTimeout(poll, 1000);
}
poll();
</script>
</body>
</html>
"""


class MockupError(Exception):
    """A usage or state problem to report to the caller."""


# --- where mockups live -------------------------------------------------------


def checkout_root(cwd: Path) -> Path:
    found = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True
    )
    if found.returncode != 0:
        raise MockupError("not inside a Git checkout")
    return Path(found.stdout.rstrip("\n"))


def topic_directory(checkout: Path, topic: str) -> Path:
    if not TOPIC.fullmatch(topic):
        raise MockupError(
            f"invalid topic {topic!r}: use lowercase letters, digits, and single hyphens"
        )
    directory = checkout / ".sdd" / "mockups" / topic
    # A link at any level would put drafts and server state outside the checkout.
    for path in (directory.parent.parent, directory.parent, directory):
        if path.is_symlink():
            raise MockupError(f"{path} is a symbolic link")
    return directory


def prepare(checkout: Path, topic: str) -> Path:
    directory = topic_directory(checkout, topic)
    directory.mkdir(parents=True, exist_ok=True)
    # Keeps drafts out of Git even where the checkout does not ignore .sdd/.
    ignore = directory.parent / ".gitignore"
    if ignore.is_symlink():
        raise MockupError(f"{ignore} is a symbolic link")
    if not ignore.exists() or ignore.read_text(encoding="utf-8") != "*\n":
        ignore.write_text("*\n", encoding="utf-8")
    return directory


def newest_mockup(directory: Path) -> tuple[Path, str] | None:
    """Return the newest regular ``*.html`` directly in directory, and its version."""
    found = []
    try:
        entries = list(os.scandir(directory))
    except OSError:
        return None
    for entry in entries:
        if not entry.name.endswith(".html"):
            continue
        try:
            info = entry.stat(follow_symlinks=False)
        except OSError:
            continue
        if stat.S_ISREG(info.st_mode):
            found.append((info.st_mtime_ns, entry.name, info.st_size))
    if not found:
        return None
    modified, name, size = max(found)
    return directory / name, f"{name}:{modified}:{size}"


def _read_regular(path: Path) -> bytes | None:
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        return None
    with os.fdopen(descriptor, "rb") as handle:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return None
        return handle.read()


# --- self-containment check ---------------------------------------------------

_URL_ATTRIBUTES = {
    "src", "href", "xlink:href", "poster", "background", "data",
    "action", "formaction", "manifest", "ping",
}
_CSS_ATTRIBUTES = {
    "style", "fill", "stroke", "filter", "clip-path", "mask", "cursor",
    "marker", "marker-start", "marker-mid", "marker-end",
}
_FORBIDDEN_TAGS = {"script", "iframe", "frame", "base", "embed"}
_CSS_URL = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))""", re.IGNORECASE)
_CSS_IMAGE_SET = re.compile(r"image-set\(((?:[^()]|\([^()]*\))*)", re.IGNORECASE)
_CSS_ESCAPE = re.compile(r"\\(?:([0-9a-fA-F]{1,6})\s?|(.))", re.DOTALL)


def _is_local(reference: str) -> bool:
    value = reference.strip()
    return not value or value.startswith("#") or value.lower().startswith("data:")


def _srcset_urls(value: str) -> list[str]:
    urls = []
    rest = value
    while rest := rest.lstrip(" \t\r\n\f,"):
        url = re.match(r"\S+", rest).group()
        rest = rest[len(url):]
        if url.endswith(","):
            url = url.rstrip(",")
        else:
            rest = rest.partition(",")[2]
        urls.append(url)
    return urls


def _css_problems(css: str) -> list[str]:
    def decode(match: re.Match) -> str:
        if match.group(1):
            code = int(match.group(1), 16)
            return chr(code) if 0 < code < 0x110000 else "\ufffd"
        return match.group(2)

    css = _CSS_ESCAPE.sub(decode, re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL))
    problems = []
    if re.search(r"@import\b", css, re.IGNORECASE):
        problems.append("CSS @import")
    for match in _CSS_URL.finditer(css):
        target = next(group for group in match.groups() if group is not None)
        if not _is_local(target):
            problems.append(f"CSS url({target.strip()[:80]})")
    for match in _CSS_IMAGE_SET.finditer(css):
        without_urls = re.sub(r"(?:url|type)\([^)]*\)", "", match.group(1), flags=re.IGNORECASE)
        for quoted in re.findall(r"""["']([^"']*)["']""", without_urls):
            if not _is_local(quoted):
                problems.append(f"CSS image-set({quoted[:80]})")
    return problems


class _Checker(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.problems: list[str] = []
        self.tags = 0
        self._style: list[str] | None = None
        self._style_at = (1, 0)

    def _report(self, message: str, at: tuple[int, int] | None = None) -> None:
        line, column = at or self.getpos()
        self.problems.append(f"{line}:{column + 1}: {message}")

    def _finish_style(self) -> None:
        if self._style is None:
            return
        css = "".join(self._style)
        # <style> inside SVG decodes character references; <style> in HTML does not.
        for problem in dict.fromkeys(_css_problems(css) + _css_problems(unescape(css))):
            self._report(problem, self._style_at)
        self._style = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags += 1
        self._finish_style()
        values = {name: value or "" for name, value in attrs}
        if tag in _FORBIDDEN_TAGS:
            self._report(f"<{tag}> is not allowed")
        if tag == "meta" and values.get("http-equiv", "").strip().lower() == "refresh":
            self._report('<meta http-equiv="refresh"> is not allowed')
        if tag == "link" and "stylesheet" in values.get("rel", "").lower().split():
            self._report("<link rel=stylesheet> is not allowed; put the CSS in <style>")
        if tag in {"animate", "set"} and values.get("attributename", "").lower().endswith("href"):
            self._report(f"<{tag}> must not animate a reference")
        for name, value in ((name, value or "") for name, value in attrs):
            if name.startswith("on"):
                self._report(f"script attribute {name} is not allowed")
            elif name in _URL_ATTRIBUTES and not _is_local(value):
                self._report(f"<{tag} {name}> refers to {value.strip()[:80]}")
            elif name in {"srcset", "imagesrcset"}:
                for url in _srcset_urls(value):
                    if not _is_local(url):
                        self._report(f"<{tag} {name}> refers to {url[:80]}")
            elif name in _CSS_ATTRIBUTES:
                for problem in _css_problems(value):
                    self._report(f"<{tag} {name}>: {problem}")
        if tag == "style":
            self._style = []
            self._style_at = self.getpos()

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        # HTML ignores the slash on <style/>, so keep collecting what follows it.

    def handle_endtag(self, tag: str) -> None:
        if tag == "style":
            self._finish_style()

    def handle_data(self, data: str) -> None:
        if self._style is not None:
            self._style.append(data)

    def close(self) -> None:
        super().close()
        self._finish_style()


def self_containment_problems(source: str) -> list[str]:
    checker = _Checker()
    checker.feed(source)
    checker.close()
    if not checker.tags:
        return ["1:1: the file has no HTML element"]
    return checker.problems


# --- server -------------------------------------------------------------------


class MockupServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, directory: Path, idle_seconds: float) -> None:
        super().__init__((HOST, 0), _Handler)
        self.directory = directory
        self.idle_seconds = idle_seconds
        self.token = secrets.token_urlsafe(32)
        self.instance = secrets.token_hex(8)
        self.last_use = time.monotonic()
        self._stopping = threading.Event()

    @property
    def port(self) -> int:
        return self.server_address[1]

    def server_bind(self) -> None:
        # HTTPServer.server_bind also does a reverse DNS lookup, which can stall.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = HOST, self.server_address[1]

    def used(self) -> None:
        self.last_use = time.monotonic()

    def request_stop(self) -> None:
        self._stopping.set()
        threading.Thread(target=self.shutdown, daemon=True).start()

    def watch(self) -> None:
        """Stop after idle_seconds without a page view or a new mockup."""
        seen = newest_mockup(self.directory)
        pause = min(1.0, self.idle_seconds / 10)
        while not self._stopping.wait(pause):
            current = newest_mockup(self.directory)
            if current != seen:
                seen = current
                self.used()
            if time.monotonic() - self.last_use >= self.idle_seconds:
                self.request_stop()


class _Handler(BaseHTTPRequestHandler):
    server: MockupServer
    timeout = 10

    def log_message(self, format: str, *args: object) -> None:
        pass

    def _reply(self, status: int, body: bytes, kind: str, policy: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if policy:
            self.send_header("Content-Security-Policy", policy)
        self.end_headers()
        self.wfile.write(body)

    def _refuse(self, status: int, text: str) -> None:
        self._reply(status, text.encode(), "text/plain; charset=utf-8")

    def _known_host(self) -> bool:
        # A site that points its own name at 127.0.0.1 sends that name here.
        allowed = {f"{HOST}:{self.server.port}", f"localhost:{self.server.port}"}
        if self.headers.get("Host", "").lower() in allowed:
            return True
        self._refuse(403, "forbidden\n")
        return False

    def do_GET(self) -> None:
        if not self._known_host():
            return
        path = self.path.partition("?")[0]
        if path == "/":
            self.server.used()
            nonce = secrets.token_urlsafe(16)
            policy = (
                f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; "
                "connect-src 'self'; frame-src 'self'; frame-ancestors 'none'; base-uri 'none'"
            )
            body = SHELL.replace("NONCE", nonce).encode()
            self._reply(200, body, "text/html; charset=utf-8", policy)
        elif path == "/mockup":
            self.server.used()
            newest = newest_mockup(self.server.directory)
            body = _read_regular(newest[0]) if newest else None
            if body is None:
                self._refuse(404, "no mockup yet\n")
            else:
                self._reply(200, body, "text/html; charset=utf-8", MOCKUP_POLICY)
        elif path == "/version":
            newest = newest_mockup(self.server.directory)
            state = {
                "version": newest[1] if newest else None,
                "hasMockup": newest is not None,
                "instance": self.server.instance,
            }
            self._reply(200, json.dumps(state).encode(), "application/json")
        else:
            self._refuse(404, "not found\n")

    def do_POST(self) -> None:
        if not self._known_host():
            return
        if self.path != "/stop":
            self._refuse(404, "not found\n")
            return
        given = self.headers.get(TOKEN_HEADER, "")
        if not secrets.compare_digest(given.encode(), self.server.token.encode()):
            self._refuse(403, "forbidden\n")
            return
        self._refuse(200, "stopping\n")
        self.server.request_stop()


# --- server state -------------------------------------------------------------


def _write_state(directory: Path, server: MockupServer) -> None:
    state = {"port": server.port, "token": server.token, "instance": server.instance}
    temporary = directory / f".{STATE_NAME}.{server.instance}"
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump(state, handle)
    os.replace(temporary, directory / STATE_NAME)


def _read_state(directory: Path) -> dict | None:
    data = _read_regular(directory / STATE_NAME)
    if data is None:
        return None
    try:
        state = json.loads(data)
        return {
            "port": int(state["port"]),
            "token": str(state["token"]),
            "instance": str(state["instance"]),
        }
    except (ValueError, KeyError, TypeError):
        return None


def _remove_state(directory: Path, instance: str | None) -> None:
    """Remove the state file unless it now belongs to another server."""
    current = _read_state(directory)
    if current is not None and current["instance"] != instance:
        return
    (directory / STATE_NAME).unlink(missing_ok=True)


def _request(state: dict, method: str, path: str, headers: dict | None = None) -> tuple[int, bytes] | None:
    connection = http.client.HTTPConnection(HOST, state["port"], timeout=3)
    try:
        connection.request(method, path, headers=headers or {})
        response = connection.getresponse()
        return response.status, response.read(65536)
    except (OSError, http.client.HTTPException, ValueError, OverflowError):
        return None
    finally:
        connection.close()


def _is_running(state: dict) -> bool:
    answer = _request(state, "GET", "/version")
    if answer is None or answer[0] != 200:
        return False
    try:
        return json.loads(answer[1])["instance"] == state["instance"]
    except (ValueError, KeyError, TypeError):
        return False


# --- commands -----------------------------------------------------------------


def _announce(port: int, topic: str, directory: Path) -> None:
    line = {"url": f"http://{HOST}:{port}/", "topic": topic, "directory": str(directory)}
    print(json.dumps(line, ensure_ascii=False), flush=True)


def start(checkout: Path, topic: str, idle_seconds: float) -> int:
    directory = prepare(checkout, topic)
    state = _read_state(directory)
    if state and _is_running(state):
        _announce(state["port"], topic, directory)
        return 0
    _remove_state(directory, state["instance"] if state else None)
    with MockupServer(directory, idle_seconds) as server:
        for name in ("SIGTERM", "SIGINT", "SIGHUP"):
            if hasattr(signal, name):
                signal.signal(getattr(signal, name), lambda *_: server.request_stop())
        _write_state(directory, server)
        try:
            threading.Thread(target=server.watch, daemon=True).start()
            _announce(server.port, topic, directory)
            server.serve_forever(poll_interval=0.1)
        finally:
            _remove_state(directory, server.instance)
    return 0


def stop(checkout: Path, topic: str) -> int:
    directory = topic_directory(checkout, topic)
    state = _read_state(directory)
    if state is None or not _is_running(state):
        if state is not None:
            _remove_state(directory, state["instance"])
        print(f"not running: {topic}")
        return 0
    answer = _request(state, "POST", "/stop", {TOKEN_HEADER: state["token"]})
    if answer is not None and answer[0] != 200:
        raise MockupError(f"the server for {topic} refused to stop")
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        current = _read_state(directory)
        if (current is None or current["instance"] != state["instance"]) and not _is_running(state):
            print(f"stopped: {topic}")
            return 0
        time.sleep(0.05)
    raise MockupError(f"the server for {topic} did not stop")


def check(path: Path) -> int:
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise MockupError(f"cannot read {path}: {error}") from error
    problems = self_containment_problems(source)
    for problem in problems:
        print(f"{path}:{problem}", file=sys.stderr)
    if problems:
        return 1
    print(f"self-contained: {path}")
    return 0


def _positive_seconds(text: str) -> float:
    value = float(text)
    if not 0 < value < float("inf"):
        raise argparse.ArgumentTypeError("must be a positive number of seconds")
    return value


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="design-mockup", description=__doc__.partition("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("prepare", "create the directory for a topic's mockups and print its path"),
        ("start", "serve the newest mockup to this computer until stopped or idle"),
        ("stop", "stop the server for a topic"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("topic")
        if name == "start":
            command.add_argument("--idle-seconds", type=_positive_seconds, default=IDLE_SECONDS)
    commands.add_parser("check", help="fail unless a mockup is one self-contained HTML file").add_argument(
        "file", type=Path
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        options = _parser().parse_args(argv)
    except SystemExit as error:
        return system_exit_code(error)
    try:
        if options.command == "check":
            return check(options.file)
        checkout = checkout_root(Path.cwd())
        if options.command == "prepare":
            print(prepare(checkout, options.topic))
            return 0
        if options.command == "start":
            return start(checkout, options.topic, options.idle_seconds)
        return stop(checkout, options.topic)
    except (MockupError, OSError) as error:
        print(f"design-mockup: {error}", file=sys.stderr)
        return 2
