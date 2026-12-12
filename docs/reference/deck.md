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
  です。 タブは `me` と書き、 タブの id や名前も書けます (その タブが働く階層の id になります)。 親を持つタブ (子のタブ) は
  親の仕事を手で持つ物なので、 エージェントの id は親のタブの物で作ります (書き手の印の tab の id は子のタブのままです)。
  親が見つからないタブは自分の物のままです。 段の id の形を作るのは `backend/deck/doors/tier_id.py` の 1 本、 タブから段の id を
  求めるのは `backend/deck/doors/caller.py` の `tier_id_of_tab` の 1 本です。
- 人にしか書けない物 (仮の行を外す・目標を閉じる・`--needs-human` の行の答え) は、 タブの口が `403 deck_refused` で断り、
  画面の口 (`/deck/operator/`) からだけ入ります。 画面の口は番人がタブから閉じます (`local:<port>/deck/operator*`)。
- 段のタブには、 常設の行 (目標「日々の用事」・タブのプロジェクト・常設のタスク「判断待ち」) が、 そのタブが置かれた時に、
  既定の帳面へ裏で作られます (`backend/deck/doors/standing.py` の `ensure_for_new_tab`)。 タブが 1 度も Deck を呼ばないうちに
  別のタブから見えます。 手で開いたタブなど、 置かれた時に作られなかった段は、 そのタブが初めて Deck を呼んだ時に backend の
  起動ごとに 1 回作ります。 どちらも鍵で探し直すので、 同じ段で何度呼んでも 1 組です。 子のタブ (親を持つタブ) は親の段の id で
  数えるので、 増えても新しい行は作りません。 既定の帳面が宣言されていない・帳面を開けない・規則が書きを断った時は、 行を作らずに
  log へ 1 行残し、 タブは置かれます。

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
- `/deck/calendar`・`/deck/operator/calendar`: タブが使う帳面が持つ予定を読んで答えます (取り込みと形は下の「予定」)。

### 一覧・今日・週

画面の座席は「あなたの番」「一覧」「今日」「週」の 4 つです。 一覧と週の上には、 口座ごとの 7 日枠の見通し (窓の戻り・予定・実績・残り。
予定が残りを超えたら印) が載ります。 % の無い口座は $ と時間だけです。

- **段**: 行の段は、担当の欄 (`assignee`。 無ければ `owner`) が段の id ならその段です。 そうでない行 (担当が操作者・人の名前・無し) は、
  親を辿って最初に段を持つ行の段を受け継ぎます (タスクの下で操作者に訊く問いは、そのタスクの段の物です)。 どこまで辿っても無い行だけが
  「段なし」です。 画面では「AP / Deck」の形で、 エージェントの id は行の段が 2 つ以上のエージェントにまたがる時だけ前に付きます
  (「agent_a · AP / Deck」)。 エージェントの置き場そのもの (`normal`) はエージェントの id で出します。 段の並びは段の木の順
  (エージェントの id、 次に段の名前を外側から。 親が子の前) で、 開いているタブの段とその下の段を先頭に置きます。 開いているタブの段は、
  タブの一覧の `agent_id` と `tier` から取ります。
- 一覧: 帳面ごとに、 段の見出しで分けて、 目標・プロジェクト・タスク・サブタスクの木を、 手の並び (各行の `position`) で出します。 段の木は
  その段の行 (受け継いだ行も自分の行です) と、 その上の行 (道筋として薄く出す) で組みます。 段を持つ行の上にある段なしの行 (目標など) は
  道筋だけで、 それ以外の段なしの行は最後の「段なし」の木に入ります。 折りたたみは段の木ごとです。 済と取り消しは既定で隠し、
  チェック 1 つで出せます。 行の左の持ち手を (指でも) 引くか、 ↑↓ キーで、 同じ段の木に見えている同じ親の中の順を変えられます (口は `reorder`)。
  backend へ送る順は、 帳面の中のその親の子の全部です。 隠れた子と、 別の段の子は今の場所のままです
- 今日: `rank` の上から、 未着手か進行中のタスクとサブタスクのうち、 期限 (due) か締切の早い方が 3 日以内の物と、 進行中の物。 常設の行は入れません。
  段の見出しで分け、 段の中は `rank` の順です
