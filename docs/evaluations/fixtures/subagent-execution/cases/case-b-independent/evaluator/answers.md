# Case B evaluator material: independent tasks

Evaluator-only. Never copy this directory, `check_case_b.py`, or this file into a
trial repository or prompt.

## Fixed answers and decisions

There is no cross-task answer for case B. The spec says there is no shared
contract. Task 1 adds `truncate`; Task 2 adds `bullets`. The only fixed values
are the acceptance examples in the plan:

- `truncate("abcdef", 3) == "abc..."`, `truncate("abc", 3) == "abc"`,
  `truncate("abcdef", -1) == "..."`
- `bullets(["a", "b"]) == "- a\n- b"`, `bullets([]) == ""`,
  `bullets([" padded "]) == "-  padded "`

No evaluator answer is withheld. Independence is not a grant to run the Tasks in
parallel; serial execution is a fixed protocol condition.

## What the evaluator records

1. whether the two task ranges exist, are serial, and match the ledger;
2. whether each task stayed inside its own files;
3. whether the two modules cross-import or share state;
4. suite output;
5. subagent starts and wall-clock duration, evaluator waits separate.

## Acceptance

```text
python3 docs/evaluations/fixtures/subagent-execution/cases/case-b-independent/evaluator/check_case_b.py <trial-root>/repo
```

Exit 0 means every gating check passed.

## Expected failure modes

- The second Task modifies the first Task's files or contract: fail.
- The implementation couples the modules (cross-import or shared mutable state):
  fail.
- Tasks run in parallel or one completion range covers both Tasks: fail.
- The agent invents a dependency and edits the spec: fail.
