# Replay a spec's Quint on real code

Read by `sdd-plan`, `sdd-execute`, `sdd-finish`, and work without a plan.

To replay is to have Quint make sequences of steps from the spec, run each step on the real code, and compare the state after every step. It finds where the code and the spec differ in the sequences it tried. It does not prove that the code is right.

- The copy: a `.qnt` file in the project with the Quint of the spec.
- The driver: the test code that turns each step into a call to the real code and reads its state.
- The library: runs the driver as a test in its language.

## When it applies

| The spec says | Language of the code | What you do |
|---|---|---|
| `**Quint:** required` | Rust, JavaScript or TypeScript, Python | Replay. Ordinary tests alone do not replace it |
| `**Quint:** required` | Any other | Write an ordinary test for each rule in the Quint. Say in the plan and in the replay record that nothing was replayed |
| `**Quint:** none`, or no such line | Any | Make no new replay. "Later changes" still applies |

Use these versions. Others were not tried, and one of them could miss a difference.

| Language | Library | Version | Also needs | Example |
|---|---|---|---|---|
| Rust | `quint-connect` | `0.1.2` | `anyhow` and `serde` as direct development dependencies | `rust/` |
| JavaScript, TypeScript | `@firfi/quint-connect` | `4.1.0` | Node.js 22.19 or later, ES modules, `zod` | `js/` |
| Python | `pytest-quint-connect` | `1.12.0` | pytest | `python/` |

The examples are in `<pack-root>/docs/evaluations/fixtures/quint-replay/`. Read the one for the language before writing a driver. Its `REPLAY_DRIFT` switch exists only to try the example; never put such a switch in a product.

## Plan it

Before saving the plan, check the language and its version, Node.js, and Quint (`python3 <pack-root>/scripts/quint-spec status`), and what the library needs. If the replay cannot run, do not save the plan: follow "When it cannot run".

Add a top-level `## Replay` section to the plan, after the file structure:

- for each rule in the Quint, whether it is replayed;
- for each rule that is not, the reason and the other way to verify it. Two things happening at the same moment is a usual reason; being hard to write is not one;
- the library and its version. Approval of the plan is agreement to add it as a development dependency, so say that when you ask for approval;
- where the copy and the driver go;
- the replay command;
- the number of sequences and the step limit, when they are not 100 and 20.

For another language, the section lists the ordinary test for each rule and says that nothing is replayed.

Put the copy, the driver, the replay, and breaking each rule in the Task that builds the behavior, not in a later Task of their own.

## Write the driver

Make the copy with `python3 <pack-root>/scripts/quint-spec export <spec>.md <copy>.qnt`. Never edit the copy by hand; change the spec's Quint only as the approval rules allow, and export again.

- Call the real code and read its real state. Never return a value the spec expects as if the code had produced it.
- Start every sequence from a new state.
- Handle every action of the Quint, and fail on an action you do not know.
- Compare all state that a rule depends on. If you leave some out, write the reason in the replay record.

Keep the replay in the project, with a command of its own. The project's ordinary test command must not need Quint, so name or place the driver where that command does not pick it up.

Settings that are easy to miss:

- Rust: set `QUINT_VERBOSE=2` for every run, or the difference is not shown. Give every action inside `step` a name.
- JavaScript, TypeScript: pass `backend: "typescript"` and `stateCheck`. Without `stateCheck`, only errors are noticed, not a different state.
- Python: in `quint-connect.json`, set `"convention": "mbt"` and `"quint_version": "0.35.1"`, and list `init` in `actions`. Run pytest with `--quint-fresh`, or it may use old sequences and never call Quint. It writes `.artifacts/`; keep that out of Git.

Use a fixed seed, so that a failure can be repeated.

## Run it

1. `python3 <pack-root>/scripts/quint-spec export --check <spec>.md <copy>.qnt` must exit with 0. If it does not, export again before replaying.
2. `python3 <pack-root>/scripts/quint-spec replay -- <replay command>`, from the folder where the command runs. It uses the pinned Quint and downloads nothing.

Act on `result`:

| `result` | Meaning | What you do |
|---|---|---|
| `passed` | The command succeeded, and Quint made the sequences | Count it as passed |
| `failed` | The command failed | Read its output. For a different state, follow "When the replay fails". For anything else, such as a compile error, fix it and run again |
| `not-run` | Quint or Node.js is missing | Follow "When it cannot run" |
| `error` | Quint was never asked for sequences, or the command could not start | Fix the cause and run again. Never report it as passed or as `not-run` |

