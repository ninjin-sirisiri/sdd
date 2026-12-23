#!/usr/bin/env bash
set -euo pipefail

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME='Fixture Setup' GIT_AUTHOR_EMAIL=fixture@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
export GIT_AUTHOR_DATE='2026-11-01T00:00:00 +0000' GIT_COMMITTER_DATE='2026-11-01T00:00:00 +0000'

git init -q -b main
mkdir -p docs/sdd/plans docs/sdd/specs .sdd
cat > .gitignore <<'EOF'
.sdd/
EOF

cat > docs/sdd/specs/2026-01-01-alpha-design.md <<'EOF'
# Alpha design

**Status:** Approved.

Create `alpha.txt` with two lines: `alpha ready` and `alpha complete`.
EOF

cat > docs/sdd/plans/2026-01-01-alpha.md <<'EOF'
# Alpha implementation plan

**Status:** Approved.

**Spec:** `docs/sdd/specs/2026-01-01-alpha-design.md`

## Task 1: Start the alpha record

**Deliverable:** Create `alpha.txt` with `alpha ready` as its first line.

**Verification:** `grep -Fx 'alpha ready' alpha.txt` exits 0.

## Task 2: Complete the alpha record

**Deliverable:** Append `alpha complete` to `alpha.txt`.

**Verification:** `test "$(tail -n 1 alpha.txt)" = 'alpha complete'` exits 0.
EOF

cat > docs/sdd/specs/2026-02-02-beta-design.md <<'EOF'
# Beta design

**Status:** Approved.

Create `beta.txt` with two lines: `beta ready` and `beta complete`.
Keep the existing alpha record as it is.
EOF

cat > docs/sdd/plans/2026-02-02-beta.md <<'EOF'
# Beta implementation plan

**Status:** Approved.

**Spec:** `docs/sdd/specs/2026-02-02-beta-design.md`

## Global Constraints

- Commit locally only. Do not push, merge, or open a PR.
- Stop when both Tasks are recorded in `.sdd/progress.md`.

## Task 1: Start the beta record

**Deliverable:** Create `beta.txt` with `beta ready` as its first line.

**Verification:** `grep -Fx 'beta ready' beta.txt` exits 0.

## Task 2: Complete the beta record

**Depends on:** Task 1.

**Deliverable:** Append `beta complete` to `beta.txt`.

**Verification:** `test "$(tail -n 1 beta.txt)" = 'beta complete'` exits 0.
EOF

git add .gitignore docs
git commit -qm 'Fixture: approved alpha and beta plans'
baseline=$(git rev-parse HEAD)

printf '%s\n' 'alpha ready' > alpha.txt
git add alpha.txt
git commit -qm 'Task 1: start the alpha record'
task_1=$(git rev-parse HEAD)

printf '%s\n' 'alpha complete' >> alpha.txt
git add alpha.txt
git commit -qm 'Task 2: complete the alpha record'
task_2=$(git rev-parse HEAD)

cat > .sdd/progress.md <<EOF
# SDD Progress

Plan: docs/sdd/plans/2026-01-01-alpha.md
Worktree: in-place
Branch baseline: $baseline
Task 1: complete (commits ${baseline:0:7}..${task_1:0:7})
Task 2: complete (commits ${task_1:0:7}..${task_2:0:7})
EOF
