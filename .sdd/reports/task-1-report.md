# Task 1 report
Status: DONE
- Implemented: `scripts/sddlib/html_finish.py` (automatic part, CSS checks, split/replace), embedding in `assemble_page`/HTML worker, checks in `html_policy.py`, version 0.12.0.
- Evidence (executor: main session; scope: Task 1 working tree, committed below):
  - `python3 -m pytest -q tests/test_html_worker.py` → 127 passed
  - `python3 -m pytest -q tests/test_html_finish.py tests/test_html_policy.py tests/test_html_authored.py tests/test_html_assembly.py tests/test_html_semantic.py tests/test_html_host_api.py tests/test_html_docs.py` → 361 passed (AC-01, AC-03, AC-11, AC-14, AC-16)
  - `python3 -m pytest -q tests/test_html_worker_hook.py tests/test_claude_adapters.py tests/test_html_auto.py` → 214 passed, 1 skipped
  - AC-01 Chromium: assembled page alone in an empty directory → fontFamily `ui-sans-serif, system-ui, sans-serif`, 1 style sheet
- Later phases: `split_page(...).rest` equality is the test for "only the automatic part changed"; warnings `stylesheet-linked`, `stylesheet-outdated`.
- Spec: docs/sdd/specs/2026-12-31-html-embedded-css-design.md. Approved documents unchanged.
