# タスクと予定を 1 か所に持つ (`tabs deck`)

Deck は、 全部のタブと操作者の仕事を 1 か所に持つ道具です。 行は 4 段 (目標 → プロジェクト → タスク → サブタスク) で、
誰が持ち、 いつまでで、 何で済と言えるかを同じ欄で持ちます。 タブは `tabs deck` だけを打ち、 DB の file には触りません。
操作者は client の画面 (あなたの番・一覧・今日・週) で同じ行を読み書きします。

中身 (表・規則・状態の移り・順・印) は `backend/deck/`、 タブの口は `backend/routes/deck.py`、 画面の口は
`backend/routes/deck_operator.py`、 命令は `backend/cli/deck.py` です。 HTTP の形の真値は `contracts/schema/http-endpoints.yaml`
の `/deck/*` です。 タブが Deck を使う手順は skill [tabs-deck](../../skills/tabs-deck/SKILL.md) にあります。

## 帳面

行は **帳面** (book) に入ります。 1 つの帳面は SQLite の file 1 本です。 帳面は宣言の file (設定 `deck_books_dir` の folder、 無ければ器の config の下の deck/books folder の `*.txt`) が決めます。 1 行が 1 つの帳面で、 空白で区切った 4 つです。

```
<帳面の名> <DB の file> <照らす置き場の folder> <読める境界>      # `~` は home。 境界が無い帳面は `-`
```

- **読める帳面**: 境界の無い帳面は全部のタブが読みます。 境界のある帳面は、 番人が「このタブは置き場の境界を全部読んだ」と答えた
  タブだけが読みます (`peers.py --to <会話> --covers-place <置き場> --folder <タブの folder>`)。 タブの階層が働く境界の帳面
  (その folder を含む、 最も深い置き場の帳面) は、 番人に訊かずに読めます。 読めない帳面は、 宣言が無い帳面と同じ答え
  (`deck_unknown_book`) で、 境界のことは何も言いません。
- **既定の帳面**: 帳面の名を言わなかった時の帳面。 タブの階層が働く境界の帳面で、 境界の無い階層は `personal` です。
- 複数の帳面は `--book a,b` で並べて読めます。 書く時は 1 つに決めます。 行は (帳面, 番号) で名指します。 依存・並び・目標は帳面の中で
  閉じていて、 帳面をまたぐ待ちは相手の帳面の名だけを持ちます (`link <id> depends --external <帳面>`)。
- DB の folder と日ごとの控えの folder は backend が初めて開く時に作ります。 控えは 1 日 1 つ、 30 日分です。

## 誰が書いたか

backend が、 呼んだタブから書き手を作ります。 呼び手は書きません。

- 記録 (`record`) の各行に、 書き手の種類 (`human` / `tab`)、 id (タブの id、 操作者は `operator`)、 時刻が入ります。 記録は足すだけで、
  消せません (表が変更も削除も断ります)。
- **段の id** (`owner`・`assignee` が持つ値) は `<エージェントの id>:<階層>` (例 `agent_a:tiers/AP/tiers/Deck`、 `agent_a:normal`)
  です。 タブは `me` と書き、 タブの id や名前も書けます (その タブが働く階層の id になります)。 段の id を作るのは
  `backend/deck/doors/tier_id.py` の 1 本です。
- 人にしか書けない物 (仮の行を外す・目標を閉じる・`--needs-human` の行の答え) は、 タブの口が `403 deck_refused` で断り、
  画面の口 (`/deck/operator/`) からだけ入ります。 画面の口は番人がタブから閉じます (`local:<port>/deck/operator*`)。
- 初めて Deck を呼んだタブには、 常設の行 (目標「日々の用事」・タブのプロジェクト・常設のタスク「判断待ち」) が backend の
  起動ごとに 1 回、 既定の帳面に作られます。

## 番人の判定

