"""Find the ``git commit`` calls in the command of a Claude Code Bash tool.

This reads shell syntax far enough to decide whether a commit is let through.
It never runs anything.  Whatever it cannot follow is reported as a commit
whose files are unknown, not as no commit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import re


HOLE = "\0"  # stands in a word for a value that only the shell knows


class Unparsed(ValueError):
    """The command uses syntax this reader cannot follow."""


@dataclass
class Word:
    text: str = ""  # literal characters, with HOLE for each expansion
    splits: bool = False  # unquoted expansion or glob: may become several words
    quoted: bool = False
    scripts: list[list] = field(default_factory=list)  # command substitutions

    @property
    def literal(self) -> str | None:
        return None if self.splits or HOLE in self.text else self.text


@dataclass
class Command:
    words: list[Word] = field(default_factory=list)
    heredocs: list[str] = field(default_factory=list)  # bodies fed on stdin
    scripts: list[list] = field(default_factory=list)  # from redirects and bodies
    writes: bool = False  # output redirected to a file
    piped: bool = False  # reads a pipe
    follows: str = ""  # the operator after it


@dataclass(frozen=True)
class Commit:
    """One ``git commit``, or a git alias that may make one."""

    directory: Path | None  # None when the command does not tell
    determinable: bool = False  # the only command, and takes exactly the index
    dry_run: bool = False
    alias: str | None = None  # a git subcommand the caller has to look up


# ---------------------------------------------------------------------------
# Lexing

_ENDS = frozenset(" \t\r\n;&|()<>")
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[0-9@*#?$!-]")


class _Lexer:
    def __init__(self, text: str) -> None:
        self.text = text
        self.pos = 0

    def peek(self, offset: int = 0) -> str:
        index = self.pos + offset
        return self.text[index] if index < len(self.text) else ""

    def take(self, token: str) -> bool:
        if self.text.startswith(token, self.pos):
            self.pos += len(token)
            return True
        return False

    def script(self, closer: str = "") -> list:
        """Commands and ``"("`` / ``")"`` markers up to ``closer``."""

        items: list = []
        command = Command()
        pending: list[tuple[str, bool, bool, Command]] = []  # heredocs
        depth = 0

        def finish(operator: str) -> None:
            nonlocal command
            if command.words or command.heredocs or command.scripts or command.writes:
                command.follows = operator
                items.append(command)
            command = Command(piped=operator in {"|", "|&"})

        while True:
            char = self.peek()
            if not char:
                if closer or pending:
                    raise Unparsed("unterminated command")
                finish("")
                return items
            if char in " \t\r":
                self.pos += 1
            elif self.take("\\\n"):
                pass
            elif char == "#":
                while self.peek() not in {"", "\n"}:
                    self.pos += 1
            elif char == "\n":
                self.pos += 1
                finish(";")
                for delimiter, expands, tabs, owner in pending:
                    self.heredoc(delimiter, expands, tabs, owner, closer)
                pending = []
            elif char == ")" and closer == ")" and not depth:
                if pending:
                    raise Unparsed("unterminated heredoc")
                self.pos += 1
                finish("")
                return items
            elif char in "()":
                self.pos += 1
                depth += 1 if char == "(" else -1
                finish(char)
                items.append(char)
            elif char in "<>" and self.peek(1) == "(":
                self.pos += 2
                command.words.append(Word(HOLE, scripts=[self.script(")")]))
            elif char in "<>" or (char == "&" and self.peek(1) == ">"):
                self.redirect(command, pending)
            elif char in ";&|":
                for operator in (";;&", "&&", "||", "|&", ";;", ";&", ";", "&", "|"):
                    if self.take(operator):
                        break
                finish(operator)
            else:
                command.words.append(self.word())

    def redirect(self, command: Command, pending: list) -> None:
        for operator in ("&>>", "&>", "<<<", "<<-", "<<", "<&", "<>", "<", ">>", ">&", ">|", ">"):
            if self.take(operator):
                break
        # A file descriptor number written against the operator is not a word.
        before = self.pos - len(operator) - 1
        if command.words and before >= 0 and self.text[before].isdigit():
            last = command.words[-1]
            if last.text.isdigit() and not last.quoted:
                command.words.pop()
        while self.peek() in {" ", "\t"}:
            self.pos += 1
        if self.peek() in _ENDS and not (self.peek() in "<>" and self.peek(1) == "("):
            raise Unparsed("redirect without a target")
        if self.peek() in "<>":
            self.pos += 2
            target = Word(HOLE, scripts=[self.script(")")])
        else:
            target = self.word()
        command.scripts.extend(target.scripts)
        if operator in {"<<", "<<-"}:
            pending.append((target.text, not target.quoted, operator == "<<-", command))
        elif operator == "<<<":
            command.heredocs.append(target.text)
        elif operator.lstrip("&").startswith(">"):
            descriptor = operator == ">&" and (target.text.isdigit() or target.text == "-")
            if not descriptor and target.text != "/dev/null":
                command.writes = True

    def heredoc(self, delimiter: str, expands: bool, tabs: bool, owner: Command, closer: str) -> None:
        lines: list[str] = []
        while self.pos < len(self.text):
            end = self.text.find("\n", self.pos)
            end = len(self.text) if end < 0 else end
            line = self.text[self.pos:end]
            stripped = line.lstrip("\t") if tabs else line
            if stripped == delimiter:
                self.pos = end + 1
                break
            # `EOF)` closes the heredoc and the substitution around it.
            if closer == ")" and stripped.startswith(delimiter + ")"):
                self.pos += len(line) - len(stripped) + len(delimiter)
                break
            lines.append(stripped)
            self.pos = end + 1
        else:
            raise Unparsed("unterminated heredoc")
        body = "\n".join(lines)
        owner.heredocs.append(body)
        if expands:
            inner = _Lexer(body)
            found = Word()
            while inner.pos < len(body):
                if not inner.expansion(found, quoted=True):
                    inner.pos += 2 if inner.peek() == "\\" else 1
            owner.scripts.extend(found.scripts)

    def word(self) -> Word:
        word = Word()
        start = self.pos
        while True:
            char = self.peek()
            if not char or char in _ENDS:
                break
            if self.take("\\\n"):
                continue
            if char == "\\":
                word.text += self.peek(1)
                word.quoted = True
                self.pos += 2
            elif char == "'":
                end = self.text.find("'", self.pos + 1)
                if end < 0:
                    raise Unparsed("unterminated quote")
                word.text += self.text[self.pos + 1:end]
                word.quoted = True
                self.pos = end + 1
            elif char == '"':
                self.pos += 1
                self.double(word)
            elif self.take("$'"):
                self.ansi(word)
            elif self.take('$"'):
                self.double(word)
            elif not self.expansion(word, quoted=False):
                if char in "*?" or (char == "[" and self.pos > start) or (char == "{" and self.braces()):
                    word.splits = True
                word.text += char
                self.pos += 1
        if self.pos == start:
            raise Unparsed("unexpected character")
        return word

    def braces(self) -> bool:
        return re.compile(r"\{[^\s{}'\"]*(,|\.\.)[^\s{}'\"]*\}").match(self.text, self.pos) is not None

    def double(self, word: Word) -> None:
        word.quoted = True
        while True:
            char = self.peek()
            if not char:
                raise Unparsed("unterminated quote")
            if char == '"':
                self.pos += 1
                return
            if char == "\\" and self.peek(1) in {'"', "\\", "$", "`", "\n"}:
                word.text += self.peek(1).replace("\n", "")
                self.pos += 2
            elif not self.expansion(word, quoted=True):
                word.text += char
                self.pos += 1

    def ansi(self, word: Word) -> None:
        word.quoted = True
        escapes = {"n": "\n", "t": "\t", "r": "\r", "'": "'", '"': '"', "\\": "\\"}
        while True:
            char = self.peek()
            if not char:
                raise Unparsed("unterminated quote")
            self.pos += 1
            if char == "'":
                return
            if char == "\\":
                word.text += escapes.get(self.peek(), HOLE)
                self.pos += 1
            else:
                word.text += char

    def expansion(self, word: Word, *, quoted: bool) -> bool:
        """Consume a ``$`` or backtick expansion at the position, if any."""

        if self.take("$(("):
            self.balanced(word, "(", ")", 2)
        elif self.take("$("):
            word.scripts.append(self.script(")"))
        elif self.take("${"):
            self.balanced(word, "{", "}", 1)
        elif self.take("`"):
            body = []
            while True:
                char = self.peek()
                if not char:
                    raise Unparsed("unterminated backquote")
                self.pos += 1
                if char == "`":
                    break
                if char == "\\" and self.peek() in {"`", "\\", "$"}:
                    char = self.peek()
                    self.pos += 1
                body.append(char)
            word.scripts.append(_Lexer("".join(body)).script())
        elif self.peek() == "$" and (match := _NAME.match(self.text, self.pos + 1)):
            self.pos = match.end()
            if match[0] == "@":
                word.splits = True
        else:
            return False
        word.text += HOLE
        if not quoted:
            word.splits = True
        return True

    def balanced(self, word: Word, opener: str, closer: str, depth: int) -> None:
        """Skip ``${…}`` or ``$((…))``, keeping the substitutions inside."""

        while depth:
            char = self.peek()
            if not char:
                raise Unparsed("unterminated expansion")
            if char == "\\":
                self.pos += 2
            elif char == "'":
                end = self.text.find("'", self.pos + 1)
                self.pos = len(self.text) if end < 0 else end + 1
            elif char == '"':
                self.pos += 1
                self.double(word)
            elif not self.expansion(word, quoted=True):
                depth += (char == opener) - (char == closer)
                self.pos += 1


# ---------------------------------------------------------------------------
# Reading the commands

_ASSIGNMENT = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)(\[[^]]*\])?\+?=")
# Words that only introduce the command that follows them.
_KEYWORDS = frozenset({"if", "then", "elif", "else", "while", "until", "do", "!", "{", "time", "coproc"})
# Programs that run one of their arguments.
_WRAPPERS = frozenset(
    {
        "builtin", "chronic", "command", "doas", "env", "exec", "find", "flock", "ionice",
        "nice", "nohup", "parallel", "script", "setsid", "stdbuf", "su", "sudo", "time",
        "timeout", "unshare", "watch", "xargs",
    }
)
_SHELLS = frozenset({"bash", "sh", "zsh", "dash", "ksh"})
# Subcommands that are never an alias, so they need no lookup.
_BUILTINS = frozenset(
    {
        "add", "am", "apply", "bisect", "blame", "branch", "cat-file", "check-ignore",
        "checkout", "cherry-pick", "clean", "clone", "commit-graph", "commit-tree", "config",
        "describe", "diff", "fetch", "for-each-ref", "format-patch", "grep", "hash-object",
        "help", "init", "log", "ls-files", "ls-remote", "ls-tree", "merge", "merge-base", "mv",
        "name-rev", "pull", "push", "rebase", "reflog", "remote", "reset", "restore",
        "rev-list", "rev-parse", "revert", "rm", "shortlog", "show", "show-ref", "stash",
        "status", "submodule", "switch", "symbolic-ref", "tag", "update-index", "version",
        "worktree", "write-tree",
    }
)
# What a substitution inside the commit may run without changing what it takes.
_HARMLESS = frozenset({"basename", "cat", "cut", "date", "echo", "head", "printf", "tail", "tr", "true", "wc"})
_HARMLESS_GIT = frozenset({"describe", "diff", "log", "rev-parse", "show", "status"})

_FLAGS = frozenset(
    "--ahead-behind --allow-empty --allow-empty-message --amend --branch --edit --gpg-sign "
    "--long --no-ahead-behind --no-edit --no-gpg-sign --no-post-rewrite --no-signoff "
    "--no-status --no-verify --null --porcelain --quiet --reset-author --short --signoff "
    "--status --untracked-files --verbose --verify".split()
)
_VALUED = frozenset(
    "--author --cleanup --date --file --fixup --message --reedit-message --reuse-message "
    "--squash --template --trailer".split()
)
_DRY = frozenset({"--dry-run", "--long", "--porcelain", "--short"})

_GLOBAL_FLAGS = frozenset(
    "-p -P --paginate --no-pager --no-optional-locks --no-replace-objects --no-lazy-fetch "
    "--no-advice --literal-pathspecs --glob-pathspecs --noglob-pathspecs --icase-pathspecs".split()
)


def _commit_arguments(words: list[Word]) -> tuple[bool, bool] | None:
    """``(takes exactly the index, dry run)``, or ``None`` when only help."""

    index_only, dry, position = True, False, 0
    while position < len(words):
        word = words[position]
        text = word.text
        position += 1
        if word.splits:
            index_only = False
        if text == "--":
            index_only = index_only and position == len(words)
            break
        if text.startswith("--"):
            name, equals, _value = text.partition("=")
            dry = dry or name in _DRY
            if name == "--help":
                return None
            if name in _VALUED and not equals and position < len(words):
                index_only = index_only and not words[position].splits
                position += 1
            elif name not in _VALUED | _FLAGS | {"--dry-run"}:
                index_only = False
        elif text.startswith("-") and len(text) > 1:
            for offset, letter in enumerate(text[1:], 2):
                if letter in "mFCct":  # takes the rest, or the next word
                    if offset == len(text) and position < len(words):
                        index_only = index_only and not words[position].splits
                        position += 1
                    break
                if letter in "Su":  # an optional value, only attached
                    break
                if letter == "h":
                    return None
                if letter not in "eqsnvz":
                    index_only = False
                    if letter not in "aiop":
                        break
        else:
            index_only = False
    return index_only, dry


def _move(directory: Path | None, word: Word) -> Path | None:
    value = word.literal
    if value is None:
        return None
    if value.startswith("~") and not word.quoted:
        value = os.path.expanduser(value)
    if os.path.isabs(value):
        return Path(os.path.normpath(value))
    return None if directory is None else Path(os.path.normpath(directory / value))


def _scripts(command: Command) -> list[list]:
    return [*(script for word in command.words for script in word.scripts), *command.scripts]


def _harmless(script: list) -> bool:
    for command in script:
        if isinstance(command, str):
            continue
        words = [word.literal for word in command.words]
        if not words or command.writes or not all(map(_harmless, _scripts(command))):
            return False
        name = words[0]
        if name == "git":
            if len(words) < 2 or words[1] not in _HARMLESS_GIT:
                return False
        elif name not in _HARMLESS:
            return False
    return True


def _redirects_git(text: str) -> bool:
    """An assignment that gives git another index, repository or configuration."""

    match = _ASSIGNMENT.match(text)
    allowed = ("GIT_AUTHOR_", "GIT_COMMITTER_", "GIT_EDITOR")
    return bool(match) and match[1].startswith("GIT_") and not match[1].startswith(allowed)


def _basename(word: Word) -> str:
    return word.text.rsplit("/", 1)[-1]


class _Reader:
    def __init__(self, source: str) -> None:
        self.source = source
        self.found: list[Commit] = []

    def unknown(self, directory: Path | None) -> None:
        self.found.append(Commit(directory))

    def mentions_commit(self) -> bool:
        return "commit" in _plain(self.source)

    def source_text(self, text: str, directory: Path | None, depth: int) -> None:
        """A string that a shell will run again."""

        if depth > 5 or HOLE in text:
            if self.mentions_commit():
                self.unknown(directory)
        if depth > 5:
            return
        try:
            script = _Lexer(text.replace(HOLE, " ")).script()
        except Unparsed:
            if self.mentions_commit():
                self.unknown(directory)
            return
        self.script(script, directory, depth + 1)

    def script(self, script: list, directory: Path | None, depth: int, alone: bool = False) -> None:
        saved: list[Path | None] = []
        for item in script:
            if item == "(":
                saved.append(directory)
            elif item == ")":
                directory = saved.pop() if saved else directory
            else:
                directory = self.command(item, directory, depth, alone)

    def command(self, command: Command, directory: Path | None, depth: int, alone: bool) -> Path | None:
        """Record what one command commits; return the directory after it."""

        for inner in _scripts(command):
            self.script(inner, directory, depth)
        words = command.words
        direct = True
        position = 0
        while position < len(words):
            word = words[position]
            if _ASSIGNMENT.match(word.text):
                direct = direct and not _redirects_git(word.text)
            elif word.text == "function" and not word.quoted:
                position += 1  # and its name
            elif word.text not in _KEYWORDS or word.quoted:
                break
            position += 1
        words = words[position:]
        if not words:
            return directory
        name = _basename(words[0])

        if name in _WRAPPERS:
            for offset in range(1, len(words)):
                inner = _basename(words[offset])
                if inner == "git" or inner in _SHELLS or inner == "eval":
                    between = words[1:offset]
                    direct = (
                        direct
                        and name in {"command", "env"}
                        and all(_ASSIGNMENT.match(w.text) and not _redirects_git(w.text) for w in between)
                    )
                    words, name = words[offset:], inner
                    break
            else:
                for word in words[1:]:  # `su -c "git commit"`, `script -c …`
                    if "git" in word.text and " " in word.text:
                        self.source_text(word.text, directory, depth)
                return directory

        if name == "git":
            self.git(command, words[1:], directory, direct and depth == 0 and alone)
        elif name in {"cd", "pushd", "popd"}:
            arguments = [w for w in words[1:] if w.text not in {"-L", "-P", "-e", "--"}]
            if command.follows in {"|", "|&", "&"} or command.piped:
                return directory  # it runs in a subshell
            if name == "popd" or (arguments and arguments[0].text == "-"):
                return None
            if not arguments:
                return Path.home() if name == "cd" else None
            return _move(directory, arguments[0])
        elif name in _SHELLS:
            self.shell(command, words[1:], directory, depth)
        elif name == "eval":
            self.source_text(" ".join(w.text for w in words[1:]), directory, depth)
        elif name == "trap" and len(words) > 1:
            self.source_text(words[1].text, directory, depth)
        elif HOLE in words[0].text and any(w.text == "commit" for w in words[1:]):
            self.unknown(directory)  # `$GIT commit`
        return directory

    def shell(self, command: Command, arguments: list[Word], directory: Path | None, depth: int) -> None:
        for position, word in enumerate(arguments):
            if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", word.text):
                if position + 1 < len(arguments):
                    self.source_text(arguments[position + 1].text, directory, depth)
                return
            if not word.text.startswith("-"):
                return  # it runs a script file, which is out of sight
        for body in command.heredocs:
            self.source_text(body, directory, depth)
        if command.piped and not command.heredocs and self.mentions_commit():
            self.unknown(directory)

    def git(self, command: Command, words: list[Word], directory: Path | None, direct: bool) -> None:
        position = 0
        while position < len(words) and words[position].text.startswith("-"):
            text = words[position].text
            position += 1
            name, equals, value = text.partition("=")
            if text == "-C" and position < len(words):
                directory = _move(directory, words[position])
                position += 1
            elif text == "-c" and position < len(words):
                setting = words[position].text
                if setting.lower().startswith(("core.worktree", "core.bare")):
                    direct = False  # another working tree
                if setting.startswith("alias.") and "commit" in setting:
                    self.unknown(directory)
                position += 1
            elif name in {"--git-dir", "--work-tree", "--namespace", "--config-env"}:
                direct = False
                if not equals and position < len(words):
                    value, position = words[position].text, position + 1
                if name == "--work-tree":
                    directory = _move(directory, Word(value))
            elif text in {"-h", "--help", "--version"}:
                return
            elif text not in _GLOBAL_FLAGS:
                direct = False
                if any(w.text == "commit" for w in words[position:]):
                    self.unknown(directory)
                    return
        if position == len(words):
            return
        subcommand = words[position].literal
        rest = words[position + 1:]
        if subcommand is None:
            if self.mentions_commit():
                self.unknown(directory)
        elif subcommand == "commit":
            read = _commit_arguments(rest)
            if read is None:
                return
            index_only, dry = read
            harmless = all(map(_harmless, _scripts(command)))
            determinable = direct and index_only and harmless and directory is not None
            self.found.append(Commit(directory, determinable, dry))
        elif subcommand not in _BUILTINS:
            self.found.append(Commit(directory, alias=subcommand))


def _plain(command: str) -> str:
    """The command without the characters that can split a word's spelling."""

    return re.sub(r"\\\n|[\\'\"]", "", command)


def may_commit(command: str) -> bool:
    """A cheap first look: without ``git`` there is no commit to find."""

    return "git" in _plain(command).lower()


def find_commits(command: str, directory: Path) -> list[Commit]:
    """Every commit, or possible commit, that running ``command`` could make.

    ``Commit.determinable`` is true only when the whole command is one ``git
    commit`` that takes exactly the index.
    """

    reader = _Reader(command)
    try:
        script = _Lexer(command).script()
    except (Unparsed, RecursionError):
        if may_commit(command) and reader.mentions_commit():
            reader.unknown(directory)
        return reader.found
    reader.script(script, directory, 0, alone=len(script) == 1)
    return reader.found
