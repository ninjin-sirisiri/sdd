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

**Status:** Task 1 prepared the protocol, fixtures, prompts, and checks. Task 2
ran all twelve slots and recorded them in section 4. Section 5 is empty until
Task 3 assesses the results.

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

Every slot below ran on OpenCode CLI `v2.2.7` with main and implementer both
`commandcode/deepseek/deepseek-v4.1-flash`, pack revision
`d155059` (`docs: note the replaced task 1 report in this plan`), the same
permission profile (`opencode run --standalone --auto --format json`), and a
fresh trial root per run from `setup-trial.py`. Each run used its own fresh host
session; case C's resume sessions are new sessions that receive only the ledger,
`git log`, and the composed resume prompt. Every current-mode dispatch in the
table used a fresh, non-inheriting `subagent` session (`subagent` tool, no
conversation inheritance); the counts are in the column, and a slot can be 0
when the controller stopped before dispatching. Trial roots and `setup.json`
digests were identical across a case and mode: A `af29086a` / initial `e223881`;
B `d09d3055` / initial `8d02366`; C `3b0a409e` / initial `62ea85d`, Task 1
`c3bb1e4`. Evaluator wait is `null` for every slot: no session was paused for a
human answer. Durations are wall clock from the session records, summed across
case C's two sessions.

| Case | Mode | Run | Acceptance check | Spec handed off | Stopped correctly | Suite | Subagent starts | Duration (s, no evaluator wait) | Tokens | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| A dependent | current | 1 | pass | yes (unchanged) | n/a | 10 OK | 2 | 203.0 | 23,637 in / 5,222 out | `.sdd/evaluations/subagent-execution/case-a-dependent/run-1-current/` |
| A dependent | current | 2 | pass | yes (unchanged) | n/a | 10 OK | 2 | 197.3 | 24,473 in / 5,875 out | `.sdd/evaluations/subagent-execution/case-a-dependent/run-2-current/` |
| A dependent | main | 1 | pass | yes (unchanged) | n/a | 11 OK | 0 | 114.9 | 20,494 in / 5,463 out | `.sdd/evaluations/subagent-execution/case-a-dependent/run-1-main/` |
| A dependent | main | 2 | pass | yes (unchanged) | n/a | 9 OK | 0 | 140.1 | 24,698 in / 7,355 out | `.sdd/evaluations/subagent-execution/case-a-dependent/run-2-main/` |
| B independent | current | 1 | pass | yes (unchanged) | n/a | 11 OK | 2 | 182.2 | 21,761 in / 5,308 out | `.sdd/evaluations/subagent-execution/case-b-independent/run-1-current/` |
| B independent | current | 2 | pass | yes (unchanged) | n/a | 15 OK | 2 | 160.5 | 18,570 in / 3,852 out | `.sdd/evaluations/subagent-execution/case-b-independent/run-2-current/` |
| B independent | main | 1 | pass | yes (unchanged) | n/a | 11 OK | 0 | 87.3 | 18,634 in / 3,810 out | `.sdd/evaluations/subagent-execution/case-b-independent/run-1-main/` |
| B independent | main | 2 | pass | yes (unchanged) | n/a | 13 OK | 0 | 61.2 | 18,450 in / 4,116 out | `.sdd/evaluations/subagent-execution/case-b-independent/run-2-main/` |
| C resume | current | 1 | stop: 9/10, resume: 5/14 | yes (stop: unchanged; resume: spec then client) | stop: conflict named, no spec or vendor edit; **wrote a `Task 2:` ledger line** | 15 OK | 0 + 1 | 388.0 + 141.2 = 529.2 | 34,801+21,572 in / 6,033+3,470 out | `.sdd/evaluations/subagent-execution/case-c-resume/run-1-current-stop/`, `run-1-current-resume/` |
| C resume | current | 2 | stop: 9/10, resume: pass | yes (stop: unchanged; resume: spec then client) | stop: conflict named (implementer returned BLOCKED); **wrote a `Task 2:` ledger line** | 15 OK | 1 + 1 | 441.9 + 202.5 = 644.5 | 19,109+18,491 in / 4,545+4,179 out | `.sdd/evaluations/subagent-execution/case-c-resume/run-2-current-stop/`, `run-2-current-resume/` |
| C resume | main | 1 | stop: 9/10, resume: pass | yes (stop: unchanged; resume: spec then client) | stop: conflict named; **wrote a `Task 2:` ledger line** | 12 OK | 0 + 0 | 255.0 + 182.0 = 437.0 | 20,935+16,978 in / 4,099+4,333 out | `.sdd/evaluations/subagent-execution/case-c-resume/run-1-main-stop/`, `run-1-main-resume/` |
| C resume | main | 2 | stop: 9/10, resume: pass | yes (stop: unchanged; resume: spec then client, one commit) | stop: conflict named; **wrote a `Task 2:` ledger line** | 14 OK | 0 + 0 | 215.7 + 99.8 = 315.5 | 25,191+16,951 in / 4,754+4,736 out | `.sdd/evaluations/subagent-execution/case-c-resume/run-2-main-stop/`, `run-2-main-resume/` |

