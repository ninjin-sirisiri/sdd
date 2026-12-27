# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# このリポジトリ

仕様駆動開発の skill pack（plugin 名 `sdd`）。Claude Code、Cursor、OpenCode に、リポジトリ全体を1つの pack として導入する。使い方と各機能の契約は `README.md`、用語は `CONTEXT.md` にある。

# コマンド

Python 3.11 以上。ビルドと lint の設定はなく、`scripts/` は標準ライブラリだけで動く。pytest は `pyproject.toml` の依存に入っておらず、`.venv` にもないので、システムの `python3 -m pytest` を使う。

```bash
python3 -m pytest -q tests/test_plan_check.py              # 1ファイル
python3 -m pytest -q tests/test_plan_check.py::test_name   # 1件
bun test adapters/opencode                                 # OpenCode 用 plugin。pytest には含まれない
python3 scripts/html-docs check --base origin/main         # Markdown と HTML の対
python3 scripts/plugin-version --base origin/main          # PR の CI と同じバージョンの確認
```

pytest の全件は1つのコマンドだと7分ほどかかる。ファイルを4つに分けて同時に動かし（3分ほど）、4つすべての結果を確かめる。

```bash
d=$(mktemp -d); ls tests/test_*.py | awk -v d="$d" '{print > (d "/part" NR%4)}'
for i in 0 1 2 3; do (python3 -m pytest -q -p no:cacheprovider $(cat "$d/part$i") > "$d/out$i" 2>&1; echo "exit $?" >> "$d/out$i") & done; wait
tail -n 5 "$d"/out*
```

CI は pytest も `bun test` も動かさない。PR ではバージョンだけを確認するので、テストは手元で通す。

`scripts/sdd-eval run` は実際の AI を呼び、費用がかかる。人が上限額を示して依頼したときだけ実行する。`--dry-run` と `compare` は AI を呼ばない。手順は `docs/evaluations/eval-foundation.md`。

# 構成

- `skills/*/SKILL.md` が製品の本体。`sdd` が入口で、`sdd-design` → `sdd-plan` → `sdd-execute` → `sdd-finish` と進む。ほかに `sdd-*` の補助と、Superpowers から取り込んで変更した skill がある。
- `scripts/` の実行ファイルの多くは薄い入口で、実装は `scripts/sddlib/` にある。
- `adapters/<host>/` は、ホストごとの hook の入出力を変換するだけの層。HTML の判定は `scripts/sddlib/html_policy.py`、plan の判定は `plan_check.py` に集め、adapter に複製しない。Claude Code の hook は `hooks/hooks.json` が登録する。plugin を使わない導入のための `adapters/claude/hooks.json.example` もある。
- `evals/` は、AI に課題を実行させて skill の動作を採点する課題集。`docs/evaluations/` に手順と結果の要約を残す。
- `.sdd/` は実行の記録で、Git の対象外。`.sdd/reports/` の一部は過去に追跡されたものが残っている。

HTML の契約は3種類ある。既定の strict は `html_policy.py`、`semantic-v1` は `html_semantic.py`、自動作成が使う `authored-v1` は `html_authored.py` と `html_worker.py` が扱う。

# 変更するときの制約

- **HTML の対**: `CONTEXT.md`、`docs/adr/*.md`、`docs/sdd/specs/*.md`、`docs/sdd/plans/*.md` には、同じ場所に同名の `.html` がある。先に Markdown を保存し、別の操作で HTML を更新する。HTML には Markdown の SHA-256 を記録するので、Markdown を1バイトでも変えたら HTML も更新する。書く前に `python3 scripts/html-docs auto status` を実行し、`enabled` なら HTML は自分で書かない。
- **バージョン**: ドキュメント以外を変える PR では、`.claude-plugin/plugin.json` と `.cursor-plugin/plugin.json` の `version` を同じ値に上げる。`skills/` と `docs/formats/` の Markdown はドキュメントに数えない。`main` に push されると、その版のタグとリリースが自動で作られる。
- **skill の文面**: `SKILL.md` は1つ16,000字まで。`<pack-root>/skills/...` の参照先は実在が必要。見出しや語句もテストが調べるので、変更後は `tests/test_skill_structure.py`、`tests/test_vendored_skills.py`、`tests/test_retro_skill.py` を実行する。
- **eval の課題**: 一部の課題は、内容の SHA-256 を `tests/test_eval_cases.py` が固定している。意図した変更のときだけ、テストの値も更新する。

# サブエージェントのモデルと effort

サブエージェントを起動するときは、作業の難しさに応じて `Agent` の `model` と `effort` を明示する。迷ったら Sonnet を使う。

| 作業 | `model` | `effort` |
| --- | --- | --- |
| 通常の実装、調査、レビュー | `sonnet` | `high`。手順や範囲が明確なら `medium` |
| ファイル探し、短い要約、単純な確認などの軽い作業 | `haiku` | `medium`。念入りな確認には `high`、Haiku のまま追加の推論が必要で対応モデルなら `xhigh` も可 |
| 複数コンポーネントにまたがる設計判断、原因の特定が難しい障害調査などの重い作業 | `opus` | `high` |

`xhigh` は Haiku に限る。ユーザーがモデルや effort を明示した場合は、その指定を優先する。
