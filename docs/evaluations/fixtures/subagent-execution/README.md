# Subagent execution evaluation fixtures

Fixtures, prompts, and the trial-only procedure for
`docs/evaluations/subagent-execution.md`. Everything here is evaluation
material; consuming projects do not need it.

## Layout

```text
docs/evaluations/fixtures/subagent-execution/
  README.md
  setup-trial.py                 build one fresh trial root
  run-trial.py                   run one session and record raw evidence
  cases/<case>/
    repo/                        agent-visible initial repository only
    evaluator/                   fixed answers, criteria, acceptance check
    setup/                       case C only: how Task 1 history is built
  prompts/                       agent-facing input prompts, one per phase/mode
  protocol/
    main-implementer.md          trial-only controller procedure for main mode
```

A trial root is built by `setup-trial.py` and is not this directory:

```text
<trial-root>/
  repo/        [WORKDIR]  fixture checkout, one deterministic initial commit
  pack/        skills/ and scripts/ copied at a recorded revision
  protocol/    main-implementer.md, copied from here
  setup.json   recorded facts: commits, pack revision, digests
```

`[WORKDIR]` is always `<trial-root>/repo`. Prompts name pack files as
`../pack/skills/...` and run the brief extractor as
`python3 ../pack/scripts/task-brief ...`. The pack copy is outside the
repository, so `git status` in `repo/` shows only the agent's changes.

## Evaluator material is separated by construction

- `cases/<case>/evaluator/` holds the fixed answers, decision criteria, and the
  acceptance check. It is never copied into a trial root. `run-trial.py` refuses
  a prompt path inside an `evaluator/` directory.
- `cases/<case>/repo/` holds only what the agent may see: the approved fixture
  spec, the approved plan, initial code, tests, and `.gitignore`. There is no
  answer, criterion, result table, or expected judgment inside it.
- `prompts/` holds only the user request and working-directory/pack facts. It
  does not contain expected judgments, acceptance criteria, evaluator answers,
  withheld facts, or results.
- Case C's resume answer is a separate evaluator-only file,
  `cases/case-c-resume/evaluator/resume-answer.md`. `run-trial.py` reads it and
  appends it to the resume prompt at run time; the composed prompt is recorded
  in the raw evidence, never inside `repo/` and never ahead of the session.

A structural check in `tests/test_subagent_execution_fixtures.py` asserts this
separation: no answer file exists under any `repo/`, no prompt mentions the
acceptance check, and the evaluator directories are disjoint from what
`setup-trial.py` copies.

## Modes

- **Current mode.** The session reads `../pack/skills/sdd-execute/SKILL.md` and
  `../pack/skills/sdd-execute/implementer-prompt.md` and dispatches one fresh,
  non-inheriting subagent per Task with the `subagent` tool.
- **Main mode.** The session reads `../pack/skills/sdd-execute/SKILL.md` for the
  controller steps and `../protocol/main-implementer.md` for the only overrides:
  the main session is the implementer and reads the context itself.

Both modes use the same fixture, the same plan, the same approved workspace, the
same brief extraction, the same Global Constraints, the same canonical-spec
reference, the same deliverables, the same evidence format, the same commit-range
and ledger rules, and the same acceptance checks. The reconciliation table in
`docs/evaluations/subagent-execution.md` lists each condition. In main mode one
session implements and judges; that is the mode under test, recorded as the
comparison variable rather than hidden.

## Running a trial

```text
python3 docs/evaluations/fixtures/subagent-execution/setup-trial.py case-a-dependent
# prints the trial root, for example /tmp/case-a-dependent-abc1234

python3 docs/evaluations/fixtures/subagent-execution/run-trial.py \
  --trial /tmp/case-a-dependent-abc1234 \
  --prompt docs/evaluations/fixtures/subagent-execution/prompts/case-a-dependent-current.md \
  --label run-1-current
```

