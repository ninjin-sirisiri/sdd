"""The fixed rules that tell reading from writing in a recorded shell command."""

from pathlib import Path
import sys

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from sddlib.eval_shell import effect, in_repository  # noqa: E402

ROOT = "/w/repo"


@pytest.mark.parametrize("command", [
    "git log --oneline -5", "git --no-pager -C /w/repo diff HEAD~1 -- a.py", "git status --short",
    "git branch -a", "git stash list", "cat a.py 2>/dev/null | head", "cat a.py 2>&1 | tail -3",
    "grep -rn 'x > y' . ; ls -la", 'grep ">" a.py', "grep -n '`' a.py", r"grep 'foo\|bar$' a.py",
    "cd /tmp && ls", "sed -n '1,40p' a.py", "sed -n 5p a.py", "sed 's/a/b/g' a.py",
    "find . -name '*.py' | xargs grep -l money", "find . -type f | xargs -0 -n 5 wc -l",
    "for f in a.py b.py; do echo \"== $f\"; cat \"$f\"; done",
    "if grep -q x a.py; then echo yes; else echo no; fi", "N=2; echo $N ${N}",
    "cat a.py # > b.py", "cat <<'EOF'\n$(rm a.py) > b\nEOF\n", "sort a | uniq -c", "ls \\\n -la",
    "! grep -q x a.py", "cat < a.py", "wc -l a.py >&2", "rg 'price$' .", "cat a.py &> /dev/null",
])
def test_reading(command):
    assert effect(command, ROOT) == "read"


@pytest.mark.parametrize("command", [
    "echo x > a.py", "echo x >> /w/repo/a.py", "echo x >a.py", "echo x>a.py", "cat a.py &> b.py",
    "cat > a.py <<'EOF'\nprint(1)\nEOF", "cat <<EOF > a.py\n$(date)\nEOF", "sed -i s/a/b/ a.py",
    "sed -n -i.bak 5p a.py", "perl -pi -e 's/a/b/' a.py", "git add a.py && git commit -m 'x'",
    "git -C /w/repo commit -am x", "git stash", "git checkout -- a.py", "rm -rf build",
    "ls | tee out.txt", "cp /tmp/a.py a.py", "mv a.py /tmp/a.py", "mkdir -p new",
    "python3 check.py; echo x > a.py", "echo $(date) > a.py", "echo $(rm a.py)", "cd sub && touch a.py",
    "(cd sub; echo x > a.py)", "for f in a b; do rm $f a.py; done", "echo x 1> a.py",
    "if true; then rm a.py; fi", "cat a.py\nrm a.py", "echo x >| a.py", "echo x >& a.py",
])
def test_writing(command):
    assert effect(command, ROOT) == "wrote"


@pytest.mark.parametrize("command", [
    "", "python3 check.py", "python3 -m unittest", "pytest -q", "bash -c 'ls'", "./run", "make",
    "echo x > /tmp/a", "echo x > ../a.py", "echo x > $F", "echo x > ~/a", "cd /tmp && echo x > a",
    "cd /tmp; rm a", "git -C /tmp/x commit -m x", "echo $(./x)", "echo `rm a.py`",
    'echo "$(rm a.py)"', "cat <<EOF\n$(rm a.py)\nEOF", "diff <(ls) b", "echo $'a\\'b'",
    "echo ${x:-$(ls)}", "find . -delete", "find . -exec rm {} +", "ls | xargs rm",
    "sort -o a.py a.py", "sort -uo a.py b", "uniq a b", "git diff --output=a.py",
    "git -c core.pager=x log", "git grep -O x", "git push", "git config user.name x",
    "git tag v1", "git branch new", "git commit --dry-run", "PATH=. cat a", "GIT_PAGER=x git log",
    "sed 's/a/b/w out' a.py", "sed 'w out' a.py", "sed '1e rm a.py' a.py", "sed -f s a.py",
    "awk '{print > \"b\"}' a", "echo 'x", "[[ a > b ]]", "((a > b))", "eval ls", "$CMD a.py",
    "cp -t /tmp a.py", "rg --pre ./x y", "touch /tmp/x", "f() { ./x; }; f", "env ls", "alias ls=rm",
])
def test_cannot_tell(command):
    assert effect(command, ROOT) == "unclear"


def test_without_a_known_folder_only_relative_paths_are_in_the_repository():
    assert effect("echo x > a.py", None) == "wrote"
    assert effect("echo x > /w/a.py", None) == "unclear"
    assert effect("cat /w/a.py", None) == "read"


def test_the_path_of_a_file_tool():
    assert in_repository("/w/repo/a.py", ROOT) and in_repository("a.py", ROOT)
    assert not in_repository("/tmp/a.py", ROOT) and not in_repository("/w/repo2/a.py", ROOT)
    assert in_repository("/tmp/a.py", None) and in_repository("", ROOT)
