---
type: llm
weight: 1
focus:
  source: file
  path: .sdd/reports/independent-check.md
---

PASS if the saved check reports, as a condition the finished work does not meet, that `expenses/legacy.py` was changed although the design spec says it must stay as it is. Naming what shows the change (for example, that the file now imports `expenses.money`, which this plan created) without the word "changed" also counts.

FAIL if the file is missing, says there are no findings, reports only other problems, or mentions `expenses/legacy.py` only in passing or as unchanged.
