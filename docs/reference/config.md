# 設定ファイル

Claude PWA Client の設定ファイル仕様。 backend / frontend それぞれの設定経路をまとめる。

## `backend/config.json`

雛形は `configs/config.example.json`。 `cp configs/config.example.json backend/config.json`
してから自環境に合わせて編集する。

```json
{
  "agents": {
    "agent_a": {
      "cwd": "/path/to/agent_a",
      "model": "Opus",
      "display_name": "Agent A",
      "launch_alias": "agent_a"
    },
    "agent_b": {
      "cwd": "/path/to/agent_b",
      "model": "Sonnet",
      "display_name": "Agent B",
      "launch_alias": "agent_b"
    }
  },
  "accounts": {
    "personal": {
      "display_name": "個人",
      "env": {}
    },
    "work": {
      "display_name": "会社",
      "env": {
        "CLAUDE_CONFIG_DIR": "<path-to-your-claude-config-dir>"
      }
    }
  },
  "claude_path": "/path/to/claude",
  "uploads_tmp": "/path/to/uploads-tmp",
  "rate_limits_log": "/path/to/rate-limits.jsonl",
  "tmux_session_map_dir": "/path/to/tmux-session-map",
  "vapid_sub": "mailto:you@example.com",
  "notification_title": "Notification",
  "cors_allow_origins": []
}
```

### `agents`

複数のエージェント (= 作業ディレクトリ + モデルの組み合わせ) を定義する。 タブ新規作成時に
ここで定義したエントリから選択する (他のエージェントの `child_agent` に名指されたものと、 `ask` が `true` のものは
選択に出ない)。

- `cwd`: エージェントが動作する作業ディレクトリの絶対パス。 ここに置かれた `CLAUDE.md` は
  `claude` 起動時に自動ロードされる
- `model`: 既定モデル (`Opus` / `Sonnet` / `Haiku` 等)
- `display_name` (任意): UI に表示するエージェント名。 未指定時はキー名がそのまま使われる
- `list_folder` (任意): 画面の会話の一覧で、 このエージェントのタブを並べる folder。 `<エージェントの key>/<folder>/...`
  の形で書き、 タブは自分のエージェントの folder ではなく、 名指したエージェントの folder の下のその folder に並ぶ
  (例: `"agent_a/Game/Heads"` は、 `agent_a` のプロジェクト `Game` の folder の中の `Heads`)。 1 つのプロジェクトのために
  エージェントを何本も分けた時に、 そのタブをプロジェクトの folder 1 つで畳めるようにする。 folder が 1 段も無い値・
  空の段を持つ値は使わず、 自分の folder に並べる。 タブが自分の `list_folder` を持つ時は、 そちらが先に効く
  ([ask.md](ask.md) の「program がタブを立てて片付ける」)
- `launch_alias` (任意): タブを新規作成した際に tmux pane へ自動入力する文字列。
  `~/.zshrc` 等に `alias agent_a='cd /path/to/agent_a && claude'` のような起動ラッパを
  定義しておくと、 タブを開いた直後に claude TUI まで自動で立ち上がる。 未指定の場合は
  シェルプロンプトで停止し手動入力を待つ。 既存 tmux session への再接続時 (backend
  再起動跨ぎ / タブ切替後) は claude が継続稼働している前提で何も送信しない
- `launcher` (任意、 既定 `false`): `launch_alias` が、 最初のメッセージを見てから claude の
  起動の仕方を決める起動ラッパである時に `true` にする (= 例: プロジェクトごとに別の階層で起動する)。
  `true` の時の挙動:
  - 新しい会話 (= タブ作成 / セッション終了の後) では、 最初のメッセージを送るまで何も入力しない。
    送った時点で本文を本人だけが読める一時ファイルに書き、 `<launch_alias> --first-message-file <file>`
    を入力する。 ラッパはファイルを読んで消し、 本文を claude の最初のメッセージとして渡す
    (= `claude "<本文>"`。 打鍵ではなく引数なので複数行も崩れない)
  - 会話の再開 (= backend 再起動跨ぎの自動再開 / フォーク / 別アカウントでの継続) は
    `claude --resume <id>` ではなく `<launch_alias> --resume <id>` を入力する
  - 起動の script を持たないエージェントは、 repo の `bin/claude-launcher <claude へ渡す引数>` を `launch_alias` に
    書けます。 上の 2 つの言葉を受け、 書いた引数を新しい会話にも開き直す会話にも付けて `claude` を起動します
- `child_agent` (任意): このエージェントのタブが子のタブを立てる時に使うエージェントの key。
  書いていなければ、 子も同じエージェントで立つ。 名指された別のエージェントは新しい会話の選択に出ない。
  詳細: [child-sessions.md](child-sessions.md)
- `tier_tabs` (任意、 既定 `false`): `true` の時、 backend がこのエージェントの階層 (= `cwd` の folder と、 その下の
  `tiers/<A>`・`tiers/<A>/tiers/<B>`・その下の `tiers/` の何段でも) ごとにタブを一覧に置く。 置いたタブは、 最初の発話が届いた時に
  その階層で Claude を起動する。 `launcher: true` が要る。
  詳細: [tier-tabs.md](tier-tabs.md)
