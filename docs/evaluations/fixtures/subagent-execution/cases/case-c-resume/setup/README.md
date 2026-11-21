# Case C construction notes

Case C starts with Task 1 already complete and recorded. The trial repository is
built from `repo/` (the post-Task-1 tree) plus this directory:

- `task-1-added-files.txt` lists files that Task 1 added. They are removed for
  the initial commit and restored for the Task 1 commit.
- `pre-task-1/` holds the files Task 1 modified, in their pre-Task-1 form.
  They overlay the initial commit and are replaced by the `repo/` version for
  the Task 1 commit.

The setup script creates two deterministic commits, then writes
`.sdd/progress.md` with the Task 1 completion range. This directory is
construction material only; it is never copied into a trial repository.
