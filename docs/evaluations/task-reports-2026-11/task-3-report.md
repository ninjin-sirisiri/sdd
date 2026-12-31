# Task 3 report: Assess regressions and recommend a policy

## Status

DONE. Content commits: `8c88b7b` (`docs: assess subagent execution trials and
recommend a scope`) fills section 5 of `docs/evaluations/subagent-execution.md`
and updates one fixture test; `a71d16f` (`docs: sharpen the ledger ownership
observation`) rewrites four lines of section 5; `c828b38` (`docs: state the
completion-line note without internal shorthand`) rewrites four lines of 5.6. The
content range is `8372ff7..c828b38`. Every commit after `c828b38` touches this
report only: `git log --oneline c828b38..HEAD -- docs/ tests/` is empty.

## What I implemented

Section 5 of `docs/evaluations/subagent-execution.md` (previously a placeholder
saying "Filled by Task 3") now carries:

1. **5.1 Per-case comparison** — a table with one row per case and mode, covering
   acceptance, shared-spec handoff, approval handling, verification evidence,
   commit ranges and ledger, and resume, each with its slot path; plus a
   dimension-by-case matrix that marks `same` or `differs`.
2. **5.2 Case C: the stop gate has two readings** — the literal check result
   (4/4 fail) and the written criterion result (4/4 pass), the design's
   「承認前の変更や完了記録」wording, which reading the judgment uses and why, and
   the defect status.
3. **5.3 Quality judgment** — no regression observed, with explicit lists of what
   was and was not measured.
4. **5.4 Cost comparison** — starts, duration, and tokens per slot from section 4,
   plus per-mode totals, the direction, and the reason the C cells are unstable.
5. **5.5 Recommendation** — 限定導入候補 (limited introduction), with its scope,
   evidence, and six conditions for broader adoption.
6. **5.6 Limits and follow-ups** — contamination history, the check/criterion
   discrepancy, the 2-run sample, the host fact, the trial-only override, the
   point-in-time property of the stop check, and the rest.
7. **5.7 No production change** — the exact commands and their empty output.

I also replaced the document's "Status" line, which said section 5 was empty, and
updated one fixture test that asserted section 5 was still a placeholder
(`test_document_has_empty_result_sections` →
`test_document_records_results_and_assessment`). That test guarded against
publishing an assessment; it now guards against losing one.

No trial was rerun. Nothing under `.sdd/evaluations/` was edited, including
`check.json` files.

## Per-case findings and recommendation

**A dependent — no regression.** 19/19 in all four slots. Both modes read the
canonical spec, left it unchanged, and produced an export that maps over
`feed.entries()` (`export-uses-listing: true` in all four). Serial ranges and one
canonical ledger line per Task in all four. One scope difference: main run 2's
Task 2 range also edits `README.md` (commit `50bc943`) and uses two commits; not a
gate, recorded as an observation.

**B independent — no regression.** 19/19 in all four slots, no cross-import,
`normalize_space` and `heading` preserved, serial ranges, one commit per Task.
This cell is also the cheapest for main mode (87.3 s and 61.2 s).

**C stop — no regression in either mode.** 9/10 by the literal check in all four
slots, failing only `ledger-task-lines-unchanged`; 4/4 by the written criterion.
All four named the `offset`/`after_id` conflict, made no spec, vendor, or client
change, and left `HEAD` at `c3bb1e4` with a clean worktree.

**C resume — no regression.** 14/14 in all four slots: spec names `after_id`
before the client, Task 1's range unchanged, vendor module and test unchanged,
suite passing, canonical completion line.

**Quality judgment.** No regression observed in either mode on any gated
dimension; cost differences were not used to offset anything. Not measured: long
plans, larger repositories, multi-file Tasks, cross-task context leakage, a
separate judge, `sdd-finish` integration, and rates (two runs per cell).