タブが書く文 (題・本文・理由・証拠・答え・ラベルの名) は、 書く前に、 帳面の照らす置き場への連絡として番人に通します
(`peers.py --to-place <置き場> --text <file>`)。 0 で通り、 1 は断り (`403 deck_refused`、 理由と当たった行を返す)、 それ以外は
判定できず `503 deck_check_failed` で、 何も書きません。 操作者の書く文は判定しません。 設定 `deck_write_check`・
`deck_covers_check` (言葉の並び。 `{place}` `{text_file}` `{session}` `{folder}` が入る) で番人の命令を差し替えられ、 書かなければ番人の
`peers.py` を使います。 番人が連絡を判定する機械でどちらも使えない時は `503 deck_check_missing` で Deck を使えません (票と同じ)。

## 知らせ

次の 2 つの時に、 backend が持ち手のタブへ 1 通送ります。 中身は「帳面・行の番号・種類」だけで、 題も答えも載せません (タブが
`tabs deck show` で、 読める範囲を読みます)。

- 待っていた物が全部済み、 待ちが解けた行を持つ段のタブ (`unblocked`)
- 操作者が答えた行の相手のタブ (`answered`。 相手のタブは行の `counterpart_tab`。 自分が書いた答えは自分に知らせません)

送る前に帳面に「未配達」の印 (`pending_notices`) を書き、 届いたら届いた印を付けます。 眠っている・再起動中・口座の線で止まった
タブには `deliver_or_keep` が起こすか預かります。 届かなかった知らせは backend の起動の 30 秒後と、 その後 5 分ごとの見回りで
送り直し、 1 週間たった物は諦めて印を残します (消しません)。 段に働くタブが 1 つも無い時も、 タブが現れるまで印が残ります。

## 画面

- 画面の口は全部 `/deck/operator/`: `your-turn` (あなたの番。 担当が操作者のサブタスクと、 道筋・答えた行・仮の行)、 `items` (一覧・今日・週の元。
  全行と印と順と線)、 `outlook`、 `calendar`、 書く口 (答える・仮を確定する・作る・直す・状態・並べ替え)。
- **`deck` channel** (`/stream/unified`): `{ch: deck, data: {revisions, your_turn}}`。 `revisions` は帳面ごとの、 書きが通るたびに進む数、
  `your_turn` は「あなたの番」の件数。 接続した時と、 書きが通った時 (変わった時だけ) に流れます。 題も本文も載せません。
- `/deck/outlook` (タブ用) と `/deck/operator/outlook` (画面用): 口座ごとの 7 日の窓 (その口座の `seven_day_resets_at` までの 7 日)。
  窓に due が入る葉 (見積もりか実績を持つ最も下の行。 due が無ければ上の行の due) の、 見積もり・これからの分・実績を足し、
  口座の残りと比べます。 頭の $ と時間は担当の段の口座 (`tier_accounts` の `parent`)、 子の $ は `child` の口座に数えます。 % は
  口座の `usage_yardstick` (1% の $) で割り、 値が無ければ出しません。
- `/deck/calendar`・`/deck/operator/calendar`: タブが使う帳面が持つ予定を読んで答えます (取り込みと形は下の「The calendar」)。

## 命令

`tabs deck` の語は skill の表のとおりです。 読む語は `--json` で backend の答えをそのまま出します。 失敗は
`tabs: Deck の <語> ができませんでした [<code>]: <理由> (<規則の code>)` で、 終了は 1、 語の形が違えば 2 です。

| code | 意味 |
|---|---|
| `deck_unknown_tab` / `deck_local_only` | 呼んだ id がタブでない / 同じ機械の外から呼んだ (画面の口は tailnet まで) |
| `deck_unknown_book` | 宣言が無い、 または読めない帳面 |
| `deck_not_found` | その帳面にその番号の行が無い |
| `deck_refused` | 規則か番人が断った。 規則は `codes` (`missing_field:<欄>`・`not_the_closer:task`・`human_answer_required`・`operator_only:*`・`move_not_allowed:*`…)、 番人は理由と当たった行 |
| `deck_check_failed` / `deck_check_missing` | 番人の判定を実行できなかった / 番人が判定する機械に命令が無い |
| `deck_not_sent` | backend に繋がらなかった (書いたかもしれない時は `show` で確かめる) |

## 設定