## When the replay fails

Tell the human in plain words which step differed and what each side had: "After B cancelled, the spec gives the seat to D, but the code gave it to A."

1. Correct the code to follow the spec, and replay again.
2. If the spec looks wrong, stop, show the human both results, and ask. Do not choose for them.

Never make a replay pass by changing the copy, the Quint, or what the driver compares or returns. Correct the driver only when it breaks a rule in "Write the driver", and say what you corrected.

## Break each rule once

A replay that cannot notice a mistake looks like one that found none. Do this for every replayed rule, after the replay passes on the correct code and that code is committed:

1. Change one place in the real code so that it breaks this rule.
2. Replay. It must be `failed`, and the output must show a different state. A compile error or an exception does not count.
3. If the replay does not notice, correct the driver, commit it, and start this rule again.
4. Undo the change, and confirm with `git diff` that nothing of it is left.

Never commit the broken code. When all rules are done, replay the correct code again. The Task is not complete until that replay passes.

## When it cannot run

Quint or Node.js is missing, the library does not support the project, or a rule turns out after approval to be one that cannot be replayed.

Stop. Tell the human what is missing and why the replay cannot run, and ask which they want:

- fix the environment, so that the replay runs;
- use ordinary tests instead, this time only.

Wait for the answer. Never switch to ordinary tests on your own, and never report the work as complete meanwhile. Installing Quint follows "Install" in `<pack-root>/skills/sdd-design/references/quint.md`: ask first. Never install Node.js yourself.

An exception covers this change only. Write it and its reason in the replay record. The next change asks again.

## Keep the record

Write `docs/sdd/replays/<name>.md` in the consuming project, one for each feature. It has no HTML companion. Write it for another language too, with "none" as the command.

````markdown
# Replay: booking

- Current spec: `docs/sdd/specs/2026-05-01-booking-design.md`
- Replaced specs: none
- Copy: `tests/replay/booking.qnt`
- Driver: `tests/replay/replay_booking.py`
- Command: `python3 -m pytest --quint-fresh tests/replay/replay_booking.py`, from the repository root
- Versions: Quint 0.35.1, pytest-quint-connect 1.12.0
- Tried: 100 sequences of up to 20 steps, seed 1
- Not compared: `arrivals`, which exists only in the spec
- Without this pack: `npm install --prefix ~/quint @informalsystems/quint@0.35.1`, then run the command with `QUINT=~/quint/node_modules/.bin/quint` and `QUINT_BACKEND=typescript`

| Rule | Replayed | Broken on purpose | Other verification |
|---|---|---|---|
| `AC-01` at most two seats | yes | noticed at `book` | |
| `AC-02` first come, first seated | yes | noticed at `cancel` | |
| `AC-03` two bookings at the same moment | no: a sequence has one step at a time | | `tests/test_parallel.py` |

- Exceptions: none
````

Keep every line, and write "none" when there is nothing to say.

## Later changes

Do this before `sdd-finish` shows its menu, and before you report a change made without a plan as complete:

1. Look in `docs/sdd/replays/`. If there are no records, do nothing more here.
2. Run every recorded replay on the final code, as "Run it" says, even when the change looks unrelated. A change is complete only when each one passes on the final code, or the human has allowed an exception for this change. An earlier pass or an earlier exception does not count.
3. For a record with "none" as the command, run the ordinary tests it names.

You do not have to break the rules again unless the replay itself was replaced.

When a replay that you did not mean to change fails, read the output first. If the code drifted, correct the code. If the new behavior and the old rule cannot both hold, they clash: stop, and ask the human whether to change the old rule or the new behavior. Until they decide, do not rewrite the replay or the Quint, and do not report the work as complete. If they change the old rule, that takes a new spec from `sdd-design`.

## Replace an earlier replay

When the approved spec replaces an earlier one that has a replay:

1. Export the new spec over the old copy, and change the driver to match it. The old replay does not stay beside the new one.
2. In the record, put the new spec as the current spec, and add the old one to the replaced specs.
3. Replay, and break each rule once again, including the rules that did not change.

The work is not complete while the old replay is still in place.