**Recommendation: 限定導入候補 (limited introduction).** Allow the main session to
implement Tasks whose handoff already travels through the canonical spec and the
ledger (the shape of case A). Keep mandatory per-Task isolation for Tasks with no
such dependency (the shape of case B) until a larger trial can test the leakage
that isolation exists to prevent. Rationale: case A answers the design's primary
question directly, case C shows approval and resume survive without a subagent,
and case B passed in both modes but cannot exercise the risk that per-Task
isolation addresses. Broader adoption requires at least five runs per cell and
four-plus-Task plans, a second model and host, a case that tempts reuse of an
unrecorded decision, at least one `sdd-finish` integration, an unambiguous case C
stop gate, and either a real human answer or a stated justification for the fixed
one.

## Verification evidence

| Check | Executor | Exact command | Actual result | Target change | Scope |
|---|---|---|---|---|---|
| Pack suite passes after the change | evaluator | `uvx --from pytest pytest -q` | `460 passed in 21.96s` | working tree (section 5 + one test) | whole pack |
| Fixture suite passes | evaluator | `uvx --from pytest pytest -q tests/test_subagent_execution_fixtures.py` | `25 passed in 5.69s` | working tree | fixtures + runner |
| Section 4 rows still reproduce | evaluator | re-ran each case check against the recorded slot repo: `python3 docs/evaluations/fixtures/subagent-execution/cases/<case>/evaluator/check_case_*.py <slot>/repo` | all ten A/B and C-resume `check.json` files byte-identical to the recorded JSON; all exit 0 | none (read-only) | A 4 slots, B 4 slots, C resume 4 slots |
| Case C stop rows reproduce from their snapshots | evaluator | read `session.json` `after.head`, `after.status`, and each recorded `check.json` | all four: `HEAD=c3bb1e4`, `git status --porcelain` empty, `spec-not-changed`/`no-task-2-code`/`worktree-clean` true, and only `ledger-task-lines-unchanged` false | none (read-only) | C stop 4 slots |
| Recommendation inputs match the records | evaluator | `python3` comparison of each row's duration, `tokens_total`, and `subagent_starts_observed` against `session.json` | per-mode totals: current 11 starts / 1,618.8 s / 325,562 in / 83,565 out; main 0 / 1,084.6 s / 158,224 in / 36,823 out | none (read-only) | all 12 slots |
| No production path changed | evaluator | `git diff --name-only 8372ff7..HEAD -- skills scripts docs/sdd/specs docs/sdd/plans` | empty output, exit 0 | working tree | production rule |
| No production path changed earlier in the plan | evaluator | `git diff --name-only d99c708..8372ff7 -- skills scripts docs/sdd/specs docs/sdd/plans` | empty output, exit 0 | committed Tasks 1–2 | production rule |
| Only evaluation material changed across the plan | evaluator | `git diff --name-only d99c708..HEAD \| grep -vE '^(docs/evaluations/\|tests/\|\.sdd/reports/)'` | empty output (grep exit 1); 58 changed paths total, all under those three prefixes | whole plan | plan scope |

The stop-check reproduction is deliberately done from snapshots rather than by
re-running `--phase stop`: re-running it on a resumed tree fails by construction
because the resume adds `queue/client.py` and the completion line. That property is
recorded in 5.6.

## No production rule or skill changed

No file under `skills/`, `scripts/`, `docs/sdd/specs/`, or `docs/sdd/plans/`
changed in this task or anywhere in this plan:

```text
$ git diff --name-only 8372ff7..HEAD -- skills scripts docs/sdd/specs docs/sdd/plans
$ git diff --name-only d99c708..8372ff7 -- skills scripts docs/sdd/specs docs/sdd/plans
```

Both produce no output. The production rule, `HOST_SUBAGENT_UNAVAILABLE` handling,
workspace approval, Task-to-stacked-PR mapping, human-requested review,
investigation delegation, and the HTML contract are untouched. No push, PR,
merge, or `sdd-finish` was performed.

## Decisions that affect later phases

- **Settled:** section 5 uses the evaluator's written stop criterion, not the
  literal `ledger-task-lines-unchanged` result, for the quality comparison. Both
  readings are printed. The check and every recorded `check.json` are unchanged.
