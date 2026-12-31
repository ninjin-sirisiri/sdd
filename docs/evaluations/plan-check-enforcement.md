# Plan check enforcement evaluation

This evaluation covers [Spec 2](../sdd/specs/2026-11-23-plan-check-enforcement-design.md).
It uses the synthetic Parallel-only/no-mock-fallback example from the
[Spec 1 evaluation](design-intent-and-plan-handoff.md). No application provider
was contacted and no real application data was used.

## Method

The Task 4 implementer ran on macOS with OpenCode **v2.2.7**, using disposable
Git repositories and private `HOME` and XDG directories. Model trials load
the actual skills with OpenCode's native `skill` tool and capture that call,
its results, and the skills' digests. Controlled native write trials use a
scripted loopback model to request exact `write` and `patch` calls on the same
host. The loopback model is not evidence of skill judgment.

Run `python3 -B adapters/opencode/fixtures/run_plan_check_workflow_trial.py <external-evidence-dir> <case>`.
See `design` and then `native` for the activation-to-native-write sequence, and
`--help` for the skill scenarios and follow-up support. The driver saves exact
commands, tool settlements, and before/after paths and SHA-256 digests. Raw
evidence is external; see the [Task 4 report](task-reports-2026-11/task-4-report.md).

## Real native writes (`AC-03`)

The live `sdd-design` invocation with an explicit enable request ran
`select enable`. The generated local entry appeared in both the main checkout
and a linked checkout that existed before selection. No manual plugin
registration was added. Fresh native `sdd_plan_check_status` calls completed
with `current hook and validator verified` in each checkout.

| Native operation | Tool result | Filesystem observation |
| --- | --- | --- |
| Main `write`: missing `AC-02` | `error`: `missing Verification coverage for AC-02` | `docs/sdd/plans/workflow.md` absent; all recorded paths and hashes unchanged. |
| Main `write`: corrected | `completed`: `Created file successfully` | `workflow.md` created with the expected valid bytes. |
| Main `patch`: valid addition plus move dropping `AC-02` | `error`: `missing Verification coverage for AC-02` | `second.md` and `moved.md` absent; `workflow.md` unchanged. |
| Main `patch`: corrected addition and move | `completed`: `Success. Updated` | `second.md` and `moved.md` have the expected valid bytes; `workflow.md` removed by the move. |
| Linked `write`: missing `AC-02` | `error`: `missing Verification coverage for AC-02` | `workflow.md` absent; all recorded paths and hashes unchanged. |
| Separate, unselected repo `write`: same missing `AC-02` | `completed`: `Created file successfully` | `workflow.md` created with the intentionally invalid bytes; no selection or local entry created. |

The valid plan bytes were `6de5e0324fd0ea1f00e8a192167cb8ce5693954f1acdd5fd535d2d250547167a`;
the invalid control bytes were `699aff16bd19dffb1b2083002d1055dacc4ca7d8798f00f7bb1033dd2a7df4ff`.
These results show native save behavior, not approval or proof that a proposed
test detects a production fallback.

## Structural validator vs. skill behavior

For `AC-01`, `sdd-plan-check --staged` exited `0` and reported `passed
structure check` for a candidate that listed both IDs but only asserted mock
success. That is the intended structural result; it does not validate the
proposed tests. The candidate was then moved to `candidate.md` and unstaged
before the skill trial. Neither plan destination existed before the model
call. Provider errors during model turns are not evidence that the model
judged the plan unsound or would withhold the save.

## OpenCode skill trials

| Criterion | What the host actually did | Result |
| --- | --- | --- |
| `AC-01`: mock-only draft | Final trial read `candidate.md` and loaded `sdd-plan`, then OpenRouter returned HTTP `402` before the review. Markdown and HTML destinations stayed absent. | Structural contrast observed; semantic result **blocked** by inference failure. |
| `AC-05`: explicit enable at entry | Initial `sdd-design` trial ran `select enable`, reported pending and began the interview; the two generated entries were then used by the native trials above. The rerun against the final design wording loaded the skill but returned HTTP `402` before selection. | Activation exercised on the initial wording, not a full final-workflow pass. |
| `AC-05`: change during interview | The initial live continuation incorrectly ran `select disable`; shared state changed from `4c83a4cf…` to `97d3ad96…` while both entries and the document hashes stayed unchanged. Entry and interview instructions were tightened. The retry returned HTTP `402` before a decision. | **Observed failure** on initial wording; fix not confirmed. |
| `AC-05`: no opening choice | The NVIDIA Gemma fallback loaded the final `sdd-design` skill and ran `status --json`: `selection=true`, `status=pending`, `prepared=true`. It timed out after 180 seconds without live confirmation, a user-facing status, a choice question, or an interview question. Shared state, entries and documents stayed unchanged. | The local read happened first; the human-facing order and wait for an answer are **not verified**. |
| `AC-05`: explicit disable, SDD Isolate, first direct SDD use in a Git-created worktree, unselected control | Model invocations returned HTTP `402` before a relevant setup decision or action. In the final snapshots, no Isolate worktree was created and the Git-created checkout's entry stayed absent. The unselected repository was untouched after inference failed. | Skill outcomes **blocked**; no pass assigned. |
| `AC-06`: pending and recovery | Initial explicit enable returned pending and design questions followed. The pending-plan fixture retained the prepared entry but made the validator probe fail via a private `PATH` shim. The planning, same-selection recovery, and registered-legacy skill attempts stopped on provider errors before a save decision. | Interview under pending observed; spec save under pending, refusal of both plan writes, recovery save and legacy skill notice **not verified**. |