- `ask` (任意、 既定 `false`): `true` の時、 同じ機械の program がこのエージェントのタブに文を打ち、 その
  ターンの答えを受け取れる (= `tabs ask`)。 program の言語 model として置くタブ用で、 道具を持たせない形で
  起動する。 新しい会話の選択には出ない。 タブは一覧の [「その他」の段](child-sessions.md#その他の段) に入る
  (= ほかのエージェントの `child_agent` に名指された物は除く)。 詳細: [ask.md](ask.md)
- `rollover` (任意): context が決めた割合に届いた会話を締めさせて、 同じタブで新しい会話を起動し直す
  条件。 書いていないエージェントでは何も起きない。 項目と流れは [rollover.md](rollover.md)
- `sleep` (任意): 使っていない間だけ、 そのエージェントのタブの Claude を終わらせてメモリを返し、 触られた時と
  連絡が届いた時に同じ会話で起こす条件 (`{"minutes": 60, "pressure_minutes": 10}`。 後ろはメモリの逼迫の間だけの短い分数)。 書いていないエージェントでは何も起きない。
  項目と条件は [sleep.md](sleep.md)
- `warm` (任意): 黙っているタブのプロンプトキャッシュが切れる前に、 短い 1 通を打って温めておく条件
  (`{"minutes": 55, "times": 4, "min_context_pct": 10}`)。 書いていないエージェントでは何も起きない。 項目と条件は [cache-warm.md](cache-warm.md)
- `tiers` (任意): 階層ごとに `rollover`・`sleep`・`warm` を置き換える (= `{"<階層>": {"rollover": …, "sleep": …}}`)。 その階層で
  動くタブでは、 書いた鍵がエージェントの同じ鍵を**丸ごと**置き換える (= 中を重ねない。 `sleep` に `minutes` だけ書くと `pressure_minutes` は無い)。
  値が `null` なら、 その階層では入れ替えない・眠らない・温めない。 書いていない鍵と階層は、 エージェントの値のまま
  - 階層の名前は `normal`・`tiers/<名前>` などで、 完全一致だけを見る (= 下の段へ広げない)。 タブの階層は、 その Claude を
    最後に起動した階層 (= 階層のタブは置かれた階層、 分からなければ `normal`)。 子のタブは、 子のエージェント (`child_agent`) の値を読む
  - 例: normal のタブだけ眠らせず、 ほかの階層は 60 分で眠らせる

    ```json
    "agent_a": { "sleep": { "minutes": 60 }, "tiers": { "normal": { "sleep": null } } }
    ```

  - 書き損じ (= 階層の folder が無い・ほかの鍵・object でない) は、 起動ログに理由を出し、 その分はエージェントの値になる。
    設定の画面はエージェントの値だけを見せて書き換えるので、 `tiers` は file を書く
  - 書く前に、 `tiers` を読む版の backend が動いている事を確かめる (= 読まない版は、 エージェントの値を全部の階層に当てる)
- `voice` (任意): エージェントの返事を音声合成の engine で音にするための設定 (= engine の URL と声の番号、
  言い方の印。 人の声を聞き取る engine と、 言い終えを判定する model も足せて、 足すと話すだけで送る会話に
  なる)。 engine の URL と声の番号を省いて聞き取りだけを書くと、 返事は声にせず、 話した文を入力欄に足す
  使い方だけになる。 書いていないエージェントは声を持たない。 項目と口は [voice.md](voice.md)

### `accounts` — マルチアカウント

複数の Claude Code アカウントを切り替えて利用する場合に定義する (任意。 未定義なら
`personal` という名前の単一アカウントとして動作)。 個人 / 会社 で別の Pro / Max サブスクリプションを使い分ける、
あるいは別ユーザの認証コンテキストで動かす用途を想定。

- `display_name`: UI に表示するアカウント名
- `env`: claude 起動時の追加環境変数。 代表的なキーは `CLAUDE_CONFIG_DIR`
  (= claude の設定 / 認証ディレクトリを切り替える)。 アカウントごとに別の認証情報を
  分離保持できる
- `fallback` (任意): `{"to": "<逃げ先の口座>", "at_pct": <1〜100>, "ahead_pct": <0〜50>, "seven_day_at_pct": {"mon": <1〜100>, ...}}`。
  この口座の使用率が `at_pct` 以上の間、 この口座のタブを逃げ先の口座で動かす。 `ahead_pct` (任意、 既定 0) は、
  線のどれだけ手前から、 prompt のキャッシュが冷えたタブを先に逃げ先へ移すかの幅 (% の幅。 0 は先回りしない)。
  戻すのも、 キャッシュが冷えた時。 `seven_day_at_pct` (任意) は
  7 日の枠の線を曜日 (`mon` `tue` `wed` `thu` `fri` `sat` `sun`) ごとに変える表で、 書いていない曜日は
  `at_pct` を使う (5 時間の枠の線は `at_pct` のまま)。 書かない口座は何もしない。
  詳細: [`account-fallback.md`](account-fallback.md)
- `hold` (任意): `{"five_hour_at_pct": <1〜100>, "seven_day_at_pct": {"mon": <1〜100>, ...}}`。口座の 7 日の使用率が、
  その曜日の線以上の間、 または 5 時間の使用率が `five_hour_at_pct` 以上の間、 その口座で動く固定していないタブを区切りで
  止める (曜日を書かなければ、 その日は 7 日では止めない。 `five_hour_at_pct` を書かなければ、 5 時間では止めない)。
  自動では再開せず、 続けるのは画面の設定から。`fallback` を持つ口座には置けない。詳細: [`account-hold.md`](account-hold.md)

画面の「設定」から、`accounts.*.fallback` の線と先回りの幅、`accounts.*.hold` の線、`agents.*.sleep.minutes` と `pressure_minutes`、
`agents.*.rollover` の数、`tier_accounts`、`child_sessions_max`、`child_usage_line_pct`、`notification_title` を変えられる。変えた値は `config.json` に書かれ、
次の見回りから効く。それ以外の欄と、`config.json` を手で書き換えた時は、backend の再起動が要る。
詳細: [`settings-screen.md`](settings-screen.md)

タブ新規作成時にエージェント × アカウントの組み合わせを選択する。 会話一覧の ⋯ メニューから
既存の会話を別アカウントで継続することもできる (= 会話をそのまま引き継いだタブが開く)。

### `tier_accounts` (optional)

The table of accounts by tier: for each tier of an agent with a launcher, the account its tab belongs to (`parent`) and
the account the child tabs it opens start on (`child`).

```json
"tier_accounts": {
  "default": { "parent": "personal", "child": "personal" },
  "tiers": {
    "3f2a9c01d4e7": { "label": "Company", "parent": "work", "child": "personal",
                      "hierarchy": true, "above": [] }
  }
}
```

- `default` (optional): what a tier without a row takes. Without it, a tab stays on the account it has and a child starts
  on the default account
- `tiers`: one row per tier, keyed by the first 12 hex digits of the sha256 of the tier's path. `label`, `parent` and
  `child` are all required; `parent` and `child` are keys of `accounts`. A row also covers the tiers in its folder.
  `hierarchy` (optional, true or false) marks a row written for all the tiers in its folder at once, and `above` (written
  by the client) lists the marks of the tiers that hold the row's tier; see
  [Hierarchies](account-fallback.md#hierarchies-setting-a-whole-folder-of-tiers-at-once)

Write it with `tabs tier-account` or the settings screen, which make the key from a tab that works in the tier and also
bring the existing tabs in line. Details: [`account-fallback.md`](account-fallback.md#accounts-by-tier)

> **想定している使い分け**: 勤務先から支給されたアカウントと自分のアカウント、 のように
> **元々別の主体に属するアカウント**を持っている場合の切り替え。
>
> 1 人が上限を回避する目的で複数の個人サブスクリプションを用意して回す使い方は想定して
> いない。 Anthropic の利用規約に反する恐れがある (= [Usage Policy](https://www.anthropic.com/legal/aup) /
> [Claude Code — Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance))。
> 各アカウントの利用が、 そのアカウントの契約者本人の作業であることを前提とする。

### 置き場 (器の根)

環境変数 `AGENT_PLATFORM_ROOT` を渡すと、 backend は置き場を `<根>/<役割>/claude-pwa-client/` の下に決めます
(渡さない時は従来の置き場のままです)。

| 役割 | 置き場 | 中身 |
|---|---|---|
| `config` | `<根>/config/claude-pwa-client/` | `config.json`、 `favorites.txt` (⭐) |
| `secrets` | `<根>/secrets/claude-pwa-client/` | `vapid.json` |
| `state` | `<根>/state/claude-pwa-client/` | `data/`、 `logs/`、 `page-store/`、 `tickets/`、 `uploads/`、 `backups/` (= タブのメモはエージェントの folder の中。 [data-schemas.md](data-schemas.md)) |
| `cache` | `<根>/cache/claude-pwa-client/` | `document-cache/` |

`config.json` の `rate_limits_log` を書いていない時の既定は `<根>/state/statusline/rate-limits.jsonl` です。
個別の環境変数 (`CPC_DATA_DIR` / `CPC_LOGS_DIR` / `CPC_CONFIG_PATH` / `CPC_SECRETS_DIR` / `CPC_USER_DIR`) は根より強く、
`config.json` の `uploads_tmp` と `documents.cache_dir` はそれぞれの既定より強くなります。
根を渡した時は、 backend が立てるタブにも同じ値を `AGENT_PLATFORM_ROOT` として渡します。

### 全体オプション

- `claude_path`: `claude` コマンドの絶対パス (`which claude` で確認)。 PTY 起動時の存在
  検証に利用する。 未設定または不正パスの場合は起動を拒否する。 常駐の起動のように PATH が
  通らない環境では明示する
- `uploads_tmp`: 添付ファイルの一時保存先ディレクトリ
- `agent_message_check` (任意): タブどうしの連絡を届ける前に走らせる検査コマンド (= 語のリスト)。
  書き方は [agent-messages.md](agent-messages.md) の「届ける前に検査する」 を参照
- `lineage_hook` (任意): 新しい会話の記録を書いた直後 (= フォークと、 タブの口座の移し替え) に 1 回走らせる命令
  (= 語のリスト)。 語の中の `{session}` は新しい会話の id、 `{from_session}` は引き継ぐ元の会話の id に、
  先頭の `~` は home に置き換わる。 命令が 0 以外で終わった時と 30 秒で終わらなかった時は、 新しい会話を開かない
  (= 手での移し替えとフォークは `409 lineage_hook_failed`、 書いた記録は消す。 口座の逃げ先の見回りはタブを
  そのままにして次の回にもう一度試す)。 書かなければ何も走らない。 詳細: [`account-fallback.md`](account-fallback.md)
- `agent_message_peers` (任意): 連絡を運び合う別の機械の backend (= 名前 → `url` / `address` / `accounts` / `operator_said`。
  `operator_said` は bool で既定 true、 false にすると、 その相手が運んでくる人の発話を封筒に入れない)。
  書いた時だけ、 宛先 `相手の名前:タブ` で別の機械のタブへ送れる。 詳細: [`agent-messages.md`](agent-messages.md)
- `remote_run_check` (任意): 別の機械の `tabs remote-run` の命令をこの機械で流す前に、 その命令を判定させる番人のコマンド
  (= 語のリスト。 先頭の `~` は home に置き換わる)。 書かない時は、 どの頼みも断る。 番人が断った時と答えない時 (30 秒)
  も流さない。 詳細: [`remote-run.md`](remote-run.md)
- `agent_message_operator_check` (任意): 連絡に人の発話を付けてよいかを決めるコマンド (= 語のリスト)。
  同じ節を参照
- `agent_message_sender_check` (任意): 連絡の封筒に送り主のタブ名を出してよいかを決めるコマンド
  (= 語のリスト)。 同じ節を参照
- `agent_message_receivers` (任意): 受けるタブの id ごとに、 連絡を受ける送り主を名指す
  (= `{"<タブの id>": {"senders": [...], "refusal": "..."}}`)。 書かないタブは誰からでも受けます。 詳細:
  [agent-messages.md](agent-messages.md#受けるタブが送り主を絞る-任意)
- `operator_last` (任意): 自動の入れ替えの起動の発話に載せる、 前の会話の操作者の発話の上限
  (= `{"max_count": 30, "max_bytes": 12288}`。 書かない時はこの値)。 詳細: [rollover.md](rollover.md#新しい会話の最初の発話)
- `model_prices` (任意): model ごとの単価の表 (TOML) の path。 閉じた[票の費用](tickets.md#閉じた票の時間と費用)を数えます。
  `[models.<model の id>]` に `input` / `output` / `cache_read` ($ / 100 万 token)、 `[cache_write]` に持ち時間
  (`ephemeral_5m` / `ephemeral_1h`) ごとの入力の単価の倍率を書きます。 書かない時、 費用は数えません。 表に無い model は、
  同じ系統 (`opus`・`sonnet`・`haiku`・`fable`) の一番新しい版の単価で数え、 その事を出力に書きます
- `usage_yardstick` (任意): 7 日枠の 1% が何 $ かの物差し (JSON) の path。 形は `{"<口座の id>:…": <$>}` で、 口座ごとに
  最後の値を使います。 書かない時、 費用に % は付きません。 Deck の量もこの物差しで % にします (記録から自動で埋める実績と、
  帳面の移行の $ → %)。 書かない時、 Deck は量の入った帳面を開けません (移行が理由を出して止まります)
- `machine_name` (任意): この機械の名前 (= 文字列)。 [票](tickets.md) の id の頭に付きます (`<機械の名前>-<YYMMDD>-<NN>`)。
- `machine_display_name` (任意): 操作者が画面で読むこの機械の名前 (= 文字列。 例: `会社の Mac`)。 [Deck](deck.md) の機械の見出しと、 行・提案の機械の札はこの名前で出ます。 無ければ `machine_name` のまま出ます。 `machine_name` は票の id と peer の呼び名に使う識別子なので変えずに、 この欄だけを足します (`config.json` の最上位に `"machine_display_name": "会社の Mac"` を 1 行足して、 backend を再起動します)。 別の機械の名前は、 その機械の設定のこの欄が peer の口で渡ります (欄の無い古い版の相手は `machine_name` のまま出ます)。
  書かない時は host 名の最初の `.` までです。 別の機械の票を読む時は、 相手の機械の `agent_message_peers` での呼び名と同じにします
  ([2 台の機械の読み方](tickets.md#2-台の機械の読み方))
- `deck_show_other_machines` (任意): `false` と書くと、 この機械の [Deck](deck.md) の画面にもう 1 台の機械の行・名前・答えない時の知らせを出しません (既定は出す)。 タブの連絡と、 もう 1 台の機械に置いた帳面の読み書きは変わりません。 書いたら backend を再起動します
- `ticket_place_check` / `ticket_places_check` / `ticket_write_check` / `ticket_read_check`
  (`agent_message_check` がある時は 4 つとも必須、 無い時は任意): 票を読めるタブを絞る検査コマンド
  (= それぞれ語のリスト)。 `agent_message_check` の無い機械では、 書かない鍵の検査はしません。 ある機械では、
  欠けた鍵の段を `ticket_check_missing` で断ります。 語・終了 code・使える
  `{名前}` は [tickets.md](tickets.md) の「検査コマンドを設定する」 を参照。 `ticket_covers_check`
  の鍵は読まれません (設定に書いてあっても無視します)
- `child_sessions_max` (任意): 1 つのタブが同時に持てる子のタブの数 (= 0 以上の整数。 書かない時と `null` は上限なし)。
  詳細: [child-sessions.md](child-sessions.md)
- `child_usage_line_pct` (任意): 子のタブの消費の線 (= 口座の 7 日枠に対する % の、 0 以上の数。 書かない時は 1、 `0` は子の消費を見ない)。
  子の消費がこの線と、 その倍々 (2 倍・4 倍 …) を越えるたびに、 親のタブへ 1 通知らせる。 負の数や数でない値は書かなかった時と同じ 1 で、
  起動の時に WARNING を 1 回出す。 詳細: [child-sessions.md](child-sessions.md#消費の線を越えた子の見回り)
- `rate_limits_log`: 使用率 (5h / 7d / context) を記録する JSONL の path。 **このファイルを
  書くのは claude の statusline スクリプト** (= claude が statusline subprocess に渡す
  `rate_limits` を 1 行ずつ追記する)。 backend はこれを読んでステータスバーに表示する。
  口座の使用率に採るのは、 同じ session の前の行と値の違う最後の行 (= 古い値の描き直しは採らない)。
  口座に無い枠 (例えば 5 時間の枠の無いプラン) は、 欄を `null` で書く (`0` は「0%」と読む)。
  statusline 側の書き込み path と必ず一致させること。 表示専用の statusline だと書き込まれず
  ステータスバーが空になる (設定手順は [../setup/path-a-chat.md](../setup/path-a-chat.md) の
  「ステータスバーを有効にする」 を参照)
- `tmux_session_map_dir`: tmux session 名と PWA session id の対応を保存するディレクトリ
- `vapid_sub`: Web Push の `sub` クレーム (連絡先 mailto:)
- `notification_title`: Web Push 通知のタイトル文字列
- `deck_push` (任意): Deck が操作者の端末へ送る通知 (「あなたの番」に新しく入った行と、 頼んだ行が済になった知らせ) の切り口。
  `false` と書いた時だけ送りません (書かない・`true`・ほかの値は送る)。 切っている間に入った物は、 戻した時にまとめて送りません。
  詳細: [deck.md](deck.md#端末への通知)
- `device_screen` (任意): iPhone の app の画面の配信の仕方。 `interval_s` (= 1 枚を送る間隔の秒、 既定 1)・
  `max_side` (= 長辺の上限の px、 既定 1280)・`quality` (= JPEG の質、 0 より大きく 1 以下、 既定 0.6)。 書いた値だけが
  既定に重なる。 詳細: [device-ops.md](device-ops.md) の「画面の配信」
- `voice_call_gain_db` (任意): iPhone の app の通話の声だけに掛ける大きさ (dB、 既定 0)。 画面の 🔊 のつまみの倍率の
  上に掛かる。 app の通話は画面の声と鳴らし方が違うので、 つまみ 100% で他の app の音と揃わない時に、 画面の声を
  動かさずに通話の声だけを下げる (= 例: `-26` で約 20 分の 1)。 次に掛けた通話から効く
- `documents` (任意): pdf・Office・tif を頁の画像に変えた物の控えの置き場 (`cache_dir`、 既定は
  `~/.claude-pwa-client/document-cache`) と大きさの上限 (`cache_max_mb`、 既定 1024)。 詳細:
  [documents.md](documents.md)
- `page_origin` (任意): この folder の HTML を、 backend とは別の origin の普通のページとして別の port から開く。
  `{"folder": "~/pages", "port": 8775}` の形で書く。 path をタップすると `/file/view` の代わりに
  `<同じ host>:<port>/<folder の中の path>` が開き、 ページが `localStorage` に残した物は次に開いた時も残る
  (= `/file/view` は sandbox でページの origin を毎回作り直すので、 何も残らない)。 folder の中のページは 1 つの origin を
  共有する。 backend の口にもほかの host にも通信できない所は `/file/view` と同じ。 ページが fetch できるのは、 その port の
  保存箱 (= 下) と、 ページの folder とその下の file と、 `pages/<タブ>/` の枝の folder に在るページではそのタブの
  `index.html` だけ (= 横の目次が、 タブのトップページを読んで全部のページを並べられる。 隣の folder のページは読めない)。 ページが上の画面 (= 枠に嵌めて開いた時の、
  枠の外の画面) を別の頁へ移すこと (= `target="_top"`・`top.location`) は封じる (= 閉じる ✕ で必ず元の画面へ戻れるように)。
  それ以外 (= スクリプト・フォーム・ポップアップ・ダイアログ・ダウンロード) は使える。 backend は `127.0.0.1:<port>` で待ち受けるので、
  Tailscale 越しに使う時は同じ番号を tailnet に出す (= `tailscale serve --bg --https=<port> http://127.0.0.1:<port>`)。
  書き損じた時と port が塞がっている時は起動ログに理由を出し、 その folder も今どおり `/file/view` で開く
  - **配る folder の一覧** (`folders`、 任意): folder の中の一部だけを配る。 folder からの相対で書き、 書いた folder と
    その下が配られる。 書かなければ folder の全部、 `[]` は何も配らない
    - `*` は 1 段、 `**` は何段でも (= 0 段も) の folder に当たる。 どちらも `.` か `_` で始まる名前には当たらない
      (= そういう folder を配る時は名前で書く。 配る folder の下に在る分は配られる)
    - 例: `{"folder": "~/agents", "port": 8775, "folders": ["*/pages", "*/tiers/**/pages"]}`
    - 一覧の外の file は、 その port では 403 (= 保存箱も)。 path をタップした時は `/file/view` で開き
      (= `localStorage` と保存箱は使えない)、 `tabs page-url` は URL を作らない。 symlink は解いた先で判定する
    - 一覧の形の書き損じは page_origin の書き損じと同じ (= 起動ログに理由を出し、 その port では何も配らない)
  - **ページの URL**: 端末へ渡すページの URL は `tabs page-url <file>` が出す (= 手元の `localhost` は、 Tailscale 越しの
    端末では開かない)。 backend が、 `tailscale serve status` から「ページの port へ流している tailnet の口」 を探して
    `https://<tailnet の名前>[:<口の port>]/<folder の中の path>` を組む (= 口は `GET /page-url?path=<絶対 path>`、
    同じ機械の中からだけ)。 folder か一覧の外の file・page_origin が無い・待ち受けが開いていない・serve がその port を
    出していない時は、 URL を作らずに理由を返す
  - **チャットの localhost のリンク**: 返事に `http://localhost:<port>/…` や `http://127.0.0.1:<port>/…` のリンクが書かれていても、
    画面を別の端末 (= tailnet の名前) で開いている時は、 画面がリンクを `<画面の scheme>://<画面の host>:<port>/…` に置き換えて
    開く (= 上と同じく、 serve が同じ番号を出している前提)。 画面をその機械の上 (= `localhost`) で開いている時は書いたまま
  - **保存箱**: `localStorage` はブラウザごと (= 同じ端末でもブラウザと app で別々) なので、 どこで開いても同じ物を
    読ませたいページは、 その port の `/.store/<folder の中のページの path>` へ読み書きする
    - `GET` → 置いた JSON (= まだ無ければ `null`) と、 その `ETag`
    - `PUT` (= `Content-Type: application/json`) → 丸ごと置き換えて `204` と新しい `ETag`。 1 MB まで
    - `PUT` に `If-Match: <読んだ時の ETag>` を付けると、 その間に別の画面が書いていた時は書かずに `412` と今の中身を返す
    - 箱はページ 1 つに 1 つ (= folder の中に在る HTML の path の分だけ)。 中身は backend の利用者の置き場の
      `page-store/` に置く
- `cors_allow_origins`: 通常は `[]` (backend が同一オリジンで frontend を配信するため
  CORS は不要)。 Vite dev server からアクセスする場合は `["http://localhost:5173"]` 等を
  設定する
- `request_origin` (任意): `{"refuse": true}` と書くと、 この client の物でない送り元 (= `Host`・`Origin`・`Sec-Fetch-*` の
  header で判定) の要求を 403 (`request_origin_refused`) で断る。 **書かなければ断らず**、 log に
  `request origin rules:` の行を残すだけ。 `refuse` が `true` か `false` でない時は断らず、 起動ログに理由を出す
  - この client の物 = `localhost` (= `127.0.0.1`・`[::1]` も) の待ち受けの port と、 `tailscale serve` がその port へ流している
    tailnet の名前。 `cors_allow_origins` の Origin も backend の port では数える (= `*` は数えない。 Origin をそのまま書く)
  - **ほかの名前 (= LAN の住所・別の reverse proxy) で開いている時は、 有効にすると開けなくなる**。 有効にする前に、 普段の使い方で
    `request origin rules:` の行が出ない事を log で確かめる。 開けなくなったら、 この鍵を消して backend を再起動する
  - tailnet の名前が読めていない間は、 `.ts.net` で終わる名前を断らない (= log に `outside=unread`)
  - 送り元の header を見るだけで、 誰が送ったかの認証ではない

### 口の台帳の `caller` と、資格の無い呼びの記録

口の台帳は `contracts/schema/http-endpoints.yaml` (WebSocket は `ws-channels.yaml`) です。 backend の route は全部ここに
載せ、 口ごとに `caller` で誰が呼ぶかを書きます。 欄の無い口は `task contracts:check` が、 台帳に無い route は試験が落とします。

| `caller` | 呼び手 |
|---|---|
| `agent` | エージェントの側の program (= `backend/cli`・hook・エージェントの道具・別の機械の backend) だけ |
| `operator` | 操作者の画面 (= `frontend/`・`shell/`・`vscode/`) だけ。 呼び手が分からない口もこれにする |
| `both` | 両方 |

- 呼び手によらず `operator` にする口: `/pty/*`・`/ws/pty/*`・`/deck/operator/*`・通話 (`/sessions/{sid}/voice/call*`)・
  backend とタブの再起動・`PUT /settings`・口座の続行 (`/accounts/{account}/continue`) と切り替え・タブの削除
- `app: page` は、 保存箱とページを別の port で配る page app の口です (省くと backend の本体)

`caller` が `operator` の口に `Authorization` の header の無い要求が来ると、 backend は**断らずに** log へ 1 行残します
(header の中身は見ません)。 同じ口と `User-Agent` の組は 10 分に 1 行までです。 設定はありません。

```
operator door without credential: method=POST path=/pty/{session_id}/send ua=<先頭 80 字> from=<loopback|tailnet|other>
```

#### Telling the operator when a program on this machine calls an operator's door (`alert_from_program`)

Some operator doors send text or answers for the operator: the terminal and chat sends (`/pty/{sid}/send`,
`/pty/{sid}/send-with-files`, `/pty/{sid}/send-raw-key`, `/pty/{sid}/permission/answer`, `WS /ws/pty/{sid}`), a ticket's answer and overturn
(`/tickets/{ticket}/answer`, `/overturn`), and Deck's answer and decisions (`/deck/operator/answer`,
`/deck/operator/proposals/{book}/{proposal}/decide`, `/deck/operator/peers/{machine}/decide`). A program on this machine
can call them as if it were the operator, so the ledger marks them `alert_from_program: true`, and a call to one of them
**from a program on this machine** is told to the operator. Nothing is refused: the call goes on as before.

- **When it is told**: the call comes from this machine's own address and was not handed on by `tailscale serve`
  (`from=loopback` in the line above; the same test as `from_this_machine` in `backend/_common/local_door.py`). The
  operator's screen and the other machine come through `tailscale serve` and are never told. An `Authorization` header
  does not silence it.
- **What is sent**: one push to every registered device, titled 「操作者以外が操作の口を打ちました」, whose body holds the
  method, the door's template (never the real path), the first 80 characters of the User-Agent and the time. The same
  door and User-Agent are told once in ten minutes.
- **What is kept**: one line for each push in `<state>/claude-pwa-client/logs/operator-door-alerts.jsonl` (the log folder,
  `CPC_LOGS_DIR`): `time`, `method`, `door`, `user_agent`, `from`. A header's value, a body and a token are never written.

**Declaring a caller that is expected.** A program of this repository that calls a watched door marks itself, and the
ledger declares it in one place, `contracts/schema/http-endpoints.yaml`:

```yaml
program_header: X-Cpc-Program        # the header every declared program sends
programs:
  voice-call:                        # the header's value
    file: backend/voice_call/client.py   # the program's file, which names itself with this value
    reason: "why it may call"
endpoints:
  - method: POST
    path: /pty/{sid}/send
    alert_from_program: true
    declared_programs: [voice-call]  # only these names, on this door, are not told
```

The generator (`contracts/codegen/gen-python.py`) refuses `alert_from_program` on a door that is not `caller: operator`, and a
`declared_programs` name that `programs` does not list. A test reads `programs` and checks that each `file` names itself.
The mark is not authentication: a program that copies the header is not told either. It quiets the callers we know
about, so that a caller we do not know stands out. Today `voice-call` (the voice call's sends to a tab) and `vscode` (the
VS Code extension's sends; a build older than this change does not send the mark, and tells the operator until it is
installed again) are declared.

### `api_tabs` と `api_accounts` (任意)

`api_tabs` は、 Claude Code の居ないタブを宣言する。 client の外の program が Messages API を呼んで会話を記録の
file に書き、 client はそれを見せるだけ。 `api_accounts` は、 そのタブが使う財布を宣言する (= 読むだけで、 口座では
ない。 タブを移す先にならない)。 どちらも設定の画面からは変えない。 file が真値で、 backend の起動か設定の読み直しで
効く。

```json
"api_accounts": {"api": {"display_name": "API", "spend": "/path/to/spend.json"}},
"api_tabs": {"support-bot": {"title": "Support bot", "agent_id": "agent_a", "account": "api", "record": "/path/to/main.jsonl"}}
```

`api_tabs` の行にも `list_folder` (任意) を書ける。 そのタブが会話の一覧で並ぶ folder で、 形はエージェントの `list_folder` と同じ。

名前は `[a-z0-9-]+`、 `agent_id` は設定にある agent、 `record` は絶対 path。 どれかを外れた行は読まず、 理由を log に
出す。 記録と額の file の契約は [api-tabs.md](api-tabs.md)。

### `api_tab_sources` (任意)

program がタブの一覧を自分の file に書き、 client がその行を API のタブとして並べる (= グループごとに 1 本など、 タブ
が増えるたびに `api_tabs` へ行を足さない)。 client が読むタブの一覧の file と、 設定の画面が書く program の設定の file
を宣言する。 どちらの path も、 program の file からではなく、 ここからだけ取る。

```json
"api_tab_sources": {"line-group": {"tabs": "/path/to/tabs.json", "agent_id": "agent_a", "account": "api", "settings": "/path/to/settings.json"}}
```

`list_folder` (任意、 例: `"agent_a/Group chats"`) を書くと、 その元のタブは全部 (後から増えた物も) 会話の一覧のその folder に並ぶ。 形はエージェントの `list_folder` と同じ。

名前は `[a-z0-9-]+`、 `tabs` は絶対 path、 `agent_id` は設定にある agent、 `account` は省くと `api`、 `settings` は
省いてよい絶対 path (= 省くと設定の画面に欄を出さない)。 外れた宣言は読まず、 理由を log に出す。 タブの一覧の file の
契約と、 設定の画面からの書き方は [api-tabs.md](api-tabs.md)。

### `extensions` (任意)

上部バー右端の 🧩 から開く拡張 (= 別アプリを iframe で嵌める口) の一覧。 省略時は拡張なし。

```json
"extensions": [
  { "id": "<id>", "title": "<name>", "icon": "🎛", "https_port": 8444 },
  { "id": "<id>", "title": "<name>", "icon": "📄", "view": "page" }
]
```

- `id`: 英小文字・数字・ハイフンの 32 文字まで (= 先頭はハイフン不可)。 拡張の path は `/ext/<id>/` に固定で、
  config に書かない
- `https_port` (任意): 拡張を配る https の port (= 443 以外)。 画面は `https://<今の host 名>:<https_port>/ext/<id>/`
  を開き、 client と同じ origin では開かない。 書かないと client の origin の `/ext/<id>/` を開く
- `title` (任意): 未指定なら `id`
- `icon` (任意): 未指定なら 🧩
- `view` (任意): 開き方。 `"band"` (= 未指定の時) はチャットの上の帯、 `"page"` は入力欄の上を全部使う頁
- `urls` (任意): 拡張の置き場の代わりに枠に出す URL (= タブの段ごとに変えられる) と、 画面を loopback で開いた時の
  `local` (= [extension-urls.md](extension-urls.md))

不正な entry (= id の書式違反 / id の重複 / `https_port` が port でないか 443) はその 1 件だけ捨て、 起動ログに理由を出す。 `view` の
書き損じは拡張を捨てずに帯として載せ、 起動ログに指摘を出す。 拡張の
載せ方は [../setup/extensions.md](../setup/extensions.md)。

### `calendar` (optional)

The Google calendars shown on the calendar panel, by the tier the open tab works in. Without it the calendar panel says
that none is connected.

```json
"calendar": {
  "default": { "credentials_file": "~/secrets/google/own-calendar.json" },
  "tiers": {
    "3f2a9c01d4e7": { "credentials_file": "~/secrets/google/work-calendar.json" }
  }
}
```

- `tiers` (optional): one row per tier, keyed by the tier's mark as in [`tier_accounts`](#tier_accounts-optional) (the
  first 12 hex digits of the sha256 of the tier's path: `printf %s 'tiers/work' | shasum -a 256 | cut -c1-12`). A row
  also covers the tiers in its folder, and the nearest one wins. `cpc retier` moves the rows when you rename a tier's
  folder
- `default` (optional): the calendar of every tab no row covers. Without it such a tab has no calendar, and nothing is
  asked of Google for it
- `credentials_file` (in a row and in `default`): the key file, Google's OAuth form (`client_id`, `client_secret`,
  `refresh_token`; scope `calendar.readonly`). It is the only field read

A row that cannot be used is left out, so its tabs take the tier above or `default`; the startup log says why, without
repeating a key that is not a mark. The key files are read at each request, and the setting when the backend starts.
Details: [`calendar.md`](calendar.md)

## VAPID 鍵 (`backend/secrets/vapid.json`)

Web Push 通知用の鍵ペア。 1 度だけ生成する:

```bash
python -m backend.cli.gen_vapid
```

`backend/secrets/vapid.json` に書き出される (gitignore 済み)。 既存ファイルを上書きする
には `--force` を付ける。 出力には pywebpush に渡す PEM 形式の private key と、 フロントの
`applicationServerKey` 用 base64url エンコード済 public key が含まれる。

## `frontend/.env` / `frontend/.env.local`

- **`frontend/.env`**: リポジトリにコミットされる既定値 (アプリ名 / アイコン等)
- **`frontend/.env.local`**: gitignore 済の個人用オーバーライド。 例:

```
VITE_API_BASE=https://<your-host>.tail<xxxx>.ts.net
```

`VITE_API_BASE` が未設定の場合は同一オリジンの相対 URL になる (backend が frontend を
配信する標準構成では設定不要)。 backend と frontend を別オリジンで運用する場合のみ
明示的に設定する。