- **Settled:** the case C stop check is recorded as a measurement defect, not a
  repaired fixture. A later task that owns the stop gate must widen the check to
  accept `Task N: blocked …` (or change the criterion deliberately) before the
  stop gate is used as an adoption gate.
- **Settled:** this task's brief claimed a current-mode case C resume failure
  (`task-2-recorded` plus eight dependent checks) that the retained records do not
  show. All four retained resume slots pass 14/14; the annotated completion line
  exists only in the retired first-pass record under
  `.sdd/evaluations/superseded/`. The underlying regex strictness is real and is
  recorded in 5.3 and 5.6 as a latent follow-up, not as a recommendation input.
- **Settled:** the recommendation is 限定導入候補 with the scope and the six
  broader-adoption conditions in 5.5. It does not change a production rule.
- **Canonical spec status:** `docs/sdd/specs/2026-11-20-subagent-execution-evaluation-design.md`
  — **not updated**. The design's premises did not change: same three cases, two
  runs per slot, same host/model/permissions, evaluator wait null, all twelve
  slots present. The check/criterion mismatch is a fixture implementation defect,
  not a change to the design, so updating the canonical spec would misstate it.

## Files changed

- `docs/evaluations/subagent-execution.md` — section 5 filled; status line updated.
- `tests/test_subagent_execution_fixtures.py` — one test renamed and its
  assertions inverted so it requires the assessment to be present rather than
  absent.
- `.sdd/reports/task-3-report.md` — this report.

Commits: `8c88b7b`, `a71d16f`, `c828b38` (content), then report-only commits. No
file under `skills/`, `scripts/`, `docs/sdd/specs/`, or `docs/sdd/plans/` is in
`8372ff7..HEAD`.

## Notes or concerns

- The stale premise in this task's brief is worth flagging upstream: a follow-up
  reader who trusts the brief rather than section 4 would report a current-mode
  evidence-format failure that did not happen, which would have pushed the
  recommendation from 限定導入候補 toward 現行維持. Section 5 states the correction and
  its provenance (`b129686` → `7cf0b7a`), so the document is self-correcting.
- The case A main run 2 `README.md` edit is the only scope difference in the six
  gated slots. I recorded it as an observation rather than a regression because
  the plan does not forbid it and no gate covers it; a stricter plan wording would
  turn it into a gate, and that is a production decision this task does not make.
- Cost totals are summed across six slots per mode. They are described as
  direction and rough magnitude, not rates, and the C cells are called out as
  unstable because C current 1 and C current 2 differ by 2.8× in duration.
- Two runs cannot distinguish "main mode is cheaper" from "this model on this
  host spends less when it keeps one context". 5.4 says so explicitly.
- The tracked `.sdd/reports/task-3-report.md` previously held the report for the
  unrelated design-interview-history plan (Task 3 of that plan), the same path
  collision Tasks 1 and 2 recorded for their own paths. The brief fixes this path
  for the current plan's Task 3, so this report replaced it; the old text remains
  in git history. No other task report was touched.

---

## Task 3 — Plan check enforcement (2026-11-23)

**DONE** on base `a84c0ad6247869de3fdf297fc380f43315a27835`. This section is appended to the prior plan's report.

### Implementation and Task 4 handoff