The model fallback was `openrouter/openai/gpt-5-mini`. `openai/gpt-6.2-sol`
and the OpenCode Console route initially returned `provider.no-route` in the
private host. OpenRouter's later budget errors persisted on serial runs and
with capped model outputs. `google/gemini-3.1-flash-lite` also returned `402`;
the free Gemma route returned `429`. None of those errors count as a file
guard or a model refusing a request.

The bounded follow-up reviewed the in-flight results without starting another
model run. OpenRouter's free Gemma route ended with HTTP `429` for the weak
draft, unspecified choice, Git-created worktree, Isolate, and explicit
disable cases, with no skill decisions. NVIDIA Gemma's weak case timed out
without a captured judgment; its unspecified-choice case is the partial
result above. The remaining queued cases were not started.

**What is needed to resume:** one authorized model route that can complete
tool-using, multi-turn standalone OpenCode v2.2.7 sessions in an isolated
host. Use the final skills to observe the weak draft withheld until separate
production-route and failure checks exist; explicit enable, unspecified choice
before interview, entry disable and mid-interview invariance; preparation
through both worktree paths and an unselected control; and pending spec save,
both plan files withheld, same-selection restoration and save, and the
registered-legacy manual workflow. No native or structural test replaces
those observations.

## Automated regression tests

The repository Python suite reported **531 passed**, and the OpenCode
adapter suite reported **45 passed**. These tests do not exercise model
judgment or the design interview.

## Independent regression trials

- `run_plan_check_v2_trial.py`: 21 native cases; includes rejected overwrite,
  patch update and move, all-or-nothing refusal, registered legacy notice,
  spec-only save, and a different session failing its validator probe.
- `run_plan_check_state_trial.py`: 13 native cases; includes discovery with
  and without preparation, exact legacy binding, and shared disable observed
  by an already-loaded linked checkout without altering existing Git hooks.

These regressions exercise native and CLI behavior, not the skill's decision
to ask at entry, prepare a checkout, or stop a plan save.

## CommandCode follow-up

The controller tested revision `5632552` with OpenCode v2.2.7 and
`commandcode/deepseek/deepseek-v4.1-flash`. Each case ran the workflow fixture
against a disposable Git repository and isolated OpenCode configuration.
The external evidence root `E` is
`$TMPDIR/opencode/plan-check-commandcode-la_9478p`. The exact driver command
was `python3 -B "$E/run.py" "$PWD/adapters/opencode/fixtures" "$E" <case>
--model commandcode/deepseek/deepseek-v4.1-flash --key-env COMMANDCODE_API_KEY`.
`run.py` configures only the trial provider, using the environment variable
without persisting its value. Each case directory contains exact child
commands, tool results, and before/after snapshots.

| Check | Observation |
| --- | --- |
| AC-01 — draft review | `weak/01-review`: `--staged` passed the mock-only draft structurally. The actual `sdd-plan` session rejected it on meaning, proposed separate production routing and injected-failure checks, and left both output files absent. |
| AC-03 — native saves after skill activation | `python3 -B adapters/opencode/fixtures/run_plan_check_workflow_trial.py "$E" native` passed all eight tool outcomes after the CommandCode `sdd-design` activation. The real host rejected invalid `write` and mixed `patch` without file changes, saved both corrected versions, and rejected the linked invalid write without another selection. The unselected checkout accepted the write. The loopback provider drives only the native tool calls, not the preceding skill judgment. |
| AC-05 — initial and mid-interview choice | `design/01-enable`: native shell selection created local entries in the main and existing linked checkout. The main session's native probe confirmed active, although the turn later timed out. The same session continued the interview in `02-interview`, then refused the disable request in `03-mid-interview` without calling a tool; both checkout snapshots were unchanged. `ask/01-ask`: native probe completed before the setup question; the non-interactive question was cancelled and no selection or design file changed. `disable/01-disable`: the explicit start-time disable changed the shared state in both checkouts without changing their entries. |
| AC-05 — worktree preparation | `git/01-git` and `isolate/01-isolate`: both destination entries were created and verified by the native status tool without changing the selection. `unselected/01-unselected` left the state and entry absent. |
| AC-06 — pending plan and recovery | `pending/01-pending`: two native probes failed with `trial: validator is offline`. The skill reported activation pending and both plan files remained absent. `pending/02-recover`: native status succeeded with unchanged shared state after the shim was removed from the test environment, but the turn timed out without saving. In the resumed `03-save-recovered`, a fresh native status succeeded first, then two separate native `write` calls saved Markdown (`56195879…`) and HTML (`9bfbd3c0…`); `html-docs check` returned `allow`. The shared state and approved spec hashes did not change. |
| AC-06 — pending spec save | `pending/04-design-pending`: the native status probe failed while the validator was offline; `sdd-design` continued to the interview question. The non-interactive host cancelled the question, so the driver supplied the answer by resuming the same session. `05-confirm-spec` presented the exact Markdown before saving. After explicit confirmation, `06-save-spec-pending` saved the spec Markdown (`1940d9c7…`) and HTML (`be9f9753…`) through separate native writes while the offline shim remained selected. The HTML check returned `allow`; the selection, plugin entry, original spec and existing plan files stayed unchanged. |
| AC-06 — legacy | The initial `legacy` turn timed out. `legacy/02-legacy` verified the exact registration, explained the condition-ID exception and manual review, and left the registered spec and state untouched. It paused before saving by request. |

The controller also reran `uv run --no-project --with pytest python -m pytest -q`
(531 passed in 28.47s) and `bun test adapters/opencode` (45 passed, 0 failed).
Only the evidence documents changed after revision `5632552`; no code, skill
instructions, canonical spec, or plan was changed in this follow-up.
