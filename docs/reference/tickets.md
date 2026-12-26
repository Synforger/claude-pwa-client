# 閉じた票の記録を読む (`tabs ticket`)

> **票は読むだけの記録になりました。** タブどうしの頼みと操作者への問いは [Deck](deck.md) の行です (`tabs deck add` で担当を付けた
> 依頼、 `tabs deck ask`)。 票へ書く口 (開く・書き足す・渡す・問う・下ろす・閉じる) と、 操作者の答えを受ける口・票の画面・票の通知は
> ありません。 書く口は `410 ticket_moved_to_deck` で断ります。 残るのは、 すでに書かれた票を読む口だけです。
> 開いたままだった票は、 backend が起動した時に Deck の行へ移して閉じます ([票から行への移し](deck.md#票から行への移し))。

票 (ticket) は、 1 つの頼みに 1 枚の file で、 関わったタブが書き足した記録です。 誰も消さず、 言い換えていません。 最初に頼んだ人の言葉が、
そのまま読めます。 タブは `tabs ticket` で読むだけで、 file には触りません。 同じ機械の中のタブだけが使えます (別の機械の票は
[2 台の機械の読み方](#2-台の機械の読み方))。

## 使う

```sh
tabs ticket show <id> [--since-mine]                    # 票を全部、 時刻の順に読む (--since-mine: このタブが書いた件までを省く)
tabs ticket mine [--json] [--unsettled]                 # このタブが持つ、 閉じていない票を読む
tabs ticket stays [--json]                              # 起動の移しが動かさずに残した票を、 code ごとに読む ([票を移す](#検査の前に書かれた票を移す))
tabs ticket new | add | ask | pass | withdraw | close ...   # 断る (= `ticket_moved_to_deck`。 backend の文をそのまま出す)
```

| 断る口 | 断りの文が名指す Deck の命令 |
|---|---|
| `new` (`POST /tickets`) | `tabs deck add` (頼みは、 担当を付けた依頼) |
| `add` (`POST /tickets/{id}/entries`、 別の機械からの `/agent-messages/tickets/{id}/entries`) | `tabs deck set` (進みと決めは、 持っている行へ) |
| `pass` (`POST /tickets/{id}/pass`、 別の機械からの `/agent-messages/tickets/{id}/pass`・`/notify`) | `tabs deck add` の依頼と、 知らせの `tabs send` |
| `ask` (`POST /tickets/{id}/asks`) | `tabs deck ask` |
| `withdraw` (`POST /tickets/{id}/withdraw`) | `tabs deck answer` |
| 操作者の答えの 4 つの口 (`POST /tickets/{id}/answer`・`GET /tickets/{id}/answer`・`POST /tickets/{id}/answer/holder`・`POST /tickets/{id}/answer/seen`) と、 決めを戻す口 (`POST /tickets/{id}/overturn`) | `tabs deck answer` (操作者は「あなたの番」の画面で答える) |
| `close` (`POST /tickets/{id}/close`、 別の機械からの `/agent-messages/tickets/{id}/close`) | `tabs deck done` |

断る口は、 形の検査より先に断ります (= 他の欄は読まず、 何も書きません。 コードは `backend/tickets/ticket_moved_to_deck.py`)。 `params.door` に口の語が入ります。

- 送り主は、 打ったタブ自身です (`PWA_SID`。 [tabs](../../skills/tabs/SKILL.md) と同じ)。 タブの外では動きません
- `show --since-mine`: このタブが最後に書いた件までを省き、 その後の件だけを出します。 最初の件 (= 頼み) と操作者の原文は
  毎回付け、 省いた件の数を 1 行で言います。 このタブが一度も書いていない票は全部を出します。 長い票を頭から読み直さないための形です
- `mine`: このタブが今持っている、 閉じていない票を 1 枚 1 行で出します ([持っている票を読む](#持っている票を読む-tabs-ticket-mine))
- 票の本文は、 `show` で読みます。 連絡の 1 行に写して回さないでください

失敗した時は、 標準エラーに `tabs: <見出し> [<code>]: <理由>` を出して 1 で終わります。

| code | 意味と次の手 |
|---|---|
| `ticket_moved_to_deck` | 書く口は畳みました (HTTP 410)。 文が、 代わりに使う Deck の命令を名指します |
| `ticket_unknown` | その id の票がありません。 id を確かめてください |
| `ticket_bad_since` | `GET /tickets/held` の `since` が ISO の時刻ではありません (= `mine` は自分で付けるので、 口を直に打った時だけ出ます) |
| `ticket_inside_boundary` | その票は境界の中にあり、 別の機械のタブは関われません |
| `ticket_peer_down` | 票の家の機械が答えません。 家が戻ってから打ち直します |
| `ticket_peer_failed` | 票の家の機械が、 code の無い失敗を返しました。 少し待って打ち直します |
| `ticket_bad_relay` | 別の機械から届いた読む呼びかけの形が正しくありません (= 2 台の client の版が違う時に出ます) |
| `ticket_unknown_sender` | このタブの id (`PWA_SID`) が backend のタブにありません |
| `ticket_local_only` | 別の機械から呼ばれました |
| `ticket_place_unknown` | 票の置き場を見つけられません |
| `ticket_check_missing` | 連絡を検査する機械 (`agent_message_check` がある) で、 票の検査コマンドの鍵が設定にありません。 設定に書いて backend を起動し直すまで、 その段は断ります |
| `ticket_backend_stopping` | backend が止まる所でした。 読む命令は何も変えていないので、 backend が起動し直してから同じ命令をもう一度打ちます |
| `ticket_not_read` | 読む命令 (`show`・`mine`) が答えを受け取れませんでした (= code の無い失敗)。 読むだけなので何も変わっていません。 少し待って打ち直します |

### backend が止まる所だった時

止める合図を受けると、 読む口は検査コマンドと別の機械の答えを待つのをやめ、 止まる猶予 (数秒) の中で `ticket_backend_stopping` と答えます
(`params.reason` は `backend_stopping`)。 `mine` は票を同時に (4 枚ずつ) 見るので、 票が多くても 1 枚ずつ見た時の長さにはなりません。

## 票の形と置き場

票 1 枚は `<置き場>/<id>.jsonl` で、 1 行が 1 件の JSON です。 件は次の欄を持ちます。

| 欄 | 中身 |
|---|---|
| `kind` | `opened` (最初の頼み) / `operator` (操作者の原文) / `added` / `asked` / `withdrawn` (問いを下ろした) / `passed` / `closed` / `tally` (閉じた時の時間と費用) / `answered` / `overturned` (決めを戻すよう求めた) / `delivered` / `returned` / `seen`。 `answered` 以降の 5 つと `tally` は client が書いた件で、 `tab`・`tab_title`・`tier` は空です |
| `at` | 時刻 (ISO、 UTC) |
| `tab` / `tab_title` / `tier` | 書いたタブの id・名前・階層 |
| `text` | 本文 |
| `title` | `opened` だけ |
| `waiting` / `due` | 付けた時だけ |
| `decided` | `added` だけ、 付けた時だけ。 `true`。 その件は決めで、 本文の 1 段目がちょうど 3 行でした |
| `ask_kind` / `recommend` | `asked` だけ (`recommend` は任意) |
| `to` | `passed`・`delivered`・`returned` |
| `asked_at` / `recommended` | `answered` と `withdrawn` と `delivered` (答えた問いの `at`) |
| `decided_at` | `overturned` だけ (戻すよう求めた決めの件の `at`) |
| `result` | `delivered` だけ (`typed` / `kept` / `notified` / `unconfirmed` / `refused`) |
| `from` | `returned` だけ |
| `typed_in` | `operator` だけ (その言葉が打たれたタブの id) |

票の file に書く物はもうありません。 上の欄は、 これまでに書かれた票を読むための記録の形です。

id は `<機械の名前>-<YYMMDD>-<NN>` です (例: `home-261119-01`)。 機械の名前は設定の [`machine_name`](config.md) で、 無ければこの機械の
host 名の最初の `.` までです。 年と機械の名前が入るので、 2 台で同じ id は出ません。

置き場は、 票が開いた時に 1 つに決まり、 後から動きません (= 起動の時の移しを除く。 [検査の前に書かれた票を移す](#検査の前に書かれた票を移す))。
検査コマンドの設定が無い時は、 すべての票が `<根>/state/claude-pwa-client/tickets/` (根を渡さない時は `~/.claude-pwa-client/tickets/`) にあります。
そこにある `index.json` は、 全部の票の **置き場の鍵・今の持ち主・最初に頼んだタブ・状態・求める物・出どころ・期限** だけを持ちます
(題と本文は入れません)。 状態は `open` / `waiting` / `waiting-operator` / `closed` です。 出どころ (`origin`) は、 操作者の言葉が 2 行目に入って開いた票だけ
`operator`、 ほかは `self` です。 期限 (`due`) は `YYYY-MM-DD` か無しです。 `origin` と `due` が無い古い行は、 `self` と無しとして読みます。

## 見直しの印

`mine` の行と `GET /tickets` の `marks` には、 見直した方がよい時に付く印があります。 当たる印を全部、 次の順で並べて返します。

| 印 | 付く時 |
|---|---|
| `overdue` | 期限が今日より前 |
| `due_soon` | 期限が今日から 2 日以内 |
| `waiting_stale` | `waiting` か `waiting-operator` で、 タブの最後の行が 5 日以上前 |
| `idle` | `open` で、 タブの最後の行が 14 日以上前 |

- `waiting-operator` には `overdue` と `due_soon` だけ付き、 `closed` には付きません
- 「最後の行」 は、 タブが書いた行の時刻です。 client が書いた行 (操作者の答え・届けた記録など) は数えません。 期限は、 backend の機械の日付で比べます

## 持っている票を読む (`tabs ticket mine`)

```sh
tabs ticket mine [--json] [--unsettled]
```

このタブが今持っている、 閉じていない票を、 動いている票 (`open`・`waiting-operator`) は 1 枚 1 行で、 待ちの票は
「待ち N 枚: <id> …」 の 1 行で出します。 行は `id  状態  出どころ  [印 期限 <日>]  題 — 次の 1 手` です。 開いたままの票は、
backend が起動した時に Deck の行へ移して閉じるので、 移しの後は「持っている票はありません」 と出ます。

- 出どころは、 `操作者` (操作者の言葉が入って開いた票)・`別のタブ` (持つタブと違うタブが開いた票。 渡された票と、 別の機械の票)・`自分` です
- 次の 1 手は、 タブが書いた最後の行 (本文のある物) の本文の 1 行目です。 題と同じく、 このタブが読める物だけが出ます (読めない題は
  「(題を読めません)」、 読めない行は読めない行だと言う文になります)
- 別の機械が持つ票で、 持ち主がこのタブの物も一緒に出ます。 その機械が答えない時は、 「<機械> の機械が答えません」 の行を足し、 残りは出します
- 別の機械の票は、 その機械に 1 回だけ訊きます (`GET /agent-messages/tickets/held`)。 その機械は、 題と次の 1 手の 2 行だけをこのタブ向けに検査して、
  一覧の 1 行に要る値だけを返します。 その口の無い古い版の機械 (404) には、 一覧と票ごとの `show` で訊きます
- `--json` は、 backend が返した物をそのまま出します (`GET /tickets/held`。 欄は `contracts/schema/http-endpoints.yaml`)
- `--unsettled`: **このタブの今の会話がまだ書き足していない、 動いている票** (`open`) のうち、 そのタブが書ける置き場の票を並べて、 1 で終わります。
  無ければ何も出さず 0 で、 見られなかった時は 3 で終わります。 出る票の続きは Deck の行に書きます

口は `GET /tickets/held?tab=<id>[&since=<ISO の時刻>]` で、 この機械の program だけが呼べます。 欄ごとの意味は契約にあります。

## 全部の票を読む (`GET /tickets`)

`GET /tickets` は、 この機械の全部の票を題と状態つきで返します (= 全部の件を読む呼びかけで、 件は判定しません)。 欄は `id`・`title`・`opened_at`・
`status`・`wants`・`holder`・`opener`・`place_outside`・`origin`・`due`・`marks`・`last_at`・`next` です。 `next` は、 票の今の 1 行です (最後に書き足された
1 段目。 問い待ちの票なら問いの 1 段目)。 置き場が見つからない票は題が無いまま並びます。 同じ機械の program だけが呼べます。

## 検査コマンドを設定する

票を読めるタブを、 読んだ範囲で絞る時のために、 [`agent_message_check`](agent-messages.md) と同じ形 (= 語のリスト) の検査コマンドを設定の鍵で渡します。
`agent_message_check` の無い機械では任意で、 どれも書かなければ、 その段の検査はしません (= 票は境界の外の置き場に 1 つだけで、 誰でも読めます)。
`agent_message_check` のある機械では 4 つとも要ります。 欠けた鍵の段は、 検査せずに通すのではなく `ticket_check_missing` で断り、 起動の時の log に
欠けた鍵の名前を WARNING で出します。 語の中の `{名前}` は値に置き換わります。 `{session}` は、 そのタブの Claude の会話の id (= 会話の記録 file の名前) です。
値が空になる `{名前}` は、 直前の `--` で始まる語と一緒に省かれます。

| 鍵 | いつ | 語の中で使える物 | 終了 code |
|---|---|---|---|
| `ticket_place_check` | 起動の時の移しで、 票の置き場を決める時 | `{session}`、 `{typed_in}` (操作者の発話が打たれた会話)、 `{folder}` (= タブの階層の folder) | 0: 標準出力の 1 行目が、 票を置く folder の絶対 path。 1: 読んだ範囲が 1 つの置き場に収まらない (`ticket_place_split`)。 それ以外: `ticket_place_unknown` |
| `ticket_places_check` | backend が最初に票に触れる時と、 索引に知らない置き場の鍵が出た時 | なし | 0: 標準出力の 1 行に 1 つ、 票を置く folder の絶対 path |
| `ticket_write_check` | 起動の時の移しで、 票の中身が今の置き場に置けるかを見る時 | `{place}` (票の folder)、 `{text_file}`、 `{typed_in}` | 0: 置ける。 1: 置けない。 それ以外: 判定できない |
| `ticket_read_check` | `tabs ticket show` の 1 件ごと | `{session}` (読むタブ)、 `{text_file}` | 0: 見せる。 それ以外: その件は「読めない境界の書き足し」 の 1 行に置き換わる (題も同じ扱い)。 書いたタブの名前と階層も同じコマンドで判定する (下) |

`{text_file}` は、 判定する本文を書いた、 その run の間だけの file です。 `opened` の件は題と本文を続けた物です。

置き場の folder は、 backend が **file には書きません**。 索引は folder の path の代わりに、 その path の SHA-256 の頭 16 文字 (= 鍵) を持ち、
鍵から folder への対応は `ticket_places_check` の答えから backend の memory の中に作ります。 `ticket_places_check` を書かない時は、 境界の外の置き場 1 つだけです。

### 検査の前に書かれた票を移す

検査コマンドを後から設定した時のために、 backend は起動のたびに、 境界の外の置き場にある票のうち、 答えを覚えていない票を確かめます
(`ticket_place_check` と `ticket_write_check` がある時だけ)。 票の file の行をそのまま (= 書いたタブの名前と階層も含めて) 境界の外の
置き場への書き足しとして `ticket_write_check` に掛け、 断られた票は、 開いたタブの置き場 (`ticket_place_check`、 票に操作者の発話があれば
`{typed_in}` も) へ file ごと移し、 索引の置き場の鍵を書き換えます。 判定は同時に 8 枚までで、 1 枚終わるたびに結果を覚えます
(= 途中で backend が止まっても、 判定した分は次の起動で飛ばします)。

動かさずに残した票は、 人が決める票です。 同じ票は同じ答えを出し続けるので、 結果を code で、 状態の置き場の `data` の `ticket_relocate_judged.json` に覚え、
次の起動では判定せずに飛ばします。 覚えた答えが今も当たるのは、 次の 5 つが全部、 覚えた時と同じな間です。

- 票の file (SHA-256)
- 番人の規則: `ticket_place_check` と `ticket_write_check` の命令と、 `ticket_places_check` が答える置ける folder の一覧 (= 命令が替わるか、
  境界が増えて置ける folder が変わると、 全部の票を判定し直します)
- 開いたタブが、 タブの一覧に居るか
- 開いたタブの階層の folder
- 覚えてから 7 日以内であること (= 過ぎると判定し直し、 同じ答えなら log は INFO です)

覚えた file が無い・読めない・形が違う・欄が欠けている・時刻が未来の時は、 その票 (file が読めない時は全部) を覚えていない票として判定し直し、
log に INFO を 1 行出します。 境界の外の一覧から出た票 (= 移した票・消えた票) の行は、 一覧が空でなく、 最後まで判定し切った起動で消します。

| code | 意味 | 覚える | 人が決める事 |
|---|---|---|---|
| `fits` | 境界の外に置いてよい | いいえ (番人の決まりが厳しくなったのを、 次の起動で拾うため) | なし |
| `moved` | 開いたタブの置き場へ移した | いいえ (一覧から出る) | なし |
| `outside_boundary` | 開いたタブの置き場が境界の外 | はい | 票は読むだけの記録です。 置き場を番人の設定で決めるか、 外に置いたままにします |
| `opener_removed` | 開いたタブが一覧に居ない | はい | 置き場を番人が決められません。 人が置き場を決めるか、 読むだけの記録として外に置いたままにします |
| `place_split` | 開いたタブが読んだ境界が 1 つの置き場に収まらない (`ticket_place_split`) | はい | 境界をまたいだ票です。 人が置き場を決めるか、 外に置いたままにします |
| `not_fit` | 開いたタブの置き場にも置けないと、 番人が答えた | はい | 票の中身が境界の外へも中へも置けません。 人が扱いを決めます |
| `judge_failed` | 番人が答えなかった (判定が動かない・`ticket_place_unknown`・例外) | いいえ (次の起動で判定し直します) | 番人の設定と log を直します |
| `no_file`・`changed_meanwhile` | 票の file が無い・判定の間に変わった | いいえ | なし |

覚えた票の一覧は `tabs ticket stays [--json]` で読めます (`GET /tickets/relocate-stays`)。 1 行が `<code>  <票の id>  <状態>` で、 状態は索引の
`open`・`closed` (索引に行が無い票は `-`) です。 無い時は何も出さず、 標準エラーにそう言います。 `--json` は backend の答え (`stays` は code ごとの
`{"id", "status"}` の並び (id の順、 `status` は索引に行が無い票で null)、 `judged_at` は覚えた最新の時刻 (epoch 秒)) をそのまま出します。
閉じた票 (`closed`) は Deck へ移り終えた読むだけの記録なので、 人が決める事が残るのは開いている票だけです。

## 件を、 読むタブが読めるかの扱い

- `show` の件は、 読むタブに対して 1 件ずつ `ticket_read_check` を通ります。 止まった件は
  `{"kind": ..., "at": ..., "hidden": true, "text": "読めない境界の書き足し"}` だけになり、 誰が書いたかも出ません
- `show` は、 件を書いたタブの名前と階層も、 書き手ごとに 1 回 `ticket_read_check` へ通します (= 本文とは別に)。 止まった書き手は、 名前が
  「別の境界のタブ」 になり、 階層は出ません。 タブの id は出ます
- `GET /tickets/held` の `writable` は、 票の置き場を見つけられた間は `true` です (= 欄は、 一覧を読む側のために残してあります)
- `GET /tickets` は全部の件を読み、 件を判定しません

## 閉じた票の時間と費用

票が閉じた時に、 client が `tally` の件を 1 つ足しています (起動の時の移しが開いたままの票を閉じる時も、 同じ件を足します)。 1 段目は開いてから閉じるまでの
時間と、 数えた費用の和です。 続けて持っていたタブごとに、 持っていた時間と費用を 1 行ずつ出します。

- 誰がいつ持っていたかは、 票の件から決まります (開いたタブ、 続けて `passed` と `returned` の宛先)
- 費用は、 持っていた間のそのタブの会話の記録にある応答の token の数に、 [`model_prices`](config.md) の単価を掛けた値です。
  **票の仕事だけの値ではありません** (同じ間の別の仕事も含みます)。 同じ応答は 1 回だけ数えます。 子のタブの会話は、 そのタブが票を持った間だけ数えます
- 単価の表に無い model を同じ系統の版の単価で数えた時は、 行にそう書きます
- 7 日枠の % の見当は、 [`usage_yardstick`](config.md) に口座の物差しがある時だけ付きます
- 別の機械のタブは「別の機械」、 単価の表が無い時と記録が無い時はそう書いて、 数えません (値は作りません)
- 会話の記録の在処は、 タブが会話を始めるたびに `<data>/tab_records.jsonl` に控えます (閉じたタブの分も残ります)

## 2 台の機械の読み方

backend を 2 台で動かし、 [別の機械のタブへ送る](agent-messages.md#別の機械のタブへ送る-任意) 設定がある時、 別の機械の票も読めます。

- **家の機械**: 票を開いた機械です。 票の id は家の機械の名前 (`machine_name`) で始まり、 票の file と一覧の行は家にだけあります。 家でない機械のタブの
  `show` は、 その機械の backend が家へ運び、 家が答えます。 運ぶ前に、 この機械のタブの口座が相手の機械と話せるかを確かめます
- **名前を揃える**: 家を id から引くので、 両方の機械で、 `machine_name` と、 相手の設定の `agent_message_peers` での呼び名を同じにします
  (例: 自宅の `machine_name` が `home` なら、 会社の設定でも自宅を `home` と呼ぶ)
- **預かりません**: 家が答えない時は `ticket_peer_down` で返します。 後で届ける形はありません
- **操作者の言葉は家から出ません**: 別の機械のタブが `show` で読むと、 `operator`・`answered`・`overturned` の行は種類と時刻だけになります。
  ほかの行は、 どの境界も読んでいない相手への連絡として検査されます
- **境界の中の票は家から出ません**: 別の機械のタブは関われず (`ticket_inside_boundary`)、 別の機械へ返す一覧にも載りません。 境界の外の票も、
  別の機械へ返す一覧には題を出しません
- **持っている票の一覧**: 別の機械のタブの `mine` には、 家がそのタブの持つ票を 1 枚 1 行で返します。 行を検査するのは題と次の 1 手の 2 行だけで、
  ほかの行・書き手・操作者の言葉は渡しません
- 運ぶ口は全部 `/agent-messages/tickets/…` の下にあり、 設定した相手の機械からだけ呼べます (契約は `contracts/schema/http-endpoints.yaml`)。
  そのうち書く 4 つ (`entries`・`close`・`pass`・`notify`) は上の表のとおり断ります

### backend の log

- `ticket relay: op=show id=… to=<機械> result=ok|down|refused|stopped` (= この機械のタブの読みを、 票の家へ運んだ時)
- `ticket relayed in: op=show|held|list id=… from=<機械>:<タブ>` (= 別の機械のタブの読みを、 家として受けた時)
- `ticket relocate: <id> moved …` (= 起動の時の移し)
- `ticket relocate: <id> stays: <理由>` (= WARNING は、 新しく残した票と、 覚えた code と変わった票だけ。 7 日が過ぎて判定し直して同じ code
  だった票は INFO です。 番人が答えなかった票は毎回 WARNING です)
- `ticket relocate: <N> kept from earlier judgements (<code> <数>, …); <M> judged` (= 起動の移しの終わりに 1 行。 飛ばした数と code ごとの数、
  判定した数)
- `ticket move: created=… existed=… left=…` (= 開いたままの票を Deck の行へ移した時。 [deck.md](deck.md#票から行への移し))

## 設定

`machine_name` と、 上の検査の鍵は [config.md](config.md) の「全体オプション」 にあります。 開いたままの票を Deck の行へ移す
`deck_move_tickets_on_start` は [deck.md](deck.md#票から行への移し) にあります。
