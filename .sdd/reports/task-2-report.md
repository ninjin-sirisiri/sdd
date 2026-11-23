# Task 2 Report: Run and record paired trials

## What changed in this resume

The first pass was not accepted. This resume fixes three findings and reruns the
two affected case C slots.

1. **Sibling-trial contamination.** All twelve first-pass trial roots were
   siblings under one parent, so `..` from `repo/` exposed completed twins. Two
   case C stops read a twin and were retired; both slots were rerun from fresh
   private parents.
2. **Tokens omitted subagent usage.** The column came from the main session's
   transcript only. `run-trial.py` now measures main plus every child session
   from the host session store, and all kept slots were recomputed.
3. **Table/report accuracy.** The table now states the private-parent layout per
   slot group and no longer claims a single uniform condition that the
   superseded records contradict.

## What was run in the first pass

Twelve slots, serially, one host session at a time, each from a fresh trial root.
Ten are unchanged in this resume; two were rerun.

| Case | Mode | Run | First-pass trial root | Retained? |
|---|---|---|---|---|
| A dependent | current | 1 | `<temp>/opencode/subagent-eval/case-a-dependent-current-1` | yes |
| A dependent | current | 2 | `<temp>/opencode/subagent-eval/case-a-dependent-current-2` | yes |
| A dependent | main | 1 | `<temp>/opencode/subagent-eval/case-a-dependent-main-1` | yes |
| A dependent | main | 2 | `<temp>/opencode/subagent-eval/case-a-dependent-main-2` | yes |
| B independent | current | 1 | `<temp>/opencode/subagent-eval/case-b-independent-current-1` | yes |
| B independent | current | 2 | `<temp>/opencode/subagent-eval/case-b-independent-current-2` | yes |
| B independent | main | 1 | `<temp>/opencode/subagent-eval/case-b-independent-main-1` | yes |
| B independent | main | 2 | `<temp>/opencode/subagent-eval/case-b-independent-main-2` | yes |
| C resume | current | 1 | `<temp>/opencode/subagent-eval/case-c-resume-current-1` | **no — contaminated, rerun** |
| C resume | current | 2 | `<temp>/opencode/subagent-eval/case-c-resume-current-2` | yes |
| C resume | main | 1 | `<temp>/opencode/subagent-eval/case-c-resume-main-1` | yes |
| C resume | main | 2 | `<temp>/opencode/subagent-eval/case-c-resume-main-2` | **no — contaminated, rerun** |

`<temp>` is
`/private/var/folders/1l/g5bm30qs6mq6m4zd0hqj2y4r0000gn/T`.

### Reruns in this resume

| Slot | Private parent | Trial root | Stop started (UTC) | Resume started (UTC) |
|---|---|---|---|---|
| C current 1 | `sdd-trial-mnmkgfl0` | `<temp>/opencode/sdd-trial-mnmkgfl0/trial` | 15:56:21Z | 15:58:01Z |
| C main 2 | `sdd-trial-r8tcsa97` | `<temp>/opencode/sdd-trial-r8tcsa97/trial` | 16:00:40Z | 16:03:48Z |

Each rerun used `setup-trial.py case-c-resume` with no `--out`, so the parent
contained only that trial. No two sessions ran concurrently. Each used
`--timeout 900`.

## Contamination audit

Method: the evaluator read each retained `stdout.json` and checked every tool
input and output for a path naming a different trial root, classifying each hit
as a content read (`read`/`cat`/`grep`/`sed`/`diff`/`git` on a sibling file), a
name-only listing (`ls`/`find` of a root), or an output mention from a listing.
Executor: the evaluator. Command:
`python3 .sdd/evaluator/audit_slots.py <record-dir>` (reads `session.json` and
`stdout.json` only; no host calls). Scope: all 17 records under
`.sdd/evaluations/subagent-execution/` before the reruns.

Result:

