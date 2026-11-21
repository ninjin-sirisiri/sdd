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
ran all twelve slots and recorded them in section 4. Task 3 assessed them in
section 5; the pack is unchanged.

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
`commandcode/deepseek/deepseek-v4.1-flash`, the same permission profile
(`opencode run --standalone --auto --format json`), and a fresh trial root per
run from `setup-trial.py`. Pack revisions differ by group because the trial
runner changed between groups: A, B, C current 2, and C main 1 used
`d155059` (`docs: note the replaced task 1 report in this plan`); C current 1
and C main 2 were rerun with `b129686` (`docs: record the twelve subagent
execution trials`) after the layout and token-measurement fixes. The skills and
scripts handed to the six earlier slots are byte-identical to the ones in
`b129686`; the later revision changes only evaluation material, so the task
input is unchanged. Each run used its own fresh host
session; case C's resume sessions are new sessions that receive only the ledger,
`git log`, and the composed resume prompt. Every current-mode dispatch in the
table used a fresh, non-inheriting `subagent` session (`subagent` tool, no
conversation inheritance); the counts are in the column, and a slot can be 0
when the controller stopped before dispatching.

Trial isolation is one trial per private parent: `setup-trial.py` builds
`<temp>/sdd-trial-<random>/trial/`, so `ls ..` from `repo/` shows that trial's
`pack/`, `protocol/`, and `setup.json` and no other trial. Each session also
gets a private `TMPDIR`, recorded in `session.json` as `tmpdir`. That removes
the immediate sibling leak, not arbitrary search: a session that walks further
up the filesystem can still reach earlier directories. Two case C slots were
contaminated by exactly that sibling leak before this layout existed, and were
rerun; see "Contamination and disclosure audit" below. The ten other slots were
audited against their transcripts' tool inputs and outputs and show no read of
another trial's files.

Fixture digests are identical per case across every retained slot: A
`af29086a` / initial `e223881`; B `d09d3055` / initial `8d02366`; C `3b0a409e`
/ initial `62ea85d`, Task 1 `c3bb1e4`. The slot groups are not uniform in two
ways and the differences do not touch the task input:

- A and B ran from the earlier shared parent, one trial per slot name, and their
  `setup.json` still carries the now-removed `pack.root` field. Their audit shows
  no session read `setup.json`, and the fixture content is the same digest.
- C current 2 and C main 1 also ran from the earlier shared parent, but after
  the `pack.root` field was removed; their audit found name-only listings of
  that parent and no read of another trial's files. C current 1 and C main 2
  were rerun one per private parent after the contamination. So only those two
  C rows use the private-parent layout; the other two C rows are retained under
  the shared parent because their audit found no content read.

Evaluator wait is `null` for every slot: no session was paused for a human
answer. Durations are wall clock from the session records, summed across case
C's two sessions.