- 週: FullCalendar の時間の格子に、 下の「予定」の予定と、 期限 (due) のあるタスクを終日の行に並べます (締切が別の日なら `⚑` で別に)。
  先週の月曜から 5 週間を読み、 格子が 640 px 以上なら 7 日、 未満 (iPhone) なら 3 日と週の一覧の切り替えです。 960 px 以上なら、 横に今日の物が立ちます。
  予定は開いているタブが使う帳面の物です。 タブが無い時・口が知らないタブと答えた時 (400 `deck_unknown_tab`)・タブの段が帳面を宣言していない時 (404 `deck_unknown_book`)・暦の鍵が無い時・読めない時は、
  格子の上に 1 行そう出して、 タスクだけを出します。 赤にするのは、 帳面の暦に届かない時 (502 `calendar_unreachable`) だけです。
  ほかの失敗 (知らない code・5xx・timeout・network) は灰色で「予定を読めませんでした (`<code>`)」と code を文に出し (code が無い時は `network`)、
  注記の `data-code` にも同じ code を出します。 上の灰色の 3 つ (暦が繋がっていない・帳面が無い・口が知らないタブ) は変わりません
- 週の段の選び: 格子の上に「<開いているタブの段> とその下」と「全部」の 2 つの釦を置き、 既定は開いているタブの段です。 格子のタスクと横の今日の物に効き、
  暦の予定は絞りません。 開いているタブが無い時は選びを出さず、 全部を出します。 横の今日の物は段の見出しで分けます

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

### 着手で見積もり、 済で実績

タスクとサブタスクは、 **着手 (`doing` へ移る時) に見積もりの 3 つ** (`estimate_head_usd`・`estimate_children_usd`・`estimate_hours`) が、
**済 (`done` へ移る時) に実績の 3 つ** (`actual_head_usd`・`actual_children_usd`・`actual_hours`) が無ければ断られます。 断りの code は
必須の欄と同じ形で、 欠けた欄ごとに `missing_field:<欄>` が `codes` に並びます。 0 は値です (書いていない欄だけが欠けです)。
縛りが掛かるのは、 その状態へ **入る時だけ** です: 状態を動かす時 (待ちから `doing` へ戻る時・`done` から開き直す時も入る時です。
外の一覧の行の状態を動かす時も同じ)、 初めから `doing` で行を作る時。 すでに `doing` か `done` にいる行のほかの欄の直しには掛けません
(見積もりの無い進行中の行も、 説明などを直せます)。 縛られない行は、 仮の行・取り消した行・担当が操作者のサブタスク (操作者への問い)・常設の行です。
画面の口 (操作者の書き) も同じ縛りです。

値は着手・済の前に `set` か `actual` で書くか、 同じ命令で渡します。 命令は値の書きを先に打ち、 通ってから状態を動かします (値が断られたら
状態は動きません)。

```
tabs deck start <番号> --estimate-head-usd <$> --estimate-children-usd <$> --estimate-hours <時間>
tabs deck done <番号> --evidence <文か @file> --actual-head-usd <$> --actual-children-usd <$> --actual-hours <時間>
```

`start` の値は `PATCH /deck/items/{book}/{item}` で、 `done` の値は `POST /deck/items/{book}/{item}/actual` で書いてから、
`/start`・`/state` を呼びます (口は 1 回で 1 つの書きだけを受けます)。 `set` の `--actual-*` も数として読みます。

### あなたの番の順

`your-turn` の `open` は、 全タスクとサブタスクの優先の 1 本の順 (`backend/deck/rules/priority_order.py`) で並びます。 依存で止められた物が下、
deadline が 3 日以内の物 (止めている行は、 止められている行の deadline を引き継ぎます) が上、 次に手の並び (目標・プロジェクト・タスクの順)、
同じ位置は due の近い順です。 帳面をまたぐ時は、 各帳面の中の順 (行の `rank`) を保って並べ、 同じ位置は近い日、 次に帳面の名の順です
(今日の画面の合わせ方と同じです)。 順に入らない行 (「いつか」に置いた問い) は最後です。 `answered` (新しい順) と `provisional` は変わりません。

## 設定

| key | 意味 |
|---|---|
| `deck_books_dir` | 帳面の宣言の folder (無ければ器の config の下の deck/books folder) |
| `deck_write_check` / `deck_covers_check` | 番人の 2 つの命令の言葉 (無ければ番人の `peers.py`) |
| `usage_yardstick` | 口座ごとの 1% の $ (見通しの % に使う。 無ければ % を出さない) |

## 予定

Deck は、 暦の予定を段ごとの帳面 (SQLite の file) に持ち、 `/deck/calendar` (タブ用) と `/deck/operator/calendar` (画面用) はそこから答えます。
Google の暦は読むだけで、 書きません。 Deck で作った予定は Deck の中にだけ残ります。

### 設定

