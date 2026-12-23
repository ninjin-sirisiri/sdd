#!/bin/bash
# Claude Code のクラウド環境用セットアップスクリプト。
# リポジトリに置くだけでは実行されない。クラウド環境の設定の「Setup script」に登録する。
# リポジトリに同梱していないスキルを ~/.claude/skills に入れる。
export DISABLE_TELEMETRY=1

# 失敗してもセッションの起動は止めず、警告だけを出す。
add() {
  npx -y skills@1.12.2 add "$1" --skill "$2" -g -a claude-code -y </dev/null ||
    echo "warning: スキル $2 をインストールできませんでした" >&2
}

add ChromeDevTools/chrome-devtools-mcp chrome-devtools-cli
add GoogleChrome/modern-web-guidance modern-web-guidance
add TanStack/router react-start
add nextlevelbuilder/ui-ux-pro-max-skill ui-ux-pro-max

exit 0