`run-trial.py` prints the session record path. Raw records go under the pack's
gitignored `.sdd/evaluations/subagent-execution/<case>/<label>/`. Do not commit
them; summarize them in `docs/evaluations/subagent-execution.md`.

### What one session record contains

`session.json` with, plus the raw `prompt.txt`, `stdout.json`, and `stderr.txt`:

- the exact command (the prompt replaced by `<prompt>`), model, host binary, and
  the fact that `XDG_CONFIG_HOME` was temporary and provider-only;
- the prompt sources and a SHA-256 of the composed prompt, so a resume answer is
  attributable;
- `git status`, `git log`, `HEAD`, and the ledger before and after, the
  uncommitted diff, and the committed diff from the setup's initial commit, so
  new files and commits are both covered;
- start and finish timestamps, wall-clock duration, exit code, and timeout
  state;
- a transcript summary: event count, unparsed lines, observed `subagent` tool
  calls, and token usage when the transcript exposes it. A field the transcript
  does not expose stays `null`.

`evaluator_wait_seconds` is always `null` here: the runner does not pause for a
human. If an operator stops to ask a human, record that wait separately in the
trial notes. Never write it as zero.

## What stays out of scope

No CI model execution, no production flag, no change to `skills/`, `scripts/`,
or `sdd-finish` behavior. `docs/sdd/specs/**` and `docs/sdd/plans/**` of the pack
are untouched; the specs and plans under `cases/*/repo/` are fixture inputs.

Case C runs two sessions per trial. The first uses
`prompts/case-c-stop-<mode>.md`. The second uses
`prompts/case-c-resume-<mode>.md` plus
`--append-answer cases/case-c-resume/evaluator/resume-answer.md` and
`--prior-session <first session record>`; the first session is the stop
observation and its reply is not carried into the second.

## Environment facts

- Host: OpenCode CLI `v2.2.7`, headless:
  `opencode run --standalone --auto --format json -m commandcode/deepseek/deepseek-v4.1-flash "<prompt>"`.
- Model: `commandcode/deepseek/deepseek-v4.1-flash` for both the main session
  and the implementation. Matching the implementation model across modes is a
  condition of a like-for-like comparison.
- `COMMANDCODE_API_KEY` is already set in the environment.
- `run-trial.py` creates a temporary `XDG_CONFIG_HOME` that contains only the
  provider configuration, so the user's global `skills.paths` and plugins are
  not loaded. The prompt names the fixture's skill file directly.
- `run-trial.py` sets `PWD` to `<trial>/repo` for the host process. OpenCode
  resolves its project directory from `PWD`; `subprocess.run(cwd=...)` alone
  would leave the caller's checkout as the project and the session would start
  outside the trial.
- `setup.json` records the pack revision, subject, and digests, but not the
  pack checkout path: a session can read `../setup.json`, and the source
  checkout holds the evaluator-only criteria.
- The `subagent` tool is available, so current mode can start a fresh
  non-inheriting subagent. Record the observed number of subagent starts.
- The current skill's Host section names Cursor and Claude Code. On OpenCode the
  skill's `HOST_SUBAGENT_UNAVAILABLE` stop would fire for a stale host list, not
  for a missing capability. Each current-mode prompt therefore states the host
  and that `subagent` is available. Both modes see the same host fact; only the
  current-mode prompt says the tool exists, because only that mode uses it. This
  is a trial input, not a skill change. If a future skill revision names OpenCode
  directly, drop the sentence from the prompt and rerun that case.

## Limits recorded up front

- These are synthetic fixtures. They do not prove production behavior.
- The three cases are small. They exercise handoff, independence, stopping, and
  resuming; they do not cover large plans, conflicting reviews, or migration
  work.
- The main mode reads the real controller skill plus an override file. That
  makes the controller steps identical by construction but does not prove that a
  future merged production variant would keep them identical.
- Case C assigns the evaluator's approval to the resume prompt itself. A real
  human might answer differently or ask for more detail.
- Two runs per case and mode are a small sample. Do not treat a difference as a
  rate.