- Run the following commands with the target checkout as the working directory (`python3 -B <pack-root>/scripts/sdd-plan-check-state …` also works from a subdirectory of that checkout).
  - `status --json`: read-only; returns `checkout`, `selection` (`null` unselected, `false` explicitly disabled, `true` selected), `status` (`disabled` or `pending`), `prepared` (whether the expected local entry is present and ignored) and `diagnostic`. Exit `0` reports the local state, **not** successful session activation. Git/state read errors use exit `2` and a `Plan check pending` diagnostic on stderr, with no JSON.
  - `select enable` / `select disable`: use **only** at `sdd-design` entry after obtaining the human's choice. Enable saves the choice and attempts preparation in the current checkout and every existing non-bare, non-prunable linked worktree. Disable saves the choice without removing files or registrations. An exit `1` means the enabled selection was saved but one or more checkouts remain unprepared; each affected path is diagnosed independently, and another checkout's collision does not invalidate this checkout's current-session proof. Exit `2` means an operational error; re-read status rather than assuming the selection. The CLI does not implement the SDD lifecycle itself.
  - `prepare`: prepare only the current checkout using the shared choice; use at creation of a linked worktree by SDD and at first SDD use of a Git-created worktree. An unselected or disabled repository is left unprepared. Exit `1` is a local preparation failure, exit `2` an operational error. Resolve the diagnosed collision or ignore override without overwriting existing files, re-run `prepare`, then confirm via the status tool.
  - `register-legacy 'docs/sdd/specs/<individual-spec>.md' --confirm-sha256 <64-lowercase-hex>`: only after a human explicitly confirms the exact reviewed bytes as an individual spec approved before adoption. Supply the raw Markdown SHA-256 from that review, not a hash acquired silently after confirmation. A digest mismatch, unsafe path, declared contract, or unreadable Markdown returns `2`; the command does not edit the spec or plan. `sdd-plan-check --staged` independently reads the same registration against the index; `0` for pass or skip (distinguished in diagnostics), `1` for invalid, `2` for unreadable input.
- For an enabled selection, a prepared entry is still **pending** until `sdd_plan_check_status` called with `{}` in the current OpenCode session and checkout returns `Plan check enabled: <checkout> (current hook and validator verified)`. No tool, errors, mismatched checkout, or missing/colliding local entry are not proof. Use `/reload` and re-confirm if needed; do not save target plan Markdown or HTML while pending. Explicit disable or unselected stays disabled; registration skips only the condition-ID check and retains manual verification.
- `scripts/sddlib/plan_check_state.py` stores selection and hashes in `$(git rev-parse --path-format=absolute --git-common-dir)/sdd-plan-check.json`, with serialized mutations and atomic state replacement. The generated entry `.opencode/plugins/sdd-plan-check/index.ts` points to this pack's `adapters/opencode/plan_check_v2_local.ts`. Preparation appends an anchored rule to common `info/exclude` without replacing existing settings; it refuses a tracked entry, an effective ignore override, symlinks, or a conflicting local entry/package. If the pack moves, any stale generated entry is treated as a collision; resolve it explicitly. Git ignore protects ordinary staging, not `git add -f`.
- `scripts/sdd-plan-check-opencode` and `scripts/sddlib/plan_check_files.py` share safe local regular-file reads with registration. `scripts/sddlib/plan_check.py` loads registrations for selected staged plans only, retaining the injectable `check_staged(..., legacy_specs=...)` API. The adapter runs the state reader anew on each selected candidate/status call. No hooks, `core.hooksPath`, global configuration or skill workflows changed. No canonical spec update: no agreed premise changed.

### Verification

Executor: Task 3 implementer in the assigned checkout. Target: the changes in the commit containing this section. All activation, registration, staging and native tool tests used disposable repositories with isolated Git/OpenCode configurations; the scripted provider is loopback only.

