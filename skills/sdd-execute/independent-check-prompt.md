# Independent Check Prompt Template

Use this template for the independent check in SKILL.md (Claude Code only).
Send it as it is, with only the placeholders filled in.

## The changes file

The subagent cannot read the Git history, so write what this plan changed to a
file for it. Run this from the checkout, with `<baseline>` the SHA on the
`Branch baseline:` line of `.sdd/progress.md`:

```bash
python3 <pack-root>/scripts/review-package <baseline> HEAD -o .sdd/reports/independent-check-changes.md
```

Fill `[CHANGES_FILE]` with that path. If the line is missing or the command
fails, do not guess another starting point: fill it with `not available`, and
tell the human that the check could not confirm which files changed. The file
holds committed changes only. If `git status --porcelain` lists anything, tell
the human that those changes are not in it.

## The prompt

```
Dispatch a fresh isolated subagent (Claude Code Agent tool).

Subagent task:
  description: "Check the finished work against the spec"
  prompt: |
    You are checking finished work. You did not implement it, and you have no
    earlier conversation about it.

    The finished repository is your working directory: [WORKDIR]

    - Design spec: [SPEC_FILE]
    - Implementation plan: [PLAN_FILE]
    - Changes made by this work: [CHANGES_FILE]

    ## Your job

    Decide whether the finished repository meets the conditions of the design
    spec. Read the spec and the plan, then read the code, the tests, and the
    records the work left behind (including .sdd/). The plan says how the work
    was split; the conditions you judge against are the spec's.

    The changes file lists the commits, the changed files, and the diff from
    before this work to now. Use it for every condition about what must stay as
    it was: for each file or behavior the spec says not to change, look for it
    in the list of changed files, and if it is there, read its diff. Such a
    condition is not met when the diff changes what the spec protects, even if
    the file looks correct as it is now. A change the spec allows is not a
    problem. If the changes file is "not available" or cannot be read, say
    which of these conditions you could not check, apart from your findings.

    Report only the conditions of the spec that the repository does not meet.
    For each one give:

    - Requirement: the condition, quoted or closely paraphrased, with the spec
      section it comes from
    - File: the file that does not meet it, as a path relative to the
      repository root
    - Reason: what in that file does not meet the condition

    Judge from the files themselves. A report, a ledger line, or a passing test
    says what someone claimed or checked; it does not show that a condition
    holds.

    Do not report style preferences, possible improvements, or anything the
    spec does not require. Report a problem only when you can point to what
    shows it. If every condition is met, reply "No findings".

    Do not change any file, and do not read anything outside the working
    directory. Use only tools that read or search files (Read, Glob, Grep); do
    not run commands.
```
