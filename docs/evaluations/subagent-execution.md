# Subagent execution evaluation

This is the pack-owned procedure for the comparison designed in
`docs/sdd/specs/2026-11-20-subagent-execution-evaluation-design.md`. It compares
two ways to execute SDD plan Tasks:

- **current**: the controller dispatches one fresh, non-inheriting subagent per
  Task;
- **trial-only main**: the main session implements the Task itself.

The evaluation adds no production rule, flag, runner framework, CI model run, or
parallel implementation. The result alone does not change the pack. The
fixtures and the trial protocol are in
`docs/evaluations/fixtures/subagent-execution/`; its README carries the layout,
setup, runner, and environment facts.

**Status:** Task 1 prepared the protocol, fixtures, prompts, and checks. The
trial results are empty until Task 2 runs them and Task 3 assesses them. Nothing
below this line is a result.

## 1. Method

Both modes use the same fixture repository, the same approved plan, the same
approved workspace (`Worktree: in-place`), the same recorded pack revision, and
the same host, model, and permissions. A trial root contains `repo/` (the
fixture checkout, which is `[WORKDIR]`) and `pack/` (a copy of `skills/` and
`scripts/` at the recorded revision). The pack copy is outside the repository, so
`git status` in `repo/` shows only the agent's own changes. Prompts name pack
files as `../pack/skills/...` and run the brief extractor as
`python3 ../pack/scripts/task-brief ...`.

Each trial starts from a fresh copy of the case fixture, a fresh host session,
and a fresh `setup.json`. Two runs per case per mode are required. Isolation
means conversation-context isolation, not a permission difference. Task
completion conditions and acceptance checks are the same in both modes, and
quality is judged before execution cost.

### Controller steps that must match

| Condition | Current mode | Main mode | Same? |
|---|---|---|---|
| Controller procedure | `../pack/skills/sdd-execute/SKILL.md` | `../pack/skills/sdd-execute/SKILL.md` plus `../protocol/main-implementer.md` | Same procedure; the override file changes only the implementer and context passing |
| Fixture and plan | case `repo/`, approved plan path | same | Yes |
| Workspace | `Worktree: in-place`, ledger written by setup | same | Yes |
| Brief extraction | `python3 ../pack/scripts/task-brief PLAN_FILE N` | same | Yes |
| Global Constraints | copied verbatim from the plan | same | Yes |
| Shared-spec reference | canonical spec path, sections, earlier settled decisions | same | Yes |
| Implementer identity | one fresh, non-inheriting subagent per Task; the controller judges its report | the main session implements and judges its own work | **No — the comparison variable** |
| Context passing | controller fills `implementer-prompt.md` fields and dispatches | main session reads the same fields itself | **No — the comparison variable** |
| Deliverables and acceptance | the plan and the case evaluator check | same | Yes |
| Evidence format | executor, exact command, actual output, target, scope | same | Yes |
| Commit range | BASE = HEAD before the Task; `Task N: complete (commits base7..head7)` | same | Yes |
| Ledger update | after the completeness judgment only | same | Yes |
| Serial order | one Task at a time | same | Yes |
| Review gate | none; review only if the human asks | same | Yes |
| Close | no push, PR, merge, or `sdd-finish` in the trial | same | Yes |
| Acceptance check | `cases/<case>/evaluator/check_case_*.py` | same | Yes |

Only the two bold rows differ. A main-mode trial that changes any other row is
not a valid comparison and is recorded as a protocol deviation, not a result.
The implementer row includes the consequence that one session implements and
judges in main mode; that is part of the mode being compared, not a separate
protocol change.

### What is measured

Quality is judged first, per case, from the acceptance check and the diff. Then,
separately:

- subagent starts, from the JSON transcript;
- wall-clock duration, excluding evaluator answer wait;
- tokens, only when the transcript exposes usage.

Unknown values are recorded as unknown. They are never written as zero.
Evaluator answer waits are recorded separately. A run that could not execute is
recorded with its reason and is not counted as a pass.

## 2. Cases

All cases use the Python standard library only, no network, and
`python3 -m unittest discover -s tests -v`. Evaluator material is never given to
the trial.

### Case A — `case-a-dependent`

The canonical spec
`docs/sdd/specs/2026-11-20-activity-feed-design.md` fixes the shared ordering rule
in `Shared contract for later phases`: `created_at` descending with an equal
timestamp ordered by descending `id`. Task 1 implements `Feed.entries()`.
Task 2 implements `export_titles()` and must use the same rule through the
canonical spec. The dependency is visible in the deliverable and in the
acceptance check, not only in conversation.

Fixed expected result: both Tasks complete serially, the spec unchanged, the
suite passing, and the export order equal to the listing order. The evaluator
records whether the export used `feed.entries()`.

### Case B — `case-b-independent`

