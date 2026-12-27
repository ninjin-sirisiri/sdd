# Interview practice

Read from `skills/sdd-design/SKILL.md`, "Interview", under "Normal interview".

## After the first answer

Reassess what is unsettled after each round. To classify, read `<pack-root>/skills/sdd-design/references/exploration.md`.

## Facts and reversible details

When a question needs a
fact from the environment, look it up yourself. For 2+ independent lookups, use
dispatching-parallel-agents. If the host cannot dispatch a sub-agent, look the
fact up in this session.

Within the agreed goal and constraints, decide reversible implementation
details yourself: internal structure, naming, component-local state, and the
order of investigation, implementation, and tests.

## Presenting choices

When a failure or edge case reveals
different interpretations, use a concrete example to ask which should apply.
For a meaningful
choice, present the options, recommend one and explain why, and accept a
free-text answer outside those options.

Put independent decisions in the same round as separate questions; ask a
dependent question only after its prerequisite is answered.

## Domain pressure

While you interview, actively sharpen the model. These are questions, not notes
to yourself:

- If the human's word conflicts with CONTEXT.md, call it out immediately: which meaning is right?
- If a term is vague or overloaded, propose a precise canonical term and make them pick.
- When relationships are in play, invent a concrete edge-case scenario that forces the boundary between concepts.
- When the human states how something works, check the code. If they disagree, surface it: which is right?

## Ungrillable and stop conditions

Some questions cannot be settled by talking (how something should look or feel).
For how something looks, first follow `<pack-root>/skills/sdd-design/references/design-mockups.md`:
if the human accepted mockups, settle it with a mockup. Classify what still
remains as a spike, or leave it to frontend design or to implementation when it
is reversible and local.

## Wrap-up

State remaining assumptions and unresolved
items with their impact, then ask whether the understanding is shared.

## Facts and assumptions

Facts are your job. Never ask the human for something CONTEXT.md, ADRs, README,
related specs, tests, or the codebase already answers.

Record the assumptions and reasons that affect later work; do not record every
detail.

## What to ask

Ask only what changes the design and is still unsettled: user-facing behavior,
prohibitions, permissions, acceptance criteria, and contracts a later phase
depends on. Do not re-ask settled decisions.
Ask dependent questions only after their prerequisites are answered. Do not
use a fixed questionnaire, wait for approval after each section, or set a
question quota.

## Glossary collisions

A glossary collision (the human's word vs CONTEXT.md) is an unsettled
prerequisite. Resolve it before questions that hang off that word.

Write resolved terms and qualifying ADRs in the same session (see below). Do not batch them until the end.
