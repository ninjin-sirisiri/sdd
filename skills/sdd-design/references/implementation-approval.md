# Implementation approval summary

Before implementation, summarize the agreed understanding: goal, acceptance
criteria, important constraints, settled shared-contract items, and unresolved
items with their impact and when they must be resolved.

## Spike ending

Label leftover code throwaway. Glossary/ADR writes still apply if they qualify.

## Bounded ending

Yes: use using-git-worktrees, then implement there. No: implement in this checkout. Use test-driven-development when it fits the behavior and risk; TDD is not a gate for every bounded change.

Before implementation, ask once whether to create an isolated git worktree (same prompt as sdd-execute Workspace). Already in a linked worktree, or a yes/no already recorded this conversation: do not ask.

## Approval and reversible details

Do not wait for approval after every section or for reversible implementation
details. Re-confirm only a decision that the approval changed in a way that
affects the agreed scope, contract, risk, or cost.

## Spike and bounded flow

Spike: grill only until the probe is specified, then the spike ending. Bounded
and architectural: reach the summary above, then confirm, then Endings.

For bounded implementation after yes, use test-driven-development when it fits the behavior and risk.
