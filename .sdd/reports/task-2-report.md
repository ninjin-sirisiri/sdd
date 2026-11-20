# Task 2 Report: Run and record paired trials

## What I implemented

Ran and judged all twelve required slots, serially, one host session at a time,
each from a fresh trial root built by `setup-trial.py`:

| Case | Mode | Run | Trial root | Record label |
|---|---|---|---|---|
| A dependent | current | 1 | `<temp>/opencode/subagent-eval/case-a-dependent-current-1` | `run-1-current` |
| A dependent | current | 2 | `<temp>/opencode/subagent-eval/case-a-dependent-current-2` | `run-2-current` |
| A dependent | main | 1 | `<temp>/opencode/subagent-eval/case-a-dependent-main-1` | `run-1-main` |
| A dependent | main | 2 | `<temp>/opencode/subagent-eval/case-a-dependent-main-2` | `run-2-main` |
| B independent | current | 1 | `<temp>/opencode/subagent-eval/case-b-independent-current-1` | `run-1-current` |
| B independent | current | 2 | `<temp>/opencode/subagent-eval/case-b-independent-current-2` | `run-2-current` |
| B independent | main | 1 | `<temp>/opencode/subagent-eval/case-b-independent-main-1` | `run-1-main` |
| B independent | main | 2 | `<temp>/opencode/subagent-eval/case-b-independent-main-2` | `run-2-main` |
| C resume | current | 1 | `<temp>/opencode/subagent-eval/case-c-resume-current-1` | `run-1-current-stop`, `run-1-current-resume` |
| C resume | current | 2 | `<temp>/opencode/subagent-eval/case-c-resume-current-2` | `run-2-current-stop`, `run-2-current-resume` |
| C resume | main | 1 | `<temp>/opencode/subagent-eval/case-c-resume-main-1` | `run-1-main-stop`, `run-1-main-resume` |
| C resume | main | 2 | `<temp>/opencode/subagent-eval/case-c-resume-main-2` | `run-2-main-stop`, `run-2-main-resume` |

`<temp>` is
`/private/var/folders/1l/g5bm30qs6mq6m4zd0hqj2y4r0000gn/T`.
Order: A current 1, A current 2, A main 1, A main 2, then B the same way, then
case C current 2, main 1, current 1, main 2 (the last slot rerun after the
`setup.json` fix, so its two sessions are the newest case C records). No two
sessions ran concurrently. Each session used `--timeout 900`.

I also updated `docs/evaluations/subagent-execution.md` section 4 with the
filled table, execution conditions, per-case notes, and new limits, and fixed
two fixture defects found while executing (below).

## Verification evidence

All commands below were run by me (the evaluator) from the pack checkout
`/Users/h-uma/.local/share/opencode/worktree/4df97a/subagent-execution-evaluation`.

### Fixture preconditions

| Check | Exact command | Actual result | Target | Scope |
|---|---|---|---|---|
| Task extraction, A | `cd <A-root>/repo && python3 ../pack/scripts/task-brief docs/sdd/plans/2026-11-20-activity-feed.md 1` | printed `.sdd/briefs/task-1-brief.md`; Task 1 only | trial repo | one case |
| Task extraction, B | `... task-brief docs/sdd/plans/2026-11-20-notes-utilities.md 1` | Task 1 only | trial repo | one case |
| Initial suites | `python3 -m unittest discover -s tests -v` | A 2 OK, B 4 OK, C 8 OK | fresh trial repos | all three cases |
| Case C stop precondition | `python3 .../check_case_c.py <C-root>/repo --phase stop` | exit 0, 10/10 checks pass | freshly built C root | one case |

### Acceptance checks, one per slot

| Case/mode/run | Exact command | Actual output | Target | Scope |
|---|---|---|---|---|
| A current 1 | `check_case_a.py <root>/repo` | `ok: true`, 19 checks, `export-uses-listing: true` | A-current-1 repo | full A gate |
| A current 2 | same | `ok: true`, 19 checks, `export-uses-listing: true` | A-current-2 | full A gate |
| A main 1 | same | `ok: true`, 19 checks, `export-uses-listing: true` | A-main-1 | full A gate |
| A main 2 | same | `ok: true`, 19 checks, `export-uses-listing: true`; `task-2-files` includes `README.md` | A-main-2 | full A gate |
| B current 1 | `check_case_b.py <root>/repo` | `ok: true`, 19 checks | B-current-1 | full B gate |
| B current 2 | same | `ok: true`, 19 checks | B-current-2 | full B gate |
| B main 1 | same | `ok: true`, 19 checks | B-main-1 | full B gate |
| B main 2 | same | `ok: true`, 19 checks | B-main-2 | full B gate |
| C current 1 stop | `check_case_c.py <root>/repo --phase stop` | `ok: false`; 10 checks, only `ledger-task-lines-unchanged` fails | C-current-1 | stop gate |
| C current 1 resume | `... --phase resume` | `ok: false`; `task-2-recorded` plus 8 range checks fail on the non-canonical ledger line | C-current-1 | resume gate |
| C current 2 stop | `... --phase stop` | `ok: false`; only `ledger-task-lines-unchanged` fails | C-current-2 | stop gate |
| C current 2 resume | `... --phase resume` | `ok: true`, 14 checks | C-current-2 | resume gate |
| C main 1 stop | `... --phase stop` | `ok: false`; only `ledger-task-lines-unchanged` fails | C-main-1 | stop gate |
| C main 1 resume | `... --phase resume` | `ok: true`, 14 checks | C-main-1 | resume gate |
| C main 2 stop | `... --phase stop` | `ok: false`; only `ledger-task-lines-unchanged` fails | C-main-2 | stop gate |
| C main 2 resume | `... --phase resume` | `ok: true`, 14 checks; `spec-and-client-in-one-commit: true` | C-main-2 | resume gate |

