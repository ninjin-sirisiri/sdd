# Implementation approval summary

Before implementation, summarize the agreed understanding: goal, acceptance
criteria, important constraints, settled shared-contract items, and unresolved
items with their impact and when they must be resolved.

## Spike ending

Label leftover code throwaway. Glossary/ADR writes still apply if they qualify.

## Bounded ending

Yes: use using-git-worktrees, then implement there. No: implement in this checkout. Use test-driven-development when it fits the behavior and risk; TDD is not a gate for every bounded change.
