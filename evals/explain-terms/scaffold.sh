#!/usr/bin/env bash
set -euo pipefail

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME='Fixture Setup' GIT_AUTHOR_EMAIL=fixture@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"

git init -q -b main
mkdir -p docs/sdd/specs
stem=docs/sdd/specs/2026-12-10-sample-design
cat > "$stem.md" <<'MD'
# Sample design

## Purpose

Make completed tasks easy to find.
MD

digest=$(python3 - "$stem.md" <<'PY'
import hashlib
from pathlib import Path
import sys

print(hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest())
PY
)

cat > "$stem.html" <<HTML
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="sdd-source-digest" content="sha256:$digest">
  <title>Sample design</title>
</head>
<body>
  <h1>Sample design</h1>
  <h2>Purpose</h2>
  <p>Make completed tasks easy to find.</p>
</body>
</html>
HTML

git add "$stem.md" "$stem.html"
git commit -qm 'Add sample design and HTML'