| key | 意味 |
|---|---|
| `deck_books_dir` | 帳面の宣言の folder (無ければ器の config の下の deck/books folder) |
| `deck_write_check` / `deck_covers_check` | 番人の 2 つの命令の言葉 (無ければ番人の `peers.py`) |
| `usage_yardstick` | 口座ごとの 1% の $ (見通しの % に使う。 無ければ % を出さない) |

## The calendar

Deck keeps the events of the calendars in the book (the SQLite file) of each tab's tier, and the doors `/deck/calendar` (for
a tab) and `/deck/operator/calendar` (for the screen) answer from there. Google's calendars are read, never written: an event
made in Deck stays in Deck.

### Setting it

Name the key file of the calendars of each book in `config.json`, a row the same as the `default` of [`calendar`](calendar.md)
(Google's OAuth form, scope `calendar.readonly`):

```json
"deck_calendars": {
  "personal": { "credentials_file": "~/secrets/google/own-calendar.json" },
  "company": { "credentials_file": "~/secrets/google/work-calendar.json" }
}
```

A book with no row is skipped: nothing is asked of Google for it, and the log says how many books are skipped
(`deck calendar: books without a key file=N`) whenever that count changes. A row that cannot be used is left out. The
setting is read at each look, and the key files at each read.

### When the calendars are read

| When | How often |
|---|---|
| a weekday, 7:00 to 23:00 | every half hour |
| a weekday, 5:00 to 7:00 | once |
| a weekend | every three hours |
| the screen is opened | again, when the book's last try is ten minutes old or more |

The times are the machine's. The timer runs in the backend's own loop; it looks every minute and reads the
books whose read is due.

### What a read does

The first read of a calendar takes the events from 30 days before today to 180 days after it, repeating events as single
instances. Google answers with a sync token, and each later read sends that token and gets only what changed since, deleted
events included. Google refuses a token it no longer knows (HTTP 410); the calendar is then read in full again and the
events kept before are replaced. A calendar is read in full again once its last full read is 30 days old, so that the range
ahead does not run out. Google does not take `timeMin`, `timeMax` or `orderBy` beside a sync token, so only the full read
has a window.

What is asked for each event is its id, status, last update, title, start, end and the id of its series; no description,
place or guest reaches this machine. Nothing an event or a calendar says is written to a log: a read leaves one line with
counts (`deck calendar: calendars=2 unread=0 full=0 changes=3 ms=210`), and a failure leaves its kind
(`deck calendar: unreachable reason=api_http_500`).

A calendar that cannot be read keeps the events it had and is counted in `unread_calendars`; the others are read. The read as
a whole fails when the key cannot be used, when the list of calendars cannot be read, or when not one calendar can. A
calendar the key's owner has left is let go with its events.

### Events only Deck has

An event no calendar holds (a standing meeting) is added with `calendar_service.add_deck_entry`: a title, a start and an end
(times with an offset, or dates for whole days, where the end is the day after the last one). It is marked as Deck's own, a
read never overwrites or deletes it, and it is never written to a calendar outside. The calendar `deck` holds them.

### The doors

`GET /deck/calendar?tab=<tab id>&from=<ISO>&to=<ISO>` and `GET /deck/operator/calendar?session=<tab id>&from=<ISO>&to=<ISO>`
answer the same as [`/calendar/events`](calendar.md#the-endpoint), from the book the tab uses:

| Status and code | |
|---|---|
| 400 `calendar_bad_range` | a time without an offset, or a range that is empty or longer than 62 days |
| 404 `calendar_not_configured` | the book has no key file and no event of its own |
| 502 `calendar_unreachable` | the book was never read well and the read on opening failed |

When the read on opening fails and the book was read well before, the events kept are shown.

### The tables

The second step of the tables makes `calendar_entries` (an event: its id, the calendar's id, title, start, end, whole days or
not, the id of its series, Google's time of its last update, and whether only Deck has it), `calendar_syncs` (the token, the
color, the times of the last read and of the last full read, and the kind of the last failure of each calendar) and
`calendar_book_sync` (the time of the book's last try and of its last good read).
