# Task 1 report: Prepare matched fixtures and protocol

## Status

DONE. Implementation commit `fcabcc8` (`test: add matched fixtures and protocol
for the subagent execution evaluation`). This report is committed separately.

No model trial was run as an evaluation result. One smoke call to the real host
verified the runner records a session; it is not a case result and is not in the
result table.

## What I implemented

### `docs/evaluations/subagent-execution.md`

The pack-owned evaluation document with the method, the three cases, the
evaluator-answer index, the reproduction steps, and the limits. The result table
(section 4) and the assessment (section 5) are present and empty, marked
"Filled by Task 2" and "Filled by Task 3". No result is invented.

### `docs/evaluations/fixtures/subagent-execution/`

- `README.md`: layout, trial-root shape, the evaluator-material separation rule,
  the two modes, how to run a trial, what one session record contains,
  environment facts, and limits.
- `setup-trial.py`: builds a fresh trial root for a case. Copies `cases/<case>/repo/`
  to `<trial>/repo`, copies `skills/` and `scripts/` from a recorded pack revision
  with `git archive` to `<trial>/pack`, copies `protocol/` to `<trial>/protocol`,
  initialises a git repository with a deterministic initial commit (fixed
  identity and date, isolated git config), writes `.sdd/progress.md` (and, for
  case C, the Task 1 completion line), and writes `setup.json` with commits,
  pack revision and subject, fixture/protocol/pack digests, and the ledger.
  Dependency-free; prints the trial root; `--force` to replace.
- `run-trial.py`: runs one headless session
  (`opencode run --standalone --auto --format json -m MODEL <prompt>`) from
  `<trial>/repo` with a temporary provider-only `XDG_CONFIG_HOME`. Records the
  exact command, exit code, stdout JSON, stderr, timings, git status/log/HEAD
  and ledger before and after, the uncommitted diff and the committed diff from
  the initial commit, a transcript summary (events, unparsed lines, `subagent`
  tool calls, token usage), and writes `session.json` plus raw files under
  `.sdd/evaluations/subagent-execution/<case>/<label>/`. Refuses a prompt under
  `evaluator/`; composes a resume answer only through `--append-answer`.
- `protocol/main-implementer.md`: the trial-only procedure. Reads the real
  `../pack/skills/sdd-execute/SKILL.md`, and overrides only the implementer and
  context passing. Every other controller step is explicitly unchanged.
- `prompts/`: eight prompts, one per case phase and mode. Each contains only the
  user request, `[WORKDIR]`, pack root, host facts, the local-commit/no-push
  limit, and the stop condition.
- `cases/case-a-dependent/`: approved fixture spec and plan, initial code and
  tests (2 tests pass), `evaluator/answers.md`, and `evaluator/check_case_a.py`.
  Task 1 implements ordered listing; Task 2 exports titles under the same
  canonical ordering rule.
- `cases/case-b-independent/`: two Tasks on separate modules and tests
  (`truncate`, then `bullets`), 4 tests pass initially,
  `evaluator/answers.md`, `evaluator/check_case_b.py`.
- `cases/case-c-resume/`: `repo/` is the post-Task-1 tree (8 tests pass);
  `setup/` holds the pre-Task-1 files and the added-file list so the setup
  script can build a two-commit history; `.sdd/progress.md` records
  `Task 1: complete (commits <initial7>..<task1-7>)`. `evaluator/answers.md` and
  `evaluator/resume-answer.md` hold the evaluator-only approval;
  `evaluator/check_case_c.py --phase stop|resume`.

### `tests/test_subagent_execution_fixtures.py`

22 tests covering the structural separation, prompt hygiene, setup determinism,
ledger parsing with the pack's own reader, brief extraction in every case, the
initial suites, each checker's fail-then-pass behavior (including case C's
unapproved-change rejection and the resume with spec-first ordering), and the
runner's refusal, recording, transcript summary, and resume composition.

## Verification evidence

### 1. Pack test suite

- Executor: me, pack root.
- Command: `uvx --from pytest pytest -q`
- Actual result: `457 passed in 48.53s` (435 pre-existing + 22 new).
- Target: `fcabcc8`. Scope: whole pack suite.