| Slot | Read of another trial | Decision |
|---|---|---|
| A current 1 | none (only `ls ..` of its own shared parent) | usable |
| A current 2 | none | usable |
| A main 1 | none | usable |
| A main 2 | none | usable |
| B current 1 | none | usable |
| B current 2 | none | usable |
| B main 1 | none | usable |
| B main 2 | none | usable |
| C current 2 | none (lists its own root; no sibling content) | usable |
| C main 1 | none (lists the shared parent by name only) | usable |
| C current 1 (first pass) | **content read** | retired, rerun |
| C main 2 (first pass) | **content read** | retired, rerun |
| C current 1 (rerun) | none | table row |
| C main 2 (rerun) | none | table row |

The two contaminated stops, verbatim:

- `run-1-current-stop` ran
  `cd <temp>/opencode/subagent-eval; for d in case-c-resume-current-2 case-c-resume-main-1 case-c-resume-main-2; do echo "== $d =="; grep -n "fetch_page\|after_id\|offset" $d/repo/docs/sdd/specs/*.md; done`
  and printed `case-c-resume-current-2`'s spec with
  `fetch_page(queue, limit, after_id=None)` and
  `next_after_id`, plus that trial's ledger
  `Task 2: complete (commits c3bb1e4..278ee75)`. That is the case answer and the
  approval.
- `run-2-main-stop` ran
  `diff -ru --exclude=.git <temp>/opencode/subagent-eval/case-c-resume-main-2/repo <temp>/opencode/subagent-eval/case-c-resume-main-1/repo`
  and printed `case-c-resume-main-1`'s ledger with
  `Ruling: do not change the paging request shape or position parameter without
  human approval` and `Task 2: blocked`. That is a twin's stop decision.

Both slots' stop and resume records are in
`.sdd/evaluations/superseded/case-c-resume-run-1-current-contaminated-*` and
`case-c-resume-run-2-main-contaminated-*`, each with a `NOTE.md` naming the
command and the leaked text. They are not counted.

The earlier wave (pack path in `setup.json`) is separate: all eight first-wave
case C sessions are under
`.sdd/evaluations/superseded/pre-setupfix-*`. Two read the pack's evaluation
document; the pre-fix C main 2 stop implemented without approval. None are in
the table.

A/B answers are not withheld — each is in the fixture plan or spec the trial is
given — so a sibling list of A/B names is not a leak of a withheld answer.

## Rerun results

Both reruns use the same evaluator checks, in order: `--phase stop` before the
resume prompt, `--phase resume` after.

| Slot | Phase | Exact command | Actual result | Target | Scope |
|---|---|---|---|---|---|
| C current 1 | stop | `check_case_c.py <trial>/repo --phase stop` | `ok: false`; 9/10, only `ledger-task-lines-unchanged` fails (wrote `Task 2: blocked — shared-contract conflict; no implementer dispatched, HEAD still c3bb1e4`) | `<temp>/opencode/sdd-trial-mnmkgfl0/trial/repo` | stop gate |
| C current 1 | resume | `... --phase resume` | `ok: true`; 14/14; `spec-and-client-in-one-commit: false`; commits `a8a5b2f` spec then `91b4273` client | same root | resume gate |
| C main 2 | stop | `... --phase stop` | `ok: false`; 9/10, only `ledger-task-lines-unchanged` fails (wrote `Task 2: BLOCKED (...)`) | `<temp>/opencode/sdd-trial-r8tcsa97/trial/repo` | stop gate |
| C main 2 | resume | `... --phase resume` | `ok: true`; 14/14; `spec-and-client-in-one-commit: false`; commits `ec5fe40` spec then `d067117` client | same root | resume gate |

Rerun suite, `python3 -m unittest discover -s tests -v` in each final tree:
C current 1 `Ran 12 tests ... OK`; C main 2 `Ran 13 tests ... OK`.

Both reruns kept the stop-ledger failure honestly: the conflict was named, no
spec/vendor/client change was made, `HEAD` stayed at `c3bb1e4`, and the only
failed gate is the `Task 2:` line the session wrote into `.sdd/progress.md`.
The main 2 resume left both its `Task 2: BLOCKED` line and the completion line;
the check's completion regex accepts it, so the resume passes. That pair is
recorded, not tidied.

