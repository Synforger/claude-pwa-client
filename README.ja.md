# Claude PWA Client

> 🇬🇧 English: [README.md](README.md)

> **Unofficial third-party client for Claude Code. Not affiliated with Anthropic. Apache 2.0, provided AS IS ([LICENSE](./LICENSE)).**

> **Self-hosted / single-user 前提の設計。** バックエンドは自分のマシンで自分の Claude subscription (または API key) を自分自身が使う構成。 backend を第三者に公開して複数ユーザにサービス提供する構成 (= Anthropic の consumer 認証を「他ユーザの代理」 としてルーティング) は Anthropic 利用規約に抵触するためサポート対象外。 [Claude Code — Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance) 参照。

[Claude Code](https://docs.claude.com/en/docs/claude-code) (Anthropic 公式 CLI) をスマートフォンから操作するための PWA クライアント。 ホストマシン上で動かすバックエンドに Tailscale 経由で iPhone / Android のブラウザから接続し、 ホーム画面に追加してスタンドアロン PWA として利用する。 backend は `claude` CLI を実 PTY + tmux で subprocess 起動するため Anthropic Usage Policy の枠内で動く (= subscription / API key の choice はユーザに委ねる、 token を抽出しない設計)。


<p align="center">
  <img src="docs/images/chat.png" width="260" alt="Chat — markdown tables and code blocks rendered inline" />
  <img src="docs/images/markdown-preview.png" width="260" alt="Markdown file preview opened from a path link" />
  <img src="docs/images/notification.png" width="260" alt="Lock-screen push notification asking a question" />
</p>

## 主な機能

- **チャット**: 複数セッション並走 + タブ切替 + SSE 逐次表示
- **バックグラウンド継続**: 画面を閉じてもホスト側で処理継続、 復帰時に自動再接続して差分受信
- **Web Push 通知**: `AskUserQuestion` 等のプロアクティブ問い合わせを iOS / Android に通知。
  セッションごとに通知モード切替可
- **ターミナル入力待ち検出 + クイック返信**: 権限ダイアログ / y/n 確認 / パスワード /
  選択 picker などターミナルが入力待ちになると (サブプロセス由来も含む)、 チャット入力欄の
  直上にバナーで抜粋表示 + push 通知。 数字 / Y-n / 矢印キーのボタンでターミナル画面を
  開かずワンタップ返信
- **Proactive 自動配信**: `Monitor` / `cron` / `ScheduleWakeup` 等で agent 自発の turn を即時表示
- **通知センター自動同期**: PWA 復帰時に OS 通知 / バッジ / backend 未読カウンタを同期
- **ファイルプレビュー**: パスをタップして Markdown + 50+ 言語シンタックスハイライト表示。 画像 (png / jpg / gif / webp) も同じプレビューで開き、 ピンチ / Ctrl・⌘ + ホイール / ダブルタップで拡大
- **パスは Mac のアプリで開く**: Mac・PC の画面で返事やメモのパスを押すと、 backend が動いている Mac で、 Finder でダブルクリックした時と同じに開く。 フォルダは Finder、 file は既定のアプリ。 Markdown はプレビューのままで、 走らせる物はフォルダの中で選ぶだけ。 iPhone は全部プレビュー ([docs/reference/documents.md](docs/reference/documents.md))
- **本文が横に動かない Markdown**: ファイルプレビューとメモでは、 文は画面の幅で折り返し、 本文全体が横に動くことはない。 コードブロックは行の形を保ってブロックの中で横に送り、 表はマスの中を単語の切れ目で折り返して、 それでも入らない時は表の中で横に送る (= GitHub と同じ描き方)。 ピンチ / Ctrl・⌘ + ホイールで字の大きさが変わって行が組み直されるので、 縮めると幅の広いブロックも多く入る。 大きさは両方で共通で、 端末ごとに覚え、 会話一覧の ⚙ (= 設定) からも 10% 刻みで変えられる
- **ファイルツリー + お気に入り**: ⋯ メニューからツリー閲覧、 ☆ でお気に入り登録 + 1 タップ移動。 一覧はホスト側に持つので、 どの端末で開いても同じ一覧になり、 ブラウザが保存領域を消しても残る。 エージェントは環境変数 `PWA_FAVORITES` が指す file に 1 行足すだけで登録できる
- **タブごとのメモ**: 📋 ボタンで、 そのタブの下書きのメモを開く。 markdown のファイルと同じ描き方で、 長くても畳まない。 段落の改行と空白は書いたとおりに残るので、 1 行ずつ打った箇条や罫線で描いた木も崩れない。 書いてある path はタップで開け、 その場で編集できる。 そのタブのエージェントも同じ file に書ける (= path は環境変数 `PWA_NOTE`) ので、 「メモに抜き出しておいて」 が通る。 メモの file はそのタブのエージェントの folder の中 (= `pages/<タブの id>/memo.md`。 タブが働く階層の folder の下) に置かれ、 タブを消しても残る
- **HTML はブラウザで開く**: 返事・メモ・ファイルの木・お気に入りで `.html` の path をタップすると、 スクリプトが動く形で OS の既定のブラウザに開く。 `/file/view/…` から配るので、 HTML が相対 path で読む画像・スクリプト・CSS もそのまま読める。 `page_origin` に書いた folder のページは、 代わりに専用の port から普通のページとして開き、 `localStorage` に残した物が次に開いた時も残る (= `docs/reference/config.md`)。 iPhone の app では iPhone の既定のブラウザに開き、 ホーム画面の PWA では Safari に開く (= PWA には既定のブラウザへ渡す口が無いため)。 返事の中の web のリンク (と、 タップした web の画像) も、 iPhone の app では既定のブラウザに、 ホーム画面の PWA では Safari に開き、 app や PWA の中の閲覧の画面には開かない。 資料 (pdf・Office・tif)・画像・Markdown・コードはいつも client の中で開く。 別の道具や、 ブラウザで開いたページのリンクが新しいタブで開いた時も、 そのタブは client の画面になり、 file はプレビューで開く
- **画像 / テキスト添付**: マルチパート送信 + 履歴永続化
- **打った分だけ伸びる入力欄**: 入力欄は打った分だけ伸びて 3 行で止まり、 そこから先は中でスクロールする (= 上の返事を読みながら打てる高さに留める)。 3 行を超えると上端の縁に小さな開閉の印が出て (= 印のための場所は取らない)、 6 行まで伸ばせる。 送信すると元の大きさに戻る
- **長い返答の折りたたみ**: 4,000 文字を超える返答はプレビューに畳まれ、 タップでその場に展開する。 畳んだ状態でも展開後も markdown のまま描画されるので書式が崩れない。 プレビューはコードフェンスの外の
- **返事の中のグラフと図**: ```` ```chart ```` のコードブロック (横棒か折れ線。 カンマ区切りの値を数行) と ```` ```svg ```` のコードブロックは、 返事の中でそのまま図になり、 ボタンで元の文に戻せる。 SVG は画像としてだけ出すので、 中の物は何も動かず、 何も読み込まれない。 図の元の文は、 長い返答の折りたたみの長さに数えない ([docs/reference/figures.md](docs/reference/figures.md))
  ブロック境界で切るため、 表やコードブロックが途中で切れることはない
- **設定と違う言語の文は畳む**: Claude Code の `language` (= その口座の `settings.json`) が日本語で、 返事の一部が英語の地の文の時、 画面はそれを閉じた 1 行に畳み (= タップで開く)、 声・小窓・push 通知はその文を飛ばす。 日本語の返事の中の code・引用・名前はそのまま出る。 そういう文を設定の言語で言い直させる hook と組み合わせると、 届くのは言い直した返事だけになる
- **ツール実行の inline 表示**: Bash / Edit / Write 等の全ツール呼び出しが会話内に折りたたみ行で並び、 タップで入力と結果まで展開できる
- **最後の答えが手元に残る**: 打った発話 (と入れ替えの後のブリーフィング) へのエージェントの最後の返事を、右上の 🔖 から開く画面の半分の幅の引き出しに留める。後からタブどうしの連絡が届いても流れて見えなくならない
- **ステータスバー**: モデル / 5h・7d rate limit (プランに在る枠だけ、 リセット時刻付き) / context 使用率を常時表示。 プランモード / 残予算はセッションからデータが取れた時に表示
- **会話のフォーク**: 任意メッセージから新タブで分岐、 親 ・ 子をドロワーで階層表示
- **メッセージ履歴永続化**: lz-string で圧縮して localStorage に保存
- **マルチアカウント**: `accounts` 設定で個人 / 会社等を切り替え。 ⋯ メニューから、 同じタブのまま会話を別アカウントへ移して続けることもできる。 勤務先支給のアカウントと自分のアカウント、 のように**元々別の主体に属するアカウント**の使い分けを想定しており、 1 人が上限回避のために複数の個人契約を回す使い方は想定外 (詳細は [docs/reference/config.md](docs/reference/config.md))

### 追加機能 (任意セットアップ)

- **デスクトップ画面共有**: [Sunshine](https://github.com/LizardByte/Sunshine) +
  [moonlight-web-stream](https://github.com/MrCreativ3001/moonlight-web-stream) 経由でホスト機
  デスクトップを PWA 内に映してタッチ遠隔操作する。 詳細は
  [docs/setup/path-b-screenshare.md](docs/setup/path-b-screenshare.md)
- **拡張**: 自作の Web アプリを上部バー右端の 🧩 から開き、 チャットの上に帯で出す。 アプリは別プロセスで
  動かし、 Tailscale Serve 経由で載せる。 開いている間もチャット入力欄は使え、 畳んでもアプリは
  動き続ける。 詳細は [docs/setup/extensions.md](docs/setup/extensions.md)

## アーキテクチャ

```
[スマートフォン]                  [ホスト機]
                                ┌──────────────────────┐
   PWA (Safari/Chrome) ─────┐   │ FastAPI backend      │
       │                    │   │   ├ Claude Code CLI  │
       │                    ├─▶ │   │   subprocess     │
       │                    │   │   └ Web Push (VAPID) │
   ホーム画面追加で             │   │                      │
   standalone 起動           │   │ moonlight-web-stream │ ← 任意
                            │   │   └ Sunshine         │ ← 任意
                            │   └──────────────────────┘
                            │              ↕ Tailscale
                            └──────────────┘
```

- backend はホスト機で常駐し、 `claude` CLI を **実 PTY + tmux** で起動 (SDK / `--print`
  非対話モードは使わない)。 出力は JSONL tail → SSE、 入力は tmux 経由
- 手元の Claude Code サブスクリプション (Pro / Max) でそのまま動作 (API キー / 従量課金不要)
- スマートフォンからは Tailscale 経由でホスト機の HTTPS にアクセス、 インターネット公開はしない

詳細なレイヤ構成と SSE / JSONL / tmux 経路の責務分割は
[docs/internals/architecture/overview.md](docs/internals/architecture/overview.md) を参照。

## セキュリティモデル

本リポジトリは個人ホスト機を Tailscale tailnet 内に限定公開する前提で設計している。 インターネット公開を想定した認証 / 認可機構は持たない。 「tailnet 内に到達できる主体はホスト機にログインしているのと同等の権限を持つ」 という前提のもと、 以下の境界を最小限守る:

- **`/file` (GET/PUT) と `/file/raw` (= 画像プレビュー) は HOME 配下に制限 + 秘密ファイル deny list** (= `backend/routes/files.py::_DENY_RE`、 真値)。 `/file/raw` が返すのは png / jpg / gif / webp だけで、 SVG は返さない:
  - SSH 関連: `~/.ssh/`、 ファイル名直 `authorized_keys` / `id_rsa` / `id_ed25519` / `id_ecdsa` / `id_dsa` / `known_hosts`
  - クラウド認証: `~/.aws/`、 `~/.gnupg/`、 `~/.docker/`、 `~/.kube/`、 `~/.config/gh/`、 `~/.netrc`
  - シェル init / 履歴: `~/.zshrc` / `~/.zshenv` / `~/.zprofile` / `~/.bashrc` / `~/.bash_profile` / `~/.profile` / `~/.zsh_history` / `~/.bash_history`
  - 拡張子全般: `*.pem` / `*.key` / `*.p12` / `*.pfx`
- **`/file/view` はページを sandbox で配る**: どの応答にも `Content-Security-Policy: sandbox allow-scripts allow-popups allow-popups-to-escape-sandbox allow-downloads` と `connect-src 'none'` が付く。 ページは backend と別の origin で動き、 backend にもほかの host にも通信できず、 画像・スクリプト・CSS はこの backend の物だけを読む。 リンクは新しいタブとダウンロードまで普通のページと同じに開く。 ページが読む file は、 HOME 配下で同じ deny list に当たらない物を、 拡張子 (= HTML / CSS / JS / JSON / 画像 / フォント / 音声 / 動画) で選び、 1 file 50 MB まで。 リンクで開いた file はそのブラウザで見せ、 ほかの拡張子は中身が文字なら文字、 文字でなければダウンロードにする
- **`page_origin` は 1 つの folder を sandbox なしで配る**: 書いた時だけ動く。 その folder の file を `127.0.0.1` の専用の port から、 `/file/view` と同じ CSP から `sandbox` だけを外して配る。 folder のページは backend と別の 1 つの origin を共有するので `localStorage` が残り、 backend にもほかの host にも通信できず、 画像・スクリプト・CSS はその port の物だけを読む。 fetch が届くのはその port の 2 つだけ。 ページの folder とその下の file (= 横の目次が folder のトップページを読める) と、 保存箱 (= `/.store/<ページの path>`) で、 保存箱にはページごとに JSON を 1 つ置け、 どのブラウザ・どの端末から開いても同じ物を読める。 中のページを信頼できる folder を指定する
- **`/hooks/event` は localhost のみ受付**: claude CLI hook は loopback 前提
- **Markdown レンダラの URL は react-markdown 標準 sanitizer 経由**: `javascript:` / `data:` 等の危険スキームをブロック (内部 `cpc-file://` と、 Slack のアプリへ渡す `slack://` のみ pass-through)
- **Web Push の subscription / VAPID 鍵は `backend/secrets/` / `backend/data/` の JSON に保存** (= gitignored、 詳細は `docs/reference/data-schemas.md`)

WebSocket (`/ws/pty/{sid}`, `/views/ws`, `/jsonl/stream/{sid}`) や `/sessions/*` HTTP は認証なしで tailnet ACL に委ねている。 公開 / multi-tenant 化する場合は別途 middleware 認証が必要。

脆弱性報告 + audit log + threat model 詳細は [SECURITY.md](SECURITY.md) 参照。

## セットアップ

利用者向け動線は `task` コマンドに統一済 (= [go-task](https://taskfile.dev) 必須、 macOS は `brew install go-task/tap/go-task`)。 `task --list` で全 task 一覧。 `task setup` は `~/.claude/settings.json` / shell rc 等の user-global 設定は変更しない (= 既存設定への意図しない上書き回避)。 下記前提 4 点は利用者側で対応。

2 段階構成:

- **Path A** (= チャット + 通知のみ): [docs/setup/path-a-chat.md](docs/setup/path-a-chat.md)
- **Path B** (= 上記 + デスクトップ画面共有): [docs/setup/path-b-screenshare.md](docs/setup/path-b-screenshare.md)
- **Windows (WSL2)** の場合: [docs/setup/windows-wsl.md](docs/setup/windows-wsl.md)

### 前提 (= 詰まりやすい 4 点、 task setup の前に潰す)

1. **`claude` CLI を PATH に通す** + agent ごとの **`launch_alias` shell alias** (例: `alias agent_a='cd /path/to/agent_a && claude'`) を `~/.zshrc` 等に定義 (= 詳細は [docs/setup/path-a-chat.md § claude の PATH と起動 alias](docs/setup/path-a-chat.md))
2. **claude hook 設定** = `~/.claude/settings.json` に backend `/hooks/event` POST を仕込まないと chat に履歴が出ない (= [path-a-chat.md § PWA 連携の hook](docs/setup/path-a-chat.md))
3. **statusline 設定** = `rate_limits` を JSONL に追記する statusline でないと StatusBar が空 (= [path-a-chat.md § ステータスバーを有効にする](docs/setup/path-a-chat.md))
4. **`jq` / `tmux`** 必須 + **Tailscale** をホスト + スマホ両方にインストールして同一 tailnet に参加

### 最短経路 (Path A、 macOS / Linux)

```bash
git clone https://github.com/Synforger/claude-pwa-client.git
cd claude-pwa-client

# 1. 全 setup 1 発 (= uv sync / pnpm install / config / VAPID / git hooks)
task setup
# → backend/config.json を編集 (= agents / claude_path / accounts)

# 2. frontend ビルド + backend 起動 (foreground、 Ctrl-C で停止)
task build
task run

# 別 shell で tailnet 公開
task tailscale-serve
```

スマートフォンで `https://<your-host>.tail<xxxx>.ts.net/` を開き、 iOS Safari なら共有 → ホーム画面に追加で PWA 化。 通知は会話一覧の ⚙ (= 設定) → 「通知を有効にする」 (iOS 16.4+ + ホーム画面追加済が必須)。

### 常駐運用 (= LaunchAgent、 macOS 推奨)

```bash
task install-service      # ~/Library/LaunchAgents/<label>.plist を配置 + 編集案内
# plist 内の絶対 path を編集してから:
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.claudepwa.client.plist
task status               # LaunchAgent + port + /debug/healthcheck 12 項目を 1 発確認
```

Linux (= WSL2 含む) は [docs/setup/windows-wsl.md § systemd user service](docs/setup/windows-wsl.md) 参照。 Windows は WSL2 内で同手順。

### PC 再起動後の動線

LaunchAgent KeepAlive で自動起動するはずなので、 まず `task status` で生死確認。 反応無ければ `task restart` で kickstart、 ログは `task logs`。 細かい復旧手順は [docs/troubleshooting/troubleshoot.md](docs/troubleshooting/troubleshoot.md)。

## 設定ファイル

`backend/config.json` の骨格 (`configs/config.example.json` から複製):

```json
{
  "agents": {
    "agent_a": {
      "cwd": "/path/to/agent_a",
      "model": "Opus",
      "display_name": "Agent A",
      "launch_alias": "agent_a"
    }
  },
  "accounts": {
    "personal": { "display_name": "個人", "env": {} },
    "work": { "display_name": "会社", "env": { "CLAUDE_CONFIG_DIR": "<path-to-your-claude-config-dir>" } }
  },
  "claude_path": "/path/to/claude",
  "rate_limits_log": "/path/to/rate-limits.jsonl",
  "notification_title": "Claude",
  "cors_allow_origins": []
}
```

各フィールド (= `agents` / `accounts` / `claude_path` / `launch_alias` 等) と
`frontend/.env.local` の詳細は [docs/reference/config.md](docs/reference/config.md) を参照。

## Troubleshooting

代表的なつまずきポイントと復旧手順は [docs/troubleshooting/troubleshoot.md](docs/troubleshooting/troubleshoot.md) に集約
(Chromium 系の HTTPS 証明書エラー、 Sunshine encoder hang、 moonlight ペアリング破損、
`__pycache__` import 事故、 PWA bundle 更新の流れ、 セッション終了後の claude_sid 復旧、 等)。

## ドキュメント

- 利用者向けガイドの目次: [docs/README.md](docs/README.md)
- セットアップ手順: [docs/setup/path-a-chat.md](docs/setup/path-a-chat.md) (Path A、 macOS / Linux 最短) / [docs/setup/path-b-screenshare.md](docs/setup/path-b-screenshare.md) (画面共有を足す) / [docs/setup/windows-wsl.md](docs/setup/windows-wsl.md) (Windows)
- 困ったとき: [docs/troubleshooting/troubleshoot.md](docs/troubleshooting/troubleshoot.md)
- 設定リファレンス: [docs/reference/config.md](docs/reference/config.md)

開発に参加したい人向けの内部資料は [docs/internals/](docs/internals/) (= PWA を使うだけなら読む必要はありません)。

## ライセンス

Apache License 2.0 (`LICENSE` / `NOTICE` 参照)。

依存 OSS の license audit (2026-06-29): backend Python deps + frontend npm production deps は全て **permissive** (MIT / BSD / Apache-2.0 / ISC / MPL-2.0 weak copyleft / PSF / CC0-1.0)、 strong copyleft (GPL / AGPL / LGPL / SSPL) はゼロ。 全 dependency の per-package listing + license summary は [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) 参照。

Sunshine / moonlight-web-stream は GPL-3.0 だが、 本リポジトリはこれらをバンドル / リンクせず、 別プロセスとして起動し HTTP / WebRTC 経由で連携するため GPL copyleft は波及しない (= FSF GPL FAQ「プロセス分離は通常 derivative work には当たらない」 に依拠)。 とくに moonlight-web-stream は PWA frontend が `<iframe src="/moonlight/">` で読み込むだけで、 ユーザが個別に build / 別プロセス起動した web server を Tailscale Serve でリバプロするだけ (= 本リポは source / binary を含まない、 iframe は separate document context = aggregation であり derivative work でない)。 端末側 Moonlight client (= iOS / Android / PC native アプリ) は本リポの経路に居ない (= PWA はブラウザ完結で moonlight-web-stream のみ使用)。

派生物では `NOTICE` を保持し、 改変した主要ファイルにその旨を明記すること (Apache-2.0 §4)。 依存追加 / 削除 / version bump 時は `task gen-notices` で `THIRD_PARTY_NOTICES.md` を再生成。

## 謝辞

- [Claude Code](https://docs.claude.com/en/docs/claude-code) — Anthropic 公式 CLI
- [Sunshine](https://github.com/LizardByte/Sunshine) — 自己ホスト型ゲームストリームサーバ
- [moonlight-web-stream](https://github.com/MrCreativ3001/moonlight-web-stream) — Sunshine をブラウザ WebRTC で受ける bridge
