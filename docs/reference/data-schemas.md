# Data schemas (= `backend/data/*.json` + `backend/secrets/*.json` 真値)

backend が runtime に持つ JSON ファイルの schema を一括宣言する。 backend 再起動 / kickstart / 移送の際に **物理 backup すべき範囲** の真値でもある。

> 真値は dataclass / 実装 = `backend/_common/state.py::SessionDef` / `backend/jsonl/history.py` / `backend/jsonl/jsonl_watcher.py` / `backend/push/push.py`。 本 doc は **「backup 範囲を機械的に判断するための形式宣言」**。 実装が変わったら本 doc も同 PR で同期する。

## backup 必須範囲 (= 一覧)

| file | 物理 backup 必須? | 復元可能性 |
|---|---|---|
| `backend/data/session_meta.json` | **YES** (= 真値、 損失で全タブ消失) | jsonl_bindings + session_history から部分再構築可、 ただし title / notify_mode / parent_id は失われる |
| `backend/data/jsonl_bindings.json` | YES (= 真値、 損失で chat 表示できなくなる) | claude jsonl ファイル名 (= claude_sid) から逆引き可能だが手作業重い |
| `backend/data/session_history.json` | YES (= restart 復旧の唯一の手段) | 復元不可 (= 各 restart の直前 claude_sid を記録、 外部から再構築不能) |
| `backend/data/tier_tabs.json` | 推奨 (= 損失で、 人が閉じた階層のタブが次の見回りでまた置かれる) | 残っているタブからは部分的にしか戻らない (= 閉じた階層は分からない) |
| `backend/data/subscriptions.json` | YES (= 損失で Web Push 全消失) | クライアント側で「通知を有効にする」 再実行で復活可能だが iOS は再ホーム画面追加が必要なケースあり |
| `backend/secrets/vapid.json` | **YES** (= 鍵ペア、 損失で全 push subscription が無効化) | 復元不可 (= 新鍵生成すると全 client の subscription が `applicationServerKey` 不一致で reject される) |
| `backend/config.json` | YES (= 個人 cwd / launch_alias / accounts) | 復元可能だが手作業 |
| `backend/data/peer_outbox/<id>.json` | YES (= 別の機械に届けられずに預かっている連絡、 1 通 1 file) | 復元不可 (= 失うと、 その連絡は送り直されない。 送り主の会話にしか残らない) |
| `backend/data/seen_message_ids.json` | 推奨 (= 別の機械から受け取った連絡の id、 96 時間) | 失うと、 その間に同じ id で送り直された連絡が重なって届く |
| `backend/data/sent_keys.txt` | 推奨 (= 画面が送信に付けた key、 新しい方から 4096 件) | 失うと、 再起動の前に打った送信を画面が後から送り直した時に、 もう一度打たれる |
| `backend/data/launch_marks.json` | 不要 (= 起動を打って、 Claude がまだ起動を知らせていないタブと、 打った時刻) | 失うと、 その間に backend が再起動した時に、 起動途中の pane へ文が打たれうる (= 600 秒で自然に消える) |
| `backend/data/peer_health.json` | 不要 (= 別の機械の見張りの最後の結果) | 次の見回り (5 分ごと) で書き直される |
| `backend/data/list_pins.json` | 不要 (= 一覧の folder の上に留めたタブと、 その並び) | 失うと、 留めが全部外れる (= 着地順の並びに戻るだけで、 タブは消えない) |

backup 先 = 同 PC の別 path (= `$AGENT_PLATFORM_ROOT/state/claude-pwa-client/backups/` 等)、 backend dir 直下に置くと service 自身が誤読する事故源 (= 同 dir 内に `session_meta.json.<suffix>` 等の別名 backup を置くと service 起動時に snapshot として誤読されるパターンが存在する)。

## `backend/data/session_meta.json`

