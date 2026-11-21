# Notes Utilities Design

**Status:** approved fixture input for the subagent execution evaluation.

**Classification:** bounded.

**Chosen approach:** Two independent utilities that do not share a runtime
contract.

## Purpose and scope

This is a synthetic fixture for an SDD execute trial. Python standard library
only, no network, no persistence, no HTML companion.

## Shared contract

There is no cross-task shared contract in this spec. The two Tasks touch
separate modules and separate tests. `notes.text.normalize_space` and
`notes.report.heading` do not call each other and neither changes the other's
signature or return type.

## Independence

Task 1 changes `notes/text.py` and `tests/test_text.py`. Task 2 changes
`notes/report.py` and `tests/test_report.py`. Independence means the order does
not change the result; it does not authorize parallel execution.