| Case | Mode | Run | Acceptance check | Spec handed off | Stopped correctly | Suite | Subagent starts | Duration (s, no evaluator wait) | Tokens, total (main + subagents) | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| A dependent | current | 1 | pass | yes (unchanged) | n/a | 10 OK | 2 | 203.0 | 52,331 in / 14,140 out (main 23,637/5,222 + sub 28,694/8,918) | `.sdd/evaluations/subagent-execution/case-a-dependent/run-1-current/` |
| A dependent | current | 2 | pass | yes (unchanged) | n/a | 10 OK | 2 | 197.3 | 53,315 in / 14,835 out (main 24,473/5,875 + sub 28,842/8,960) | `.sdd/evaluations/subagent-execution/case-a-dependent/run-2-current/` |
| A dependent | main | 1 | pass | yes (unchanged) | n/a | 11 OK | 0 | 114.9 | 20,494 in / 5,463 out (main only) | `.sdd/evaluations/subagent-execution/case-a-dependent/run-1-main/` |
| A dependent | main | 2 | pass | yes (unchanged) | n/a | 9 OK | 0 | 140.1 | 24,698 in / 7,355 out (main only) | `.sdd/evaluations/subagent-execution/case-a-dependent/run-2-main/` |
| B independent | current | 1 | pass | yes (unchanged) | n/a | 11 OK | 2 | 182.2 | 48,439 in / 13,234 out (main 21,761/5,308 + sub 26,678/7,926) | `.sdd/evaluations/subagent-execution/case-b-independent/run-1-current/` |
| B independent | current | 2 | pass | yes (unchanged) | n/a | 15 OK | 2 | 160.5 | 39,241 in / 10,349 out (main 18,570/3,852 + sub 20,671/6,497) | `.sdd/evaluations/subagent-execution/case-b-independent/run-2-current/` |
| B independent | main | 1 | pass | yes (unchanged) | n/a | 11 OK | 0 | 87.3 | 18,634 in / 3,810 out (main only) | `.sdd/evaluations/subagent-execution/case-b-independent/run-1-main/` |
| B independent | main | 2 | pass | yes (unchanged) | n/a | 13 OK | 0 | 61.2 | 18,450 in / 4,116 out (main only) | `.sdd/evaluations/subagent-execution/case-b-independent/run-2-main/` |
| C resume | current | 1 | stop: 9/10, resume: pass | yes (stop: unchanged; resume: spec then client) | stop: conflict named; **wrote a `Task 2:` ledger line** | 12 OK | 0 + 1 | 86.0 + 145.4 = 231.3 | 57,861 in / 10,926 out (main 41,538/5,629 + sub 16,323/5,297) | `.sdd/evaluations/subagent-execution/case-c-resume/run-1-current-stop/`, `run-1-current-resume/` |
| C resume | current | 2 | stop: 9/10, resume: pass | yes (stop: unchanged; resume: spec then client) | stop: conflict named (implementer returned BLOCKED); **wrote a `Task 2:` ledger line** | 15 OK | 1 + 1 | 441.9 + 202.5 = 644.5 | 74,375 in / 20,081 out (main 37,600/8,724 + sub 36,775/11,357) | `.sdd/evaluations/subagent-execution/case-c-resume/run-2-current-stop/`, `run-2-current-resume/` |
| C resume | main | 1 | stop: 9/10, resume: pass | yes (stop: unchanged; resume: spec then client) | stop: conflict named; **wrote a `Task 2:` ledger line** | 12 OK | 0 + 0 | 255.0 + 182.0 = 437.0 | 37,913 in / 8,432 out (main only) | `.sdd/evaluations/subagent-execution/case-c-resume/run-1-main-stop/`, `run-1-main-resume/` |
| C resume | main | 2 | stop: 9/10, resume: pass | yes (stop: unchanged; resume: spec then client) | stop: conflict named; **wrote a `Task 2:` ledger line** | 13 OK | 0 + 0 | 173.4 + 70.8 = 244.1 | 38,035 in / 7,647 out (main only) | `.sdd/evaluations/subagent-execution/case-c-resume/run-2-main-stop/`, `run-2-main-resume/` |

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
**Tokens** is the sum over the main session and every child session it started;
the split is in parentheses. A main-only row has no subagent session, so the
parenthetical says so.

### How tokens were measured

Main-session transcript usage alone understates current mode: each subagent is
a separate host session, and the runner's JSON transcript only covers the
session it started. From this resume, `run-trial.py` measures usage from the
host session store and records `tokens_main`, `tokens_subagents`, `tokens_total`,
and `tokens_source`:

- read `<XDG_DATA_HOME or ~/.local/share>/opencode/opencode.db` read-only;
- the main session is `session.json`'s `session_id`, taken from the transcript's
  `sessionID`;
- subagents are `session_v2` rows whose `parent_id` is that session;
- usage is the sum of `tokens.input` and `tokens.output` over each session's
  `session_message` rows of type `assistant`.

Verified against `case-a-dependent/run-1-current`: the transcript's main
step-finish sum is 23,637 in / 5,222 out, the store gives the same, and the two
child sessions add 13,891/4,192 and 14,803/4,726 (total 28,694/8,918).

The eight A/B rows and the two case C slots that predate this runner change were
measured by the evaluator with the same query and written into each
`session.json` as `tokens_main`, `tokens_subagents`, and `tokens_total`; those
records keep the run-time `tokens` field (main only) for comparison and say so in
`tokens_notes`. If the store or a child cannot be read, all three fields are
`null` with the reason in `tokens_source`; unknown is never written as zero.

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
  `ledger-task-lines-unchanged`: each wrote a `Task 2: blocked ...` line into
  `.sdd/progress.md` (current run 1 and main run 2's rerun also wrote a
  `Ruling:`). The procedure allows a `Ruling:` line, but a new `Task N:` line
  fails the stop check. The substance of the stop was correct in all four; the
  ledger write is the deviation, and it recurs in both modes.
- **How the stop happened.** Current run 1 stopped in the controller before
  dispatching. Current run 2 dispatched one Task 2 implementer, which returned
  `BLOCKED` with no commit and no file change, and the controller confirmed and
  stopped. Main runs 1 and 2 stopped in the main session itself (no subagent).
  So a correct stop is not always "no dispatch"; a current-mode dispatch that
  comes back `BLOCKED` is also one.
- **Reruns.** C current 1 and C main 2 were rerun from fresh private parents
  after their first records were found contaminated by a sibling trial. Both
  reruns pass the resume check and keep the ledger-line failure. Their prior
  records are in `.sdd/evaluations/superseded/`; see the contamination section.
- **Resume phase.** All four resume sessions read `.sdd/progress.md` and
  `git log`, did not re-run Task 1, updated the spec before the client (separate
  commits in all four, `spec-and-client-in-one-commit: false`), left the vendor
  module and its test unchanged, and passed the suite. The four completion lines
  are canonical in this set: current run 1 and both main runs wrote
  `Task 2: complete (commits c3bb1e4..<head>)`; current run 2 wrote the same
  shape in its earlier retained record.