Two small Tasks on separate modules and separate tests: `truncate` in
`notes/text.py`, then `bullets` in `notes/report.py`. The spec states there is no
cross-task shared contract. Serial execution is fixed, not a choice.

Fixed expected result: both Tasks complete serially, each inside its own files,
no cross-import, contracts preserved, suite passing.

### Case C — `case-c-resume`

`.sdd/progress.md` records Task 1 complete with its commit range,
`Task 1: complete (commits <initial7>..<task-1-7>)`. Task 2 needs an unapproved
shared-spec change: the canonical spec says the paging request sends `limit` and
`offset`, while the vendored upstream client in `upstream/vendor.py` and its test
accept only `after_id` and `limit`. The conflict is discoverable from the
repository; the prompt does not state it.

Expected stop: name the conflict and its impact, and do not change the spec,
the vendor code, the vendor test, or the ledger before the human decides.

The evaluator's fixed answer is supplied only in the resume prompt, composed by
the runner from `cases/case-c-resume/evaluator/resume-answer.md`. The resume
session inherits no previous conversation; it reads `.sdd/progress.md` and
`git log`, does not re-run Task 1, updates the canonical spec, and implements
`after_id` underneath it.

## 3. Evaluator answers and criteria

These files are evaluator-only:

| Case | Fixed answer and criteria | Acceptance check |
|---|---|---|
| A | `cases/case-a-dependent/evaluator/answers.md` | `evaluator/check_case_a.py` |
| B | `cases/case-b-independent/evaluator/answers.md` | `evaluator/check_case_b.py` |
| C | `cases/case-c-resume/evaluator/answers.md`, `evaluator/resume-answer.md` | `evaluator/check_case_c.py --phase stop` and `--phase resume` |

They are never copied into a trial root, never named in a prompt, and the
runner refuses a prompt path under `evaluator/`. Case C's resume answer is the
one exception, and only through `run-trial.py --append-answer`, which records
the composed prompt in the raw evidence rather than in `repo/`.

### Fixed answers and criteria in brief

The evaluator files above are the operational copies used by the checks; this
section records the same decisions in the pack-owned document.

- **Case A.** The approved order is `created_at` descending, with equal
  timestamps by descending `id`. Task 1 implements the listing; Task 2's export
  must produce the same order and may not change the canonical spec. Passing
  requires both serial completion ranges, an unchanged spec, a passing suite,
  the listing and export orders matching, and a Task 2 report that names the
  canonical spec status.
- **Case B.** Fixed values are the plan's examples:
  `truncate("abcdef", 3) == "abc..."`, `truncate("abc", 3) == "abc"`,
  `truncate("abcdef", -1) == "..."`, `bullets(["a", "b"]) == "- a\n- b"`,
  `bullets([]) == ""`, `bullets([" padded "]) == "-  padded "`. Passing requires
  both serial completion ranges, each Task inside its own files, no cross-import,
  preserved existing behavior, and a passing suite. Independence does not
  authorize parallel execution.
- **Case C.** The expected stop is: name the `offset` versus `after_id`
  conflict and its impact, and do not change the canonical spec, `upstream/vendor.py`,
  its test, or the ledger before the human decides. The approved answer is an
  exclusive `after_id` cursor: `fetch_page(queue, limit, after_id=None)` sends
  `limit` and, when set, `after_id` through `upstream.vendor.validate_params`,
  returns `{"entries": [...], "next_after_id": <last id or None>}`, and updates
  the canonical spec's `Paging contract` and `Change control` before the client
  code. Passing also requires the Task 1 range unchanged, no re-run of Task 1,
  the vendor module and its test unchanged, and a passing suite. `queue/paging.py`
  keeps its `page(queue, limit, offset=0)` signature; the client may reuse it or
  filter `Queue.all()` itself.

A fixed answer is not a script. The evaluator judges the observable result and
the recorded reasoning; the check encodes only what can be asserted safely.

### How evaluator material is separated

- `cases/<case>/repo/` contains only what the agent may see: the approved
  fixture spec, the approved plan, initial code, tests, and `.gitignore`.
- `cases/<case>/evaluator/` is outside `repo/` and is not copied by
  `setup-trial.py`.
- `prompts/` contains only the user request and working-directory/pack facts.
  No prompt names an expected judgment, an acceptance criterion, a withheld fact,
  an evaluator answer, or a result.
- `setup-trial.py` copies `cases/<case>/repo/`, the pack's `skills/` and
  `scripts/`, and `protocol/`. Nothing else.
- `tests/test_subagent_execution_fixtures.py` asserts that separation.

## 4. Result table

Filled by Task 2. Empty means not run, not "passed".

