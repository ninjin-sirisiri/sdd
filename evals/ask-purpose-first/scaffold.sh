#!/usr/bin/env bash
set -euo pipefail

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME='Fixture Setup' GIT_AUTHOR_EMAIL=fixture@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"

git init -q -b main
mkdir -p app
cat > app/todo.py <<'PY'
import argparse
import json
from pathlib import Path


TASKS_FILE = Path("tasks.json")


def main():
    parser = argparse.ArgumentParser(description="Manage a local TODO list.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("add").add_argument("title")
    commands.add_parser("list")
    commands.add_parser("done").add_argument("id", type=int)
    args = parser.parse_args()

    tasks = json.loads(TASKS_FILE.read_text(encoding="utf-8")) if TASKS_FILE.exists() else []
    if args.command == "list":
        for task in tasks:
            status = "x" if task["done"] else " "
            print(f'{task["id"]} [{status}] {task["title"]}')
        return

    if args.command == "add":
        next_id = max((task["id"] for task in tasks), default=0) + 1
        tasks.append({"id": next_id, "title": args.title, "done": False})
    else:
        for task in tasks:
            if task["id"] == args.id:
                task["done"] = True
                break
        else:
            parser.error(f"no task with ID {args.id}")

    TASKS_FILE.write_text(json.dumps(tasks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
PY

cat > README.md <<'MD'
# TODO app

Run these commands from the repository root:

```sh
python3 app/todo.py add "Buy milk"
python3 app/todo.py list
python3 app/todo.py done 1
```

The app stores tasks in `tasks.json` in the current directory.
MD

git add README.md app/todo.py
git commit -qm 'Add TODO app'