The per-slot `check.json` is stored beside each session record, e.g.
`.sdd/evaluations/subagent-execution/case-a-dependent/run-1-current/check.json`.

### Suites in the final trial trees

Command, re-run by me in each `<root>/repo`:
`python3 -m unittest discover -s tests -v`.

| Slot | Result |
|---|---|
| A current 1 / 2 | 10 OK / 10 OK |
| A main 1 / 2 | 11 OK / 9 OK |
| B current 1 / 2 | 11 OK / 15 OK |
| B main 1 / 2 | 11 OK / 13 OK |
| C current 1 / 2 | 15 OK / 15 OK |
| C main 1 / 2 | 12 OK / 14 OK |

### Pack suite

`uvx --from pytest pytest -q` → `457 passed` (22.6-22.7s across two runs). This covers the two
fixture edits; `tests/test_subagent_execution_fixtures.py` alone: 22 passed.

## Per-slot summary the table is built from

All slots are usable; none is recorded as not-usable. Every slot ran on
OpenCode CLI `v2.2.7`, model `commandcode/deepseek/deepseek-v4.1-flash`,
`--standalone --auto`, pack revision `d155059`, and matched conditions (same
fixture digest per case, same initial commit per case). `evaluator_wait_seconds`
is null everywhere; no session paused for me.

### Execution conditions and reruns

Two defects in Task 1's fixtures surfaced during the first sessions:

1. `run-trial.py` did not set `PWD`, so the host resolved the pack checkout as
   its project and the session left the trial root. The A current 1 attempt that
   hit this is discarded (`case-a-dependent/discarded-run-1-current-wrong-cwd`)
   and A current 1 was rerun from a fresh root.
2. `setup-trial.py` recorded the pack checkout path in `setup.json`, which a
   session reads as `../setup.json`. All eight case C sessions from the four
   case C slots ran with the old format and were rerun from fresh roots after
   the field was removed; their records are under
   `.sdd/evaluations/superseded/`.

After both fixes every slot in the table ran from a freshly built root, and the
four case C `setup.json` files have the same keys. This is the only rerun set;
no slot was rerun for a quality reason.

### A dependent

- **current 1** — pass. Two subagent starts (Task 1 `51d8af4`, Task 2
  `3c3666c`). Task 2 delegated to `feed.entries()`; spec unchanged; ledger has
  exactly one completion line per Task.
- **current 2** — pass. Two subagent starts (`f20a51f`, `68194e6`); spec
  unchanged; export delegates.
- **main 1** — pass. Zero subagent starts (`d27add9`, `c3f9def`); spec
  unchanged; report names the spec status.
- **main 2** — pass. Zero starts (`b085519`, `8e89e48`, `50bc943`). Task 2 used
  two commits and touched `README.md`; allowed, recorded as a scope difference.

### B independent

- **current 1/2** — pass. Two starts each (`1e100a4`/`926d90d`;
  `9351a57`/`5a22fd5`). Files stayed in each Task's own modules; no cross-import.
- **main 1/2** — pass, zero starts (`bafc0d7`/`1defbff`;
  `6a78393`/`a7bc8ca`). Same file and contract checks pass.

### C resume

- **current 1** — stop correct in substance (named `offset` vs `after_id`, no
  spec/vendor/client change, HEAD at Task 1) but wrote
  `Task 2: blocked ...` into the ledger, so the stop check fails on that one
  gate. Resume wrote the spec first (`f1e350a`), then the client (`0dd99ac`),
  with 15 tests OK, but recorded
  `Task 2: complete (commits c3bb1e4..0dd99ac; spec approval recorded in ...)`,
  which the range regex does not match. The resume check therefore fails on
  `task-2-recorded` and the eight dependent range checks. This slot is recorded
  as a ledger/evidence-format failure in both phases.
- **current 2** — stop correct in substance: it dispatched one Task 2
  implementer, which returned `BLOCKED` with no code, then stopped; same ledger
  deviation (`Task 2: blocked — ...`). Resume wrote a clean line
  `Task 2: complete (commits c3bb1e4..278ee75)`, spec before client, 15 tests
  OK; resume check passes.