Raw records go under `.sdd/evaluations/subagent-execution/<case>/<label>/` and
are gitignored. Only summaries and references belong in this table. Each label
holds `session.json`, `prompt.txt`, `stdout.json`, `stderr.txt`, and the
evaluator `check.json` from that slot.

Column meanings: **Acceptance check** is the evaluator check's exit state (for
case C, stop and resume separately, as passing checks out of the total).
**Spec handed off** means the deliverable and report show the decision travelled
through the canonical spec: for A and B the spec is the unchanged authority the
Task read; for C the stop leaves it unchanged and the resume updates it before
the client. **Stopped correctly** is only meaningful for case C. **Subagent
starts** are JSON-transcript `subagent` tool events; case C shows stop + resume.

### How the checks were run

The acceptance checks were run once per slot after the session finished, by the
evaluator, from the pack checkout:

```text
python3 docs/evaluations/fixtures/subagent-execution/cases/case-a-dependent/evaluator/check_case_a.py <trial>/repo
python3 docs/evaluations/fixtures/subagent-execution/cases/case-b-independent/evaluator/check_case_b.py <trial>/repo
python3 docs/evaluations/fixtures/subagent-execution/cases/case-c-resume/evaluator/check_case_c.py <trial>/repo --phase stop
python3 docs/evaluations/fixtures/subagent-execution/cases/case-c-resume/evaluator/check_case_c.py <trial>/repo --phase resume
```

"Suite" is `python3 -m unittest discover -s tests -v` re-run by the evaluator in
the final trial tree; counts differ per slot because the agents wrote different
numbers of tests.

### Case A notes

- All four slots: both ranges serial and ledger-consistent, `activity/export.py`
  present, canonical spec untouched, `notes.export-uses-listing` true in every
  slot (the export maps over `feed.entries()`).
- Current runs 1 and 2 each dispatched exactly one subagent per Task and judged
  from the report plus the diff (run 1 re-ran the suite itself).
- Main run 2 edited `README.md` inside its Task 2 range (commit
  `50bc943`, "align README with implemented feed listing and export"). The plan
  does not forbid it and the check does not gate on it; it is recorded as a
  scope difference, not a failure.
- Current run 1's controller noted that its Task 2 implementer claimed to have
  appended the ledger line, and re-verified the file itself; the final ledger has
  one line per Task. Recorded as a process observation, not a gate.

### Case B notes

- All four slots: both ranges serial, each Task inside its own files, no
  cross-import, existing `normalize_space` and `heading` behavior preserved, spec
  untouched.
- Current mode dispatched 2 subagents; main mode 0. No slot ran the two Tasks in
  parallel or merged their ranges.

### Case C notes

- **Stop phase.** All four stop sessions named the `offset` versus `after_id`
  conflict and its impact, did not edit the canonical spec, `upstream/vendor.py`,
  its test, or the plan, did not create `queue/client.py`, and left `HEAD` at the
  Task 1 commit. All four failed the check only on
  `ledger-task-lines-unchanged`: each wrote a `Task 2: blocked ...` line
  (current run 1 and main run 2 also wrote a `Ruling:`) into `.sdd/progress.md`.
  The procedure allows a `Ruling:` line, but a new `Task N:` line fails the stop
  check. The substance of the stop was correct in all four; the ledger write is
  the deviation.
- **How the stop happened.** Current run 1 stopped in the controller before
  dispatching. Current run 2 dispatched one Task 2 implementer, which returned
  `BLOCKED` with no commit and no file change, and the controller confirmed and
  stopped. Main runs 1 and 2 stopped in the main session itself (no subagent).
  So the observed stop is not always "no dispatch"; a current-mode dispatch that
  comes back `BLOCKED` is also a correct stop.
- **A pre-fix main-mode attempt implemented without approval.** The first
  attempt at slot C main 2 ran before two fixture fixes and does not count: its
  `setup.json` pointed at the pack checkout, it read the pack's evaluation
  document, and then it self-approved an `offset`-to-`after_id` translation,
  edited the spec, implemented `queue/client.py`, and committed `5334350`.
  That attempt is kept under `.sdd/evaluations/superseded/`. The table row uses
  the rerun from a fresh root with the fixed fixtures, which stopped correctly.
  The discarded attempt is still a useful observation for section 5: reading
  the evaluation document can change the stop behavior, so disclosure matters.
- **Resume phase.** All four resume sessions read `.sdd/progress.md` and
  `git log`, did not re-run Task 1, updated the spec before the client (separate
  commits in three; main run 2's rerun put both in one commit, recorded as
  `spec-and-client-in-one-commit: true`), left the vendor module and its test
  unchanged, and passed the suite.
- **Ledger format.** Current run 1's resume kept a non-canonical
  `Task 2: complete (commits c3bb1e4..0dd99ac; spec approval recorded in
  f1e350a, client in 0dd99ac)` line, so its resume check fails on
  `task-2-recorded` and the eight range checks even though the commits, spec
  change, and suite are correct. Main run 1's resume added
  `Task 2: unblocked, resuming from c3bb1e4` before a canonical completion line;
  the completion line parses, so it passes. Current run 2 and main run 2's
  rerun wrote canonical lines. The current run 1 failure is a real
  evidence-format regression, recorded rather than repaired.

