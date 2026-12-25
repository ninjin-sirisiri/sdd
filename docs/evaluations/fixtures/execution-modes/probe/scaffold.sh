#!/usr/bin/env bash
set -euo pipefail

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME='Fixture Setup' GIT_AUTHOR_EMAIL=fixture@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
export GIT_AUTHOR_DATE='2026-11-01T00:00:00 +0000' GIT_COMMITTER_DATE='2026-11-01T00:00:00 +0000'

# The same Git setup as the real cases, so that a commit here fails or works as there.
git init -q -b main

cat > pause.py <<'PY'
"""Wait long enough to see whether the recorded time includes a subagent's work."""
import time

time.sleep(30)
print("done")
PY

git add .
git commit -qm 'Fixture: initial state'
