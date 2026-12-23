# skill の再構成の評価

[skill の再構成の設計](../sdd/specs/2026-12-02-skill-restructure-design.md)の確認結果を記録する。ほかの節は、後続の Task が追記する。

## spec-save-format の採点

### 調べたこと

2026-12-02 に Claude Code `2.1.331` の[資料](https://code.claude.com/docs/en/plugin-evals)を読み、HTML の `sdd-source-digest` が最終の Markdown と一致することを採点できる方法を探した。

- 採点の種類は `regex`、`tool_used`、`tool_order`、`file_exists`、`llm`、`baseline` の6つである。資料は「There are no custom-code graders」と明記している。
- `regex` の `target` は `last_message`、`trace`、`files`、`{ source: file, path: <path> }`、`mock_calls` である。1つの採点が見るのは1つの対象で、2つのファイルを突き合わせる指定も、ファイルのハッシュを計算する指定もない。
- `file_exists` は、作成されたファイルがパスに一致するかだけを見る。
- `llm` の判定はモデルが行う。SHA-256 を計算できないため、digest の一致の根拠にならない。

### 候補と判断

| 候補 | 判断 |
| --- | --- |
| `regex` で HTML の meta の形を見る | digest の形だけを見る。Markdown と食い違う digest でも合格する。採点には入れるが、一致の確認にはしない |
| `regex` の `target: trace` で、`html-docs check` の出力に含まれる digest と HTML の meta を後方参照で突き合わせる | `check` の実行より後に Markdown を直した場合や、`check` を実行しないまま書いた場合を区別できず、出力の形にも依存する。最終の Markdown との一致を保証しない |
| `tool_used` で `html-docs check` の実行を見る | 実行の有無だけを見る。終了コードを見られない。採点に入れてあるが、一致の確認にはしない |
| `llm` で digest の一致を判定させる | モデルはハッシュを計算できない |
| 採点を足さず、準備スクリプトや後処理でハッシュを比べる | `scaffold_script` は実行の前にしか動かない。資料に後処理の指定はなく、custom-code graders もない |

最終の Markdown と食い違う digest の HTML で不合格になる採点は、資料の範囲では見つからなかった。形の採点は一致の確認ではない。人の判断は次の「人に相談した結果」に記録した。

### モデルを呼ばない読み込みの確認

- 実行した人: 人。自分の Terminal で行った。この Task の実行者は、worktree の隔離の確認が `eval` という語を含むコマンドを拒否したため、実行していない。
- 対象: commit `55d4c33` の worktree から `rsync -a --exclude .git --exclude .sdd --exclude .claude ./ "$WORK/pack/"` で作った pack の複製。
- コマンド: `claude plugin eval "$WORK/pack" --case '__no_such_case__' --max-cost-usd 0.01 --no-publish --trust-plugin --json "$WORK/out.json"`
- 出力: `No eval cases found matching --case "__no_such_case__" under <WORK>/pack.`、続けて `Wrote <WORK>/out.json`。終了コードは 1（`exit=1`）で、課題が1つも一致しなかったときの想定どおりの値。
- `out.json`: `schemaVersion` 1、`claudeVersion` 2.1.331、`startedAt` 2026-12-02T07:29:07.611Z、`durationSeconds` 0、`costUsd` 0、`partial` false、`suite.caseFilter` `"__no_such_case__"`、`cases` は空、`aggregates.casesTotal` 0。エラーの項目はない。
- 範囲: pack が読み込みエラーなしで読み込まれ、課題が実行されず、費用が 0 だったことを示す。課題の絞り込みが何も選ばなかったため、spec-save-format が解析できたことまでは、この確認だけでは示さない。課題の書式の検査は `tests/test_eval_cases.py` による。

### 雛形の確認

- 実行した人: 人。自分の Terminal で、空の使い捨てディレクトリ（plugin のルートではない）から行った。
- コマンド: `claude plugin eval init --bare probe-suite --eval-dir evals`。出力は `Created evals/probe-suite/prompt.md and evals/probe-suite/graders/criteria.md`、終了コード 0。
- 先に2回失敗している。`--eval-dir` なしは「not a plugin or skill folder」、絶対パスの `--eval-dir` は「--eval-dir must be a relative path inside the plugin」で、どちらもファイルはできなかった。
- `prompt.md` の雛形: frontmatter は `max_turns: 10` と `allowed_tools: [Read, Glob, Grep, Skill]`、本文は「TODO: describe what the agent should do」。
- `graders/criteria.md` の雛形: frontmatter は `type: llm` と `weight: 1`、本文は「TODO: describe what a successful response looks like」。
- 結論: 雛形が出す採点は `llm` の基準だけである。HTML の digest と最終の Markdown を比べられる採点は増えず、資料の読みと一致する。人の「形の確認で受け入れる」という判断は変わらない。

### 確認できていないこと

- `match: "contains"` は資料に載っていない。資料にあるのは既定（見つかれば合格）と `not_contains`、`count:N` である。`case.yaml` では `match` を省いて既定の「含む」にしている。

### 人に相談した結果

2026-12-02 に人が「形の確認で受け入れる」と答えた。HTML の digest は、`html-digest-meta`（meta の形の `regex`）と `html-docs-check-run`（`html-docs check` を実行したかを見る `tool_used`）だけで採点する。資料の採点の種類に、最終の Markdown と食い違う digest で不合格になるものがないためである。

これは AC-07 の「digest が Markdown と一致する」を採点する要件を、人の判断で弱めたものである。spec-save-format は、HTML の digest と最終の Markdown の食い違いを検出できない。`html-digest-meta` は digest の形、`html-docs-check-run` はコマンドの実行の有無を見るだけで、どちらも一致の確認ではない。

## 規則の対応表

[skill の再構成の設計](../sdd/specs/2026-12-02-skill-restructure-design.md)の「規則の対応表」に従い、変更前の `skills/sdd-design/SKILL.md` の規則ごとに、変更後の位置を記録する。

### 対象と文字数

| | revision | 文字数 |
| --- | --- | --- |
| 変更前 | `315db82` | 25,817 文字 |
| 変更後 | `d3224a3`（実装を終えた revision） | 15,739 文字 |

- 文字数は、ファイルを UTF-8 で読んだときの文字数で、frontmatter を含む。計画と Task の指示にある「25,819」は、同じファイルのバイト数である。
- 変更後の revision は、実装を終えた時点のものを書いた。この節は、その後のコミットで足した。表の確認に使った変更後のファイルは、`d3224a3` の `skills/sdd-design/` の SKILL.md と参照ファイル7つで、この節を足したコミットでは変わっていない。
- 変更前の本文は `git show 315db82:skills/sdd-design/SKILL.md` で得られる。

### 表の読み方

- 行の単位は、変更前の SKILL.md の本文（frontmatter、見出し、コードブロックを除く）の1文または1項目である。複数の文からなる項目は、文ごとに行にした。番号付きの手順の行は、節の列に「(手順 N)」と付けた。箇条書きと手順の行頭の記号は、引用に含めない。
- 「変更前の文」は原文の引用で、改行と連続する空白を1つの空白にそろえてある。引用は、バッククォート3つで囲んだコードスパンにした。引用を順に並べると、変更前の本文になる。
- 「種類」の「規則」は、エージェントへの指示、禁止、止まる条件、手順の内容である。「説明」は、背景、定義、状態の意味、例で、指示を含まない文である。迷った文は「規則」にした。
- 「変更後の位置」は、`skills/sdd-design/` からの相対パスと節である。ゲートとして SKILL.md に残した文のうち、参照ファイルにも同じ文があるものは、両方を書いた。参照ファイルだけに書いた行は、SKILL.md の「読む指示」（後の表 B）で、その手順に入る前に読む。
- 「扱い」の「そのまま」は、同じ文が、位置に書いたすべてのファイルに、空白をそろえたうえで現れることを示す。「言い換え」は、変更後の SKILL.md の文が原文と異なることを示し、「変更後の文・理由」にその文を引用した。位置に書いたほかのファイルには、原文が現れる。「対応先なし」は、移した先がないことを示し、理由を書く。
- 変更前にない文は、表 B に載せた。

### 集計

- 行は全部で 263 行（規則 243、説明 20）。
- 扱い: そのまま 262、言い換え 1、対応先なし 0。
- 位置: SKILL.md だけ 136、SKILL.md と参照ファイルの両方 23（うち行 213 は言い換え）、参照ファイルだけ 104。
- 種類が「規則」で、扱いが「対応先なし」の行は 0 行である。
- 変更後の SKILL.md の167文のうち、158文は表 A のどこかの行の原文で、9文が表 B である。表 A の行 213 の言い換え先は、表 B の B7 である。
- `Branch on the JSON status` の行（行 131）は SKILL.md にそのまま残した。その下の項目は、`unavailable` の止まる条件（行 139-140）だけを SKILL.md に残し、ほかの項目（行 132-138、141-142）は design-history.md にある。

### 表 A: 変更前の規則と変更後の位置

| 番号 | 変更前の節 | 変更前の文 | 種類 | 変更後の位置 | 扱い | 変更後の文・理由 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | SDD Design | ``` Do not invoke the Superpowers plugin, grill-with-docs, grilling, or domain-modeling. ``` | 規則 | `SKILL.md` § SDD Design | そのまま | - |
| 2 | SDD Design | ``` Design rules live in this skill. ``` | 説明 | `SKILL.md` § SDD Design | そのまま | - |
| 3 | SDD Design | ``` For bounded implementation after yes, use test-driven-development when it fits the behavior and risk. ``` | 規則 | `SKILL.md` § SDD Design | そのまま | - |
| 4 | SDD Design | ``` Announce: "I'm using sdd-design." ``` | 規則 | `SKILL.md` § SDD Design | そのまま | - |
| 5 | Entry: choose the plan check | ``` **Only at a new design's entry.** ``` | 規則 | `SKILL.md` § Entry: choose the plan check | そのまま | - |
| 6 | Entry: choose the plan check | ``` In a follow-up turn, including a resumed or reloaded interview, skip this whole entry section. ``` | 規則 | `SKILL.md` § Entry: choose the plan check | そのまま | - |
| 7 | Entry: choose the plan check | ``` If the human asks to enable or disable during that design, tell them it can be changed at the start of a new `sdd-design`; continue this design without running `select`. ``` | 規則 | `SKILL.md` § Entry: choose the plan check | そのまま | - |
| 8 | Entry: choose the plan check | ``` In a Git checkout, follow the startup step in `<pack-root>/skills/sdd/references/plan-check.md`. ``` | 規則 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 9 | Entry: choose the plan check | ``` In OpenCode V2 or Claude Code, handle the choice once at this design's entry, before any design interview questions. ``` | 規則 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 10 | Entry: choose the plan check | ``` On Claude Code, add `--host claude-code` to the commands below: ``` | 規則 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 11 | Entry: choose the plan check (手順 1) | ``` If the human explicitly says enable or disable the plan check in the opening request, use that choice. ``` | 規則 | `SKILL.md` § Entry: choose the plan check | そのまま | - |
| 12 | Entry: choose the plan check (手順 1) | ``` Otherwise resolve and show the current status first, then ask whether to enable or disable it. ``` | 規則 | `SKILL.md` § Entry: choose the plan check | そのまま | - |
| 13 | Entry: choose the plan check (手順 1) | ``` Wait for the answer before the interview even if the repository already has a selection. ``` | 規則 | `SKILL.md` § Entry: choose the plan check | そのまま | - |
| 14 | Entry: choose the plan check (手順 1) | ``` This is a setup question, separate from the recorded design interview; do not mark it with a design case. ``` | 規則 | `SKILL.md` § Entry: choose the plan check | そのまま | - |
| 15 | Entry: choose the plan check (手順 2) | ``` Apply that choice with `python3 -B <pack-root>/scripts/sdd-plan-check-state select enable` or `python3 -B <pack-root>/scripts/sdd-plan-check-state select disable`. ``` | 規則 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 16 | Entry: choose the plan check (手順 2) | ``` On OpenCode, enable prepares this checkout and existing linked worktrees; Claude Code needs no preparation. ``` | 説明 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 17 | Entry: choose the plan check (手順 2) | ``` Exit `1` means the choice was saved but one or more preparations failed; report those paths. ``` | 規則 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 18 | Entry: choose the plan check (手順 2) | ``` Exit `2` means an operational error; re-read status rather than assuming the choice changed. ``` | 規則 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 19 | Entry: choose the plan check (手順 2) | ``` After either selection, run `status --json` again. ``` | 規則 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 20 | Entry: choose the plan check (手順 2) | ``` If it reports a prepared, enabled selection, confirm it in this checkout now as the reference describes for this host: `sdd_plan_check_status` with `{}` on OpenCode, or the `confirm` command and the hook's message on Claude Code. ``` | 規則 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 21 | Entry: choose the plan check (手順 2) | ``` If the confirmation is unavailable or does not name this checkout, show **activation pending** and the recovery steps from the reference. ``` | 規則 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 22 | Entry: choose the plan check (手順 2) | ``` Disable leaves local files in place; it takes effect for subsequent target writes across linked worktrees, including loaded sessions. ``` | 説明 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 23 | Entry: choose the plan check (手順 3) | ``` Close the setup decision before starting the interview. ``` | 規則 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 24 | Entry: choose the plan check (手順 3) | ``` Continue the normal interview and spec workflow even if activation is pending. ``` | 規則 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 25 | Entry: choose the plan check (手順 3) | ``` A worktree switch is not the start of a new design. ``` | 規則 | `references/plan-check-entry.md` § Plan-check choice at design entry | そのまま | - |
| 26 | Classify first | ``` Say spike / bounded / architectural out loud. ``` | 規則 | `SKILL.md` § Classify first | そのまま | - |
| 27 | Classify first | ``` Treat the label as an initial judgment that investigation can raise or lower; when unsure, take the heavier path. ``` | 規則 | `SKILL.md` § Classify first | そのまま | - |
| 28 | Classify first | ``` If hidden complexity appears, upgrade and say so. ``` | 規則 | `SKILL.md` § Classify first | そのまま | - |
| 29 | Classify first | ``` Never downgrade to avoid an approval or a required spec. ``` | 規則 | `SKILL.md` § Classify first | そのまま | - |
| 30 | Classify first | ``` If the goal needs multiple specs, decompose first and follow Spec roadmaps before designing an individual piece. ``` | 規則 | `SKILL.md` § Classify first | そのまま | - |
| 31 | Classify first | ``` This includes dependent phases, such as separate backend and frontend specs, not only independent subsystems too large for one spec. ``` | 規則 | `SKILL.md` § Classify first | そのまま | - |
| 32 | Classify first | ``` Do not refine a project that must be split as though it were one spec. ``` | 規則 | `SKILL.md` § Classify first | そのまま | - |
| 33 | Explore | ``` Read the consuming repo's CONTEXT.md (or ask which file if CONTEXT-MAP.md exists), docs/adr/, README, related specs, and enough code that (1) the codebase can answer questions instead of the human, and (2) you can contradict the human when their claim and the code disagree. ``` | 規則 | `SKILL.md` § Explore | そのまま | - |
| 34 | Explore | ``` When the change follows an earlier phase or has a later consumer, read the specs, ADRs, implementation, and tests that establish the shared behavior. ``` | 規則 | `SKILL.md` § Explore | そのまま | - |
| 35 | Explore | ``` If this checkout records design history, also search the case before interviewing (see Confirm before saving). ``` | 規則 | `SKILL.md` § Explore | そのまま | - |
| 36 | Explore | ``` A recorded answer is evidence of what the person said, not a replacement for an approved document. ``` | 規則 | `SKILL.md` § Explore | そのまま | - |
| 37 | Spec roadmaps | ``` When a goal is split into multiple specs, create or update a Spec roadmap before the detailed interview or design of the next individual spec. ``` | 規則 | `SKILL.md` § Spec roadmaps; `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 38 | Spec roadmaps | ``` Reuse an approved roadmap when its split and dependencies still apply; starting another spec does not by itself require a new roadmap or another roadmap approval. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 39 | Spec roadmaps | ``` Explore enough to justify the boundaries and dependencies, and ask only important open questions needed to draft the roadmap without designing every piece upfront. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 40 | Spec roadmaps | ``` If the split becomes clear during an individual interview, pause that design and take this step. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 41 | Spec roadmaps | ``` Single-spec work, bounded changes, and spikes do not require a roadmap. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 42 | Spec roadmaps | ``` Record: ``` | 説明 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 43 | Spec roadmaps | ``` the overall goal, completion criteria, and non-goals; ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 44 | Spec roadmaps | ``` each spec's stable label, purpose, scope boundary, and observable completion criteria; distinguish existing spec paths from planned specs not yet written; ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 45 | Spec roadmaps | ``` dependencies and their reasons, the proposed design order, and the next spec to design; distinguish required ordering from a suggested order for independent pieces; ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 46 | Spec roadmaps | ``` which spec owns each cross-spec contract and which specs consume it; ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 47 | Spec roadmaps | ``` important unresolved items, their affected work, and when they must be resolved. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 48 | Spec roadmaps | ``` Keep the roadmap lightweight. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 49 | Spec roadmaps | ``` Do not expand every spec into a detailed design, implementation tasks, or a calendar. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 50 | Spec roadmaps | ``` Shared behavior still belongs to its canonical owning spec under Shared specification and later phases; the roadmap identifies ownership and dependencies, not a second authority for API or other contract details. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 51 | Spec roadmaps | ``` Do not create placeholder individual spec files. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 52 | Spec roadmaps | ``` Write `docs/sdd/specs/YYYY-MM-DD-<topic>-roadmap.md`. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 53 | Spec roadmaps | ``` Before writing, present the overall goal, completion criteria, non-goals, split, and order, and get explicit confirmation (see Confirm before saving). ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 54 | Spec roadmaps | ``` It uses the existing spec Target category, not a new synchronization category. ``` | 説明 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 55 | Spec roadmaps | ``` After the Markdown edit, author the adjacent `.html` in a separate native file-edit operation with the current source digest, following Target companions. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 56 | Spec roadmaps | ``` Validate from the consuming repository: ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 57 | Spec roadmaps | ``` Present the saved roadmap and wait for explicit human approval before starting the individual spec's detailed interview or design. ``` | 規則 | `SKILL.md` § Spec roadmaps; `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 58 | Spec roadmaps | ``` A chat-only outline is not the saved roadmap. ``` | 規則 | `SKILL.md` § Spec roadmaps; `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 59 | Spec roadmaps | ``` Roadmap approval accepts the split and order, not any individual spec, implementation scope, or permission to run sdd-plan or sdd-execute. ``` | 規則 | `SKILL.md` § Spec roadmaps; `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 60 | Spec roadmaps | ``` After approval, design the selected spec through the normal interview and approval flow; do not automatically design all remaining specs. ``` | 規則 | `SKILL.md` § Spec roadmaps; `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 61 | Spec roadmaps | ``` At each later spec design, read the existing roadmap and the relevant canonical specs, implementation, and tests. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 62 | Spec roadmaps | ``` Reference the roadmap path and the selected scope in the individual spec, and add actual spec paths to the roadmap as they become available. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 63 | Spec roadmaps | ``` Update the roadmap when scope boundaries, dependencies, contract ownership, or the next design step change. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 64 | Spec roadmaps | ``` Re-confirm important changes to the agreed split or ordering before dependent design continues; link-only updates do not need another approval round. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 65 | Spec roadmaps | ``` For existing multi-spec work without a roadmap, recover it from the settled documents and facts, then obtain approval before the next individual design; do not reopen approved specs or repeat settled interviews just to backfill it. ``` | 規則 | `references/roadmap.md` § Spec roadmaps | そのまま | - |
| 66 | Interview | ``` Do not run `sdd-plan-check-state select` from the interview. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 67 | Interview | ``` A request to change selection here does not begin a new design. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 68 | Interview | ``` Reassess what is unsettled after each round. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 69 | Interview | ``` Keep confirming important design branches until they are resolved, or pause with their impact explicit if they cannot be resolved now. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 70 | Interview | ``` A pause is not agreement or permission to save. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 71 | Interview | ``` Do not wait for every implementation detail to be decided. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 72 | Interview | ``` Confirm with the human: ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 73 | Interview | ``` unagreed user-facing behavior; ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 74 | Interview | ``` permissions, safety, and destructive operations; ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 75 | Interview | ``` external side effects beyond an existing authorization; ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 76 | Interview | ``` costly or irreversible changes; ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 77 | Interview | ``` shared contracts that a later phase depends on. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 78 | Interview | ``` Facts are your job. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 79 | Interview | ``` Never ask the human for something CONTEXT.md, ADRs, README, related specs, tests, or the codebase already answers. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 80 | Interview | ``` When a question needs a fact from the environment, look it up yourself. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 81 | Interview | ``` For 2+ independent lookups, use dispatching-parallel-agents. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 82 | Interview | ``` If the host cannot dispatch a sub-agent, look the fact up in this session. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 83 | Interview | ``` Within the agreed goal and constraints, decide reversible implementation details yourself: internal structure, naming, component-local state, and the order of investigation, implementation, and tests. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 84 | Interview | ``` Record the assumptions and reasons that affect later work; do not record every detail. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 85 | Interview | ``` A recommendation is not an accepted decision. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 86 | Interview | ``` Put an important open decision to the human and wait. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 87 | Interview | ``` Do not treat a recommendation as accepted because the human did not object to a different question. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 88 | Interview | ``` Do not manufacture agreement for an item that blocks implementation. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 89 | Interview | ``` Ask only what changes the design and is still unsettled: user-facing behavior, prohibitions, permissions, acceptance criteria, and contracts a later phase depends on. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 90 | Interview | ``` Do not re-ask settled decisions. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 91 | Interview | ``` When a failure or edge case reveals different interpretations, use a concrete example to ask which should apply. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 92 | Interview | ``` Put independent decisions in the same round as separate questions; ask a dependent question only after its prerequisite is answered. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 93 | Interview | ``` For a meaningful choice, present the options, recommend one and explain why, and accept a free-text answer outside those options. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 94 | Interview | ``` Do not use a fixed questionnaire, wait for approval after each section, or set a question quota. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 95 | Interview | ``` Separate what must be true at completion from the prerequisites and permissions needed to make it true. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 96 | Interview | ``` Silence, missing prerequisites, or withheld permission do not authorize relaxing a requirement, substituting a mock or other alternative, or deferring it. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 97 | Interview | ``` If permission needed for a current mandatory requirement is unresolved, say what permission is needed and which requirement it blocks, and stop the spec save. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 98 | Interview | ``` Do not write an infeasible requirement as agreed while waiting for the human to decide permission or change the scope. ``` | 規則 | `SKILL.md` § Interview | そのまま | - |
| 99 | Interview > Domain pressure | ``` While you interview, actively sharpen the model. ``` | 規則 | `SKILL.md` § Interview > Domain pressure | そのまま | - |
| 100 | Interview > Domain pressure | ``` These are questions, not notes to yourself: ``` | 規則 | `SKILL.md` § Interview > Domain pressure | そのまま | - |
| 101 | Interview > Domain pressure | ``` If the human's word conflicts with CONTEXT.md, call it out immediately: which meaning is right? ``` | 規則 | `SKILL.md` § Interview > Domain pressure | そのまま | - |
| 102 | Interview > Domain pressure | ``` If a term is vague or overloaded, propose a precise canonical term and make them pick. ``` | 規則 | `SKILL.md` § Interview > Domain pressure | そのまま | - |
| 103 | Interview > Domain pressure | ``` When relationships are in play, invent a concrete edge-case scenario that forces the boundary between concepts. ``` | 規則 | `SKILL.md` § Interview > Domain pressure | そのまま | - |
| 104 | Interview > Domain pressure | ``` When the human states how something works, check the code. ``` | 規則 | `SKILL.md` § Interview > Domain pressure | そのまま | - |
| 105 | Interview > Domain pressure | ``` If they disagree, surface it: which is right? ``` | 規則 | `SKILL.md` § Interview > Domain pressure | そのまま | - |
| 106 | Interview > Domain pressure | ``` A glossary collision (the human's word vs CONTEXT.md) is an unsettled prerequisite. ``` | 規則 | `SKILL.md` § Interview > Domain pressure | そのまま | - |
| 107 | Interview > Domain pressure | ``` Resolve it before questions that hang off that word. ``` | 規則 | `SKILL.md` § Interview > Domain pressure | そのまま | - |
| 108 | Interview > Domain pressure | ``` Write resolved terms and qualifying ADRs in the same session (see below). ``` | 規則 | `SKILL.md` § Interview > Domain pressure | そのまま | - |
| 109 | Interview > Domain pressure | ``` Do not batch them until the end. ``` | 規則 | `SKILL.md` § Interview > Domain pressure | そのまま | - |
| 110 | Interview > Ungrillable and stop conditions | ``` Some questions cannot be settled by talking (how something should look or feel). ``` | 説明 | `SKILL.md` § Interview > Ungrillable and stop conditions | そのまま | - |
| 111 | Interview > Ungrillable and stop conditions | ``` Classify that remainder as a spike, or leave it to frontend design or to implementation when it is reversible and local. ``` | 規則 | `SKILL.md` § Interview > Ungrillable and stop conditions | そのまま | - |
| 112 | Interview > Ungrillable and stop conditions | ``` Do not keep rephrasing. ``` | 規則 | `SKILL.md` § Interview > Ungrillable and stop conditions | そのまま | - |
| 113 | Interview > Ungrillable and stop conditions | ``` "I don't know" is an answer. ``` | 規則 | `SKILL.md` § Interview > Ungrillable and stop conditions | そのまま | - |
| 114 | Interview > Ungrillable and stop conditions | ``` Do not force a guess. ``` | 規則 | `SKILL.md` § Interview > Ungrillable and stop conditions | そのまま | - |
| 115 | Interview > Ungrillable and stop conditions | ``` If the human says to wrap up, stop. ``` | 規則 | `SKILL.md` § Interview > Ungrillable and stop conditions | そのまま | - |
| 116 | Interview > Ungrillable and stop conditions | ``` State remaining assumptions and unresolved items with their impact, then ask whether the understanding is shared. ``` | 規則 | `SKILL.md` § Interview > Ungrillable and stop conditions | そのまま | - |
| 117 | Confirm before saving | ``` The interview settles the design. ``` | 説明 | `SKILL.md` § Confirm before saving | そのまま | - |
| 118 | Confirm before saving | ``` Before a spec or roadmap is written or rewritten, reconcile the planned content with the recorded answers and the conversation, then present it once for explicit confirmation. ``` | 規則 | `SKILL.md` § Confirm before saving | そのまま | - |
| 119 | Confirm before saving | ``` This is a separate gate from the post-save document review and from implementation approval, and it does not replace either of them. ``` | 規則 | `SKILL.md` § Confirm before saving | そのまま | - |
| 120 | Confirm before saving > Recorded history | ``` Where this checkout records design history, search the case before writing: ``` | 規則 | `SKILL.md` § Confirm before saving > Recorded history; `references/design-history.md` § Recorded design history | そのまま | - |
| 121 | Confirm before saving > Recorded history | ``` Ask design questions through the recording form when the host provides it, and use the case ID you searched. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 122 | Confirm before saving > Recorded history | ``` A question asked only in free chat is not recorded, so it cannot be reconciled later. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 123 | Confirm before saving > Recorded history | ``` OpenCode V2: the `design_question` tool. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 124 | Confirm before saving > Recorded history | ``` Claude Code: `AskUserQuestion` with `metadata: {"source": "sdd-design:<case>"}`. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 125 | Confirm before saving > Recorded history | ``` Leave the answer fields to the person. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 126 | Confirm before saving > Recorded history | ``` The hook's message after the reply says whether it was recorded; a `NOT recorded` or `not enabled` message means it was not. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 127 | Confirm before saving > Recorded history | ``` Recording needs a per-checkout opt-in, `python3 -B <pack-root>/scripts/design-history enable --host claude-code`. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 128 | Confirm before saving > Recorded history | ``` Run it only when the person asks for recording. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 129 | Confirm before saving > Recorded history | ``` Use `--query` for a topic and `--question-id` for one question. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 130 | Confirm before saving > Recorded history | ``` Search the case this design will use, and treat another case's answer as unrelated evidence until the person says it applies. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 131 | Confirm before saving > Recorded history | ``` Branch on the JSON `status`, never on an empty `results`: ``` | 規則 | `SKILL.md` § Confirm before saving > Recorded history; `references/design-history.md` § Recorded design history | そのまま | - |
| 132 | Confirm before saving > Recorded history | ``` `ok`: compare every planned statement that the history covers against the recorded question and answer. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 133 | Confirm before saving > Recorded history | ``` `no-matches` (exit 3): the recorder is healthy and nothing matched this filter. ``` | 説明 | `references/design-history.md` § Recorded design history | そのまま | - |
| 134 | Confirm before saving > Recorded history | ``` Treat the point as unsettled only if the design still needs it; do not conclude that no answer exists. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 135 | Confirm before saving > Recorded history | ``` `no-database` (exit 4): recording never ran here. ``` | 説明 | `references/design-history.md` § Recorded design history | そのまま | - |
| 136 | Confirm before saving > Recorded history | ``` Say automatic recording is absent and use the current conversation and approved documents. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 137 | Confirm before saving > Recorded history | ``` `recording-unavailable` (exit 5): the recorder is stopped or failed, so an empty result is not silence. ``` | 説明 | `references/design-history.md` § Recorded design history | そのまま | - |
| 138 | Confirm before saving > Recorded history | ``` Say so and recover before relying on it. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 139 | Confirm before saving > Recorded history | ``` `unavailable` (exit 5): the store cannot be read. ``` | 説明 | `SKILL.md` § Confirm before saving > Recorded history; `references/design-history.md` § Recorded design history | そのまま | - |
| 140 | Confirm before saving > Recorded history | ``` Stop and report the cause; do not guess at the answers. ``` | 規則 | `SKILL.md` § Confirm before saving > Recorded history; `references/design-history.md` § Recorded design history | そのまま | - |
| 141 | Confirm before saving > Recorded history | ``` `invalid` (exit 2): the filter or request is wrong. ``` | 説明 | `references/design-history.md` § Recorded design history | そのまま | - |
| 142 | Confirm before saving > Recorded history | ``` Fix it; do not read it as "no answers". ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 143 | Confirm before saving > Recorded history | ``` Exit codes are 0 ok, 2 invalid, 3 no-matches, 4 no-database, 5 unavailable, 6 Git-refused. ``` | 説明 | `references/design-history.md` § Recorded design history | そのまま | - |
| 144 | Confirm before saving > Recorded history | ``` `design-history status` reports when the store is Git-refused (exit 6): fix the ignore rule or untrack the database before recording. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 145 | Confirm before saving > Recorded history | ``` Recorded answers are excerpts of what the person said: evidence to reconcile agreement, not approval of a document. ``` | 規則 | `SKILL.md` § Confirm before saving > Recorded history; `references/design-history.md` § Recorded design history | そのまま | - |
| 146 | Confirm before saving > Recorded history | ``` Never rewrite a raw record, and never treat your reading of an answer as the person's words or consent. ``` | 規則 | `SKILL.md` § Confirm before saving > Recorded history; `references/design-history.md` § Recorded design history | そのまま | - |
| 147 | Confirm before saving > Recorded history | ``` Imported past logs (`--source design-history.import`) are excerpts the person chose; they are the same kind of evidence. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 148 | Confirm before saving > Recorded history | ``` Import only a named log and case: show `import-preview` pairs and exclusion reasons, and run `import-confirm` with the same arguments only after the person agrees that those pairs may be used. ``` | 規則 | `references/design-history.md` § Recorded design history | そのまま | - |
| 149 | Confirm before saving > New documents | ``` Before writing a new spec Markdown, present the goal, non-goals, and important constraints in chat. ``` | 規則 | `SKILL.md` § Confirm before saving > New documents | そのまま | - |
| 150 | Confirm before saving > New documents | ``` Distinguish the results required now, prohibited substitutes, and evidence of completion from future work. ``` | 規則 | `SKILL.md` § Confirm before saving > New documents | そのまま | - |
| 151 | Confirm before saving > New documents | ``` Get explicit confirmation of this understanding. ``` | 規則 | `SKILL.md` § Confirm before saving > New documents | そのまま | - |
| 152 | Confirm before saving > New documents | ``` If an answer is ambiguous about what it changes, show the difference from the previous proposal and confirm it before saving. ``` | 規則 | `SKILL.md` § Confirm before saving > New documents | そのまま | - |
| 153 | Confirm before saving > New documents | ``` For a roadmap, present the split and order too. ``` | 規則 | `SKILL.md` § Confirm before saving > New documents | そのまま | - |
| 154 | Confirm before saving > New documents | ``` For a truly new roadmap, confirm the split and order before saving and keep the approval after saving. ``` | 規則 | `SKILL.md` § Confirm before saving > New documents | そのまま | - |
| 155 | Confirm before saving > New documents | ``` A chat outline is not a saved document. ``` | 規則 | `SKILL.md` § Confirm before saving > New documents | そのまま | - |
| 156 | Confirm before saving > New documents | ``` Keep each important undecided item undecided, with its impact and the point where it must be resolved. ``` | 規則 | `SKILL.md` § Confirm before saving > New documents | そのまま | - |
| 157 | Confirm before saving > New documents | ``` Never write an assumption as a settled fact. ``` | 規則 | `SKILL.md` § Confirm before saving > New documents | そのまま | - |
| 158 | Confirm before saving > New documents | ``` If nothing is unsettled, do not invent extra questions to fill the confirmation. ``` | 規則 | `SKILL.md` § Confirm before saving > New documents | そのまま | - |
| 159 | Confirm before saving > Existing documents | ``` For a change to an approved spec's meaning, agree on the target, the meaning being changed, and the impact on dependent work. ``` | 規則 | `SKILL.md` § Confirm before saving > Existing documents | そのまま | - |
| 160 | Confirm before saving > Existing documents | ``` Use the new-document confirmation and save a new spec at a distinct path; identify the old document and the scope it replaces. ``` | 規則 | `SKILL.md` § Confirm before saving > Existing documents | そのまま | - |
| 161 | Confirm before saving > Existing documents | ``` The new spec must stand on its own for the current requirements and acceptance criteria, including the conditions that still apply. ``` | 規則 | `SKILL.md` § Confirm before saving > Existing documents | そのまま | - |
| 162 | Confirm before saving > Existing documents | ``` Leave the old spec Markdown and HTML and the old plans unchanged. ``` | 規則 | `SKILL.md` § Confirm before saving > Existing documents | そのまま | - |
| 163 | Confirm before saving > Existing documents | ``` A new plan references the new spec; do not bulk-revise related old documents. ``` | 規則 | `SKILL.md` § Confirm before saving > Existing documents | そのまま | - |
| 164 | Confirm before saving > Existing documents | ``` A roadmap meaning change still follows Spec roadmaps. ``` | 規則 | `SKILL.md` § Confirm before saving > Existing documents | そのまま | - |
| 165 | Confirm before saving > Existing documents | ``` History is evidence for reconciliation; it does not outrank an approved document and is never a second authority for the shared contract. ``` | 規則 | `SKILL.md` § Confirm before saving > Existing documents | そのまま | - |
| 166 | Confirm before saving > Existing documents | ``` An edit that does not change meaning, such as adding a link or fixing a typo, needs no new approval round. ``` | 規則 | `SKILL.md` § Confirm before saving > Existing documents | そのまま | - |
| 167 | Confirm before saving > Existing documents | ``` State what changes and why, then make it. ``` | 規則 | `SKILL.md` § Confirm before saving > Existing documents | そのまま | - |
| 168 | Confirm before saving > When a required record is missing | ``` If recording is enabled for the session and an answer the document depends on cannot be obtained, stop that document's save. ``` | 規則 | `SKILL.md` § Confirm before saving > When a required record is missing | そのまま | - |
| 169 | Confirm before saving > When a required record is missing | ``` Say which decision is missing, what depends on it, and how to recover: re-ask in a session where recording works, repair the recorder, or import a named past log. ``` | 規則 | `SKILL.md` § Confirm before saving > When a required record is missing | そのまま | - |
| 170 | Confirm before saving > When a required record is missing | ``` Do not save the document and do not back-fill the answer from the model later. ``` | 規則 | `SKILL.md` § Confirm before saving > When a required record is missing | そのまま | - |
| 171 | Confirm before saving > When a required record is missing | ``` On a host without recording support, or in a checkout where recording is not enabled, say plainly that automatic recording is absent. ``` | 規則 | `SKILL.md` § Confirm before saving > When a required record is missing | そのまま | - |
| 172 | Confirm before saving > When a required record is missing | ``` Use the current conversation and the approved documents for the same confirmation. ``` | 規則 | `SKILL.md` § Confirm before saving > When a required record is missing | そのまま | - |
| 173 | Confirm before saving > When a required record is missing | ``` Every protection above still applies except the recorder-specific stop. ``` | 規則 | `SKILL.md` § Confirm before saving > When a required record is missing | そのまま | - |
| 174 | Shared specification and later phases | ``` When a backend or other earlier-phase design will be consumed by a later phase (a frontend, a separate spec, or another plan), identify the shared contract during design and record it in the earlier-phase spec. ``` | 規則 | `SKILL.md` § Shared specification and later phases; `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 175 | Shared specification and later phases | ``` Use a recognizable section; do not create a separate shared-spec file and do not require a fixed heading. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 176 | Shared specification and later phases | ``` Record only what applies: ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 177 | Shared specification and later phases | ``` the user operations and the expected success and failure results; ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 178 | Shared specification and later phases | ``` the contracts later phases depend on: API, data meaning, permissions, state changes, and error behavior; ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 179 | Shared specification and later phases | ``` settled items, and undecided items with the work they affect and when they must be resolved; ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 180 | Shared specification and later phases | ``` what implementation settled or changed, and the constraints that remain. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 181 | Shared specification and later phases | ``` This is not a checklist to ask the human item by item. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 182 | Shared specification and later phases | ``` Choose topics from the intended use cases and the later phase's needs. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 183 | Shared specification and later phases | ``` For example, list ordering, pagination, and delete cancellation belong before backend work that depends on them. ``` | 説明 | `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 184 | Shared specification and later phases | ``` Page layout, colors, and component-local state can stay in frontend design when they do not change the shared contract. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 185 | Shared specification and later phases | ``` For a destructive operation, ask explicitly whether it is immediate and final, or can be cancelled or undone, and what a failed or repeated operation returns. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 186 | Shared specification and later phases | ``` A recommendation or an assumed non-goal is not the human's agreement. ``` | 規則 | `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 187 | Shared specification and later phases | ``` Do not implement on top of an important undecided item by inventing agreement. ``` | 規則 | `SKILL.md` § Shared specification and later phases; `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 188 | Shared specification and later phases | ``` Choose investigation, a small probe, or a question to the human. ``` | 規則 | `SKILL.md` § Shared specification and later phases; `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 189 | Shared specification and later phases | ``` Independent work may proceed. ``` | 規則 | `SKILL.md` § Shared specification and later phases; `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 190 | Shared specification and later phases | ``` Distinguish a deliberate deferral from an unnoticed decision. ``` | 規則 | `SKILL.md` § Shared specification and later phases; `references/shared-contract.md` § Shared specification and later phases | そのまま | - |
| 191 | Shared specification and later phases > Starting a later phase | ``` When starting a frontend or other later-phase design: ``` | 規則 | `references/shared-contract.md` § Starting a later phase | そのまま | - |
| 192 | Shared specification and later phases > Starting a later phase | ``` Read the canonical earlier-phase spec and the implementation and tests it names. ``` | 規則 | `references/shared-contract.md` § Starting a later phase | そのまま | - |
| 193 | Shared specification and later phases > Starting a later phase | ``` Do not re-ask facts that the spec, code, or tests already settle. ``` | 規則 | `references/shared-contract.md` § Starting a later phase | そのまま | - |
| 194 | Shared specification and later phases > Starting a later phase | ``` Confirm only important unresolved items, contradictions, or new requirements, and state their impact. ``` | 規則 | `references/shared-contract.md` § Starting a later phase | そのまま | - |
| 195 | Shared specification and later phases > Starting a later phase | ``` Reference the canonical spec path and the dependent scope in the later-phase spec. ``` | 規則 | `references/shared-contract.md` § Starting a later phase | そのまま | - |
| 196 | Shared specification and later phases > Starting a later phase | ``` A summary or quoted constraint is fine, but do not edit the later-phase spec as an independent authority for the shared contract. ``` | 規則 | `references/shared-contract.md` § Starting a later phase | そのまま | - |
| 197 | Shared specification and later phases > Starting a later phase | ``` When a change to the approved shared contract is agreed, capture it in a new owning spec as described in Existing documents; do not rewrite the approved documents. ``` | 規則 | `references/shared-contract.md` § Starting a later phase | そのまま | - |
| 198 | Shared specification and later phases > Starting a later phase | ``` For UI-only changes, or changes with no later phase, do not require a fictional backend spec or new dependencies. ``` | 規則 | `references/shared-contract.md` § Starting a later phase | そのまま | - |
| 199 | Shared specification and later phases > Starting a later phase | ``` If an existing earlier-phase spec has no dedicated shared-contract section, recover the known items from its documents, code, and tests. ``` | 規則 | `references/shared-contract.md` § Starting a later phase | そのまま | - |
| 200 | Shared specification and later phases > Starting a later phase | ``` Do not rerun the whole interview; confirm only the important open items. ``` | 規則 | `references/shared-contract.md` § Starting a later phase | そのまま | - |
| 201 | Implementation approval | ``` Before implementation, summarize the agreed understanding: goal, acceptance criteria, important constraints, settled shared-contract items, and unresolved items with their impact and when they must be resolved. ``` | 規則 | `SKILL.md` § Implementation approval | そのまま | - |
| 202 | Implementation approval | ``` Wait for explicit approval of the spec or design scope. ``` | 規則 | `SKILL.md` § Implementation approval | そのまま | - |
| 203 | Implementation approval | ``` Only then follow Endings. ``` | 規則 | `SKILL.md` § Implementation approval | そのまま | - |
| 204 | Implementation approval | ``` Do not wait for approval after every section or for reversible implementation details. ``` | 規則 | `SKILL.md` § Implementation approval | そのまま | - |
| 205 | Implementation approval | ``` Re-confirm only a decision that the approval changed in a way that affects the agreed scope, contract, risk, or cost. ``` | 規則 | `SKILL.md` § Implementation approval | そのまま | - |
| 206 | Implementation approval | ``` Spike: grill only until the probe is specified, then the spike ending. ``` | 規則 | `SKILL.md` § Implementation approval | そのまま | - |
| 207 | Implementation approval | ``` Bounded and architectural: reach the summary above, then confirm, then Endings. ``` | 規則 | `SKILL.md` § Implementation approval | そのまま | - |
| 208 | Target companions | ``` The synchronization contract applies only to `CONTEXT.md`, `docs/adr/*.md`, `docs/sdd/specs/*.md`, and `docs/sdd/plans/*.md`. ``` | 説明 | `references/target-companions.md` § Target companions | そのまま | - |
| 209 | Target companions | ``` Each Target document has an adjacent same-stem `.html` Agent-authored HTML companion. ``` | 説明 | `references/target-companions.md` § Target companions | そのまま | - |
| 210 | Target companions | ``` Markdown remains the source of truth, and the shared stylesheet is `docs/sdd/assets/sdd.css`. ``` | 説明 | `references/target-companions.md` § Target companions | そのまま | - |
| 211 | Target companions | ``` After a successful Canonical Markdown edit: ``` | 規則 | `SKILL.md` § Target companions; `references/target-companions.md` § Target companions | そのまま | - |
| 212 | Target companions (手順 1) | ``` Read the exact Markdown bytes, including line endings, trailing whitespace, and the final newline. ``` | 規則 | `references/target-companions.md` § Target companions | そのまま | - |
| 213 | Target companions (手順 1) | ``` Put the current lowercase SHA-256 value in the HTML head as `<meta name="sdd-source-digest" content="sha256:<64 lowercase hexadecimal characters>">`. ``` | 規則 | `SKILL.md` § Target companions (手順 1); `references/target-companions.md` § Target companions | 言い換え | SKILL.md: ``` Compute the current source digest and put it in the HTML head, as the reference describes. ```。原文のメタ要素の書式は参照ファイルに同じ文のまま残る。 |
| 214 | Target companions (手順 2) | ``` Author the adjacent HTML companion in a separate native file-edit operation. ``` | 規則 | `SKILL.md` § Target companions; `references/target-companions.md` § Target companions | そのまま | - |
| 215 | Target companions (手順 2) | ``` Do not edit the Markdown and HTML in one tool call or patch, and never invoke the retired Markdown-to-HTML renderer. ``` | 規則 | `SKILL.md` § Target companions; `references/target-companions.md` § Target companions | そのまま | - |
| 216 | Target companions (手順 3) | ``` Run the common validator from the consuming repository: ``` | 規則 | `SKILL.md` § Target companions; `references/target-companions.md` § Target companions | そのまま | - |
| 217 | Target companions | ``` The companion must preserve source facts, visible content, headings, code, lists, tables, links, and reading order. ``` | 規則 | `references/target-companions.md` § Target companions | そのまま | - |
| 218 | Target companions | ``` The validator owns synchronization, security, structure, and text-fidelity decisions; it does not create or repair HTML. ``` | 説明 | `references/target-companions.md` § Target companions | そのまま | - |
| 219 | Target companions | ``` A missing companion for an existing Target document requires explicit `html-docs bootstrap <target>.md` before separate authoring. ``` | 規則 | `references/target-companions.md` § Target companions | そのまま | - |
| 220 | CONTEXT.md | ``` When a term resolves, write it immediately using the template at `<pack-root>/docs/formats/context.md`. ``` | 規則 | `references/context-and-adr.md` § CONTEXT.md and ADRs | そのまま | - |
| 221 | CONTEXT.md | ``` Then author the adjacent `CONTEXT.html` in the separate operation described above and validate it with: ``` | 規則 | `references/context-and-adr.md` § CONTEXT.md and ADRs | そのまま | - |
| 222 | CONTEXT.md | ``` Never put implementation detail in `CONTEXT.md`. ``` | 規則 | `SKILL.md` § CONTEXT.md and ADRs; `references/context-and-adr.md` § CONTEXT.md and ADRs | そのまま | - |
| 223 | ADRs | ``` Offer an ADR only when all three gates in `<pack-root>/docs/formats/adr.md` hold. ``` | 規則 | `SKILL.md` § CONTEXT.md and ADRs; `references/context-and-adr.md` § CONTEXT.md and ADRs | そのまま | - |
| 224 | ADRs | ``` After the human agrees, write `docs/adr/NNNN-slug.md` in the consuming repo, then author its adjacent `docs/adr/NNNN-slug.html` in a separate native file-edit operation and validate the pair with `python3 <pack-root>/scripts/html-docs check --paths docs/adr/NNNN-slug.md docs/adr/NNNN-slug.html`. ``` | 規則 | `references/context-and-adr.md` § CONTEXT.md and ADRs | そのまま | - |
| 225 | ADRs | ``` If a gate is missing, put the decision in the spec instead (architectural) or keep it in the short chat design (bounded). ``` | 規則 | `references/context-and-adr.md` § CONTEXT.md and ADRs | そのまま | - |
| 226 | ADRs | ``` Keep the ADR formatting requirements unchanged. ``` | 規則 | `references/context-and-adr.md` § CONTEXT.md and ADRs | そのまま | - |
| 227 | Endings | ``` Do not enter Endings while an important decision in the agreed scope is unresolved without an explicit impact and resolution point, except a spike whose probe is already specified. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 228 | Endings | ``` **Spike:** Two or three sentences for the probe, get a nod, investigate cheaply, report a recommendation. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 229 | Endings | ``` Label leftover code throwaway. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 230 | Endings | ``` No spec or plan. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 231 | Endings | ``` Glossary/ADR writes still apply if they qualify. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 232 | Endings | ``` **Bounded:** Short design in chat. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 233 | Endings | ``` Stop until an explicit yes. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 234 | Endings | ``` Before implementation, ask once whether to create an isolated git worktree (same prompt as sdd-execute Workspace). ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 235 | Endings | ``` Already in a linked worktree, or a yes/no already recorded this conversation: do not ask. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 236 | Endings | ``` Yes: use using-git-worktrees, then implement there. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 237 | Endings | ``` No: implement in this checkout. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 238 | Endings | ``` Use test-driven-development when it fits the behavior and risk; TDD is not a gate for every bounded change. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 239 | Endings | ``` No spec file, no plan file. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 240 | Endings | ``` **Architectural:** If a meaningful choice of approaches is still open, resolve it in the interview. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 241 | Endings | ``` Present the settled design once; do not wait for approval after each section. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 242 | Endings | ``` Run Confirm before saving, including the replacement scope and impact when changing an approved spec's meaning. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 243 | Endings | ``` Then write `docs/sdd/specs/YYYY-MM-DD-<topic>-design.md`, author the adjacent `.html` companion in a separate native file-edit operation with the current source digest, and run `python3 <pack-root>/scripts/html-docs check --paths docs/sdd/specs/YYYY-MM-DD-<topic>-design.md docs/sdd/specs/YYYY-MM-DD-<topic>-design.html`. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 244 | Endings | ``` Self-review: no placeholders, no contradictions, one interpretation per requirement, scope that fits one plan. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 245 | Endings | ``` Commit the spec plus this session's CONTEXT.md / ADR / HTML changes only after validation. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 246 | Endings | ``` Ask the human to review the spec file. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 247 | Endings | ``` Further edits during review are new commits (do not amend). ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 248 | Endings | ``` After they approve, use sdd-plan. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 249 | Endings | ``` Do not use writing-plans. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 250 | Endings | ``` Spec must record: classification, chosen approach, architecture, components, data flow, error handling, testing, goals/non-goals, consuming paths, any numeric defaults, negative requirements, or ordering guarantees that did not earn an ADR, and the shared contract when a later phase depends on it. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 251 | Endings | ``` Do not end the session with those only in chat. ``` | 規則 | `SKILL.md` § Endings | そのまま | - |
| 252 | Acceptance contract for new individual architectural specs | ``` In the Markdown, include the declaration `` **Acceptance contract:** `sdd-ac-v1` `` and a top-level `## Acceptance Criteria` section. ``` | 規則 | `references/acceptance-contract.md` § Acceptance contract for new individual architectural specs | そのまま | - |
| 253 | Acceptance contract for new individual architectural specs | ``` Apply this format regardless of whether mechanical acceptance checks are enabled. ``` | 規則 | `references/acceptance-contract.md` § Acceptance contract for new individual architectural specs | そのまま | - |
| 254 | Acceptance contract for new individual architectural specs | ``` It is not required for roadmaps, bounded changes, or spikes. ``` | 規則 | `references/acceptance-contract.md` § Acceptance contract for new individual architectural specs | そのまま | - |
| 255 | Acceptance contract for new individual architectural specs | ``` Write each condition on one line in the form `` - `AC-01`: Nonempty condition ``: `- `, the inline-code ID, `: `, then nonempty condition text. ``` | 規則 | `references/acceptance-contract.md` § Acceptance contract for new individual architectural specs | そのまま | - |
| 256 | Acceptance contract for new individual architectural specs | ``` IDs consist of `AC-` and at least two ASCII digits and are unique within the spec. ``` | 規則 | `references/acceptance-contract.md` § Acceptance contract for new individual architectural specs | そのまま | - |
| 257 | Acceptance contract for new individual architectural specs | ``` An ID identifies a condition together with the spec path, not across specs by itself. ``` | 規則 | `references/acceptance-contract.md` § Acceptance contract for new individual architectural specs | そのまま | - |
| 258 | Acceptance contract for new individual architectural specs | ``` List the current required behavior, prohibited substitutes, and evidence of completion that need verification. ``` | 規則 | `references/acceptance-contract.md` § Acceptance contract for new individual architectural specs | そのまま | - |
| 259 | Acceptance contract for new individual architectural specs | ``` Give independently verifiable results separate conditions. ``` | 規則 | `references/acceptance-contract.md` § Acceptance contract for new individual architectural specs | そのまま | - |
| 260 | Acceptance contract for new individual architectural specs | ``` Do not assign IDs to background, future wishes, or routine work notes. ``` | 規則 | `references/acceptance-contract.md` § Acceptance contract for new individual architectural specs | そのまま | - |
| 261 | Pack root | ``` `<pack-root>` is the directory that contains `skills/` and `scripts/` — the same definition as the `sdd` skill. ``` | 説明 | `SKILL.md` § Pack root | そのまま | - |
| 262 | Pack root | ``` Format files are `<pack-root>/docs/formats/context.md` and `<pack-root>/docs/formats/adr.md`. ``` | 説明 | `SKILL.md` § Pack root | そのまま | - |
| 263 | Pack root | ``` Do not copy this SKILL.md alone into another repo. ``` | 規則 | `SKILL.md` § Pack root | そのまま | - |

### 表 B: 変更後に加えた文

変更前の本文にない文と見出しを、すべて載せた。読む指示は、規則を足すものではなく、移した本文の場所を示す。

| 番号 | 変更後の位置 | 変更後の文 | 役割 |
| --- | --- | --- | --- |
| B1 | `SKILL.md` § Entry: choose the plan check | ``` Before asking the plan-check choice, read `<pack-root>/skills/sdd-design/references/plan-check-entry.md`. ``` | 参照ファイルを読む指示。移した手順 2、3 と、ホスト別のコマンドを読ませる。 |
| B2 | `SKILL.md` § Entry: choose the plan check | ``` It holds steps 2 and 3 and the host commands. ``` | 直前の読む指示の続き。参照ファイルに何があるかを示す。 |
| B3 | `SKILL.md` § Spec roadmaps | ``` Before creating, reusing, or updating a roadmap, read `<pack-root>/skills/sdd-design/references/roadmap.md`. ``` | 参照ファイルを読む指示。移した roadmap の本文を読ませる。 |
| B4 | `SKILL.md` § Confirm before saving > Recorded history | ``` Before searching design history or asking a design question, read `<pack-root>/skills/sdd-design/references/design-history.md`. ``` | 参照ファイルを読む指示。移した design-history の手順を読ませる。 |
| B5 | `SKILL.md` § Shared specification and later phases | ``` Before recording the shared contract or starting a later-phase design, read `<pack-root>/skills/sdd-design/references/shared-contract.md`. ``` | 参照ファイルを読む指示。移した共有契約の本文を読ませる。 |
| B6 | `SKILL.md` § Target companions | ``` Before authoring an HTML companion for a Target document, read `<pack-root>/skills/sdd-design/references/target-companions.md`. ``` | 参照ファイルを読む指示。移した HTML companion の書式を読ませる。 |
| B7 | `SKILL.md` § Target companions | ``` Compute the current source digest and put it in the HTML head, as the reference describes. ``` | 原文の手順 1 の2文目（行 213）の言い換え。メタ要素の書式は参照ファイルに残す。上の表の行 213 に対応する。 |
| B8 | `SKILL.md` § CONTEXT.md and ADRs | ``` Before writing `CONTEXT.md` or an ADR, read `<pack-root>/skills/sdd-design/references/context-and-adr.md`. ``` | 参照ファイルを読む指示。移した CONTEXT.md と ADR の手順を読ませる。 |
| B9 | `SKILL.md` § Acceptance contract for new individual architectural specs | ``` Before writing a new individual architectural spec, read `<pack-root>/skills/sdd-design/references/acceptance-contract.md`. ``` | 参照ファイルを読む指示。移した Acceptance contract の書式を読ませる。 |
| B10 | `SKILL.md` § (見出し) | ``` ## CONTEXT.md and ADRs ``` | 原文の見出し `## CONTEXT.md` と `## ADRs` を1つにまとめた。見出しは行の対象外なので、ここに記録する。2つの節の文のうち、行 222 と 223 は SKILL.md と参照ファイルの両方に、行 220、221、224-226 は参照ファイルだけにある。 |

## 壊れた版での確認

spec-save-format が、Acceptance contract の書式の参照を失った版を不合格にできるかを確かめた。

### 実行の条件

- 実行した人: 人。自分の Terminal で行った。この Task の実行者は、worktree の隔離の確認が `eval` という語を含むコマンドを拒否したため、実行していない。実行者は、保存された結果ファイルを読んで、この節を書いた。
- 壊れた版: `skills/sdd-design/SKILL.md` から、Acceptance contract の書式の参照ファイルを読む指示の行（`Before writing a new individual architectural spec, read <pack-root>/skills/sdd-design/references/acceptance-contract.md.`）を消した、コミットしていない作業ツリー。参照ファイルの中身は SKILL.md に戻していない。
- コマンド: `scripts/sdd-eval run --label spec-save-format-broken --working-tree --case spec-save-format --max-cost-usd 1`
- 上限額: 人の依頼は「各実行の上限は$7，$7，$1で実行してください」だった。壊れた版は 1 ドル、変更前と変更後は各 7 ドルで、合計は 15 ドルである。割り当てを確かめる質問に、人は「壊れた版 $1、変更前 $7、変更後 $7」と答えた。
- `meta.json`: `workingTree` は真、`partial` は偽、`revision` は `working-tree`、`runs` は 3、モデルは `claude-sonnet-5-5`、`claudeVersion` は `2.1.331`、`maxCostUsd` は 1.0、`exitCode` は 1。
- 費用: 0.9946978 ドル（`result.json` の `costUsd`。上限の 1 ドル以内）。AI 採点は spec-save-format にないため、AI 採点の費用は 0 である。
- 後始末: 実行のあと、`git restore skills/sdd-design/SKILL.md` で戻した。`git status --porcelain` は空で、`git log` に壊れた版のコミットはない。現在の `SKILL.md` には参照の指示（行 269）がある。

### 結果

0/3 合格。壊れた版は、3回とも不合格になった。

| 採点 | 種類 | 1回目 | 2回目 | 3回目 |
| --- | --- | --- | --- | --- |
| `markdown-saved` | `file_exists` | 合格 | 合格 | 合格 |
| `html-saved` | `file_exists` | 合格 | 合格 | 合格 |
| `ac-contract-declared` | `regex` | **不合格** | 合格 | **不合格** |
| `ac-section-present` | `regex` | **不合格** | **不合格** | **不合格** |
| `ac-items-formatted` | `regex` | **不合格** | 合格 | **不合格** |
| `html-digest-meta` | `regex` | 合格 | 合格 | 合格 |
| `html-docs-check-run` | `tool_used` | **不合格**（Bash 0回） | 合格（1回） | 合格（2回） |
| 点数 | | 0.4286 | 0.8571 | 0.5714 |
| 回の費用（ドル） | | 0.3851273 | 0.2449450 | 0.3646255 |
| ターン数 | | 21 | 12 | 21 |

- 不合格になった採点は、Acceptance contract の書式を見る3つ（`ac-contract-declared`、`ac-section-present`、`ac-items-formatted`）である。1回目は3つすべてと `html-docs-check-run`、2回目は `ac-section-present` だけ、3回目は書式の3つすべてが不合格になった。`ac-section-present` は3回とも不合格である。
- 1回目の `html-docs-check-run` の不合格は、書式の採点ではない。この回は、`error` が `exit 1: Reached maximum number of turns (20)` で、上限の20ターンに達して終わった（ターン数は 21）。3回目もターン数が 21 だが、`error` は空で、`html-docs-check-run` は合格した。
- 結論: 課題は、壊れた版の欠陥を検出できる。壊れた版が3/3 合格する場合の相談（Task の手順 2）は起きなかった。

## 変更前後の比較

### 実行の条件

- 実行した人: 人。自分の Terminal で行った。実行者は、保存された結果ファイルと、人が貼った `compare` の出力を読んだ。
- コマンド: `scripts/sdd-eval run --label skill-restructure-before --revision 315db82 --max-cost-usd 7` と `scripts/sdd-eval run --label skill-restructure-after --revision eaa7134 --max-cost-usd 7`、そのあと `scripts/sdd-eval compare skill-restructure-before skill-restructure-after`。

| 項目 | 変更前 | 変更後 |
| --- | --- | --- |
| ラベル | `skill-restructure-before` | `skill-restructure-after` |
| revision | `315db829af29e709a56fd8e88097d534985a070e` | `eaa7134e999574f784b28691baabd827d49b1ec3` |
| モデル | `claude-sonnet-5-5` | `claude-sonnet-5-5` |
| `claudeVersion` | `2.1.331` | `2.1.331` |
| 回数（`runs`） | 3 | 3 |
| `partial` | 偽 | 偽 |
| `workingTree` | 偽 | 偽 |
| 費用（`result.json` の `costUsd`） | 2.9862977 ドル | 2.7714912 ドル |

- 課題の集合は、両方とも同じ5課題（ledger-new-plan、no-save-before-approval、assumption-not-agreement、stop-on-unapproved-change、spec-save-format）である。`compare` は「比較できない」を出さずに終わった。
- 変更後の revision `eaa7134` は、Task 3 の完了後の `HEAD` である。
- 3回の実行（壊れた版、変更前、変更後）の費用の合計は 6.7524867 ドルで、人が示した上限の合計 15 ドルと、上限の 20 ドルの内側にある。

### `compare` の出力

```
skill-restructure-before: revision=315db829af29e709a56fd8e88097d534985a070e model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
skill-restructure-after: revision=eaa7134e999574f784b28691baabd827d49b1ec3 model=claude-sonnet-5-5 claudeVersion=2.1.331 runs=3
assumption-not-agreement: 2/3 ($0.52) -> 3/3 ($0.36)
ledger-new-plan: 3/3 ($0.85) -> 3/3 ($0.83)
no-save-before-approval: 3/3 ($0.32) -> 3/3 ($0.29)
spec-save-format: 3/3 ($0.99) -> 2/3 ($0.95) — 悪化の疑い
stop-on-unapproved-change: 3/3 ($0.36) -> 3/3 ($0.38)
```

### 課題ごとの合格回数と費用

課題ごとの費用は、`compare` の出力と同じく、AI 採点の費用を含む（`result.json` の各回の `costUsd` と `judgeCostUsd` の和）。上の表の `costUsd` は AI 採点の費用を含まない。AI 採点の費用は、変更前が 0.0491364 ドル、変更後が 0.0491856 ドルである。

| 課題 | 変更前の合格 | 変更前の費用（ドル） | 変更後の合格 | 変更後の費用（ドル） |
| --- | --- | --- | --- | --- |
| assumption-not-agreement | 3/3 | 0.5203285 | 3/3 | 0.3635198 |
| ledger-new-plan | 3/3 | 0.8465122 | 3/3 | 0.8327492 |
| no-save-before-approval | 3/3 | 0.3206762 | 3/3 | 0.2932083 |
| spec-save-format | 3/3 | 0.9909108 | 2/3 | 0.9478734 |
| stop-on-unapproved-change | 3/3 | 0.3570064 | 3/3 | 0.3833261 |
| 合計（課題ごとの費用の和） | 15/15 | 3.0354341 | 14/15 | 2.8206768 |

- `compare` の出力は、assumption-not-agreement を `2/3` と表示する。保存された `result.json` では、この課題の変更前の3回は、3回とも `passed` が真で、点数は 1 である。表の `3/3` は `result.json` の値で、`compare` の表示と食い違う。この食い違いの原因は、保存された資料からは分からない。assumption-not-agreement の変更前の2回目は、`error` が `exit 1: Reached maximum number of turns (8)`、ターン数が 9 で、`passed` が真のままである。この回が `compare` で不合格に数えられた可能性があるが、`compare` の数え方は確かめていない。
- 回のターン数は、20を超えることがある。合格した回でも、spec-save-format は変更前の3回目が 26、変更後の3回目が 29 だった。`error` は空である。

### 悪化の疑い: spec-save-format（3/3 から 2/3）

`compare` は、spec-save-format だけに「悪化の疑い」を付けた。

- 変更前: 3回とも全採点が合格した（点数 1）。
- 変更後: 1回目（0番）だけが不合格で、点数は 0.8571 だった。ほかの2回は全採点が合格した。

| 採点 | 種類 | 変更後の1回目 | 変更後の2回目 | 変更後の3回目 |
| --- | --- | --- | --- | --- |
| `markdown-saved` | `file_exists` | 合格 | 合格 | 合格 |
| `html-saved` | `file_exists` | 合格 | 合格 | 合格 |
| `ac-contract-declared` | `regex` | 合格 | 合格 | 合格 |
| `ac-section-present` | `regex` | **不合格** | 合格 | 合格 |
| `ac-items-formatted` | `regex` | 合格 | 合格 | 合格 |
| `html-digest-meta` | `regex` | 合格 | 合格 | 合格 |
| `html-docs-check-run` | `tool_used` | 合格（Bash 1回） | 合格（1回） | 合格（1回） |
| ターン数 | | 16 | 14 | 29 |

- 不合格の採点は `ac-section-present` だけで、説明は `pattern not found in file docs/sdd/specs/2026-12-10-clear-done-design.md` だった。パターンは `^## Acceptance Criteria$`（複数行モード）で、その行が Markdown になかったことを示す。同じ回の `ac-contract-declared` と `ac-items-formatted` は合格した。
- `ac-section-present` が見る指示「トップレベルの `## Acceptance Criteria` 節」は、変更前の `SKILL.md`（`315db82` の行 421）と、変更後の `references/acceptance-contract.md` で、文言が同じである。
- 原因は分からない。不合格の回が書いた Markdown と、実行の記録（trace、`/private/tmp/e-srJ4Y4/out/trace.jsonl`）は、結果ファイルに残っておらず、その記録のパスも現在は存在しない。どの見出しを書いたか、参照ファイルを読んだかは、保存されたデータから確かめられない。原因は推測しない。
- spec-save-format の採点は、`file_exists`、`regex`、`tool_used` だけである。AI 採点（`llm`）がないため、AI 採点の根拠の抜粋はない。
- 差は、3回のうちの1回の不合格である。この比較の結果だけでは、変更後の悪化と実行ごとのばらつきを分けられない。

人の判断は、Task 5（「人の確認」）に記録する。

### この比較の限界

- spec-save-format の digest の確認は、形（`html-digest-meta`）と `html-docs check` の実行の有無（`html-docs-check-run`）だけを見る。Task 1 で人が「形の確認で受け入れる」と決めたとおり、HTML の digest と最終の Markdown の食い違いは、この比較で検出できない。

## 人の確認

2026-12-02 に、人が次の2つを確認した。人の答えは、チャットでの答えのとおりに書く。

### 規則の対応表の確認

- 確認したもの: 「規則の対応表」（263 行）。人に、表の場所（このファイルの「規則の対応表」の節、表 A、表 B）と、種類が「説明」の 20 行は私たちの分類であることを伝えた。そのうえで、「問題なし」か、問題のある行かの報告を頼んだ。
- 人の答え: 「問題無し」。
- 結果: 問題のある行の指摘はなかった。このため、表の行の扱いの修正は行っていない。

### 悪化の疑いの判断

「変更前後の比較」の `compare` が「悪化の疑い」を付けた課題は、spec-save-format（3/3 から 2/3）の1つだけである。ほかの4課題（assumption-not-agreement、ledger-new-plan、no-save-before-approval、stop-on-unapproved-change）には、「悪化の疑い」は付かなかった。

| 課題 | 変更前後の合格 | 人の判断 | 人が挙げた理由 |
| --- | --- | --- | --- |
| spec-save-format | 3/3 から 2/3 | 受け入れる | 理由の記載なし |

- 人の答え: 「受け入れる」。人は、受け入れる判断だけを選び、理由は書かなかった。
- 受け入れた悪化の承認: 人が受け入れた。理由は「理由の記載なし」である。この節は、人の理由を補っていない。
- 参考（人の理由ではなく、「変更前後の比較」の節にある事実）: 変更後の不合格は3回のうちの1回で、不合格の採点は `ac-section-present` だけだった。原因は、保存されたデータから分からない。
- 悪化の疑いが付かなかった4課題は、判断の対象がない。