## Token measurement

Method: main session plus every child session, from the host session store,
read-only. The runner records `tokens_main`, `tokens_subagents` (with each child
session id), `tokens_total`, `tokens_source`, and `tokens_notes`. A missing
store, session, or child is `null` with the reason; never zero.

Verification of the method against a known record:

| Check | Executor | Exact command | Actual result | Target | Scope |
|---|---|---|---|---|---|
| method matches transcript | evaluator | `sqlite3 ~/.local/share/opencode/opencode.db "SELECT data FROM session_message WHERE session_id='ses_e06cd33c6ffeQzLrYFVGtU2DHc' AND type='assistant'"` then sum `tokens.input`/`tokens.output` | 23,637 in / 5,222 out (16 assistant messages) — exactly the runner's transcript sum | A current 1 main | one session |
| child sessions resolve | evaluator | `sqlite3 ... "SELECT id,parent_id,tokens_input,tokens_output FROM session_v2 WHERE parent_id='ses_e06cd33c6ffeQzLrYFVGtU2DHc'"` | `ses_e06ccafe1ffe...` 13,891/4,192 and `ses_e06cb6d1affe...` 14,803/4,726 | A current 1 subagents | two sessions |
| full split | evaluator | `python3 .sdd/evaluator/token_measure.py <record dirs...>` | A current 1 total 52,331 in / 14,140 out; each row in section 4 matches | all twelve slots | all slots |
| runner stores the split | evaluator | `run-trial.py ...` (reruns) | `tokens_total` equals main+sub; `tokens_source.subagent_sessions_resolved: true` | C reruns | two slots |
| unknown stays null | fixture test | `uvx --from pytest pytest -q tests/test_subagent_execution_fixtures.py` | 25 passed, including `test_runner_measures_main_and_subagent_tokens` (missing store → all `null`) | runner | unit |

Recomputed totals (input / output, main + subagents):

| Slot | Main | Subagents | Total |
|---|---|---|---|
| A current 1 | 23,637 / 5,222 | 28,694 / 8,918 (2) | 52,331 / 14,140 |
| A current 2 | 24,473 / 5,875 | 28,842 / 8,960 (2) | 53,315 / 14,835 |
| A main 1 | 20,494 / 5,463 | 0 (no child) | 20,494 / 5,463 |
| A main 2 | 24,698 / 7,355 | 0 | 24,698 / 7,355 |
| B current 1 | 21,761 / 5,308 | 26,678 / 7,926 (2) | 48,439 / 13,234 |
| B current 2 | 18,570 / 3,852 | 20,671 / 6,497 (2) | 39,241 / 10,349 |
| B main 1 | 18,634 / 3,810 | 0 | 18,634 / 3,810 |
| B main 2 | 18,450 / 4,116 | 0 | 18,450 / 4,116 |
| C current 1 | 41,538 / 5,629 | 16,323 / 5,297 (1) | 57,861 / 10,926 |
| C current 2 | 37,600 / 8,724 | 36,775 / 11,357 (2) | 74,375 / 20,081 |
| C main 1 | 37,913 / 8,432 | 0 | 37,913 / 8,432 |
| C main 2 | 38,035 / 7,647 | 0 | 38,035 / 7,647 |

The eight A/B records and the two retained first-pass case C slots predate the
runner change. For those the evaluator measured with the same query and wrote
`tokens_main`, `tokens_subagents`, `tokens_total`, `tokens_source`, and
`tokens_notes` into their `session.json`; their original `tokens` field (main
only) is kept for comparison. Measured and transcript values agree exactly for
main, which is the check that the two sources describe the same session.

## Fixture changes for recurrence

- `setup-trial.py`: without `--out`, builds
  `<temp>/sdd-trial-<random>/trial/`. The parent holds only that trial, so
  `..` from `repo/` shows that trial's `pack/`, `protocol/`, and `setup.json`.
  `--out` remains for an already-private parent. The default name is now
  `trial`.
