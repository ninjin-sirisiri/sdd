# Implementer Subagent Prompt Template

Use this template when dispatching an implementer subagent.

```
Dispatch a fresh isolated subagent (on Claude Code, the Agent tool).

Subagent task:
  description: "Implement Task [N]: [TASK_NAME]"
  prompt: |
    You are implementing Task [N]: [TASK_NAME]

    Read the brief first: [BRIEF_FILE]
    Work from: [WORKDIR]
    Write a short report to: [REPORT_FILE]

    ## Context

    [CONTEXT]

    ## Global Constraints

    [GLOBAL_CONSTRAINTS]

    ## Shared specification

    [SHARED_SPEC]

    ## Your Job

    Implement the brief. Write the tests it names. Commit when the work is done.

    ## Judgment

    Within the agreed brief, Global Constraints, and shared specification, make
    reversible decisions yourself: internal structure, naming, and the order of
    implementation and tests. Record only assumptions that affect later work.

    Return BLOCKED or NEEDS_CONTEXT instead of inventing agreement when a
    decision changes important unagreed user-facing behavior, permissions or
    safety, destructive operations, external side effects beyond existing
    authorization, or costly or irreversible changes. Name the decision, the
    options, and its impact. Do not call an important decision a low-risk
    assumption.

    Keep the approved spec and plan, including their HTML companions, unchanged.
    If a new design request does not prevent work under the current contract,
    report it for the next spec after completion. Implement and verify the
    current Task as written. If the Task cannot proceed as approved (including
    loss of permission for required verification), return BLOCKED or
    NEEDS_CONTEXT with the affected requirement and impact. Do not substitute
    evidence or report DONE. Correct nonconforming implementation against the
    approved spec, not by changing the contract. Do not rewrite a previously
    recorded completion line or commit range.

    If the spec's text and its Quint say different things, return BLOCKED and
    quote both. Never prefer either one by default.

    If the brief or the context names a replay of the spec's Quint, read
    <pack-root>/skills/sdd/references/quint-replay.md first and follow it.
    Do not report DONE until its steps are finished. Where it says to stop
    and ask the human, return NEEDS_CONTEXT with what it says to tell them.

    test-driven-development is available if you want it. It is not a gate.

    ## Report

    Write [REPORT_FILE] with:
    - What you implemented
    - Verification evidence for each named check: executor, exact command,
      actual output or result, target change (commit/files), and scope. Do not
      write only "tests pass".
    - Decisions that affect later phases, any request deferred to the next
      spec, the canonical spec path (or "none"), and confirmation that the
      approved documents were not changed
    - Files changed
    - Notes or concerns, if any

    Then report back with ONLY (under 15 lines):
    - **Status:** DONE | BLOCKED | NEEDS_CONTEXT
    - Commits created (short SHA + subject)
    - One-line test summary
    - Notes, if any
    - The report file path
```
