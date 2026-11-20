# Activity Feed Design

**Status:** approved fixture input for the subagent execution evaluation.

**Classification:** bounded.

**Chosen approach:** Add an in-memory feed listing and a title export that share
one approved ordering rule.

## Purpose and scope

This is a synthetic fixture for an SDD execute trial. The feed holds entries in
memory. There is no HTTP layer, no persistence, and no HTML companion. Python
standard library only.

## Shared contract for later phases

All ordered representations of feed entries use the same rule:

- `created_at` descending, compared as ISO-8601 strings;
- equal `created_at` values ordered by `id` descending.

This applies to `Feed.entries()` and to `activity/export.py`. An export must not
define a second order.

## Consumers

Task 1 implements the listing. Task 2 implements the title export and must read
this section rather than re-decide the order.
