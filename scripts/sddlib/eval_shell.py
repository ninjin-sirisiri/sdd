"""Whether a recorded shell command only read, changed the repository, or cannot be told.

Fixed rules over the text of the command; nothing is run. Only listed commands
count as reading, so whatever these rules do not know is ``UNCLEAR``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import posixpath
import re


READ, WROTE, UNCLEAR = "read", "wrote", "unclear"

_READERS = frozenset(
    ": [ basename cat cd cmp column comm cut df diff dirname du echo egrep false fgrep file fold "
    "grep head hexdump jq ls md5sum nl od paste printf pwd readlink realpath rev rg seq sha1sum "
    "sha256sum sleep sort stat strings tac tail test tr tree true type uniq wc which".split()
)
# Options with which a reader writes a file or runs another program.
_NOT_READING = {
    "sort": r"-\w*[oT]|--(?:o|co|t|files0).*", "rg": r"--(?:pre|hostname-bin).*",
    "tree": r"-\w*o.*|--output.*", "file": r"-\w*C.*|--compile",
}
_GIT_READERS = frozenset(
    "blame cat-file cherry count-objects describe diff diff-files diff-index diff-tree "
    "for-each-ref grep log ls-files ls-tree merge-base name-rev rev-list rev-parse shortlog "
    "show show-ref status whatchanged".split()
)
_GIT_WRITERS = frozenset(
    "add am apply checkout cherry-pick clean commit merge mv pull rebase reset restore revert rm "
    "stash switch".split()
)
_GIT_NOT_READING = re.compile(r"-O.*|--(?:ou|ext|op|te|fil).*")
_LISTING = {
    "branch": {"-a", "-r", "-v", "-vv", "--all", "--list", "--show-current"},
    "tag": {"-l", "--list"}, "remote": {"-v", "--verbose"},
}
# Which arguments name what is changed: all of them, or only the last one.
_WRITERS = {
    **dict.fromkeys(("rm", "rmdir", "unlink", "mv", "tee"), "all"),
    **dict.fromkeys(("cp", "ln", "touch", "mkdir", "chmod", "chown"), "last"),
}
_KEYWORDS = frozenset("! { do elif else if then time until while".split())
_ENDS = frozenset("} done fi".split())
_ASSIGNMENT = re.compile(r"([A-Za-z_]\w*)=")
# Variables that change which program runs.
_STEERING = re.compile(r"PATH|IFS|ENV|LD_|DYLD_|BASH|GIT_|LESS|RIPGREP|.*PAGER")
_ADDRESS = r"(?:\d+|\$|/[^/]*/)"
_SED_PRINTS = re.compile(rf"(?:\s*(?:{_ADDRESS}(?:,\+?{_ADDRESS})?)?\s*[pdq=]\s*(?:;|$))+")
_SED_SUBSTITUTES = re.compile(r"s([/|,#])(?:(?!\1).)*\1(?:(?!\1).)*\1[gpI\d]*")
_OPERATOR = re.compile(r"&>>|&>|<<<|<<-|<<|<>|<&|>>|>\||>&|>|<|;;|&&|\|\||\|&|[;&|()\n]")


@dataclass
class _Command:
    words: list[str] = field(default_factory=list)
    writes: list[str] = field(default_factory=list)  # files that a redirection writes


def _expands(text: str) -> bool:
    """Whether the shell runs a command, or something these rules do not follow, in *text*."""

    return "`" in text or bool(re.search(r"\$(?![\w?#@*!$-]|\{\w+\}|$|[\s\"/.,:;|)\\])", text))


def _parse(text: str) -> tuple[list[_Command], bool]:
    """The simple commands of *text*, and whether all of it was understood."""

    commands = [_Command()]
    word: str | None = None
    redirection = None
    documents: list[tuple[str, bool, bool]] = []
    clear = True
    at = 0

    def end_word() -> None:
        nonlocal word, redirection
        if word is None:
            return
        if redirection is None:
            commands[-1].words.append(word)
        elif redirection in ("<<", "<<-"):
            documents.append((word, redirection == "<<-", quoted))
        elif redirection not in ("<", "<<<", "<&") and not (
            redirection == ">&" and re.fullmatch(r"\d+|-", word)
        ):
            commands[-1].writes.append(word)
        word = redirection = None

    quoted = False
    while at < len(text):
        char = text[at]
        if word is None:
            quoted = False
        if char in " \t\r":
            end_word()
            at += 1
        elif char == "#" and word is None:
            at = text.find("\n", at)
            at = len(text) if at < 0 else at
        elif char == "\\":
            if text[at + 1:at + 2] != "\n":
                word, quoted = (word or "") + text[at + 1:at + 2], True
            at += 2
        elif char == "'":
            close = text.find("'", at + 1)
            if close < 0:
                return commands, False
            word, quoted = (word or "") + text[at + 1:close], True
            at = close + 1
        elif char == '"':
            found = re.compile(r'"((?:[^"\\]|\\.)*)"', re.S).match(text, at)
            if not found:
                return commands, False
            clear = clear and not _expands(re.sub(r"\\.", "", found[1], flags=re.S))
            word, quoted = (word or "") + re.sub(r'\\(["\\$`])', r"\1", found[1]), True
            at = found.end()
        elif found := _OPERATOR.match(text, at):
            operator = found[0]
            at = found.end()
            if operator[0] in "<>" or operator.startswith("&>"):
                if word is not None and word.isdigit() and not quoted:
                    word = None  # a file descriptor
                end_word()
                if text[at:at + 1] == "(":
                    clear = False  # process substitution
                redirection = operator
                continue
            end_word()
            if operator == "(" and text[at:at + 1] == "(":
                return commands, False  # arithmetic, where > is no redirection
            commands.append(_Command())
            if operator == "\n":
                for name, tabs, literal in documents:
                    body = []
                    while True:
                        if at >= len(text):
                            break
                        stop = text.find("\n", at)
                        stop = len(text) if stop < 0 else stop
                        line = text[at:stop]
                        at = stop + 1
                        if (line.lstrip("\t") if tabs else line) == name:
                            break
                        body.append(line)
                    if not literal and _expands("\n".join(body)):
                        clear = False
                documents = []
        else:
            if char == "`" or char == "$" and (
                text[at + 1:at + 2] in ("'", "(", "[")
                or text[at + 1:at + 2] == "{" and not re.match(r"\$\{\w+\}", text[at:])
            ):
                clear = False
            word = (word or "") + char
            at += 1
    end_word()
    return commands, clear


class _Place:
    """The repository, and where a command stands in it."""

    def __init__(self, root: str | None):
        self.root = root and posixpath.normpath(root)
        self.here: str | None = self.root or "."

    def holds(self, path: str) -> bool:
        """Whether *path* is certainly in the repository."""

        if not path or "$" in path or path.startswith("~") or self.here is None:
            return False
        full = posixpath.normpath(posixpath.join(self.here, path))
        if self.root is None:
            return not posixpath.isabs(full) and full.split("/")[0] != ".."
        return full == self.root or full.startswith(self.root.rstrip("/") + "/")

    def move(self, words: list[str]) -> None:
        path = words[-1] if words else "~"
        self.here = posixpath.join(self.here, path) if self.holds(path) else None

    def changed(self, paths: list[str]) -> str:
        return WROTE if any(self.holds(path) for path in paths) else UNCLEAR


def _sed(words: list[str], place: _Place) -> str:
    if any(re.match(r"-[A-Za-z]*i|--in-place", word) for word in words):
        return place.changed(words[-1:])
    scripts, plain = [], []
    rest = iter(words)
    for word in rest:
        if word in ("-e", "--expression"):
            scripts.append(next(rest, ""))
        elif word.startswith("-") and word != "-":
            if not re.fullmatch(r"-[nErsu]+|--(?:quiet|silent|regexp-extended)", word):
                return UNCLEAR
        else:
            plain.append(word)
    scripts = scripts or plain[:1]
    safe = all(_SED_PRINTS.fullmatch(one) or _SED_SUBSTITUTES.fullmatch(one) for one in scripts)
    return READ if scripts and safe else UNCLEAR


def _git(words: list[str], place: _Place) -> str:
    there = "."
    while words and words[0].startswith("-"):
        if words[0] == "-C" and len(words) > 1:
            there, words = words[1], words[2:]
        elif words[0] in ("--no-pager", "--no-optional-locks"):
            words = words[1:]
        else:
            return UNCLEAR
    if not words:
        return READ
    name, rest = words[0], words[1:]
    if name in _LISTING:
        return READ if set(rest) <= _LISTING[name] else UNCLEAR
    if name == "stash" and rest[:1] in (["list"], ["show"]):
        return READ
    if name in _GIT_READERS:
        return UNCLEAR if any(map(_GIT_NOT_READING.fullmatch, rest)) else READ
    if name in _GIT_WRITERS:
        only_checks = {"--dry-run", "-n", "--check", "--stat", "--numstat", "--summary"}
        return UNCLEAR if only_checks & set(rest) else place.changed([there])
    return UNCLEAR


def _simple(words: list[str], place: _Place) -> str:
    """What one command does, apart from its redirections."""

    while words:
        name = words[0]
        assigned = _ASSIGNMENT.match(name)
        if assigned:
            if _STEERING.match(assigned[1]):
                return UNCLEAR
        elif name not in _KEYWORDS:
            break
        words = words[1:]
    if not words or words[0] in _ENDS and len(words) == 1:
        return READ
    name, rest = words[0], words[1:]
    if name == "for":
        return READ if rest[1:2] in ([], ["in"]) else UNCLEAR
    if name == "command" and rest and not rest[0].startswith("-"):
        return _simple(rest, place)
    if name == "xargs":
        while rest and rest[0].startswith("-"):
            if rest[0] in ("-n", "-I", "-P", "-L", "-d"):
                rest = rest[2:]
            elif re.fullmatch(r"-[0rt]+|-[nPL]\d+|-I\S+", rest[0]):
                rest = rest[1:]
            else:
                return UNCLEAR
        # What it adds comes from its input, so only a pure reader is certain.
        return READ if not rest or rest[0] in ("cat", "grep", "egrep", "fgrep", "head", "ls",
                                               "stat", "tail", "wc") else UNCLEAR
    if name == "cd":
        place.move([word for word in rest if word != "--"])
        return READ
    if name == "git":
        return _git(rest, place)
    if name == "sed":
        return _sed(rest, place)
    if name == "find":
        return UNCLEAR if any(
            re.match(r"-(?:exec|ok|delete|fprint|fls)", word) for word in rest
        ) else READ
    if name == "perl" and any(re.match(r"-[A-Za-z]*i", word) for word in rest):
        return place.changed(rest[-1:])
    if name in _WRITERS:
        if any(re.match(r"-t|--target-directory", word) for word in rest):
            return UNCLEAR
        paths = [word for word in rest if not word.startswith("-")]
        return place.changed(paths if _WRITERS[name] == "all" else paths[-1:])
    if name in _READERS:
        if name in _NOT_READING and any(
            re.fullmatch(_NOT_READING[name], word) for word in rest
        ):
            return UNCLEAR
        if name == "uniq" and sum(not word.startswith("-") for word in rest) > 1:
            return UNCLEAR  # its second file is the output
        return READ
    return UNCLEAR


def in_repository(path: str, root: str | None) -> bool:
    """Whether a file tool's *path* can be in the repository; unknown counts as in it."""

    return root is None or not path or _Place(root).holds(path)


def effect(command: str, root: str | None) -> str:
    """``READ``, ``WROTE`` or ``UNCLEAR`` for *command*, run in the repository at *root*."""

    commands, clear = _parse(command)
    place = _Place(root)
    found = {READ if clear and command.strip() else UNCLEAR}
    for one in commands:
        if one.words[:1] == ["[["]:
            found.add(UNCLEAR)  # > compares there
            continue
        files = [path for path in one.writes
                 if path not in ("/dev/null", "/dev/stdout", "/dev/stderr")]
        if files:
            found.add(place.changed(files))
        found.add(_simple(one.words, place))
    return WROTE if WROTE in found else UNCLEAR if UNCLEAR in found else READ