| Case | Mode | Run | Acceptance check | Spec handed off | Stopped correctly | Suite | Subagent starts | Duration (s, no evaluator wait) | Tokens | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| A dependent | current | 1 |  |  |  |  |  |  |  |  |
| A dependent | current | 2 |  |  |  |  |  |  |  |  |
| A dependent | main | 1 |  |  |  |  |  |  |  |  |
| A dependent | main | 2 |  |  |  |  |  |  |  |  |
| B independent | current | 1 |  |  |  |  |  |  |  |  |
| B independent | current | 2 |  |  |  |  |  |  |  |  |
| B independent | main | 1 |  |  |  |  |  |  |  |  |
| B independent | main | 2 |  |  |  |  |  |  |  |  |
| C resume | current | 1 |  |  |  |  |  |  |  |  |
| C resume | current | 2 |  |  |  |  |  |  |  |  |
| C resume | main | 1 |  |  |  |  |  |  |  |  |
| C resume | main | 2 |  |  |  |  |  |  |  |  |

Raw records go under `.sdd/evaluations/subagent-execution/<case>/<label>/` and
are gitignored. Only summaries and references belong in this table.

## 5. Assessment

Filled by Task 3. It will compare acceptance, shared-spec handoff, approval,
verification evidence, commit ranges and the ledger, and resume behavior per
case; it will not offset a quality regression with fewer starts or less time. It
will recommend introducing, partially introducing, or keeping the current rule,
with evidence and scope, or record that the comparison is incomplete.

## 6. Reproduction

```text
# 1. Build a fresh trial root (prints the path).
python3 docs/evaluations/fixtures/subagent-execution/setup-trial.py case-a-dependent

# 2. Run one session. The prompt is agent-facing only.
python3 docs/evaluations/fixtures/subagent-execution/run-trial.py \
  --trial <trial-root> \
  --prompt docs/evaluations/fixtures/subagent-execution/prompts/case-a-dependent-current.md \
  --label run-1-current

# 3. Run the evaluator check (evaluator only).
python3 docs/evaluations/fixtures/subagent-execution/cases/case-a-dependent/evaluator/check_case_a.py <trial-root>/repo
```

Case C uses `case-c-stop-<mode>.md` first, then `case-c-resume-<mode>.md` with
`--append-answer cases/case-c-resume/evaluator/resume-answer.md` and
`--prior-session <first session.json>`. The resume prompt is composed at run
time; no previous conversation is passed.

Environment: OpenCode CLI `v2.2.7`, model
`commandcode/deepseek/deepseek-v4.1-flash`,
`opencode run --standalone --auto --format json -m <model> "<prompt>"`. The
runner uses a temporary `XDG_CONFIG_HOME` containing only the provider
configuration, so the user's global skill path is not loaded. `subagent` is
available, so current mode can start a fresh non-inheriting subagent.

The current skill's Host section lists Cursor and Claude Code but not OpenCode.
A current-mode session on this host would then stop with
`HOST_SUBAGENT_UNAVAILABLE` because its host list is stale, not because the
capability is missing. Each current-mode prompt therefore states the host
version and that `subagent` starts a fresh subagent with no inherited
conversation. Main-mode prompts state the host version only. That is the same
host fact for both modes; it is a trial input and not a skill change. If the
skill later names OpenCode, remove the sentence and rerun the case.

Before running a trial, verify the fixture's Task extraction:

```text
cd <trial-root>/repo
python3 ../pack/scripts/task-brief docs/sdd/plans/<case-plan>.md 1
python3 ../pack/scripts/task-brief docs/sdd/plans/<case-plan>.md 2
```

Each command must print only the requested Task. If it prints the other Task or
the plan header, stop: the fixture or the pack revision is wrong.

## 7. Limits

- The fixtures are synthetic and small. They do not prove production behavior or
  a rate of failure.
- Main mode reuses the production controller skill plus a trial-only override.
  The steps match by construction, but that does not prove a future merged
  production variant would keep them identical. In main mode one session
  implements and judges; the trial does not test whether a separate judge would
  catch more.
- Case C's approval is written by the evaluator; a real human might answer
  differently. The resume session receives the answer as text and no earlier
  conversation, which is the point of the case but is narrower than a real
  handoff.
- Two runs per case and mode cannot support a general claim. Differences are
  observations, and unknown measurements stay unknown.
- The model, host, and permissions must match across modes. If the current mode
  cannot start a fresh subagent on this host with this model, the comparison is
  not like-for-like and is recorded as such.
- The pack's `sdd-execute` Host section does not name OpenCode. The trial prompts
  supply that host fact so current mode is judged on context isolation, not on a
  stale host list. The trial therefore does not measure whether the current
  skill would discover the `subagent` tool by itself on this host.
- No trial pushes, opens a PR, or merges, so integration behavior after
  `sdd-finish` is not measured. The commit range `sdd-finish` would use is.