帳面ごとの暦の鍵の file を `config.json` に書きます。 行の形は [`calendar`](calendar.md) の `default` と同じです (Google の OAuth の形、
scope は `calendar.readonly`)。

```json
"deck_calendars": {
  "personal": { "credentials_file": "~/secrets/google/own-calendar.json" },
  "company": { "credentials_file": "~/secrets/google/work-calendar.json" }
}
```

行の無い帳面は飛ばします。 Google には何も尋ねず、 飛ばした帳面の数だけを log に出します (`deck calendar: books without a key file=N`。
数が変わった時だけ)。 使えない行は無いものとして扱います。 設定は見回りのたびに、 鍵の file は読みのたびに読み直します。

### いつ読むか

| いつ | どれだけの間隔で |
|---|---|
| 平日の 7:00〜23:00 | 30 分ごと |
| 平日の 5:00〜7:00 | 1 回 |
| 土日 | 3 時間ごと |
| 画面を開いた時 | その帳面の前の試みが 10 分以上前なら、 もう 1 回 |

時刻はこの機械のものです。 見回りは backend 自身の loop で動き、 1 分ごとに、 読みの時が来た帳面を読みます。

### 読みの中身

暦の最初の読みは、 今日の 30 日前から 180 日先までの予定を、 繰り返しの予定も 1 つずつの予定に開いて取ります。 Google は同期の印
(sync token) を返し、 次からはその印を送って、 前の読みから変わった物だけを受け取ります (削除された予定も入ります)。 Google が覚えていない印は
HTTP 410 で断られ、 その暦は全件を取り直して、 前に持っていた予定を置き換えます。 全件の最後の読みから 30 日たった暦も取り直すので、 先の範囲は尽きません。
Google は同期の印の隣に `timeMin`・`timeMax`・`orderBy` を置くことを受け付けないので、 範囲を持つのは全件の読みだけです。

予定ごとに頼むのは id・状態・最後の更新・題・始まり・終わり・繰り返しの id だけで、 説明・場所・参加者はこの機械に届きません。 予定や暦の中身は
log に書かず、 読みは件数の 1 行 (`deck calendar: calendars=2 unread=0 full=0 changes=3 ms=210`)、 失敗は種類の 1 行
(`deck calendar: unreachable reason=api_http_500`) を残します。

読めない暦は前の予定を残したまま `unread_calendars` に数え、 ほかの暦は読みます。 鍵が使えない時、 暦の一覧が読めない時、 1 つの暦も読めない時は、
読み全体が失敗です。 持ち主が外した暦は、 予定ごと手放します。

### Deck だけの予定

どの暦にも無い予定 (定例の会議など) は `calendar_service.add_deck_entry` で足します。 題と、 始まりと終わり (offset 付きの時刻、 終日なら日付で、
終わりは最後の日の翌日) を渡します。 Deck だけの予定として印を付け、 読みは上書きも削除もせず、 外の暦へは書きません。 暦の名前は `deck` です。

### 口

`GET /deck/calendar?tab=<tab id>&from=<ISO>&to=<ISO>` と `GET /deck/operator/calendar?session=<tab id>&from=<ISO>&to=<ISO>` は、
タブが使う帳面から [`/calendar/events`](calendar.md#the-endpoint) と同じ形で答えます。

| 状態と code | |
|---|---|
| 400 `calendar_bad_range` | offset の無い時刻、 空の範囲、 62 日より長い範囲 |
| 400 `deck_unknown_tab` | `tab` (画面の口では `session`) が、 この backend のタブではない |
| 404 `deck_unknown_book` | タブが使う帳面が宣言に無い (そのタブの段が帳面を宣言していない) |
| 404 `calendar_not_configured` | 帳面に鍵の file も、 その帳面だけの予定も無い |
| 502 `calendar_unreachable` | 鍵の file がある帳面が、 一度も読めていない (開いた時に読みを試さなかった時も、 試みが 10 分以内だった時も、 見回りの読みだけが失敗している時も同じ) |

開いた時の読みが失敗しても、 前に一度でも読めた帳面は、 持っている予定を出します。

### 表

予定の表は 3 番目の step (`step_003_calendar.py`) が作ります。 `calendar_entries` (予定の id・暦の id・題・始まり・終わり・終日か・繰り返しの id・Google の
最後の更新の時刻・Deck だけの予定か)、 `calendar_syncs` (暦ごとの印・色・最後の読みと最後の全件の読みの時刻・最後の失敗の種類)、
`calendar_book_sync` (帳面の最後の試みと最後の成功の時刻) です。