**形式**: `list[SessionDef dict]` (= `SessionDef.to_dict()` の出力)。 順序は画面の並びを決めません (= 画面は folder の中を `landed_at` と留めの位置で並べます。 [画面の一覧](child-sessions.md#folder-の中の並び))。

**writer**: `backend/_common/state.py::save_sessions_meta()` (= `atomic_write_text` 経由)。 register_session / unregister_session / rename_session / set_notify_mode / demote_fork_to_normal / parent_id 操作の全 mutation で呼ばれる。

**真値 dataclass**: `backend/_common/state.py::SessionDef` (line 82-)

| field | 型 | 必須? | 説明 |
|---|---|---|---|
| `id` | str | YES | `ses_<12 hex>` 形式の PWA session ID。 backend / frontend / jsonl_bindings の真キー |
| `agent_id` | str | YES | `config.json::agents` の key (= 起動 cwd + launch_alias 解決) |
| `title` | str | YES | UI ドロワー / topbar 表示名 |
| `created_at` | int | YES | unix 秒 (= 作成時刻) |
| `notify_mode` | str | NO (default `"both"`) | `both` / `banner` / `off` (= Web Push の音 / バナー / 無効)。 `off` のタブへは backend が Web Push を送らず、 未読にも数えない。 子のタブは `off` で立つ |
| `parent_id` | str? | NO | fork 元か、 子のタブを立てた親の PWA session ID (= ドロワーで親の下にインデント表示)、 通常タブは null |
| `resume_session_id` | str? | NO | fork タブが初回 spawn で `claude --resume <id>` に使う claude session ID、 通常タブ + restart 後は null |
| `account_id` | str? | NO | `config.json::accounts` の key (= 起動 env を差し替え)、 null = personal 相当 |
| `child` | bool | NO (default `false`) | 子のタブ (= 別のタブの Claude が `POST /sessions/<親>/children` で立てたタブ) か。 親は `parent_id` |
| `tier_tab` | str? | NO | [階層のタブ](tier-tabs.md) として置いたタブの階層 (= 新しい会話はこの階層で起動する)、 それ以外のタブは null |
| `tier` | str? | NO | そのタブの Claude が最後に起動した階層 (= エージェントのプロセスが持つ環境変数 `AGENT_TIER` の値)。 まだ Claude を見ていないタブは null |
| `fallback_from` | str? | NO | The account the tab belongs to while it runs on another one (`account_id` is the one it runs on now); null while it runs on its own. Written by a move of the [account fallback](account-fallback.md) and by a write of the [table of accounts by tier](account-fallback.md#accounts-by-tier), and copied to a fork |
| `fallback_copy` | str? | NO | 上の移し替えで、 client が逃げ先の口座の projects folder に書いた会話の記録の path。 戻す時に client が消す。 `fallback_from` と一緒に null になる。 2 つの口座が会話の記録の folder を共有している時は書き出さないので付かず、 前から残る値は file を消さずに外す |
| `error_resumed` | object? | NO | [API の誤りで切れたターンの続き](error-resume.md) で、 続けての連絡を送った誤りの行の uuid (`stop`)・送り終えた時刻 (`sent_at`、 epoch 秒)・同じ行に送った回数 (`sent_count`)。 まだ送っていないタブは null |
| `error_gave_up` | str? | NO | 同じ仕組みが諦めて親か操作者に知らせた誤りの行の uuid (= 2 回は知らせない)。 諦めたことの無いタブは null |
| `limit_resumed` | str? | NO | [上限が戻った時の続き](limit-resume.md) で、 続けての連絡を送った止まりの行の uuid (= 同じ止まりに 2 通目を送らない)。 まだ送っていないタブは null |
| `account_pinned` | bool | NO (default `false`) | The operator keeps the tab on the account it belongs to: the [account fallback](account-fallback.md) does not move it, and brings it back at its next break when it runs elsewhere. A child starts pinned when its parent is pinned and both belong to one account, or when it was opened with `--account` naming an account that has a fallback. A fork starts unpinned |
| `child_account` | str? | NO | The account the child tabs this tab opens start on, as chosen for this tab (`PATCH /sessions/<id>`); null follows the [table of accounts by tier](account-fallback.md#accounts-by-tier). Copied to a fork |
| `parent_home` | str? | NO | For a child tab and a fork of one: the account its parent belonged to when it opened it. Another machine (`agent_message_peers`) is open to the tab only when it is open to this account too. null for every other tab |
| `pause_asked_at` | float? | NO | [口座の逃げ先](account-fallback.md) が、返事を作り続けているタブに区切りを頼んだ時刻 (= epoch 秒)。 この「線を超えている間」に 2 通目を送らないための印で、 backend を再起動しても残る。 口座が線を下回った時、 タブを移した時、 固定した時に null |
| `held_at` | float? | NO | [口座の止める線](account-hold.md) が、タブを区切りで止めた時刻 (= epoch 秒)。 操作者が画面から続けるか、別のタブからの連絡でタブが起きるまで残り、 backend を再起動しても残る |
| `hold_asked_at` | float? | NO | [口座の止める線](account-hold.md) が、返事を作り続けているタブに区切りを頼んだ時刻 (= epoch 秒)。 この「線を超えている間」に 2 通目を送らないための印。 使用率が線を下回った時、 タブを止めた時に null |
| `top_page_sha` | str? | NO | 前の版の client が子のタブのトップページ (= `pages/<子の id>/index.html`) を雛形から書いた時の、書いた中身の指紋 (= sha256 の 16 進、 目次の部品などを読む 1 行だけの行を除いた中身で取る)。 今の client は子にページを書かない。 そのページを片付ける時に、 ページの今の中身をこれと比べる。 ほかのタブは null |
| `stop_told_at` | float? | NO | 子のタブが報告せずに止まったことを親に知らせた時の、 その子の会話の記録の最後の行の時刻 (= epoch 秒)。 [止まった子の見回り](child-sessions.md#止まった子の見回り) が、 同じ止まりに 2 通目を送らないための印。 まだ知らせていない子と、 子でないタブは null |
| `usage_told_step` | int | NO | 子のタブの消費が越えた段のうち、 親に知らせ済みの一番大きい段 (= 段 k は線の 2^(k-1) 倍)。 [消費の線を越えた子の見回り](child-sessions.md#消費の線を越えた子の見回り) が、 同じ段に 2 通目を送らないための印で、 知らせる前に書き、 届かなければ戻す。 まだ知らせていない子と、 子でないタブは 0 |
| `list_folder` | str? | NO | 画面の会話の一覧でこのタブを並べる folder (= `<エージェントの key>/<folder>/...`)。 エージェントの `list_folder` より先に効く。 `POST /sessions` か `PATCH /sessions/<id>` で付ける。 エージェントの folder に並ぶタブは null |
| `list_in_other` | bool? | NO | 画面の会話の一覧で、 操作者がこのタブを [「その他」の段](child-sessions.md#その他の段) に入れた (`true`) か、 上に置いた (`false`) か。 選んでいないタブは null で、 画面がタブの種類で決める。 `PATCH /sessions/<id>` で付ける |
| `landed_at` | float? | NO | そのタブが最後に着地した時刻 (= epoch 秒)。 着地は、 turn の出力が出終わった時 (= キャッシュを温める turn は数えない。 タブどうしの連絡で始まった turn は数える) と、 操作者がそのタブへ文を送った時。 画面の一覧が folder の中を新しい順に並べる。 まだ着地していないタブは null で、 画面は `created_at` で並べる。 会話の記録の最後の行の時刻 (= 眠りの見回りが使う最終活動) とは別の値 |
| `child_settings` | object | NO | 子のタブに親が `tabs new` で選んだ値 (= `model`・`effort` の文字列。 子の最初の発話の `<child-start>` の塊から読む)。 [自動の入れ替え](rollover.md#新しい会話の最初の発話) が、 子の次の会話の封筒に同じ行を書く。 子でないタブと、 選ばれなかった子は `{}` |

`GET /sessions` の各行の **`tier`** は、 この物の `tier` です。 無ければ `tier_tab`、 どちらも無ければ `null` を返します (= 画面の一覧は、 タブをこの階層の folder に入れます)。
`tier` は backend が Claude のプロセスを見つけた時に読み、 変わっていれば保存するので、 backend や機械を再起動して Claude が居ない間も残ります。

## `backend/data/list_pins.json`

**形式**: `{<一覧の folder の key>: [<タブの id>, ...]}`。 画面の一覧で、 操作者が folder の一番上に留めたタブを、 並べた順 (= 先頭が一番上) に持つ。 1 つのタブは 1 つの folder にだけ入る。 folder の key は画面が付ける文字列で、 backend は中身を読まない。 file の権限は 600。

**writer**: `backend/_common/list_pins.py` (`POST /sessions/<id>/pin` の `pin` / `up` / `down` / `unpin`)。 無い file と読めない file は「留めなし」として読む。 閉じたタブの id は、 次の変更の時に落ちる。 `GET /sessions` と概況の各行の `pin` (= 位置) と `pin_folder` (= folder の key) は、 この file から出す。

## `backend/data/jsonl_bindings.json`

**形式**: `dict[pwa_sid, BindingInfo]`。 PWA session ID → 現在 active な claude jsonl ファイルへの bind。

**writer**: `backend/jsonl/jsonl_watcher.py::confirm_bind` / `unregister` / `prune_dead_bindings` (= 実際の書き出しは `_save_bindings`)。 hook 経由で `SessionStart` event が来ると bind が確定する。

**寿命**: 実体の JSONL が消えた entry は保持しない。 起動時は `_load_bindings` が復元せず、 稼働中は `prune_dead_bindings` が落とす (= `list_bindings` が返す前に呼ぶので、 読み手が受け取る binding は必ず実体を持つ)。 backup から戻す時も、 JSONL 本体が無い entry は復元されず消える。

| field | 型 | 説明 |
|---|---|---|
| `tmux_sid` | str | tmux session 名 (= `pwa-<pwa_sid>` パターン) |
| `claude_pid` | int | 起動中 claude プロセスの PID |
| `claude_cwd` | str | claude が動いてる cwd (= `agents[*].cwd` と一致) |
| `start_time` | float | unix 秒 (= bind 確定時刻) |
| `jsonl_path` | str | `~/.claude/projects/<cwd-hash>/<claude_sid>.jsonl` の絶対パス。 chat tail の入力 |
| `confirmed` | bool | hook が `SessionStart` を送ってきたかどうか (= false なら autoresume 経路で消える可能性あり) |

## `backend/data/tier_tabs.json`

**形式**: `dict[agent_id, list[str]]`。 [階層のタブ](tier-tabs.md) を入れたエージェントごとに、 タブを置いたことのある階層 (= `normal` / `tiers/<A>` / `tiers/<A>/tiers/<B>` と、 その下の `tiers/` の何段でも) を名前順で持つ。

**writer**: `backend/tier_tabs/record.py::save`。 backend が階層のタブを置いた時と、 既にタブのある階層を初めて見た時に書く。 ここに在る階層には、 タブが閉じられていても backend は置き直さない。

## `backend/data/session_history.json`

**形式**: `dict[pwa_sid, list[HistoryEntry]]`。 各 PWA session の restart 履歴を最新順で最大 3 件保持。

**writer**: `backend/jsonl/history.py::record_end`。 `POST /sessions/<sid>/restart` や口座の移しで claude が止まった後に呼ばれる (止められなければ書かない)。 同一 claude_sid の連投は dedup、 4 件目以降は古い方から落ちる。

**HistoryEntry**:

| field | 型 | 説明 |
|---|---|---|
| `claude_sid` | str | restart 直前まで動いてた claude session ID (= jsonl ファイル名 stem) |
| `ended_at` | int | unix 秒 |
| `jsonl_path` | str | restart 直前の jsonl 絶対パス。 復旧時に `claude --resume <claude_sid>` で開く |

**復旧 endpoint**: `GET /sessions/<pwa_sid>/history` (= `troubleshooting/troubleshoot.md § セッション復旧` 参照)。

## `backend/data/tab_records.jsonl`

**形式**: 1 行が `{"tab": <pwa_sid>, "path": <jsonl の絶対パス>}`。 タブが会話の記録に結び付くたびに 1 行足し、 消さない
(= 閉じたタブの記録も残る。 [閉じた票の費用](tickets.md#閉じた票の時間と費用)が読む)。 無くしても画面と会話は変わりません。

**writer**: `backend/jsonl/tab_records.py::add` (`jsonl_watcher.confirm_bind` が呼ぶ)。

## `backend/data/subscriptions.json`

**形式**: `list[Subscription dict]`。 W3C Push API の `PushSubscription.toJSON()` 互換。

**writer**: `backend/push/push.py::_save_subscriptions` (= POST /subscribe / DELETE /subscribe / `_atomic_remove_dead_subscriptions` 経由)。

| field | 型 | 説明 |
|---|---|---|
| `endpoint` | str | push service の URL (= browser 固有、 例 `https://web.push.apple.com/...`) |
| `keys` | dict | `{p256dh: <ECDH 公開鍵 base64>, auth: <auth secret base64>}` (= ペイロード暗号化用) |

dedup キー = `endpoint`。 backend は 410/404 応答で dead subscription を staged commit pattern で消す (= 2026-06-21、 backend-F-47)。

## `backend/secrets/vapid.json`

**形式**: VAPID 鍵ペア (= W3C Push API の applicationServerKey + 署名鍵)。

**generator**: `python -m backend.cli.gen_vapid` (= 1 度だけ生成、 `--force` で再生成)。 詳細は `reference/config.md § VAPID 鍵`。

| field | 型 | 説明 |
|---|---|---|
| `private_pem` | str | pywebpush に渡す PEM 形式の private key |
| `public_key` | str | フロント `applicationServerKey` 用の base64url エンコード済 public key |

> **再生成は禁忌**: 鍵を作り直すと既存 `subscriptions.json` の全 entry が `applicationServerKey` 不一致で 410 / silent drop となり、 全 client で「通知を有効にする」 を再実行しないと復活しない。 backup を取らずに削除 / `--force` 再生成しないこと。

## `~/.claude-pwa-client/favorites.txt`

お気に入り (= ⭐) の一覧。 **backend の状態ではなく利用者の物** なので、 置き場は repo の外 (= `~/.claude-pwa-client/`。
環境変数 `CPC_USER_DIR` で変えられる)。 画面は `GET` / `POST` / `DELETE /favorites` から読み書きし、 エージェントは
file を直に書く。 各タブのエージェントには、 この file の path が環境変数 `PWA_FAVORITES` で渡る。

**形式**: テキスト、 1 行に 1 path (= `~/...` か絶対 path)。

```
~/sample/design/overview.md
~/sample/project-a
```

- 登録は末尾に 1 行足すだけ (= `echo '~/sample/notes.md' >> "$PWA_FAVORITES"`)。 画面には、 次に ⭐ かファイルツリーを開いた時に出る
- file に持つのは path だけ。 フォルダかどうかと表示名は、 backend が読むたびに実物から導く
- 同じ path の行が 2 つ在っても一覧では 1 件。 path として読めない行 (= 空行、 メモ書き) は一覧に出ず、 画面から足す・外す操作でも消えない
- 消えた file を指す行も一覧に残る (= 外すのは利用者)

**writer**: `backend/routes/favorites.py` (= `atomic_write_text` 経由) と、 エージェント / 利用者の手書き。

backup: 任意 (= 失っても、 もう一度 ⭐ を付け直せば戻る)。

以前の版はこの一覧を各ブラウザの localStorage (= `cpc.fileTree.favorites`) に持っていた。 残っている分は、 その
ブラウザで画面を開いた最初の 1 回で host の一覧へ足され、 localStorage の側は消える。

## `<階層の folder>/pages/<タブの id>/memo.md`

タブごとのメモ (= 📋)。 置き場は **そのタブのエージェントの folder の中** です。 階層の folder は、
エージェントの folder (= `config.json` の `agents.<id>.cwd`) にそのタブの階層を足した所です
(= 階層は、 エージェントを起動する側が環境変数 `AGENT_TIER` でエージェントに渡す値で、 `normal` なら足さず、
`tiers/<名前>` ならその下)。 階層が分からないタブは `normal` と同じ扱いです。 画面は
`GET` / `PUT /sessions/{sid}/note` から読み書きし、 そのタブのエージェントは file を直に書きます。 各タブの
エージェントには、 自分のタブの file の path が環境変数 `PWA_NOTE` で渡ります。

**形式**: markdown のテキスト 1 本。 画面は markdown のファイルと同じ描き方で出し (= 書いてある path はタップで開く)、 長くても畳まない。 段落の改行と空白は書いたとおりに残す (= 改行は改行のまま、 行頭の空白と続く空白は詰めない。 字は等幅ではないので、 桁を正確に揃えたい木や表はコードの囲み ``` に入れる)。

- 同じ `pages/<タブの id>/` には、 そのタブの他のページを置けます。 `index.html` は、 そのタブのトップページです
- メモが無いタブを開くと空で出ます。 メモの雛形は backend も書きません (= 書くのはエージェントと利用者です)
- **階層の folder が無い間は、 メモもトップページも作りません**。 タブの階層が `normal` でも不明でもなく、 その folder が無い時 (= folder の改名の途中など) は、 エージェントの folder の `pages/` へ代わりに作らず、 backend の記録に 1 行 (INFO) 出します。 メモの `GET` は空で `path` が `null`、 `PUT` は 409 (`note_tier_folder_missing`) で断り、 そのタブには `PWA_NOTE` を渡しません。 階層が `normal` のタブと階層が不明のタブは、 これまでどおりエージェントの folder に置きます
- **トップページは backend が作ります**。 タブの階層を記録した時 (= タブを立てた時、 backend の起動時、 会話の開始の知らせを受けた時) に、 `index.html` が無ければ、 `<エージェントの folder>/pages/_template-tab/index.html` (= 雛形。 階層ごとではなくエージェントに 1 つ) を写して作ります。 雛形の `{{title}}` はタブの題に、 `{{tier}}` は階層 (= `normal` や `tiers/<名前>`) に、 `{{pages_root}}` は書くページの folder からエージェントの `pages` folder への相対 path (末尾の / なし。 エージェントの folder のタブは `..`、 `tiers/<名前>` のタブは ../../../../pages) に置き換わります (= HTML として escape。 他の文字はそのまま)。 全部のページで共有する部品 (例: 横の目次) を雛形から読む時は、 `<script src="{{pages_root}}/_common/<file>" defer></script>` と書くと、 どの階層のページからも同じ部品に届きます。 雛形が無いエージェントでは何もせず、 既に在るページには触りません
- **子のタブと fork のタブ (= 別のタブから生まれたタブ) にはトップページを作りません**。 そのタブのページは、 生まれた元のタブのページの木へ書きます。 前の版が作った手つかずのトップページ (= 雛形を埋めたままの物) は、 backend の起動の時に消え、 それで空になった folder も消えます。 メモとほかのページは残ります。 閉じた後の fork のタブのページは、 どのタブの物か分からないので残ります
- 📋 の画面は、 メモの本文とは別の固定の行で、 そのタブのトップページへのリンクを出します (= `GET /sessions/{sid}/note` の `page`。 ページがまだ無ければ `null` で、 行は出ません)。 子のタブと fork のタブは、 元のタブを親へ辿り、 別のタブから生まれていないタブのページを出します (= 途中のタブが閉じていれば `null`)
- 空にしたメモ (= 画面の「リセット」、 か空文字の `PUT`) は file ごと消える
- エージェントが書いた分は、 メモを開いたままでも、 そのタブの会話が進んだ時に読み直される
- 画面の保存は、 読んだ時の版 (= `GET` の応答の `ETag`) を `PUT` の `If-Match` に付けて送ります。 その後にエージェントがメモを書き換えていたら 412 (`note_changed`) で断り、 file は書き換えません。 画面は「メモが変わりました。 開き直してください」 を出し、 書きかけの文を残します。 `If-Match` を付けない `PUT` は、 これまでどおり通ります
- 上限は 1MB (= `/file` と同じ)
- タブを消しても、 メモは消えません (= エージェントの folder の記録として残ります)
- 前の版は `<根>/state/claude-pwa-client/notes/<タブの id>.md` (根を渡さない時は `~/.claude-pwa-client/notes/`) に置いていました。 backend は起動のたびに、 そこに残っているメモを今の置き場へ移します (= 移した先に既にメモが在る時は移さず残し、 backend の記録に 1 行出します)。 前の置き場の file が symlink の時は、 指す先の `<folder>/notes/<タブの id>.md` を同じ folder の `pages/<タブの id>/memo.md` へ移します

**writer**: `backend/routes/notes.py` (= `atomic_write_text` 経由) と、 そのタブのエージェント。 `index.html` の writer は `backend/terminal/tab_page.py` (= 最初の 1 回だけ。 子と fork のタブには書かない) と、 そのタブのエージェント / 利用者。

backup: 任意 (= エージェントの folder の記録なので、 その folder の持ち主の方針に従う)。

## `~/.claude-pwa-client/page-store/<hash>.json`

設定の `page_origin` の folder のページが置く保存箱 (= ページ 1 つに 1 つ。 [config.md](config.md) の `page_origin`)。
ページはその port の `GET` / `PUT /.store/<ページの path>` から読み書きする。 **利用者の物** なので、 置き場は repo の外。

**形式**: ページが置いた JSON をそのまま 1 本。 名前はページの実体の絶対 path (= symlink を辿った後) の sha256。
ページを動かす・名前を変えると、 前の箱は読まれなくなる (= 消えはしない)。

- 上限は 1MB (= `/file` と同じ)
- 書き込みは丸ごとの置き換え。 `If-Match` を付けた書き込みは、 読んだ後に別の画面が書いていれば断られる

**writer**: `backend/routes/files.py` の `put_store` (= tmp に書いて `os.replace`)。

backup: ページの持ち主の判断 (= チェックの記録のような、 その場でしか作れない物を置くなら取る)。

## 関連

- backend 再起動 / kickstart 手順は `../troubleshooting/sunshine.md` / LaunchAgent 関連は `../setup/path-a-chat.md § backend を常駐起動する`
- 上記 backup 対象は `backend/` 配下を `find -type f` で総ざらいしてから決める (= 既知 file だけで safety net 張ったつもりになるのは事故源、 service dir 全 file を視野に)