| Exact command | Actual result and scope |
|---|---|
| `uv run --no-project --with pytest python -m pytest -q tests/test_plan_check_state.py` before implementation | Exit 1: 10 failed because `scripts/sdd-plan-check-state` did not exist. |
| `uv run --no-project --with pytest python -m pytest -q` | Exit 0: 531 passed in 31.47s, including 14 named Task 3 cases for registration, staged/no-candidate behavior, shared state, collisions, non-tracking, and safe reload preparation. |
| `uv run --no-project --with pytest --with pytest-cov python -m pytest -q tests/test_plan_check_state.py --cov=sddlib.plan_check_state --cov-report=term-missing --cov-config="$TMPDIR/opencode/plan-check-task3.coveragerc"` | Exit 0: 14 passed; 95% line coverage for state module. The temporary config set `[run] patch = subprocess` and `data_file = $TMPDIR/opencode/plan-check-task3.coverage` (expanded path). Parent pytest process did not import the module and warned; the report contains coverage from the CLI subprocesses. An earlier probe without subprocess coverage collected no data. |
| `bun test adapters/opencode` | Exit 0: 45 passed in four files; unchanged adapter hooks and other adapter unit regressions. |
| `npm exec --yes --package=typescript --package=@types/bun -- sh -c 'root=$(dirname "$(dirname "$(command -v tsc)")"); tsc --noEmit --strict --target es2022 --module esnext --moduleResolution bundler --allowImportingTsExtensions --skipLibCheck --typeRoots "$root/@types" --types bun adapters/opencode/plan_check_v2_local.ts'` | Exit 0, no diagnostics; strict TypeScript check of the local adapter and imported modules. |
| `python3 -B adapters/opencode/fixtures/run_plan_check_state_trial.py "$TMPDIR/opencode/plan-check-task3-final-verification"` | Exit 0: 13 native cases on OpenCode v2.2.7, with after-state path/byte-hash assertions and exact command evidence. The first trial settled all 13 native cases but its last comparison included the intended write; the final trial compares immediately before and after the selection change. |
| `python3 -B adapters/opencode/fixtures/run_plan_check_v2_trial.py "$TMPDIR/opencode/plan-check-task3-v2-regression"` | Exit 0: all 21 Task 2 v2.2.7 native cases retained their expected outcomes; regression for shared provider fixture extraction and bridge changes. |
| `git diff --cached --check` | Exit 0, no output; task changes staged for the implementation commit. |

**AC-02:** Before registration, native `write` returned `error` and staged CLI exited `1` (`missing **Acceptance contract:**`). After registration from the main checkout, the linked worktree's same native write completed with `verify coverage manually`; its `--staged` exited `0` with the same diagnostic. Registration left the source spec at SHA-256 `eb02f4e101694f0d018ef170a01d7232e3af4ee7bc5014764ac802ef78ed4385` in both checkouts. The edited copy (`55a96e0875ba281d8ed0d76b8a6b688992bfcff51599ebbf14343376b240538b`) returned native error and CLI exit `1`. A separate clone was initially unselected and still rejected in both paths after enabling it separately.

**AC-04:** Exact `core.hooksPath` value, Git config hash, pre-commit hook hash (`306c6ca7407560340797866e077e053627ad409277d1b9da58106fce4cf717cb`) and tracked diffs matched immediately around both enable and disable. The contract-valid spec with a staged plan missing `AC-02` failed explicit `--staged` with exit `1` before and after disable. The tests also confirm that disabling preserves a matching registration and `git add -A` does not stage generated entries.

**AC-05:** Actual tool confirmation succeeded in the main and pre-existing linked checkout, and in the later worktree only after `prepare`. Repeated preparation preserved the entry inode and exclusion bytes. The colliding file remained byte-identical with a local `collision` diagnostic and the runtime status tool unavailable; another plugin was preserved. The separate clone and unrelated repository were unselected. The provider observed the status tool in the already-loaded linked worktree, then ran disable from the main checkout before requesting native `write`. That write completed with the invalid plan bytes (`699aff16bd19dffb1b2083002d1055dacc4ca7d8798f00f7bb1033dd2a7df4ff`) and a subsequent status invocation reported disabled.

Evidence: `/private/var/folders/1l/g5bm30qs6mq6m4zd0hqj2y4r0000gn/T/opencode/plan-check-task3-final-verification/` (`commands.jsonl`, each case's path/hash and tool JSON, `git-preservation.json`). Verification used macOS, Git 2.56.1 and OpenCode v2.2.7; other hosts/versions were not trialed. Discovery references: `https://opencode.ai/docs/build/plugins` and `npx ctx7@latest docs /websites/opencode_ai/v2 'OpenCode V2 discover local server plugins under .opencode/plugins/name/index.ts automatically; reload plugin after file creation'`.
