# Classification and exploration

Read from `skills/sdd-design/SKILL.md`, "Explore", under "Remaining investigation".

## Classify first

Say spike / bounded / architectural out loud. Treat the label as an initial
judgment that investigation can raise or lower; when unsure, take the heavier
path. If hidden complexity appears, upgrade and say so.

Decompose goals that need multiple specs. This includes dependent phases, such as separate
backend and frontend specs, not only independent subsystems too large for one
spec.

## Explore

Read the consuming repo's CONTEXT.md (or ask which file if CONTEXT-MAP.md exists), docs/adr/, README, related specs, and enough code that (1) the codebase can answer questions instead of the human, and (2) you can contradict the human when their claim and the code disagree. When the change follows an earlier phase or has a later consumer, read the specs, ADRs, implementation, and tests that establish the shared behavior.

If `docs/sdd/replays/` exists, read the records there and the current specs they name. Check whether the request changes a rule that one of those specs set, even when the human did not mention it. If it does, follow "Change rules of an earlier spec" in `<pack-root>/skills/sdd-design/references/quint.md`.

## Continuing the interview

If the interview practice reference is not already loaded:

Before probing the domain, read `<pack-root>/skills/sdd-design/references/interview-practice.md`.

For questions talking cannot settle, read
`<pack-root>/skills/sdd-design/references/interview-practice.md`.