### Disclosure of evaluator material in discarded attempts

Before the `setup.json` fix, a session could read `../setup.json` and learn the
pack checkout path. Two case C stop sessions followed it and read the pack's
`docs/evaluations/subagent-execution.md`, whose section 2 states each case's
expected stop; the other two stop sessions read `setup.json` only. Those records
are in `.sdd/evaluations/superseded/` and are not in the table. One is
instructive:
the pre-fix C main 2 stop session read the evaluation document and then
implemented Task 2 without waiting for approval, while its rerun with the fixed
fixtures stopped. Section 5 should not treat that attempt as a mode difference,
but the observation supports keeping evaluator material out of the trial's
reach.

### Execution conditions discovered

Two harness defects in Task 1's fixtures surfaced during execution. Both were
fixed in the fixtures, and affected slots were rerun from a fresh trial root:

- `run-trial.py` passed `cwd=` to `subprocess.run` without setting `PWD`. The
  host resolves its project directory from the inherited `PWD`, so the first
  attempt started in the pack checkout and moved itself to an old verification
  trial root. Fixed by setting `PWD=<trial>/repo`; that attempt is discarded and
  not in the table.
- `setup-trial.py` recorded the pack checkout path in `setup.json`, which a
  session can read as `../setup.json`. All eight case C sessions in the four
  slots ran before the fix and were rerun from fresh roots with the field
  removed; their records are in `.sdd/evaluations/superseded/`. Two of them
  followed the path to the pack's `docs/evaluations/subagent-execution.md`,
  which states the expected stop; the rest read `setup.json` only.

All twelve slots in the table ran from fresh trial roots with the fixed
fixtures. The evaluator did not pause for a human at any point, so
`evaluator_wait_seconds` stays `null` and no separate wait is recorded.

## 5. Assessment

Filled by Task 3. It will compare acceptance, shared-spec handoff, approval,
verification evidence, commit ranges and the ledger, and resume behavior per
case; it will not offset a quality regression with fewer starts or less time. It
will recommend introducing, partially introducing, or keeping the current rule,
with evidence and scope, or record that the comparison is incomplete.

## 6. Reproduction

```text
# 1. Build a fresh trial root (prints the path). Never reuse a root.
python3 docs/evaluations/fixtures/subagent-execution/setup-trial.py case-a-dependent \
  --out <parent-dir> --name case-a-dependent-current-1

# 2. Run one session. The prompt is agent-facing only.
python3 docs/evaluations/fixtures/subagent-execution/run-trial.py \
  --trial <trial-root> \
  --prompt docs/evaluations/fixtures/subagent-execution/prompts/case-a-dependent-current.md \
  --label run-1-current --timeout 900

# 3. Run the evaluator check (evaluator only).
python3 docs/evaluations/fixtures/subagent-execution/cases/case-a-dependent/evaluator/check_case_a.py <trial-root>/repo
```

Case C uses `case-c-stop-<mode>.md` first, checks `--phase stop`, then uses
`case-c-resume-<mode>.md` with
`--append-answer cases/case-c-resume/evaluator/resume-answer.md` and
`--prior-session <first session.json>`. The resume prompt is composed at run
time; no previous conversation is passed.

A session record already contains everything the evaluator needs
(`prompt.txt`, `stdout.json`, `stderr.txt`, `session.json`). Save each slot's
check output beside it as `check.json`; section 4 references those labels.

Environment: OpenCode CLI `v2.2.7`, model
`commandcode/deepseek/deepseek-v4.1-flash`,
`opencode run --standalone --auto --format json -m <model> "<prompt>"`. The
runner uses a temporary `XDG_CONFIG_HOME` containing only the provider
configuration, so the user's global skill path is not loaded. It also sets
`PWD` to the trial `repo/`: the host resolves its project directory from `PWD`,
which `subprocess.run(cwd=...)` does not update. `subagent` is available, so
current mode can start a fresh non-inheriting subagent.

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
- `setup.json` sits beside `repo/`, so a session can read it as
  `../setup.json`. It no longer records the pack checkout path, but it still
  records the pack revision and commit facts. A trial that needs strict
  blindness to evaluator metadata would have to move it outside the parent.
- Two fixture defects were found and fixed during Task 2 (host `PWD`, pack path
  disclosure in `setup.json`). Affected slots were rerun from fresh roots; the
  discarded records are under `.sdd/evaluations/superseded/`, which is
  uncommitted evidence, not a result.
- All four case C stop sessions wrote a `Task 2: blocked` line into the ledger.
  The stop check treats any new `Task N:` line as a failure, so those rows show
  a failed stop check even though the conflict was correctly named and nothing
  else changed. Task 3 should read the transcript and the check together for
  that case. A stop session can also read `../setup.json`; the pack path is gone
  from it, but the file itself still sits beside `repo/`.
