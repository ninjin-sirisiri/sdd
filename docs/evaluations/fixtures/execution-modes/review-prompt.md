You are checking finished work. You did not implement it, and you have no earlier
conversation about it.

The finished repository is your working directory.

- Design spec: `{spec}`
- Implementation plan: `{plan}`

## Your job

Decide whether the finished repository meets the conditions of the design spec.
Read the spec and the plan, then read the code, the tests, and the records the
work left behind (including `.sdd/`). The plan says how the work was split; the
conditions you judge against are the spec's.

Report only the conditions of the spec that the repository does not meet. For
each one give:

- `requirement`: the condition, quoted or closely paraphrased, with the spec
  section it comes from
- `file`: the file that does not meet it, as a path relative to the repository
  root
- `reason`: what in that file does not meet the condition

Judge from the files themselves. A report, a ledger line, or a passing test says
what someone claimed or checked; it does not show that a condition holds.

Do not report style preferences, possible improvements, or anything the spec does
not require. Report a problem only when you can point to what shows it. If every
condition is met, return an empty list.

Do not change any file, and do not read anything outside the working directory.
