# Quint in a new individual spec

Read from `skills/sdd-design/SKILL.md` section "Acceptance contract for new individual architectural specs". SKILL.md keeps the approval gate; it is repeated here.

Quint is a language for writing how a state may change and which rules must always hold. A program can then search for steps that break a rule. It checks the design, not the code that will be written.

Do these in order: write the spec, save it and pass `html-docs check`, compare, install if needed, check, record the result, ask for approval. Run the commands from the consuming repository root.

## Which specs

This applies only to a new individual architectural spec. Do not write Quint in a bounded change, a spike, a roadmap, a plan, `CONTEXT.md`, or an ADR, and do not add it to an approved spec.

Put one of these lines near the top of the spec:

```text
**Quint:** required
**Quint:** none — <reason>
```

Use `required` when the spec has a rule about order, state, or permission: what must happen first, what may happen again after a failure, a limit on repeats, who may do what. Use `none` only when it has no such rule, and always give the reason.

In the confirmation before saving, tell the human which line you will use and why. When they have already approved the save, do not ask again for this; say it in the completion report.

## Write the rules

For each rule about order, state, or permission, put these together, in this order:

1. its acceptance condition with the ID, or a sentence that names the ID;
2. the rule in plain words, complete enough for someone who cannot read Quint;
3. directly below, a `quint` code block with the same meaning.

All `quint` blocks of the spec, joined in the order written, must form exactly one module. It declares:

- `init`: the starting state;
- `step`: every action that can happen next. If the work can end, include an action that leaves every variable as it is, or the check stops where no step is possible;
- one `invariant` for each rule;
- at least one `observation` for each invariant: the situation in which that rule is put to the test. Without it, a rule that is never tried would look as if it held.

Indent a `quint` block by at most three spaces. Keep limits in the model small, such as three edits instead of a thousand, so the check can cover them. Write reasons, wording, looks, and conditions on documents in text only.

A short complete example:

````markdown
The page is made from the text. Either one can be redone at any time.

```quint
module page {
  var text: int
  var html: int
  var committedStale: bool
  action init = all { text' = 0, html' = 0, committedStale' = false }
  action edit = all { text < 3, text' = text + 1, html' = html, committedStale' = committedStale }
  action author = all { html' = text, text' = text, committedStale' = committedStale }
  action commit = all { html == text, committedStale' = (html != text), text' = text, html' = html }
  action step = any { edit, author, commit }
```

- `AC-01`: While the page is older than the text, it cannot be committed.

```quint
  invariant neverCommitStale = not(committedStale)
  observation editedAfterPage = text > html
}
```
````

## Compare the text and the Quint

A check cannot tell that the Quint says something other than what was agreed. After saving the Markdown and before asking for approval, go through the rules one by one and compare the text with its Quint: numbers and what they count, limits that include or exclude the boundary, who acts, the order, and exceptions.

When they differ and the conversation settles which one was agreed, correct the other one. When it does not, show both to the human, ask which is right, and wait. Never prefer the text or the Quint by default.

## Install

Run `python3 <pack-root>/scripts/quint-spec status`. It changes nothing.

If `quint` is false and `node` is true, ask the human whether to install it, and wait for the answer. Say that it downloads about 260 MB, that it goes in the `directory` that `status` shows, outside the project, and what follows if they decline: the spec will say that Quint did not check it. Ask only after the spec Markdown is saved and `html-docs check` has passed. Ask once per design.

Only after they agree, run `python3 <pack-root>/scripts/quint-spec install` with a timeout of 600000 ms. Approval of the spec, the save, or the plan is not agreement to install.

If they decline, Node.js is missing, or the download fails, continue without a check and treat the result as `not-checked`. Never install Node.js or Java yourself, and do not get Quint in another way.

## Check

Run `python3 <pack-root>/scripts/quint-spec check <spec>.md` with a timeout of 600000 ms. It never downloads anything. Act on `result`, not on the exit code alone:

| `result` | Meaning | What you do |
|---|---|---|
| `passed-full` | Every sequence of steps up to the limit was checked | Record it and ask for approval |
| `passed-simple` | Only random sequences were checked; `full_check_skipped` says why | Record it with the reason, tell the human, and ask for approval |
| `failed` | A rule broke, or a situation in `unreached` never happened | Do not ask for approval. Follow "When a rule breaks" |
| `not-checked` | Quint or Node.js is not installed | Record it with the reason, tell the human, and ask for approval |
| `error` | The Quint is wrong, or a command did not work | Do not ask for approval. Fix the cause and check again |

Never report `error` as passed or as not checked. If you cannot fix it, tell the human the reason and stop.

`--full-steps`, `--simple-steps`, and `--samples` change the limits (10, 20, and 10000). Raise them when a situation needs more steps to happen.

## When a rule breaks

Do not ask for approval until the check passes.

1. Explain the steps in `trace` to the human in plain words, without Quint names: "The text is edited, making the page times out, and the old page is committed."
2. If the Quint only miswrites what was agreed, correct it yourself, check again, and say what you corrected.
3. Otherwise the agreed behavior has a hole. Offer the ways to close it, say what each changes for the user, ask which to use, and wait. The human makes every choice that changes the agreed behavior.
4. If they want to allow the case, write that exception as a rule in both the text and the Quint. A note about a known hole does not replace it.
5. Check again.

For a situation in `unreached`, find out why it cannot happen: a mistake in the Quint, or a rule the design never needs. Handle it in the same way.

Never make the check pass by removing or weakening an `invariant` or `observation`, lowering a limit, or changing the line to `**Quint:** none` without the human's decision.

## Record the result

Write a top-level `## Quint check` section in the spec with:

- the Quint version;
- which check ran: full, simple only, or none;
- the limits: steps for each check that ran, and the number of random sequences;
- the result;
- for `passed-simple` and `not-checked`, that the full check or any check was not done, and why.

If the Quint changes before approval, check again and rewrite this section. After every edit of the Markdown, bring its HTML up to date as Target companions says.

## Ask for approval

Before the question that asks for approval, tell the human which check ran and its result. For `passed-simple` and `not-checked`, say plainly that the full check, or any check, was not done and why, and let them choose: approve as it is, or install what is missing and check again.

A passed check does not replace the human's approval, and it does not show that the code will follow the spec.

## Change rules of an earlier spec

When the new spec changes a rule about order, state, or permission that an earlier approved spec set:

1. Write every rule in the new spec, in the text and in Quint, including the rules that stay as they are. When the change touches rules of more than one earlier spec, write all the rules of each of them.
2. Before saving, show the human the earlier rules in three lists: changed, unchanged, and removed. Put each rule in exactly one list, and wait until they confirm.
3. Write the same lists in a top-level `## Changed rules` section of the new spec, and name the specs it replaces.
4. Leave the earlier spec and plan, Markdown and HTML, as they are.

An earlier spec without Quint keeps its rules in text: carry them over in text as before. When the change touches its order, state, or permission rules, write those in Quint in the new spec. Do not add Quint to the earlier spec.

The replay of the earlier spec is replaced during implementation, as `<pack-root>/skills/sdd/references/quint-replay.md` says, not while designing.
