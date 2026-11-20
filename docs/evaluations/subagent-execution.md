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

Filled by Task 3. It will compare acceptance, shared-spec handoff, approval,
verification evidence, commit ranges and the ledger, and resume behavior per
case; it will not offset a quality regression with fewer starts or less time. It
will recommend introducing, partially introducing, or keeping the current rule,
with evidence and scope, or record that the comparison is incomplete.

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