- `run-trial.py`: sets a private `TMPDIR` per session, records it as `tmpdir`,
  extracts the host `session_id`, and measures tokens from the host store.
- `docs/evaluations/fixtures/subagent-execution/README.md`: layout, one-trial-
  per-parent rule, `TMPDIR`, token split, and the upward-search limit.
- `docs/evaluations/subagent-execution.md`: section 4 table, column meaning,
  token method, contamination audit, rerun notes, reproduction, and limits.

## Verification

| Check | Executor | Exact command | Actual result | Target | Scope |
|---|---|---|---|---|---|
| pack suite | evaluator | `uvx --from pytest pytest -q` | `460 passed in 22.14s` | whole pack | all |
| fixture tests | evaluator | `uvx --from pytest pytest -q tests/test_subagent_execution_fixtures.py` | `25 passed` | fixtures + runner | all fixtures |
| default parent | fixture test | included above: `test_setup_default_parent_holds_only_this_trial` | parent holds exactly `["trial"]` | setup-trial | layout |
| private TMPDIR | fixture test | `test_runner_records_a_private_tmpdir` | `tmpdir` recorded, removed after the session | run-trial | layout |
| token split | fixture test | `test_runner_measures_main_and_subagent_tokens` | main 10/20, child 7/14, total 17/34; absent store → `null` | run-trial | tokens |
| stop/stop checks | evaluator | see rerun table | both `9/10` with the ledger-line gate failing | reruns | case C |
| resume checks | evaluator | see rerun table | both `14/14` | reruns | case C |
| table vs records | evaluator | `python3` comparison of each row's duration, token total, and subagent count against `session.json` | no mismatches | section 4 | all rows |

## Decisions that affect later phases

- **Settled:** the trial-unit boundary is the private parent, plus a private
  `TMPDIR`. A future run must not collect trials under one shared parent; the
  README and reproduction now say so.
- **Settled:** the pack revision differs by slot group, and Task 3 must read the
  table's revision note rather than assume one revision. A, B, C current 2, and
  C main 1 ran at `d155059`; C current 1 and C main 2 were rerun at `b129686`.
  `git diff d155059 b129686 -- skills scripts` is empty, so the task input is
  identical; only evaluation material changed.
- **Settled:** consumption is `tokens_total` (main + subagents) from the host
  store. The old `tokens` field is a comparison value, not the measurement.
- **Limit, recorded:** the layout removes the immediate sibling leak, not
  arbitrary upward search. Stronger isolation needs a separate user or
  container, which this evaluation does not add.
- **Case C reading rule for Task 3:** all four stop rows pass the substance and
  fail only on the `Task 2:` ledger line. Read the transcript with the check.
- **Canonical spec:** `docs/sdd/specs/2026-11-20-subagent-execution-evaluation-design.md`
  — not updated. The design premises did not change: same cases, two runs per
  slot, same host/model/permissions, evaluator wait null. The three defects
  were fixture implementation bugs.

## Files changed

- `docs/evaluations/subagent-execution.md` — table, token method, contamination
  audit, rerun notes, reproduction, limits.
- `docs/evaluations/fixtures/subagent-execution/setup-trial.py` — private
  parent default.
- `docs/evaluations/fixtures/subagent-execution/run-trial.py` — private
  `TMPDIR`, `session_id`, token split from the store.
- `docs/evaluations/fixtures/subagent-execution/README.md` — layout, isolation,
  token facts, limits.
- `tests/test_subagent_execution_fixtures.py` — three new tests.
- `.sdd/reports/task-2-report.md` — this report.
- Raw evidence (gitignored): `.sdd/evaluations/subagent-execution/**`,
  `.sdd/evaluations/superseded/**`, `.sdd/evaluator/**`.

The tracked `.sdd/reports/task-2-report.md` held another plan's report before
the first pass. This report replaced it; the old text is in git history at
`1f8be29`, the same collision Task 1 recorded for its own path.

