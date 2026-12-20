# Documentation

claude-pwa-client を **インストールして使うため**の文書です。

## はじめに読むもの

| やりたいこと | どこを見る |
|---|---|
| **インストールして使い始めたい** | [setup/path-a-chat.md](setup/path-a-chat.md) |
| 自作のアプリを上部バーから開きたい (任意) | [setup/extensions.md](setup/extensions.md) |
| Windows (WSL2) で動かしたい | [setup/windows-wsl.md](setup/windows-wsl.md) |
| iPhone で、 裏に回っても声で話したい (任意) | [setup/ios-app.md](setup/ios-app.md) |
| VS Code の横に画面を出して、 見ている file と行をタブに伝えたい (任意) | [setup/vscode.md](setup/vscode.md) |

## 運用ガイド

| 状況 | どこを見る |
|---|---|
| 動かなくなった / 通知が来ない / 画面が固着する | [troubleshooting/troubleshoot.md](troubleshooting/troubleshoot.md) |
| 画面共有 (Sunshine) のメモリリーク対策 | [troubleshooting/sunshine.md](troubleshooting/sunshine.md) |

## 設定リファレンス

| 知りたいこと | どこを見る |
|---|---|
| `backend/config.json` の各フィールド / `frontend/.env.local` | [reference/config.md](reference/config.md) |
| backend が永続化する JSON ファイルの中身 / バックアップ範囲 | [reference/data-schemas.md](reference/data-schemas.md) |
| pdf・Office・tif・md を、 path のタップで頁として開きたい | [reference/documents.md](reference/documents.md) |
| Claude の返事に、 グラフや図をその場で出させたい | [reference/figures.md](reference/figures.md) |
| タブの中の Claude どうしで連絡させたい | [reference/agent-messages.md](reference/agent-messages.md) |
| 試験や build を、 もう 1 台の機械で push 済みの commit のまま流したい | [reference/remote-run.md](reference/remote-run.md) |
| VS Code からタブに話して、 コードの行を開かせたり色を付けさせたりしたい | [reference/ide.md](reference/ide.md) |
| 別のタブへの頼みと操作者への問いを、 行として残して回したい | [reference/deck.md](reference/deck.md) (票は畳みました。 閉じた票の記録の読み方は [reference/tickets.md](reference/tickets.md)) |
| Deck の週に、 帳面ごとの Google カレンダーの予定を出したい | [reference/deck.md](reference/deck.md#予定) |
| タブの段ごとの Google カレンダーの鍵 (`calendar.tiers`) で、 `/calendar/events` から予定を読みたい | [reference/calendar.md](reference/calendar.md) |
| 承認の窓 (実行してよいかの問い) が開いたことを画面と通知で知りたい / 画面から答えたい | [reference/permission-window.md](reference/permission-window.md) |
| 長くなった会話を自動で締めて、 新しい会話に入れ替えたい | [reference/rollover.md](reference/rollover.md) |
| タブの中の Claude に、 仕事を渡す別のタブを立てさせたい | [reference/child-sessions.md](reference/child-sessions.md) |
| 機械が重くなりすぎた時に、 長く走る重い流しの持ち主のタブへ知らせ、 止められたタブを後で起こしたい | [reference/load-watch.md](reference/load-watch.md) |
| エージェントの階層ごとのタブを、 最初から一覧に並べておきたい | [reference/tier-tabs.md](reference/tier-tabs.md) |
| 終わった階層を、 タブ・Deck の行・folder ごと閉じて片付けたい (閉じた階層は戻せる) | [reference/tier-close.md](reference/tier-close.md) |
| 同じ Mac の program から、 タブの Claude Code に文を渡して答えを受け取りたい | [reference/ask.md](reference/ask.md) |
| Claude Code ではなく、 Messages API を直に呼ぶ program の会話を、 見るだけのタブとして出したい | [reference/api-tabs.md](reference/api-tabs.md) |
| エージェントと声で会話したい / 返事を声にしたい | [reference/voice.md](reference/voice.md) |
| Mac のエージェントに iPhone の中を読ませたい / iPhone で操作させたい | [reference/device-ops.md](reference/device-ops.md) |

---

## 開発に参加したい人向け

設計の中身 (= backend / frontend の構成、 SSE / WebSocket プロトコル、 拡張ポイント) は [internals/](internals/) を参照。 PWA を**使うだけ**なら読む必要はありません。
