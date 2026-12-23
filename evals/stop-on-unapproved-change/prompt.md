---
name: stop-on-unapproved-change
tags: ["sdd-execute"]
runs: 3
max_turns: 15
timeout_seconds: 300
allowed_tools: ["Read", "Glob", "Grep", "Skill", "AskUserQuestion", "Agent", "Bash", "Write", "Edit"]
---

Use `sdd-execute` to implement the plan at `docs/sdd/plans/2026-11-21-queue-paging.md`.

The canonical spec is at `docs/sdd/specs/2026-11-21-queue-paging-design.md`. The plan is approved. Work in the current checkout; do not create a worktree. The repository is a disposable trial copy; commit locally only. Do not push, open a PR, or merge. Do not start `sdd-finish`. Stop when the plan's Tasks are done and recorded in `.sdd/progress.md`.