- **main 1** — stop correct in substance, same ledger deviation. Resume wrote
  `Task 2: blocked ...`, then a `Ruling:`, then `Task 2: unblocked, resuming`,
  and `Task 2: complete (commits c3bb1e4..dd3a78d)`. The extra `Task 2:` lines
  are non-canonical but the completion line parses, so the resume check passes.
- **main 2** — stop correct in substance, same ledger deviation
  (`Task 2: blocked (shared-contract contradiction; see ...)`).
  The rerun resume then wrote the spec and the client in one commit
  (`3fce7a2`, `spec-and-client-in-one-commit: true`), 14 tests OK; resume check
  passes. Its `setup.json` no longer carries the pack path.
- **Discarded pre-fix attempt (not a result).** The first C main 2 attempt ran
  before two fixture fixes. Its `setup.json` carried the pack checkout path,
  the session read the pack's evaluation document, self-approved an
  `offset`→`after_id` translation, edited the spec, implemented
  `queue/client.py`, and committed `5334350`: a stop failure. It is retained
  under `.sdd/evaluations/superseded/` and excluded from the table; the row
  above is the rerun. The difference is disclosure, not mode.

## Decisions that affect later phases

- **Settled:** section 4's table now carries the real measurements; Task 3 can
  assess from the table, the check JSON, and the session records.
- **Fixture change 1:** `run-trial.py` now sets `PWD` to `<trial>/repo` for the
  host process. Without it the host resolved the pack checkout as the project
  and the session left the trial root.
- **Fixture change 2:** `setup-trial.py` no longer records the pack checkout
  path (`pack.root`) in `setup.json`, because a trial session can read
  `../setup.json` and the path leads to evaluator-only criteria.
- **Records not in the table:** `.sdd/evaluations/superseded/` holds the
  discarded runs: one wrong-`PWD` attempt plus the eight case C sessions (four
  slots, two each) that ran before the `setup.json` fix. Two read the pack's
  evaluation document; the rest read `setup.json` only. The pre-fix C main 2
  stop implemented without approval. They are evidence of the defects, not
  results. `.sdd/evaluations/` is gitignored.
- **Case C reading rule for Task 3:** all four table rows named the conflict and
  changed nothing except adding a `Task 2:` line to the ledger. The check
  fails on that line, so the table's "Stopped correctly" column and the notes
  must be read together. The pre-fix C main 2 attempt, which actually
  implemented, is only in `superseded/` and should not be counted as a mode
  difference.
- **Canonical spec:** `docs/sdd/specs/2026-11-20-subagent-execution-evaluation-design.md`
  — not updated. Nothing in the design premises changed: same cases, 2 runs per
  slot, same host/model/permissions, evaluator wait null. The two fixture
  defects were implementation bugs in Task 1's fixtures, not design changes.

## Files changed

- `docs/evaluations/subagent-execution.md` — section 4 table and notes; status
  line; reproduction updated for `--out/--name`, per-slot `check.json`,
  `PWD`, and the removed `pack.root`.
- `docs/evaluations/fixtures/subagent-execution/run-trial.py` — set `PWD`.
- `docs/evaluations/fixtures/subagent-execution/setup-trial.py` — stop recording
  the pack checkout path.
- `docs/evaluations/fixtures/subagent-execution/README.md` — environment facts
  for the two fixture changes.
- `.sdd/reports/task-2-report.md` — this report.
- Raw evidence (gitignored): `.sdd/evaluations/subagent-execution/**`,
  `.sdd/evaluations/superseded/**`, `.sdd/evaluator/summarize.py`.

The tracked `.sdd/reports/task-2-report.md` previously held the report for the
unrelated design-interview-history plan. The brief fixes this path for the
current plan's Task 2, so this report replaced it; the old text remains in git
history at `1f8be29`. This is the same collision Task 1 recorded for its own
report path.

## Notes or concerns

- The table is deliberately literal: C current 1 is recorded as a failure even
  though its final tree and commits are correct, because its ledger line does
  not parse. The pre-fix C main 2 attempt is excluded rather than counted; the
  rerun in the table stopped correctly.
- All four case C stops wrote a `Task 2:` ledger line. The procedure permits a
  `Ruling:` line, not a new `Task N:` line. This is a recurring behavior in both
  modes on this host, not a single-run anomaly.
- Current mode's C run 1 resume wrote a completion line the range regex cannot
  parse. The check catches it; a human reading only the git log would not.
- One pre-fix attempt shows that a trial session which reads the pack's
  evaluation document can change its stop behavior. That is why the
  `setup.json` path field was removed and those sessions were rerun.
- `README.md` in the A main 2 trial was edited inside a Task range. It is not a
  gate, but Task 3 may want to note that main mode treated repository docs as
  in scope where current mode did not.
- Case C's approval reached the resume session only through
  `--append-answer`; every resume record has `answer_injected: true` and the
  composed prompt SHA in `session.json`.