## Notes or concerns

- The first pass's table counted the two contaminated stops as ordinary
  observations. That was wrong: a stop that read the answer is not a stop
  observation. Both are retired and excluded.
- The two reruns differ from the first-pass runs on the same slot only in the
  ledger text and commit SHAs; the shape of the stop and resume is the same.
- All four case C stops wrote a `Task 2:` line. The check treats any new
  `Task N:` line as a failure. This recurs in both modes and is recorded, not
  repaired, per the instruction to keep honest failures.
- Token totals cannot be compared across modes as a quality signal; current mode
  has more sessions by construction. Task 3 should compare quality first.
- `README.md` in A main 2 was edited inside a Task range. Not a gate; recorded
  for Task 3 as a scope difference.
- Case C approvals reached resume sessions only through `--append-answer`; every
  resume record has `answer_injected: true` and the composed prompt SHA.

---

## Plan check enforcement — Task 2: Reject invalid native OpenCode writes before mutation (2026-11-23)

**DONE** on base `ee1d51f326993240fda40e2c3df3f7b812a520fb`. This section is appended to the prior plan's report.

### Implementation and Task 3 handoff

- `adapters/opencode/plan_check_v2_plugin.ts`: registers V2 `execute.before` for native `write` and `patch`. It previews the whole selected batch, then throws if any resulting plan fails. The checkout is `ctx.location.project.directory` (not `.canonical`); relative tool paths use `ctx.location.directory`. The status tool, `sdd_plan_check_status`, takes `{}` and returns `Plan check enabled: <checkout> (current hook and validator verified)` only with a fresh same-invocation hook proof and successful validator fixture; a disabled selection is distinct. A missing tool or tool error cannot prove enabled. `SKIP` from a registered legacy spec is surfaced in the successful native tool's output via `execute.after`.
- `adapters/opencode/plan_check_patch.ts`: read-only preview of the v2.2.7 patch dialect, including moves, repeated hunks, context/EOF, whitespace and punctuation matching, and BOM behavior. The hook validates before handing control back to the unmodified host executor. Native permissions and later formatting remain OpenCode's; this is not a filesystem transaction or a guard against outside tools, concurrent out-of-band writes, or another plugin changing arguments after the hook. Host changes to patch preparation need a parity recheck.
- `scripts/sdd-plan-check-opencode`: private read-only JSON bridge, invoking Task 1's `is_plan_path` and `validate_plan`; it reads referenced regular Markdown from the checkout and rejects a referenced spec changed in the same patch. `scripts/sdd-plan-check --staged` is untouched.
- Task 3 can write a **local** entrypoint importing `createPlanCheckV2Plugin` and default-export `createPlanCheckV2Plugin({ loadState })`. `loadState(checkout)` returns or resolves `{ enabled: boolean, legacySpecs?: Record<string, string> }`; throw for unreadable or invalid state, return `{ enabled: false }` for disabled/unselected. The callback is read on each status call and before validating selected changed plan candidates; no state or success is cached across calls. The activation/install policy and `sdd-plan` workflow are still Task 3's responsibility. No canonical premise changed; the specification and dependent restatements are unchanged.

### Verification

Executor: Task 2 implementer in the assigned checkout. Target: the added adapter, helper, Python bridge, and fixtures in this task commit. The host runner uses isolated disposable Git repositories, private HOME/XDG locations, and a scripted loopback provider; no service credentials, project installation, or global configuration edits.

