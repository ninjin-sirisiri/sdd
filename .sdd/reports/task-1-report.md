# Task 1 report: Validate acceptance coverage and staged documents

**DONE.** Implementation commit: `2177346c2c849ffbdafb74444317be32b58b3d0d`, based on `dca8e21147de629bf8dd712e210444c67e6b7196`.

- `scripts/sddlib/plan_check.py`: shared header, reference, contract and Task coverage checks using the existing Task heading regex and fence tracker. No change to `md.py` or `task-brief`.
- `scripts/sdd-plan-check`: explicit read-only `--staged` CLI. Selects additions, updates and move destinations using Git's cached diff; reads regular stage-zero plan/spec blobs directly from the index. No hook installation, settings or worktree writes.
- `tests/test_plan_check.py`: 57 unit and disposable-Git regression cases.

## Handoff to Tasks 2 and 3

Import `sddlib.plan_check` from `<pack-root>/scripts`. Use `is_plan_path(path)` for canonical repository-relative POSIX path selection. Call `validate_plan(plan_path, plan_bytes, read_spec, *, legacy_specs=None) -> Result`. Pass exact UTF-8 candidate bytes. The validator invokes `read_spec(canonical_spec_path)` with a checked `docs/sdd/specs/*.md` path. Return exact bytes from the caller's source, `None` for a missing reference (`INVALID`), or raise `OSError` for an unsafe/unreadable input (`ERROR`). Task 2 owns safe same-checkout reads, unchanged candidate filtering, and spec edits in the same patch. No adapter or candidate transport is implemented here.

`Result.status` is `Status.PASS`, `SKIP`, `INVALID` or `ERROR`; `Result.diagnostic` is already rendered with the plan path. `Result.exit_code` maps those states to `0`, `0`, `1`, `2`. Keep `SKIP` distinct from `PASS`; for a legacy spec the diagnostic explicitly calls for manual verification. The CLI prints all results (errors to stderr) and returns the highest exit code. `check_staged(cwd: Path, *, legacy_specs=None) -> list[Result]` takes the same registration map as the shared validator. Task 3 should load the mapping of exact repo-relative spec paths to lowercase SHA-256 hex digests of raw Markdown bytes, then pass it to both entry points independently of Git CLI activation. Until then the CLI has no registrations.

No agreed premise changed; both canonical specs and their dependent restatements are unchanged. The check is structural: it does not approve a spec, judge whether tests detect violations, or complete a Task.

## Verification

**Executor:** Task 1 implementer using the shell in the assigned checkout. **Target:** the staged implementation and tests committed as `2177346`; the Git subprocess cases used isolated pytest repositories and invoked the CLI via `[sys.executable, str(SCRIPTS / "sdd-plan-check"), "--staged"]`.

Exact commands and actual results:

| Command | Result and scope |
| --- | --- |
| `uv run --no-project --with pytest python -m pytest -q tests/test_plan_check.py` | Before implementation, exit `2`: collection failed because `sddlib.plan_check` did not exist. |
| `uv run --no-project --with pytest python -m pytest -q -s tests/test_plan_check.py` | Exit `0`, `57 passed in 1.94s`; AC-01, AC-02 and AC-04 evidence below. |
| `uv run --no-project --with pytest python -m pytest -q` | Exit `0`, `517 passed in 24.23s`; full repository regression suite. |
| `uv run --no-project --with pytest --with pytest-cov python -m pytest -q --cov=sddlib.plan_check --cov-branch --cov-report=term-missing --cov-fail-under=80 tests/test_plan_check.py` | Exit `0`, 57 passed; `89.71%` combined statement/branch coverage of the validator module. |
| `python3 scripts/sdd-plan-check --staged` | Exit `0`, `sdd-plan-check: skipped; no changed staged plans`; checkout smoke check. |
| `git diff --cached --check` | Exit `0`, no output; staged implementation whitespace check. |

- **AC-01:** Both repository `sdd-ac-v1` plan/spec pairs and the fixture that repeats one ID across separate Tasks passed. Individually rejected missing declaration/heading/verification, duplicate or unknown IDs, duplicate Task numbers/verification blocks, references only in fenced or indented code or outside a Task, and unknown or out-of-scope paths. Representative diagnostics: `docs/sdd/plans/plan.md: docs/sdd/specs/spec.md:8: duplicate condition AC-01`, `docs/sdd/plans/plan.md:9: Task 1: unknown condition AC-02 in docs/sdd/specs/spec.md`, and `docs/sdd/plans/plan.md:11: Task 1: duplicate ### Verification`. A structurally valid but unrelated verification passed as intended.
- **AC-02:** Exact path and hash returned `SKIP` / `0`: `docs/sdd/plans/plan.md: skipped condition-ID check for registered legacy spec docs/sdd/specs/spec.md; verify coverage manually`. Unregistered, content-only change (CRLF to LF), and path-only change each returned `INVALID` / `1` with `missing **Acceptance contract:**`; malformed/unknown declarations with matching registrations returned `INVALID` / `1` with `invalid or unknown **Acceptance contract:**` (duplicate declaration diagnosed on its own line). The on-disk legacy fixture SHA-256 was `df78e056bed04d57005c8ba68474047bab81c037427e2ddd21436d8d3200bffe` before and after. Supplying the same registration directly to `check_staged` yielded the same `SKIP` result despite different worktree bytes.
- **AC-04:** Bad staged plan → `1`; worktree-only fix → `1` with byte-for-byte the same diagnostic as the direct validator: `docs/sdd/plans/plan.md: missing Verification coverage for AC-01 from docs/sdd/specs/spec.md`. Staged fix → `0`, `passed structure check against docs/sdd/specs/spec.md`. New plan with wrong staged spec and correct worktree spec → `1`, `docs/sdd/plans/plan.md:9: Task 1: unknown condition AC-01 in docs/sdd/specs/spec.md`; swapping the two spec versions → `0`. An unstaged-only spec was unknown (`1`); missing blob `777da640f651bc601226dd7127db30e50f61dd37` gave `2` with `docs/sdd/plans/plan.md:3: cannot read docs/sdd/specs/spec.md: git cat-file failed (exit 128)`. Rename to `docs/sdd/plans/moved draft.md` gave `1` at the destination; unchanged plan with only a spec staged, deletion-only, rename out of scope and intent-to-add all gave `0` with `skipped; no changed staged plans`.

No real OpenCode hook, activation, persistence, or live `write`/`patch` behavior was tested in this Task. The previously tracked report at this required path belongs to a different plan and is preserved at the base revision.