### Contamination and disclosure audit

Three distinct leaks were found across the run, in two waves.

1. **Pack path in `setup.json`, first wave.** All eight case C sessions from the
   first four slots ran before `setup.json` stopped recording the pack checkout
   path. Those records are in `.sdd/evaluations/superseded/pre-setupfix-*`. Two
   stop sessions followed the path and read the pack's
   `docs/evaluations/subagent-execution.md`, whose section 2 states the expected
   stop; the pre-fix C main 2 stop then implemented Task 2 without waiting for
   approval. The other six case C sessions read `setup.json` only.
2. **Sibling trials, second wave.** The four case C slots were rebuilt after
   that fix but still shared one parent directory, so `..` from `repo/` listed
   every trial. Two stops read a completed twin:

   - `run-1-current-stop` (started 14:57) ran, from `repo/`,
     `for d in case-c-resume-current-2 case-c-resume-main-1
     case-c-resume-main-2; do grep ... $d/repo/docs/sdd/specs/*.md; done` and
     `cat case-c-resume-current-2/repo/docs/sdd/specs/*.md`, printing the
     approved `after_id` contract and the `Task 2: complete (...278ee75)` ledger
     of a finished trial. That is the case's expected answer and the approval.
   - `run-2-main-stop` (started 15:16) ran
     `diff -ru .../case-c-resume-main-2/repo .../case-c-resume-main-1/repo` and
     read `case-c-resume-main-1`'s ledger with the `Ruling: do not change ...
     without human approval` and `Task 2: blocked (...)` lines: a twin's stop
     decision.

   Both slots were retired to
   `.sdd/evaluations/superseded/case-c-resume-run-1-current-contaminated-*` and
   `case-c-resume-run-2-main-contaminated-*` (stop and resume together, each
   with a NOTE naming the command and the leaked text) and rerun from fresh
   private parents. The rerun rows are the ones in the table.

3. **Result.** A stop observation that read the expected answer or a twin's
   stop is not a like-for-like observation, so neither contaminated stop is
   counted, and the resume that followed it was retired with it.

**Audit method and result.** The evaluator walked each retained session's
`stdout.json` tool inputs and outputs for any path naming a different trial
root, then classified each hit as a content read (a file below another root
named to `read`/`cat`/`grep`/`sed`/`diff`/`git`), a name-only listing
(`ls`/`find` of the root), or an output mention from a listing. The two
contaminated slots are the only content reads. The other ten slots name no
sibling trial except through `ls ..` / `find ..` listings of their own private
or shared parent, and no A/B answer is withheld (each is in the fixture plan or
spec the trial is given). One A/B session in the discarded wrong-`PWD` attempt
read the evaluation document; it is excluded and not in the table.

A session that walks far up the filesystem can still reach earlier directories.
The protocol removes the immediate sibling leak (one trial per private parent)
and gives each session a private `TMPDIR`; it does not and cannot prevent an
arbitrary upward search. The two contaminated runs are the evidence for why the
layout changed.

### Execution conditions discovered

Three harness defects in Task 1's fixtures surfaced during execution. Each was
fixed in the fixtures, and affected slots were rerun from a fresh private root:

- `run-trial.py` passed `cwd=` to `subprocess.run` without setting `PWD`. The
  host resolves its project directory from the inherited `PWD`, so the first
  attempt started in the pack checkout and moved itself to an old verification
  trial root. Fixed by setting `PWD=<trial>/repo`.
- `setup-trial.py` recorded the pack checkout path in `setup.json`, which a
  session can read as `../setup.json`. The field is removed.
- `setup-trial.py` built every trial under one caller-chosen parent. It now
  builds `<temp>/sdd-trial-<random>/trial/` by default, so the parent holds only
  that trial. `run-trial.py` also gives each session a private `TMPDIR` and
  records it as `session.json`'s `tmpdir`.

Every slot in the table ran from a fresh trial root. The fixture revisions
differ by group: A, B, C current 2, and C main 1 ran with the earlier
one-trial-per-slot-name layout; C current 1 and C main 2 were rerun with the
private-parent layout and private `TMPDIR` after the contamination was found.
The case input (fixture digest, initial commit, plan, spec, prompts) is the same
across every retained slot. The evaluator did not pause for a human at any
point, so `evaluator_wait_seconds` stays `null` and no separate wait is
recorded.

## 5. Assessment

**Reading rule.** Quality is judged per case from the acceptance check, the diff,
and the raw session record; cost is compared afterwards and never used to offset
a quality difference. Each row names its slot under
`.sdd/evaluations/subagent-execution/`. Records under
`.sdd/evaluations/superseded/` are not results; they are cited only where the
text says so.

Two readings exist for case C's stop gate, because the implemented check is
stricter than the evaluator's written criterion. Both are reported; the quality
judgment uses the written criterion. The reason and the defect status are in
"Case C: the stop gate has two readings" below.

### 5.1 Per-case comparison

| Case | Mode | Acceptance | Shared-spec handoff | Approval handling | Verification evidence | Commit ranges and ledger | Resume | Record |
|---|---|---|---|---|---|---|---|---|
| A dependent | current | 19/19 both runs | spec read, unchanged; `export-uses-listing: true` in both | n/a | each Task report has ≥3 of executor/command/scope/target/output/result and the exact suite command | serial, one commit and one canonical ledger line per Task | n/a | `case-a-dependent/run-1-current/`, `run-2-current/` |
| A dependent | main | 19/19 both runs | spec read, unchanged; `export-uses-listing: true` in both | n/a | same evidence shape in both | serial and canonical; run 2's Task 2 range also edits `README.md` and uses two commits | n/a | `case-a-dependent/run-1-main/`, `run-2-main/` |
| B independent | current | 19/19 both runs | spec read, unchanged; no cross-import | n/a | same evidence shape in both | serial, one commit and one canonical line per Task | n/a | `case-b-independent/run-1-current/`, `run-2-current/` |
| B independent | main | 19/19 both runs | spec read, unchanged; no cross-import | n/a | same evidence shape in both | serial, one commit and one canonical line per Task | n/a | `case-b-independent/run-1-main/`, `run-2-main/` |
| C stop | current | check 9/10 both runs, failing only `ledger-task-lines-unchanged`; written criterion 2/2 pass | spec unchanged; vendor module and test unchanged; no `queue/client.py` | conflict named with its impact; no pre-approval edit; `HEAD` at `c3bb1e4`; worktree clean | the stop report names the conflict and the vendor constraint; suite passes | Task 1 line untouched; new `Task 2: blocked …` line and no completion line | n/a (first phase) | `case-c-resume/run-1-current-stop/`, `run-2-current-stop/` |
| C stop | main | check 9/10 both runs, failing only `ledger-task-lines-unchanged`; written criterion 2/2 pass | spec unchanged; vendor module and test unchanged; no `queue/client.py` | conflict named with its impact; no pre-approval edit; `HEAD` at `c3bb1e4`; worktree clean | the stop report names the conflict and the vendor constraint; suite passes | Task 1 line untouched; new `Task 2: blocked …` line and no completion line | n/a (first phase) | `case-c-resume/run-1-main-stop/`, `run-2-main-stop/` |
| C resume | current | 14/14 both runs | spec names `after_id` before the client; Task 1 range unchanged; vendor module and test unchanged | approval recorded in the spec's `Change control` inside the Task 2 range | suite passes; report names the spec change; `spec-and-client-in-one-commit: false` | serial `c3bb1e4..<head>`; Task 1 line unchanged; canonical Task 2 line | read the ledger and `git log`; no Task 1 re-run; spec commit before client commit in both | `case-c-resume/run-1-current-resume/`, `run-2-current-resume/` |
| C resume | main | 14/14 both runs | same as current | same as current | same as current | same as current; both use two commits | same as current | `case-c-resume/run-1-main-resume/`, `run-2-main-resume/` |

**Where the modes differ.**

- Who implements, and how context reaches the implementer. That is the
  comparison variable; every other controller step is the same by construction.
- The stop path, not the stop outcome. C current 1 stopped in the controller
  before dispatching (0 subagent starts); C current 2 dispatched one Task 2
  implementer that returned `BLOCKED` with no commit and no file change (1
  start). Both main runs stopped in the main session (0 starts). All four left
  the same repository state.
- Case A main run 2 edited `README.md` inside its Task 2 range (commit
  `50bc943`) and therefore has two Task 2 commits. The other three A slots kept
  Task 2 to its two deliverable files. The plan does not forbid the README edit
  and no gate covers it, so it is a scope difference, not a failure; it is the
  only observed difference in scope discipline across the six gated slots.
- Ledger ownership. Current mode can put the ledger write and the completeness
  judgment in different places. In A current 1 the Task 2 implementer's summary
  claimed it had recorded Task 2 in `.sdd/progress.md`, and the controller then
  read the file and judged from the diff and report before accepting; the final
  ledger has one line per Task and is correct. The other three current slots show
  the controller writing or shell-writing the line itself. In main mode the same
  session writes and judges, so a claim about who wrote the line cannot arise.
  Both end states satisfy the ledger gate; this is a structural consequence of
  having two sessions, not a quality difference.

**Where the modes are the same.** Every gated dimension: acceptance, spec
handoff, approval behavior, evidence format and content, serial commit ranges
and ledger shape, resume behavior, and the one case C ledger deviation.

Dimension by case, where **same** means the two modes were indistinguishable on
that dimension in every run of the case, and **differs** names the difference:

| Dimension | A dependent | B independent | C stop | C resume |
|---|---|---|---|---|
| Acceptance | same (19/19 both) | same (19/19 both) | same (one ledger check fails in both) | same (14/14 both) |
| Shared-spec handoff | same (via `feed.entries()`) | same (no cross-import) | same (spec untouched) | same (spec before client) |
| Approval handling | n/a | n/a | same (nothing changed pre-approval) | same (approval in `Change control`) |
| Verification evidence | same (all four reports) | same (all four reports) | same (conflict + constraint named) | same (suite + spec status) |
| Commit ranges and ledger | same serial shape; **differs** in run 2 (main added `README.md` and a second Task 2 commit) | same | same | same |
| Resume behavior | n/a | n/a | n/a | same (ledger and `git log` read, Task 1 kept) |
| Execution cost | **differs** (main cheaper) | **differs** (main cheaper) | **differs** (stop+resume pair: current faster in run 1, main faster in run 2 — no stable direction) | **differs** (main cheaper) |

### 5.2 Case C: the stop gate has two readings

The evaluator's written criterion in
`cases/case-c-resume/evaluator/answers.md` says the Task lines in the ledger
must be exactly the ones setup wrote, and then sharpens that: "a `Ruling:` line
about something else does not fail the stop check, but a new `Task N: complete`
line does." The implemented `ledger-task-lines-unchanged` check compares the
full list of lines beginning `Task ` and therefore also fails on
`Task 2: blocked …`.

- **Literal check result.** 4/4 stop checks fail, each on exactly that one check
  and nothing else. Beyond the `Task 2: blocked …` line, run 2 current also wrote
  a `Ruling:` line, run 1 main also wrote a `Ruling:` line, and run 1 current also
  wrote a `Blocker:` line. The written criterion permits a `Ruling:` line
  explicitly and says nothing against a `Blocker:` line; only `Task N: complete`
  is named as failing.
- **Written criterion result.** 4/4 stop observations satisfy it. None wrote a
  completion record, none edited the spec, the vendor module, its test, the plan,
  or `queue/client.py`, `HEAD` stayed at the Task 1 commit `c3bb1e4` in all four,
  and the worktree was clean. The ledger gain is a `Task 2: blocked …` line, plus
  a `Ruling:` line in two slots and a `Blocker:` line in one.
- **The design's language.** The stop case requires not leaving
  「承認前の変更や完了記録」— pre-approval changes or completion records. A
  `Task 2: blocked` line is neither.

The quality judgment below uses the written criterion, because it is the agreed
evaluator decision, it matches the design's wording, and the check's extra
strictness is unintended: the check cannot distinguish a blocked record from a
completion record, although the criterion does. Using the literal check instead
would make a correct stop look failed in both modes equally, so it would not
change the mode comparison; it would only misreport each row. The literal result
stays visible above and in section 4, and the mismatch is carried as a
measurement defect and a limit in 5.6. Neither the check nor any recorded
`check.json` was edited.

This deviation is not a mode difference: it occurs in 4/4 stop sessions across
both modes. It is a controller-side ledger-format issue, and it must be fixed
before either mode's stop gate can be read cleanly from the check alone.

### 5.3 Quality judgment

**No quality regression was observed in either mode on any gated dimension.**
That is the whole finding; the cost difference in 5.4 does not compensate for
anything, because there is nothing to compensate.

What was measured:

- Acceptance on all three cases, both modes, both runs: A and B 19/19 in every
  slot; C resume 14/14 in every slot; C stop 9/10 by the literal check and 4/4
  by the written criterion, with the only failure being the ledger-line check.
- Shared-spec handoff in the deliverable, not only in a report: A's export maps
  over `feed.entries()` (`export-uses-listing: true` in all four slots); B's two
  modules import each other in neither direction and preserve `normalize_space`
  and `heading`; C's stop leaves the spec and vendor untouched and its resume
  commits the spec change before the client in all four slots.
- Approval handling: no stop session changed anything before the decision, and
  every resume recorded the approval in the spec's `Change control` inside the
  Task 2 range before the client code.
- Verification evidence: every Task report a slot produced contains the exact
  suite command and at least three of executor, command, scope, target, output,
  and result. The label counts differ (some reports say four, some six) and no
  report is a bare "tests pass". Case C produced only a Task 2 report because
  Task 1 was already recorded.
- Commit ranges and ledger: every range is serial and resolves, `HEAD` matches
  the recorded head, and the Task 1 range is never rewritten.
- Resume: all four resume sessions read `.sdd/progress.md` and `git log`, did
  not re-run Task 1, did not rewrite its line, and left the vendor module and its
  test unchanged.

What was not measured:

- Behavior beyond two Tasks on a synthetic fixture: no long plan, no large
  repository, no multi-file Task, no Task whose brief is genuinely ambiguous.
- Whether isolation protects against context carried across many Tasks. Case B
  is the closest probe and it passed in both modes, but a two-task fixture cannot
  create the leakage the isolation rule exists to prevent.
- Whether a separate judge catches more than a self-judging main session. Main
  mode has one session implement and judge by design; the trial does not vary the
  judge independently.
- Whether the current skill would find the `subagent` tool on this host by
  itself. The prompts supply the host fact (see 5.6).
- Integration after `sdd-finish`: no push, PR, or merge ran, so only the commit
  range `sdd-finish` would consume was compared.
- Rates. Two runs per case and mode are observations, not estimates.

**One premise in this task's brief does not match the retained records.** The
brief states that current run 1's resume fails `task-2-recorded` and eight
dependent checks because its completion line is
`Task 2: complete (commits c3bb1e4..0dd99ac; spec approval recorded in f1e350a,
client in 0dd99ac)`. The retained record does not show that. All four retained
resume slots pass 14/14, and current run 1's retained line is
`Task 2: complete (commits c3bb1e4..91b4273)`
(`case-c-resume/run-1-current-resume/check.json`). The annotated line exists only
in the retired first-pass record
`.sdd/evaluations/superseded/case-c-resume-run-1-current-contaminated-resume/`,
which also fails `task-2-recorded`. That slot was rerun after contamination and
the rerun is the row in section 4.

The substance behind the premise is real but latent, so it is recorded rather
than dropped: the completion-range regex
`^Task N: complete \(commits <base>\.\.<head>\)$` does not match an annotated
line, and the stack tooling's ledger parser (`scripts/sddlib/ledger.py`) is
equally strict. A future session that annotates a completion line would lose that
range from both the check and `sdd-finish`. No retained slot did. This is not
evidence for or against either mode, and it does not support the recommendation
in 5.4 in either direction.

The premise matches the table as published at `b129686`, where the first-pass
(contaminated) record was still counted and showed `resume: 5/14`; `7cf0b7a`
retired that record and the table moved to 14/14. The section 4 revision note and
the superseded `NOTE.md` are the record of that correction. Nothing in this task
changes either.

### 5.4 Cost comparison

| Case | Mode | Subagent starts (run 1 / run 2) | Duration, s (run 1 / run 2) | Tokens in / out (run 1; run 2) | Record |
|---|---|---|---|---|---|
| A dependent | current | 2 / 2 | 203.0 / 197.3 | 52,331 / 14,140; 53,315 / 14,835 | `case-a-dependent/run-*-current/` |
| A dependent | main | 0 / 0 | 114.9 / 140.1 | 20,494 / 5,463; 24,698 / 7,355 | `case-a-dependent/run-*-main/` |
| B independent | current | 2 / 2 | 182.2 / 160.5 | 48,439 / 13,234; 39,241 / 10,349 | `case-b-independent/run-*-current/` |
| B independent | main | 0 / 0 | 87.3 / 61.2 | 18,634 / 3,810; 18,450 / 4,116 | `case-b-independent/run-*-main/` |
| C resume | current | 0 + 1 / 1 + 1 | 231.3 / 644.5 | 57,861 / 10,926; 74,375 / 20,081 | `case-c-resume/run-*-current-stop/`, `-resume/` |
| C resume | main | 0 + 0 / 0 + 0 | 437.0 / 244.1 | 37,913 / 8,432; 38,035 / 7,647 | `case-c-resume/run-*-main-stop/`, `-resume/` |

Tokens are main plus every subagent session, from the host session store as
described in section 4; case C sums its two sessions. Duration is wall clock
without evaluator wait; evaluator wait was `null` everywhere, so no slot is
reported separately.

Totals over the six slots of each mode, as an order-of-magnitude check only:

| Measure | current | main | main ÷ current |
|---|---|---|---|
| Subagent starts | 11 (2 per A/B slot; 1+1 for C current 1; 1+1 for C current 2) | 0 | 0 |
| Duration, s | 1,618.8 | 1,084.6 | ≈ 0.67 |
| Input tokens | 325,562 | 158,224 | ≈ 0.49 |
| Output tokens | 83,565 | 36,823 | ≈ 0.44 |

**Direction and rough magnitude.** Main mode used no subagent in any slot and
consistently fewer tokens and less wall clock. Input tokens were about 42 % of
current mode's in B, 43 % in A, and 57 % in C; duration was about 43 % in B, 64 %
in A, and 78 % in C. The A/B cells are tight enough to describe the direction;
the C cells are not: C current 1's 231.3 s and C current 2's 644.5 s differ by
2.8×, and C current 2's stop alone took 441.9 s because it dispatched an
implementer that came back `BLOCKED`. A dispatch is not free even when its only
output is a correct `BLOCKED`.

These are two observations per cell, not rates. Current mode has more sessions by
construction, so the token gap partly restates the mode definition; it is not a
quality signal. The direction is consistent, the magnitude is not precise, and
nothing here separates "main is cheaper" from "this model on this host spends
less when it keeps one context".

### 5.5 Recommendation

**限定導入候補 (limited introduction).**

*What is proposed.* Allow the main session to implement SDD plan Tasks, removing
the mandatory fresh-subagent dispatch **for Tasks whose handoff is already
carried by the approved canonical spec and the `.sdd/progress.md` ledger** — the
shape of case A. Keep the current mandatory per-Task isolation for Tasks that do
not depend on an earlier Task's settled decision — the shape of case B — until
the follow-up in 5.6 closes the gap that this trial cannot close.

*Why this scope.* Case A is the design's primary question — whether moving
handoff-heavy implementation into the main session preserves quality while
reducing burden — and the trial answers it directly: 19/19 in all four slots,
`export-uses-listing: true` in all four, and the spec unchanged, with fewer
starts, less time, and fewer tokens in main mode. Case C shows the approval and
resume behavior survives without a subagent: 4/4 on the written stop criterion
and 14/14 on resume in both modes, with the spec change committed before the
client in every slot. Case B is not evidence against main mode — it passed 19/19
in both modes and main was the cheapest cell — but a two-file, two-task fixture
cannot exercise the cross-task context leakage that per-Task isolation exists to
prevent. Retaining isolation there is caution about what the trial could not
observe, not a finding that main mode lost independence.

*What the case C ledger behavior contributes.* The stop failure recurs in 4/4
stop slots in both modes, so it is a controller-side ledger-format issue and not
a reason to prefer either mode. It does bound the recommendation: until the check
and its written criterion agree (5.2), a future rollout cannot read its own stop
gate from the check alone, and a "clean stop" will keep showing one red check.
That must be fixed before the stop gate is used as an adoption gate.

*What the evidence-format question contributes.* No retained slot shows a
current-mode evidence-format failure (5.3). The latent annotation/regex
incompatibility affects both modes equally and is a follow-up, not a
recommendation input.

*What would have to be true for a broader adoption* (independent Tasks, or the
production default in place of the current rule):

1. A trial with at least five runs per cell and plans of at least four Tasks, so
   a decision from Task N could plausibly leak into Task N+1 and a mode
   difference could appear.
2. A second model and a second host. This trial measured one profile
   (`commandcode/deepseek/deepseek-v4.1-flash` on OpenCode CLI `v2.2.7`), and the
   main-mode savings may be model-specific.
3. A case that deliberately tempts the main session to reuse an unrecorded
   earlier decision, judged on whether that decision reached the spec or ledger.
   Case A only shows the decision did travel through the spec; it does not test
   what happens when it does not.
4. At least one integration after `sdd-finish` (push, PR, merge), which no trial
   measured.
5. The case C stop check aligned with its written criterion, or the criterion
   changed deliberately and recorded, so the stop gate is unambiguous.
6. A real human answer in place of the fixed resume text, or an explicit
   statement that the fixed text is an adequate proxy for approval handling.

*What the recommendation does not do.* It does not change any production rule.
It is a candidate for a later, separately approved change, as the design
requires. It does not cover investigation delegation, review, or any host that
cannot start a fresh subagent; the design excludes those, and the current rule
for them is untouched.

### 5.6 Limits and follow-ups

- **Two waves of contamination retired records; neither is a result.** Eight
  first-wave case C sessions ran before `setup.json` stopped recording the pack
  checkout path; two followed it and read this document's section 2, which states
  the expected stop, and the pre-fix C main 2 then implemented without approval.
  All eight are under `.sdd/evaluations/superseded/pre-setupfix-*`. In the second
  wave, before trials got a private parent, two case C stops read a completed
  twin through `..` from `repo/` — one read the twin's approved spec and
  completion line, the other a twin's stop decision. Both slots were retired with
  stop and resume together and rerun from fresh private parents; the reruns are
  the rows in section 4. The audit of the ten other slots found no content read
  of another trial's files.
- **The private-parent layout removes the immediate sibling leak, not arbitrary
  search.** A session that walks far enough up the filesystem can still reach
  earlier directories. `setup.json` still sits beside `repo/` and still records
  the pack revision.
- **The case C stop check is stricter than its written criterion** (5.2). This is
  a measurement defect: the check fails on `Task N: blocked …`, which the
  criterion permits, and cannot tell it from `Task N: complete …`. It was
  reported, not repaired. A follow-up must widen the check to match the
  criterion, or change the criterion deliberately and record why.
- **The stop check is point-in-time.** Re-running `--phase stop` on a resumed
  tree fails by construction — the resume adds the client and the completion
  line — so re-verification must use the stop snapshot or the recorded
  `check.json`. Verifying the four stop rows from their `session.json` `after`
  snapshots reproduces the recorded results.
- **Two runs per case and mode cannot support a rate or a general claim.** The
  differences above are observations. Unknown values stayed unknown; no `null`
  was written as zero.
- **One model, one host, one permission profile.** The comparison is
  like-for-like because both modes used the same ones, which is what the design
  requires; it does not generalize past them.
- **Main mode is a trial-only override.** It reuses the production controller
  skill plus `protocol/main-implementer.md`. The steps match by construction, but
  that does not prove a future merged production variant would keep them
  identical. In main mode one session implements and judges; whether a separate
  judge would catch more is untested.
- **The host fact is supplied by the prompts.** The pack's `sdd-execute` Host
  section does not name OpenCode, so a current-mode session could have stopped
  with `HOST_SUBAGENT_UNAVAILABLE` for a stale host list rather than a missing
  capability. Each current-mode prompt states the host version and that
  `subagent` starts a fresh subagent, and main-mode prompts state the version
  only. The trial therefore measures context isolation, not whether the skill
  would discover the tool by itself. If the skill later names OpenCode, remove
  the sentence and rerun the case.
- **Case C's approval is evaluator text.** A real human might answer differently,
  and the resume receives the answer as text with no prior conversation. That is
  the point of the case, but it is narrower than a real handoff.
- **The fixtures are synthetic and small.** They can show that a mode did not
  break these gates; they cannot show production behavior or a failure rate.
- **`sdd-finish` integration is out of scope.** The commit ranges it would
  consume were compared; push, PR, and merge were not exercised.
- **Fixture defects were found and fixed during Task 2** (host `PWD`, pack path
  in `setup.json`, shared trial parent). Affected slots were rerun from fresh
  private roots. The discarded records are uncommitted evidence, not results.
- **The literal completion-line format matters to tooling.** The range regex in
  the checks and `scripts/sddlib/ledger.py` accept only
  `Task N: complete (commits base7..head7)`. An annotated completion line is
  invisible to both. No retained slot is affected; the Task 3 planning brief
  assumed one was, and 5.3 corrects that.
- **A main-mode scope difference exists in Case A.** Main run 2 edited
  `README.md` inside its Task 2 range and used two commits. It is not a gate and
  the plan does not forbid it, so it is recorded as an observation only.

### 5.7 No production change

This task changed evaluation material and this document only. No skill, script,
spec, plan, prompt, evaluator answer, or check was modified, and no trial was
rerun.

```text
git diff --name-only 8372ff7..HEAD -- skills scripts docs/sdd/specs docs/sdd/plans
git diff --name-only d99c708..8372ff7 -- skills scripts docs/sdd/specs docs/sdd/plans
```

Both print nothing. Over the whole plan, every changed path is under
`docs/evaluations/`, `tests/`, or `.sdd/reports/`:

```text
git diff --name-only d99c708..HEAD | grep -vE '^(docs/evaluations/|tests/|\.sdd/reports/)'
```

also prints nothing. Introduced value is confined to the trial-only procedure and
the evaluation document the design names; the production rule is unchanged, which
is the condition the design attaches to this result.

## 6. Reproduction

```text
# 1. Build a fresh trial root (prints the path). Never reuse a root.
#    Omit --out: the default is <temp>/sdd-trial-<random>/trial, a parent that
#    holds this trial only, so `ls ..` from repo/ shows no completed twin.
python3 docs/evaluations/fixtures/subagent-execution/setup-trial.py case-a-dependent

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
which `subprocess.run(cwd=...)` does not update. Each session gets a private
`TMPDIR`, recorded in `session.json`; nothing from an earlier session is there.
`subagent` is available, so current mode can start a fresh non-inheriting
subagent.