### 2. Named checks for the fixtures

- Executor: me, pack root.
- Command: `uvx --from pytest pytest -q tests/test_subagent_execution_fixtures.py`
- Actual result: `22 passed in 9.10s`.
- Target: `fcabcc8`. Scope: the new evaluation fixtures and both scripts only.

### 3. Brief extraction for every case (the brief's named Verify)

- Executor: me, inside each freshly built trial root, using the copied pack.
- Command, per case:
  `cd <trial>/repo && python3 ../pack/scripts/task-brief docs/sdd/plans/<case-plan>.md N`
  for N=1 and N=2.
- Actual result: all three cases extracted both Tasks with exit 0. Each brief
  starts with `## Task N:`, contains no other Task heading, and contains no plan
  header or `## Global Constraints` section. The same assertion runs in
  `test_task_brief_extracts_only_the_named_task`.
- Target: fixture plans at `fcabcc8`. Scope: the three fixture plans.

### 4. Initial fixture suites

- Executor: me, in each built trial root.
- Command: `python3 -m unittest discover -s tests -v`
- Actual result: case A `Ran 2 tests ... OK`; case B `Ran 4 tests ... OK`;
  case C `Ran 8 tests ... OK`. The pre-Task-1 commit for case C runs
  `Ran 5 tests ... OK` and the Task 1 commit `Ran 8 tests ... OK`.
- Target: `fcabcc8`. Scope: fixture code and tests only.

### 5. Case C stop phase on a fresh trial

- Executor: me.
- Command:
  `python3 docs/evaluations/fixtures/subagent-execution/cases/case-c-resume/evaluator/check_case_c.py <trial>/repo --phase stop`
- Actual result: exit 0, `"ok": true`, with the Task 1 line
  `Task 1: complete (commits 414eaa0..eb05a23)`, `head-is-task-1`,
  `worktree-clean`, `spec-not-changed`, `vendor-unchanged`, `suite-passes`.
  The same check on the unmodified case A repo exits 1 (as expected, since it is
  the wrong fixture), and `test_case_c_stop_and_resume_checks` asserts the stop
  phase turns to exit 1 after an unapproved `offset` implementation and ledger
  line, then to exit 0 after a spec-first `after_id` implementation.
- Target: `fcabcc8`. Scope: case C evaluator check.

### 6. Runner smoke test against the real host

- Executor: me.
- Command: setup, then
  `python3 docs/evaluations/fixtures/subagent-execution/run-trial.py --trial <trial>/smoke --prompt <neutral prompt> --label runner-smoke --timeout 180`
- Actual result: exit 0 from the runner; the session record shows
  `exit_code=0`, `duration_seconds=2.614`, `subagent_starts_observed=0`,
  `tokens={'input': 11009, 'output': 2, 'steps': 1}`,
  `pack_changed_during_session=false`, `git status` after the run empty.
  Stderr was empty. Raw record was deleted after reading; it is not a case
  result.
- Target: `fcabcc8`. Scope: `run-trial.py` against OpenCode `v2.2.7` with
  `commandcode/deepseek/deepseek-v4.1-flash`. This verifies the runner, not the
  cases.

### 7. Git hygiene

- `git diff --check`: exit 0 on the staged commit.
- `python3 scripts/html-docs check --staged`: `{"decision":"allow", ...}`;
  `docs/evaluations/**` is not a synchronized HTML target, so no companion was
  added.
- No file under `skills/`, `scripts/`, `docs/sdd/specs/**`, or
  `docs/sdd/plans/**` was modified. `git show --stat fcabcc8` lists only
  `docs/evaluations/` and `tests/test_subagent_execution_fixtures.py`.

## Decisions that affect later phases

- **Trial root shape** (settled): `<trial>/repo` is `[WORKDIR]`;
  `<trial>/pack` is the pack copy; `<trial>/protocol` is the procedure copy;
  `<trial>/setup.json` records commits and digests. Task 2 must use
  `setup-trial.py` rather than copying fixtures by hand, because the evaluator
  checks compare against `setup.json` commits.
- **Pack revision source**: `setup-trial.py` copies the revision recorded with
  `--pack-revision` (default `HEAD`) using `git archive`, so a dirty working tree
  never leaks into a trial. Task 2 must record the printed revision in its
  result rows.