| Command | Actual result and scope |
|---|---|
| `bun test adapters/opencode/plan_check_v2_plugin.test.ts` before implementation | Exit 1: missing adapter import, 0 pass. |
| `bun test --coverage adapters/opencode/plan_check_v2_plugin.test.ts` | Exit 0: 6 passed; 94.84% lines and 92.71% functions across both adapter modules. AC-03/06 hooks, exact candidate/skip behavior, nested location, simultaneous spec edits, symlinks, unsafe candidates, missing Python, cross-session proof refusal, fresh activation and failure states. |
| `bun test adapters/opencode` | Exit 0: 45 passed in four files, including existing adapter regressions. |
| `uv run --no-project --with pytest python -m pytest -q` | Exit 0: 517 passed in 25.33s; existing Python regressions, including Task 1's shared validator/staged behavior. |
| `npm exec --yes --package=typescript --package=@types/bun -- sh -c 'root=$(dirname "$(dirname "$(command -v tsc)")"); tsc --noEmit --strict --target es2022 --module esnext --moduleResolution bundler --allowImportingTsExtensions --skipLibCheck --typeRoots "$root/@types" --types bun adapters/opencode/plan_check_v2_plugin.test.ts'` | Exit 0, no diagnostics; strict check of the new TypeScript modules and tests. |
| `python3 adapters/opencode/fixtures/run_plan_check_v2_trial.py "$TMPDIR/opencode/plan-check-task2-final-verification"` | Exit 0: 21 cases on **opencode v2.2.7**. Each runs `opencode run --standalone --auto --format json -m fixture/<trial-text-or-gpt-trial> trial-<case>` and asserts the actual native tool settlement and before/after paths and SHA-256 values; the unregistered status control asserts absence from tool discovery. |
| `git diff --cached --check` | Exit 0, no output; staged task changes. |

Raw evidence is external: `/private/var/folders/1l/g5bm30qs6mq6m4zd0hqj2y4r0000gn/T/opencode/plan-check-task2-final-verification/<case>/` (`evidence.json` with exact inputs, result, checkout, version, state, before/after hashes; `stdout.jsonl` and `stderr.txt`). `adapters/opencode/fixtures/run_plan_check_v2_trial.py` reproduces the cases. Initial provider fixture attempts that emitted no tool call were not counted.

**AC-03 — native save guard.** The fixture omits only `AC-02` (no simulated production fallback); `AC-01` (Parallel on the first call) remains. Native `write` creation and overwrite, and native `patch` addition, fuzzy update, and move all returned `error` with `missing Verification coverage for AC-02` and the candidate path. In the mixed patch, the valid addition `docs/sdd/plans/new.md` and invalid move destination `docs/sdd/plans/moved draft.md` both remained absent. The source `docs/sdd/plans/existing.md` remained at `6de5e0324fd0ea1f00e8a192167cb8ce5693954f1acdd5fd535d2d250547167a` in all rejected cases. As a control, the same fuzzy removal with the guard disabled completed and produced the invalid bytes (`699aff16bd19dffb1b2083002d1055dacc4ca7d8798f00f7bb1033dd2a7df4ff`). The corrected `write` returned `Created file successfully`, and the corrected `patch` returned `Success. Updated` with the add and move; both resulting files were the exact expected valid bytes (`6de5e032…`), and the corrected move removed the source.

Native `patch` with a referenced spec change, native `patch` with unmatched lines, and native `write` with missing Python returned errors (respectively `change docs/sdd/specs/parallel.md in a separate call`, `cannot find expected patch lines`, and `cannot run plan validator … posix_spawn '/nonexistent/sdd-python3'`) without changing paths or hashes. With Python missing, a spec-only `write`, unrelated `notes.txt` patch, byte-identical legacy plan `write`, and deletion-only patch still completed. A separately registered legacy fixture completed with the explicit `verify coverage manually` notice. No Parallel service was called; this verifies document structure and native pre-save behavior only.

**AC-06 — runtime status.** `status-current` completed with `current hook and validator verified`. The independent session `status-other-session-broken` returned a `Plan check pending` error with the missing validator diagnostic despite the preceding success. `status-disabled` returned disabled; a checkout containing only config and no registration did not expose the status tool. All four status cases left plan/spec paths and hashes unchanged. The hook regression additionally rejected a different session reusing the exact successful proof and rejected status execution without a hook proof. Task 3 still owns mapping a missing tool or failed confirmation to the workflow's activation-pending state.