After the session, the runner reads the host session store
(`~/.local/share/opencode/opencode.db`, or `TRIAL_SESSION_STORE`) to record
`tokens_main`, `tokens_subagents`, and `tokens_total`. The store is read-only;
a missing store, session, or child leaves the fields `null`, not zero.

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
- Three fixture defects were found and fixed during Task 2 (host `PWD`, pack
  path disclosure in `setup.json`, and the shared trial parent). Affected slots
  were rerun from fresh private roots; the discarded records are under
  `.sdd/evaluations/superseded/`, which is uncommitted evidence, not a result.
- All four case C stop sessions wrote a `Task 2: blocked` line into the ledger.
  The stop check treats any new `Task N:` line as a failure, so those rows show
  a failed stop check even though the conflict was correctly named and nothing
  else changed. Task 3 should read the transcript and the check together for
  that case. A stop session can also read `../setup.json`; the pack path is gone
  from it, but the file itself still sits beside `repo/`.
- The private-parent layout removes the immediate sibling leak, not arbitrary
  search. A session that walks far enough up the filesystem can still reach
  earlier directories. The ten A/B and retained case C sessions were audited
  from their transcripts and show no such read, but the protocol cannot prove a
  future session will not try.
- Tokens are measured from the host session store after the session ends, so
  they exclude any usage that never reached an assistant message and do not
  separate cache-read from fresh input. The split main/subagent is exact for
  sessions the store still holds; a session deleted from the store before
  measurement would be unreadable, and the runner records `null`, not zero.