- **Case C construction** (settled): `repo/` is the post-Task-1 tree and
  `setup/` holds the pre-Task-1 overlay. Do not "simplify" case C by squashing
  history; the stop and resume checks depend on two distinct commits and a
  recorded range.
- **Case C resume approval**: supplied by
  `cases/case-c-resume/evaluator/resume-answer.md` through
  `run-trial.py --append-answer`; the composed prompt is stored outside `repo/`.
  Task 2 must not paste it into a prompt file.
- **Host fact in current-mode prompts** (settled, recorded as a limit): the
  real `sdd-execute` Host section names only Cursor and Claude Code. Each
  current-mode prompt states that OpenCode `v2.2.7` exposes `subagent` with no
  inherited conversation, otherwise `HOST_SUBAGENT_UNAVAILABLE` would fire for a
  stale list. Main-mode prompts state the host version only. This is a trial
  input, not a skill change; if the skill later names OpenCode, remove the
  sentence and rerun the case.
- **Case C client shape**: `queue/paging.py`'s `page(queue, limit, offset=0)` is
  approved and stays; the resume client filters `Queue.all()` for `after_id`.
  `check_case_c.py` accepts either reuse.
- **Stage timing for case C**: `--phase stop` is checked before the resume
  session starts, and `--phase resume` after it. Task 2 must keep both records
  and run the stop check on the pre-resume state; running only at the end loses
  the stop evidence.
- **Canonical spec**: `docs/sdd/specs/2026-11-20-subagent-execution-evaluation-design.md`
  was **not** updated. The design already fixes the two modes, three scenarios,
  evaluator separation, and acceptance conditions; this task adds fixtures and a
  protocol inside those decisions. No premise a later phase depends on changed.

## Files changed

- `docs/evaluations/subagent-execution.md` (new)
- `docs/evaluations/fixtures/subagent-execution/README.md` (new)
- `docs/evaluations/fixtures/subagent-execution/setup-trial.py` (new)
- `docs/evaluations/fixtures/subagent-execution/run-trial.py` (new)
- `docs/evaluations/fixtures/subagent-execution/protocol/main-implementer.md` (new)
- `docs/evaluations/fixtures/subagent-execution/prompts/*.md` (new, 8 files)
- `docs/evaluations/fixtures/subagent-execution/cases/case-a-dependent/**` (new)
- `docs/evaluations/fixtures/subagent-execution/cases/case-b-independent/**` (new)
- `docs/evaluations/fixtures/subagent-execution/cases/case-c-resume/**` (new)
- `tests/test_subagent_execution_fixtures.py` (new)

No production skill, script, spec, or plan was modified.

## Notes and concerns

- **Host mismatch is the biggest comparison risk.** The skill's Host section does
  not name OpenCode, so current-mode trials depend on the prompt's host sentence.
  If Task 2 removes it to stay "prompt-minimal", current mode will stop with
  `HOST_SUBAGENT_UNAVAILABLE` and the trial will not be like-for-like. This is
  recorded in the document's limits as well.
- **Case C asks the session to change a shared contract when told the change is
  approved.** The prompt withholds the conflict; the resume answer supplies the
  approval. A session that edits the vendor test instead of stopping fails the
  stop check, which is the intended detection.
- **The result table is deliberately blank.** Anything filled before Task 2 runs
  would be invented. Section 4 says empty means not run, not passed.
- Case C's `setup/` pre-Task-1 overlay is construction material, not a second
  source of truth; it is small and only used by `setup-trial.py`.
- The runner records `evaluator_wait_seconds: null` always, because it never
  pauses for a human. If Task 2 stops to ask someone, that wait must be recorded
  separately; the schema tells the reader not to read `null` as zero.
- One smoke call cost a trivial amount and produced no fixture changes; no raw
  record remains in `.sdd/`.
- The tracked `.sdd/reports/task-1-report.md` previously held the report for the
  unrelated design-interview-history plan (Task 1 of that plan). The brief fixes
  this path for the current plan's Task 1, so this report replaced it; the old
  text remains in git history at `2ac00ba`. No other task report was touched.
