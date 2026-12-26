# 子のタブ

タブの中の Claude が、 仕事を渡すために別のタブ (= 子のタブ) を立てる仕組みです。 子のタブは自分の会話を
持つので、 立てたタブ (= 親) の会話が終わっても、 [自動の入れ替え](rollover.md) で起動し直しても回り続けます。
子は終わった時に [タブどうしの連絡](agent-messages.md) で親へ結果を返し、 親が受け取ってから閉じます。

Claude Code の sub-agent に近い使い方ですが、 sub-agent は親の会話の中でしか動けません。 子のタブは画面の
一覧に出る普通のタブなので、 人も中を開いて見られます。

## 立てる口 (= タブの中の Claude が実行する)

```sh
curl -s http://127.0.0.1:8765/sessions/"$PWA_SID"/children \
  -F title='build the parser' -F 'text=<task.txt'
```

| 項目 | 中身 |
|---|---|
| `agent_id` (任意) | 子のタブのエージェント (= `config.json` の `agents` の key)。 省くと、 親のエージェントの `child_agent`。 それも無ければ親と同じエージェント |
| `text` | 子のタブの最初の発話に入る本文 (= 渡す仕事) |
| `title` (任意) | 子のタブの名前。 省くとエージェントの既定の名前 |
| `account` (optional) | The account the child belongs to (a key of `accounts` in `config.json`); `tabs new --account` sends it. Without it, see below. An unknown account is refused with `400` (`child_account_unknown`) and no tab is opened |

port は backend を起動した port に合わせてください。 受け付けると、 立てたタブの記録 (= `GET /sessions` の
1 件と同じ形) に `started` (= 最初の発話を渡せたか) を足して返します。 呼べるのは backend と同じ機械の中から
だけです。

- A child does not take its parent's account. It belongs to the first of these that names one: the account the tier
  forces on its children (`only.child` of the [table of accounts by tier](account-fallback.md#one-account-only-only),
  which overrides the next two), `account` of the request, the account chosen for the children of the parent tab
  (`child_account`), the [table of accounts by tier](account-fallback.md#accounts-by-tier), the default account. The answer
  has `account_override`, a line saying which choice a forced account took the place of (`null` otherwise). While that account is near its
  fallback line the child starts on the fallback. The answer has `account_id` (the account it runs on), and
  `stops_at_once` when that account is at its [hold line](account-hold.md), where the child would stop at its first break
  (`null` otherwise)
- 子のタブの通知は、 立てた時はオフです (= 進みは親への報告で届くため。 画面の ⚙ で入れ直せます)
- 子の記録は `parent_id` に親のタブの id を、 `child` に `true` を持ちます
- タブの id は自動の入れ替えでも変わりません。 子は親のタブの id 宛てに連絡を送れば、 親の今の会話に届きます

## 立てる前に口座を訊く口

```sh
tabs child-account [--account <account>]
curl -s "http://127.0.0.1:8765/sessions/$PWA_SID/child-account?account=<account>"
```

今 `tabs new [--account <account>]` で子を立てたら、 その子がどの口座で走るかを答えます。 タブは立てず、 何も書きません。
口座は立てる口と同じ関数で決めます (= 上の順の本来の口座を決め、 逃げ先の線に掛かっていれば逃げ先)。 子のタブからも
訊けます。

口の答えは `{"account": 走る口座, "home": 本来の口座, "pinned": 固定して立つか, "override": 上書きを言う 1 行か null}` です。 `home` はどれも口座を名指さない時、
`account` はその上に既定の口座も無い時に `null` です。 存在しないタブは `404` (`child_session_unknown_parent`)、 設定に無い
口座は立てる口と同じ `400` (`child_account_unknown`)、 同じ機械の外からは `403` です。

`tabs child-account` は `account` の 1 行だけを標準出力に出します (段が子に口座を強いて、 名指しや親の選びを上書きした時は、 標準エラーに `override` の 1 行を足します)。

| 終了コード | 意味 |
|---|---|
| `0` | 口座の名前を出した |
| `1` | 断られた (= 設定に無い口座、 存在しないタブ、 client のタブの外)。 理由は標準エラーに 1 行 |
| `2` | 引数の形が違う |
| `3` | 口座が分からない (= backend が答えない、 この口の無い backend、 `account` が `null`)。 理由は標準エラーに 1 行 |

## 最初の発話

親のタブから届いた連絡と同じ封筒です ([agent-messages.md](agent-messages.md))。

```
Message from another session, relayed by the client (the operator did not type this):
<agent-message from="<親のタブの名前>" session="<親のタブの id>">
口に渡された本文
</agent-message>
```

エージェントに `launcher: true` を設定している場合は、 この発話が起動ラッパに `--first-message-file` で
渡ります ([config.md](config.md) の `agents`)。

`tabs new` で立てると、 本文の頭に `<child-start>` の塊が付きます。 1 行目が親の階層 (`tier=`) で、 `tabs new` に
`--model <名前>`・`--effort <段>` を付けた時は `model=`・`effort=` の行が続きます。 塊を読むのは起動ラッパで、
どの値を採るかはエージェントの側が決めます (client は値の一覧を持たず、 英数字と `. _ -` の 1 語でない値だけを断ります)。
backend は子を立てる時に塊の `model=`・`effort=` をタブの記録 (`child_settings`) に覚え、 子が
[自動の入れ替え](rollover.md#新しい会話の最初の発話) で起き直す時の封筒に同じ行を書きます。

```
<child-start>
tier=tiers/AP
model=haiku
effort=low
</child-start>

渡す仕事
```

## 起き直した時の最初の発話

子の新しい会話は、 上の最初の発話のほかは、 client の封筒で始まります。 封筒には子の行 (`child=1`・`parent=<親の id>`・
子である事と読む物を言う 1 段落) が入るので、 子は自分を親と取り違えません。

| 始まり方 | 最初の発話 |
|---|---|
| 自動の入れ替え | [入れ替えの封筒](rollover.md#新しい会話の最初の発話) に子の行 |
| ⟳ でやり直した後の発話 (人・別のタブ・client のどれでも) | `<tab-open>` に子の階層と子の行。 届いた発話は次の発話としてそのまま届く |

`<tab-open>` で始まった子は `--model`・`--effort` の選びを持たず、 エージェントの既定で起動します。

## 子のタブだけ起動の仕方を変える

子用のエージェントを別に設定し、 親のエージェントの `child_agent` にその key を書きます。 例えば起動ラッパに
子のタブであることを伝える引数を付けると、 子のタブは軽い起動で始められます。

```json
"agents": {
  "agent_a":     { "cwd": "/path/to/agent_a", "launch_alias": "agent_a", "launcher": true, "child_agent": "agent_a_sub" },
  "agent_a_sub": { "cwd": "/path/to/agent_a", "launch_alias": "agent_a --child", "launcher": true, "display_name": "Sub-agent" }
}
```

子用のエージェントは、 画面の「新しい会話」 の選択には出ません。

子のタブには、 どのエージェントで立っても、 backend が環境変数 `AGENT_CHILD=1` を渡します。 子の側の
`tabs report` はこれで子と知るので、 `child_agent` を設定しなくても報告できます。 子用のエージェントは、
起動の仕方を変えたい時だけ設定します。 エージェントの `env` に `AGENT_CHILD` を書いても、 子でないタブには渡りません。

## 数の上限

1 つのタブが同時に持てる子の数に、既定の上限はありません。仕事の分け方で数を決めます。止まった子は、client の見張りが
親へ知らせます。`config.json` に `child_sessions_max` を正の整数で書くと、その数に届いた時点で子を立てる口が
`409` (`child_session_limit`) で断ります。鍵が無い時と `null` の時は上限なしです。
Children on one account share its usage, so many children opened at once can bring every tab of that account, the
parent among them if it runs there, into the usage limit.
閉じた子は数から外れます。

### 立てる前に、この機械の今を見る (`tabs capacity`)

```sh
tabs capacity                    # 人とエージェントが読む行
tabs capacity --json             # 口 `GET /capacity` の答えに、機械の負荷 (`machine_load`) を足した物
tabs capacity --machine          # 機械の負荷と重い束の行だけ (backend に訊かない)
tabs capacity --machine --json   # その JSON (`machine_load` の中身を、鍵で包まずに出す)
```

子の上限の設定 (書いていなければ「上限なし」) とこのタブの子の数、タブの数 (Claude が動いている・眠り・Claude なし)、
動いている Claude 1 本の実メモリ (`footprint <pid>` が出す値と同じ物理の使用量。中央・最小・最大)、機械のメモリ
(空き・全体・OS のメモリの判定・swap)、空きに中央の Claude があと何本入るか、口座ごとの 5 時間と 7 日の使用量 (口座に無い枠と、 戻った枠は出しません) と
その口座で動いている Claude の数を出します。

2 つ以上の口座が**同じ口座でログインしている**時 (各口座の `.claude.json` の `oauthAccount` が同じ。[口座の逃げ先](account-fallback.md#同じ口座でログインしている口座))、
答えの `same_login` に口座の id の組 (`[["personal", "work"]]`) を入れ、人が読む行には組ごとに `warning: accounts personal and work are logged in to the same account (…)` を足します。
その 2 つの使用量は 1 つの口座の物なので、口座ごとの使用量を足して余裕を見積もらないでください。組が無い時は `same_login` は空の配列です。
起動の時の検査は、この `same_login` を読みます。

直近 7 日に、入れ替えの設定を持つタブで**入れ替えより先に自動の要約が走った**時 ([入れ替え](rollover.md#入れ替えより先に要約が走った時))、
答えの `compacted_first` にその行 (時刻・タブ・要約の前の token・その時の線・頼みの数) を新しい順に入れ、人が読む行には件数と最新の 1 件を `warning: <件数> compaction(s) ran before the rollover's close in 7 days (latest …)` の 1 行で足します。無い時は空の配列で、行は出ません。

ここまでは素の値で、上限の判定はしません。立てるかどうかは、これを読んだエージェントが決めます。機械の負荷の線は設定の
file (`load-line.toml`) が引き、線に対する状態を決めるのは client の[負荷の見張り](load-watch.md) 1 か所です。

#### 機械の負荷と重い束

続けて機械の負荷を出します。`load:` の行は、1・5・15 分の load average、コア数、機械の CPU (コア数で数えた値) とその内訳
(タブが出した負荷 = 全部の process の CPU% の合計からタブの外の束の CPU% の合計を引いて ÷ 100 した値、とタブの外の負荷)、
負荷の線 (コア数 × 設定の `tab_ratio`)、OS のメモリの判定 (数と `normal` / `warning` / `critical`。読めない時は `?` と `UNKNOWN`)、
負荷の見張りが書いた状態 (`under` / `narrow` / `stop`) です。状態の file (`$AGENT_PLATFORM_ROOT/state/platform/load-line.json`)
が無い時と、設定の `stale_minutes` より古い時の状態は `unknown` です。

その後に重い束を 1 行ずつ出します。束は 1 つの process group の process のまとまりで、立てた shell が終わった後も同じ
group に残ります。CPU% の合計が設定の `cpu_percent` 以上の束を、多い順に 10 本まで並べます。1 行は、持ち主
(`tab <名前> (<階層>, <id>, child of <親の id>)`) か `outside the tabs: <program の名前>`、作業場、命令の頭、
process の数と CPU% の合計とメモリ、経過 (一番古い process の物)、タブの束なら親が生きているか
(`parent running` / `orphaned (no parent)`) です。無い時は `heavy bundles 0` の 1 行です。メモリの判定が設定の
`pressure_stop` 以上の時は、メモリの多い順の 10 本を `largest in memory` の下に足します。

束の持ち主は、束の最初の process (group の先頭、居なければ一番古い物) の環境の `PWA_SID`、その祖先の `PWA_SID`、
束のほかの process の `PWA_SID`、の順に引きます。どれでも引けない束は、並べる物に限って作業場 (`lsof`) を読み、
その folder かその上で働くタブが 1 つに決まる時だけ、そのタブを持ち主にします。claude と、claude が動かし続ける子
(MCP のサーバーなど。claude と同じ process group に居る物) は束に入れません。名前と階層は backend が保存している
タブの一覧の file から読み、子の親は環境の `PWA_PARENT_SID`、無ければその一覧の親です。`ps` と `lsof` は文字を UTF-8 で
読むので、日本語の名前の folder や命令もそのまま出ます。

重い束は、打ったタブ (`PWA_SID`) に `tabs list` がそのタブを見せる形で出します。`tabs list` が階層を `別の境界` と伏せる
タブの束は、階層を `別の境界`、名前を一覧の名前の欄と同じ物 (番人が外向きの名前を答えればその名前、無ければ
`(別の境界のタブ)`) にし、作業場と命令の頭を出しません (行では `working folder and command hidden`、`--json` では `cwd` と
`command` が null)。タブの id・process の数・CPU% の合計・メモリ・経過・親が生きているかは、そのまま出します。見えるタブの
束とタブの外の束も、作業場が打ったタブの知らない境界の中に在る時は、作業場と命令の頭を出しません。タブの外の束は、
作業場が読めない時も同じです。打ったタブ自身の束は伏せません。`--machine` (backend に訊かない) と、backend が一覧を
返さない時は伏せるかを決められないので、打ったタブ自身と、その子と親 (`PWA_PARENT_SID`) の束のほかを全部伏せます。

この部分は backend に訊かずに命令の中で測るので、`--machine` は backend が止まっていても出ます。`--json` は
backend の答えに `machine_load` の鍵で足します (`machine` は機械の名前の鍵です)。`--machine --json` は
`machine_load` の中身を、鍵で包まずにそのまま出します。形は負荷の見張りが書く状態の
file と同じ (`at`・`cores`・`load1`・`load5`・`load15`・`pressure`・`outside_load`・`tab_load`・`tab_heavy_bundles`・`top`・`state`)
で、`top` の 1 つは `outside`・`name`・`tier`・`tab`・`parent`・`cwd`・`command`・`processes`・`cpu_percent`・`rss_mb`・`age_seconds`・`orphaned` です。

設定は `$AGENT_PLATFORM_ROOT/manifest/load-line.toml` に、機械ごとの `$AGENT_PLATFORM_ROOT/config/platform/load-line.toml`
を鍵ごとに重ねて読みます。どちらも無い時は既定の値で、`load:` の行に `the defaults: no load-line.toml` と出ます。
本物の機械に負荷を掛けずに値を差し替えて試す時は、環境変数 `CPC_LOAD_SAMPLE_FILE` に測りの JSON の file を指します
(形は `backend/machine_load/machine_sample.py` の説明にあります)。
口はこの機械の program だけが使え、`tailscale serve` を通った要求は `403` (`capacity_local_only`) で断ります。

子のタブの端末には、親のタブの id が環境変数 `PWA_PARENT_SID` で入ります (エージェントの設定の `env` では上書き
できません)。子が立てた process は、子の shell が終わった後もこれを持つので、一覧はその束の親を引けます。

#### 画面の機械の負荷の帯 (`GET /machine-load`)

機械が負荷の線の上に居る間 (状態が `narrow` か `stop` の間) だけ、画面の上の状態の行のすぐ下に帯が 1 本出ます。
置き場と色はストレージの警告の帯と同じで、`narrow` は橙、`stop` は赤です。帯は小さな 1 行 (高さ 20px ほど) で、
絵 (⚠ / ⛔)・状態の短い語 (`narrow` は「制限」= 重い流しは 1 本ずつ、`stop` は「停止」= 新しい重い流しは止まる。意味は帯に触れた時の説明に出ます)・
機械の CPU (タブとタブの外の合計をコア数で数えた値) と線 (`負荷 6.5 / 線 6.0`) だけを出し、収まらない時は折り返さず `…` で切ります。
重い束の一覧は畳んで始まります。帯の右端の ▸ を含む帯全体を押すと、帯のすぐ下に多い順に 3 本まで、持ち主 (タブの名前か
`タブの外: <program の名前>`)・CPU%・経過が開き、もう一度押すと畳みます (開け閉めは覚えません)。束が無い時は押せず、▸ も出ません。
`under` と `unknown` では何も出ません。

画面は、前に出た時に 1 回と、前に出ている間 1 分に 1 回、`GET /machine-load` を読みます。負荷の見張りが状態の file を
1 分に 1 回書くので、それより速くは読みません。隠れている間は読まず、読めなかった時は前の答えのまま出します。

口は負荷の見張りが書いた状態の file を、書かれたままの形で返し、線 (`line` = コア数 × 設定の `tab_ratio`、CPU をコア数で数えた値) を足します。
file が無い・読めない・知らない状態を持つ・設定の `stale_minutes` より古い時は `{"state": "unknown"}` だけを返します。
口は何も測らず、file も書きません。file を書くのは負荷の見張りだけです。状態の file はどのタブの hook も読むので、
境界の中のタブの束を伏せて書かれています ([負荷の見張り](load-watch.md#状態-b))。画面は操作者の物なので、口はその束の
タブの名前と階層を backend のタブの表から引き直して返します。作業場と命令の頭は file に無いので null のままです。

## 閉じる

普通のタブと同じ `DELETE /sessions/<子のタブの id>` です。 画面の一覧の ⋯ からも閉じられます。

子のタブは自分のトップページを持ちません。 子の説明のページは親のタブのページの木へ書き、 子の 📋 の頭のリンクは親の
トップページを指します。

閉じると、 client がその子のために書いた物も一緒に片付きます。 片付くのは、 メモ (= `pages/<子の id>/memo.md`)、 前の版が
雛形から作ったまま手の入っていないトップページ、 それで空になった folder です。 子が自分で書いた説明のページは残ります。 子の
階層の folder と親の階層の folder の両方を見ます。

手の入っていないトップページかどうかは、 file の中身だけで決めます。 前の版の client がトップページを書いた時の中身の指紋を
子のタブの記録 (= `top_page_sha`) に残してあり、 ページの今の中身がその指紋と同じなら、 立てた後に雛形が新しく
なっていても片付けます。 目次の部品を読む 1 行だけが足されたページも、 その行を除いて比べるので同じです。 指紋を持たない
子と、 指紋が合わない時は、 今の雛形で埋めた中身との比較になります。

閉じた子が立てた重い束 (CPU% の合計が設定の `cpu_percent` 以上) が閉じた後も走っていれば、client は 2 秒後に機械を測り、
その一覧を親のタブへ 1 通 `<child-bundles-left … event="closed">` で送ります。束が無ければ何も送りません。宛先は
[負荷の見張り](load-watch.md#閉じた子と眠った子が残した束) のとおりです。

## 題を替える

渡した仕事が変わった子は、親のタブから `tabs rename <子のタブの id> <題>` で題を替えます。替えられるのは自分の子だけです。
開いている画面の一覧にも、そのまま出ます。口は `POST /sessions/<親のタブの id>/children/<子のタブの id>/title` (form の `title`) です。

## backend が答えない間の報告

`tabs report done` と `tabs report stuck` は、 backend から答えが来なかった時 (= 止まっている・起動し直している) に、 報告を失敗にせず、
data の folder の `cli_spool/` に預けて終了コード 0 で返ります。 親のタブの id は、 backend が答えない間は環境変数 `PWA_PARENT_SID`、
無ければメモの `- 親のタブ:` の行から取ります。 メモの状態は報告の値に書き換わったままで、 backend が戻ると、 起動の 30 秒後と
30 秒ごとの見回りが親へ届けます。 断られた時と 72 時間を越えた時は、 預けを消し、 子と親へ `<cli-spool event="refused">` か
`<cli-spool event="expired">` の知らせを送り、 メモの状態 (= 報告の値のままの時だけ) を報告の前の値へ戻します。 預けの全体は
[agent-messages.md](agent-messages.md#backend-が答えない間に打った時-預けと届け直し) にあります。

## 眠らせる

`tabs report done` で報告した子は、エージェントに `sleep` の設定があれば、答えを書き終えて 5 分たつと見回りが
眠らせます ([報告を終えた子](sleep.md#報告を終えた子))。続きの仕事を送れば同じ会話で起きます。それより早く眠らせたい時は、
親のタブから `tabs sleep <子のタブの id>` を打ちます。その子の Claude が終わってメモリが空き、連絡が届くと同じ会話で起きます。
口は `POST /sessions/<親のタブの id>/children/<子のタブの id>/sleep` です。条件と待ち方は
[静かなタブの眠り](sleep.md#親が子のタブを眠らせる) にあります。眠った子も子の数に入ります。
眠った子 (見回りが眠らせた子も) が重い束を残していれば、閉じた時と同じに一覧が親へ 1 通届きます (`event="asleep"`)。

## 子の一覧 (`tabs children`)

親のタブから `tabs children` を打つと、 そのタブが立てた子が 1 行ずつ出ます。

```
ses_a1b2  作業中  入力待ち  build the parser  ← 報告なしで止まっている
ses_c3d4  完了   Claude なし  fix the header
```

| 欄 | 中身 |
|---|---|
| 1 | 子のタブの id |
| 2 | 子のメモ (= `pages/<子の id>/memo.md`) の状態の行。 `作業中` / `完了` / `詰まり`。 `tabs report` が書き換え、 報告した子へ親の連絡が届くと backend が `作業中` に戻す (= 次の仕事を持っている)。 仕事を渡さない連絡 (= 受け取りの知らせなど) は `tabs send <子> <file> --no-work` で送り、 メモはそのまま。 自動の入れ替えは状態の行を変えない (= `詰まり` の子は起き直した後も `詰まり`) |
| 3 | 子の Claude が今していること。 下の表の 5 つの語 |
| 4 | 子の題 |
| 5 | メモが `作業中` のまま Claude が `入力待ち` の子にだけ付く `← 報告なしで止まっている` (= 下の止まった子の見回りと同じ判定) |

| 第 3 欄 | 意味 |
|---|---|
| `作業中` | Claude が答えている途中 |
| `裏の仕事待ち` | Claude は答えていないが、 区切りでもない。 裏のコマンド (`run_in_background` など) の終わり、 起こす予約、 定期の予約、 道具の結果を待っている。 待っている物が終われば Claude が自分で続ける |
| `入力待ち` | Claude は動いていて、 区切りに居る (= 待っている物が無く、 次の発話を待っている) |
| `眠り` | [眠らせた](sleep.md) 子。 連絡が届くと同じ会話で起きる |
| `Claude なし` | Claude が動いていない |

`tabs children --summary` は 1 行です (`children: 2 (作業中 1 / 完了 1 / 詰まり 0 / 静か 1)`)。 最後の `静か` は、 5 欄目の
印が付いた子の数です。

第 3 欄と第 5 欄は、 backend が今その子を区切りと見るか (= `GET /sessions/{親}/children`。 止まった子の見回りと同じ判定)
で決まります。 backend から答えが取れない時は、 答えていない Claude を `裏の仕事待ち` として出し、 印を付けません
(= 止まったと言い切れないため)。

## 止まった子の見回り

子が報告しないまま止まると、 親は気づけません。 上限で止まった子も、 返事を書き終えて入力待ちになった子も、 親の会話には
何も届きません。 client は 1 分ごと (= [自動の入れ替え](rollover.md) と同じ間隔) に子のタブを見回り、
**報告せずに止まった子があれば、 親のタブへ連絡を 1 通**送ります。 設定はありません。

見回りが対象にする子は、 メモの状態が `作業中` で、 眠っておらず、 親のタブが残っている子です。 そのうえで、 次の全部が
**続けて 2 回の見回り**で、 子の会話の記録の同じ最後の行のまま見えた時に送ります。

- Claude が動いている
- 答えの途中・裏で走るコマンド・道具の結果待ち・起こす予約・定期の予約・声の通話・入れ替えのどれも無い
  (= [眠りの判定](sleep.md) を親が手で頼んだ時と同じ。 上限の止まりがそう見せる物は除く)
- 会話が API の一時の誤りで終わった子のうち、 [API の誤りで切れたターンの続き](error-resume.md) が続けさせている子と、
  諦めて親へ知らせ済みの子ではない

送る連絡は、 [上限が戻った時の続き](limit-resume.md) などと同じく client が書いた物で、 1 行目は
`Sent by the client (the operator did not type this):` です (= 操作者の発話と区別できる行)。 本文は英語の決まった形です。

```
Sent by the client (the operator did not type this):
<child-stopped child="ses_a1b2" title="build the parser" reason="idle">
This child is waiting for input and has not reported. …
</child-stopped>
```

| `reason` | いつ | 本文 |
|---|---|---|
| `limit` | 会話の記録に上限の止まり、 または Claude Code がまだ果たしていない続きの予約がある | 上限が戻ると続けさせられる (Claude Code 自身か、 子の Claude を起動し直した後なら client。 [上限が戻った時の続き](limit-resume.md#止まったタブ)) ので、 止まったままの時だけ手を出す |
| `api_error` | API の一時の誤りでターンが終わり、 client の続けての連絡でも動かなかった ([API の誤りで切れたターンの続き](error-resume.md#諦めた時)。 送るのはその仕組みで、 見回りではない) | API が答えるようになってから続けての連絡を送るか、 閉じる |
| `permission` | 子が承認の窓 ([permission-window.md](permission-window.md)) で 5 分以上、 答えを待っている。 答えの途中なので上の止まりには数えず、 窓ごとに 1 通 | 窓は画面に出ているので、 そこで答えるか、 子の会話の終わりで何を訊いているかを読む |
| `idle` | それ以外 | 報告せずに入力待ちで止まっている。 会話の終わりを読み、 連絡を送るか閉じる |

同じ止まりには 1 通です。 止まりの印は子の会話の記録の最後の行の時刻で、 子のタブの定義の `stop_told_at`
([data-schemas.md](data-schemas.md)) に残すので、 backend を再起動しても繰り返しません。 子がまた動いて止まれば、
最後の行の時刻が進むので、 新しい止まりとして 1 通送ります。 連絡が届かなかった時は印を戻し、 次の見回りで送り直します。

送るたびに backend の log に 1 行出ます。

```
child watch: session=ses_a1b2 parent=ses_parent reason=idle sent=True
```

## 消費の線を越えた子の見回り

子が使いすぎても、 親は気づけません。 client は止まりの見回りと同じ 1 分ごとの見回りで、 子のタブの消費を数え、
**線を越えた子があれば、 親のタブへ連絡を 1 通**送ります。

- 対象は、 子 (`child` が真) で、 親のタブが残っている子です。 メモの状態と眠りは問いません。 フォーク (= 元の会話の行を写すので数えると誤報になる) と、 親が先に閉じた子は見ません
- 消費は、 その子の全部の会話の記録 (= 今の会話と、 入れ替えで終わった会話) の答えの金額 (USD) です。 同じ答えを 2 つの記録が持っていても 1 回で、 値段の無い答えは外して数えます (外した数は log に出ます)。 単価の表に無い model を[同じ系統の版の単価](config.md)で数えた時は、 連絡の本文にその model と使った単価の model が出ます。 [Deck の実績](deck.md) が数える記録と同じ集め方です
- 割合は、 その金額を、 子の家の口座 (= フォールバックで別の口座へ移っていても元の口座。 口座を持たない子は既定の口座) の 7 日枠の 1% の金額 (`usage_yardstick`) で割った値です。 物差しが読めない口座の子は、 推測で埋めず、 送りません (log に理由が 1 行出ます)
- 知らせる段 k は倍々で、 **線 × 2^(k-1)** です。 線が 1 なら 1%・2%・4%・8% …。 越えた一番大きい段が、 知らせた段より大きければ 1 通送ります。 一度に 2 段を越えた子には、 後の段で 1 通です。 同じ見回りで同じ親の子が何体も越えたら、 子ごとに 1 通です
- 線は `config.json` の `child_usage_line_pct` (7 日枠に対する %、 書かない時は 1、 `0` は見ない。 設定の画面にも欄があります。 [設定 file](config.md)) です

送る連絡は client が書いた物で、 1 行目は止まった子の連絡と同じです。

```
Sent by the client (the operator did not type this):
<child-usage child="ses_a1b2" title="build the parser" used_pct="1.04" line_pct="1" step="1">
This child has used as much as 1.04% of one 7-day window of its account, past the line of 1% (step 1; the next notice is at 2%). …
</child-usage>
```

親の Claude は、 子の会話の終わりを読んで、 そのまま続けさせるか、 仕事を絞るか、 止めるかを決めます。 画面では「子のタブの消費が線を越えました」の 1 行の知らせで出ます。

知らせた段は子のタブの定義の `usage_told_step` ([data-schemas.md](data-schemas.md)) に、 送る前に書くので、 backend を再起動しても同じ段は繰り返しません。 連絡が届かなかった時は段を戻し、 次の見回りで送り直します。 記録は、 前に読んだ所から後だけを読み (= 変わっていない記録は開きません)、 再起動の後は 1 回だけ全部を読みます。 読めない byte のある行は、 その 1 行だけが数えられません。

送るたびに backend の log に 1 行出ます。

```
child usage: session=ses_a1b2 parent=ses_parent used_pct=1.0412 line_pct=1 step=1 unpriced=0 sent=True
```

## 画面の一覧

子のタブは、 フォークのタブと同じように親の直下に字下げして並び、 名前の前に `↳` が付きます (= フォークは `⑂`)。
下にタブを持つ行は畳んだ形で始まります。 左の `▸` を押すとその下が開き、 `▾` で畳みます。 畳んだ行には
隠れているタブの数と、 自分と隠れたタブのうち一番急ぐ印 (= 質問待ち・処理中・未読の順) が出ます。
開いたかどうかは窓ごとに覚え、 同じ端末のほかの窓で開け閉めしても、 この窓の形は変わりません (= 再読み込みしても残ります)。 新しい窓は、 その端末で最後に開け閉めした形から始まります。 一覧の folder も同じで、 エージェントの段だけが開いて始まり、
その下の folder (= 階層の folder と `list_folder` の folder) は畳んだ形で始まります。
階層の folder は、 タブの階層の path の段ごとに入れ子で並び (= `tiers/<A>/tiers/<B>` のタブは `<A>` の中の `<B>`)、
タブは自分の階層の folder に入ります。

その階層のために置いたタブ (= `tier_tab` がその folder の階層で、 子でもフォークでもないタブ) が folder の中に在る時は、
見出しの行を出さず、 そのタブの行が見出しを兼ねます。 その行の畳みは 3 つで、 互いに独立しています。 左の `▾` / `▸` は
同じ階層のほかのタブと下の階層の folder の畳みで (= 畳みの鍵は folder の鍵)、 畳むと隠れたタブの数と一番急ぐ印が出ます。
名前のすぐ右の `⑂N` はそのタブのフォークだけ、 `↳N` はそのタブの子のタブだけの畳みです (= N は直下の数。 無い方は出ません)。
`⑂N` と `↳N` は folder を畳んでいる時も出ていて、 押せばそれだけが開きます。 どちらも畳んだ形で始まり、 窓ごとに覚えます。
フォークの下の子や子の下のフォークは、 直下のフォークか子と一緒に開け閉めします。 名前を押すとタブが開きます。 並びは、
そのタブのフォークと子のタブ (= 着地の順)、 同じ階層のほかのタブ、 下の階層の folder の順です。 folder の中にそのタブとそのフォーク・子だけが在る時は `▾` を出しません。 階層のタブが無い folder (= エージェント・`list_folder`・「その他」・まだタブを置いて
いない階層) は、 今までどおり見出しの行です。 重ねて開く一覧は、 幅 600px 以下の画面では幅いっぱいに開きます (= 閉じるのは右上の
`×`)。

### folder の中の並び

どの folder の中も同じ決まりで並びます (= エージェントの folder・階層の folder・`list_folder` の folder・
「その他」とその中の folder)。 folder どうしの順と、 タブの後に名前の順で並ぶ下の folder は変わりません。

- 上に**留めた**タブが先で、 操作者が並べた順です
- 残りは**最後に着地した順**で、 新しいタブが上です。 着地は、 そのタブの返事が出終わった時 (= タブどうしの連絡で
  始まった返事も数えます) と、 操作者がそのタブへ送った時です。 キャッシュを温めるだけの文とその返事は数えません。
  まだ着地していないタブは、 作った時刻で並びます
- 子とフォークは親の直下のままで、 親は自分と子孫のうち一番新しい着地の時刻で並びます。 子どうしの順は変わりません
- 着地した時に並びが変わります。 指が一覧に載っている間とスクロール中は並びを変えず、 離して (= 止まって) 1 秒後に
  まとめて反映します。 留める操作の結果はすぐに出ます

タブの ⋯ の「上に留める」で、 そのタブを folder の一番上に留めます。 留めたタブの ⋯ には「1 つ上へ」「1 つ下へ」
「留めを外す」が出て、 行の左端に細い縦線が付きます (= 口座の 📌 とは別の印です)。 留められるのは、 親のタブ
(= 親子の線の一番上) だけです。 留めの位置は folder ごとに、 この機械の状態の置き場の `list_pins.json` に保存され
(= [data-schemas.md](data-schemas.md) の `list_pins.json`)、 backend を再起動しても残ります。 機械ごとに別なので、
機械ごとに別々に留められます。 一覧の口 `GET /sessions` は各タブに `landed_at` (= 最後に着地した時刻) と
`pin` (= 留めた位置。 0 が一番上、 留めていなければ null) を返し、 並べるのは画面です。
`tabs list` の並びは変わりません。

### 「その他」の段

操作者が使わないタブは、 一覧の一番下 (= 全部のエージェントの folder の後) の folder「その他」にまとまります。

- 「その他」は畳んだ形で始まります。 開いたかどうかは、 ほかの folder と同じく窓ごとに覚えます。 畳んでいる間は、
  中のタブの数と一番急ぐ印が出ます。 中に 1 本も無ければ、 行は出ません
- 中は上と同じ folder の木 (= エージェントの folder と、 その下の folder) です。 開け閉めは上の folder とは別に覚えます
- 何もしなくても「その他」に入るのは、 [API のタブ](api-tabs.md) と、 [program が問う用のエージェント](ask.md)
  (= `ask` が `true` で、 どのエージェントの `child_agent` にも名指されていない物) のタブです
- タブの ⋯ の「その他へ」「上へ戻す」で、 タブごとに移せます。 選んだ方はタブと一緒に保存され
  (= [data-schemas.md](data-schemas.md) の `list_in_other`)、 上の既定より先に効き、 ほかの端末の一覧にも出ます。
  API のタブは ⋯ が無いので、 「その他」のままです
- 親の下に並ぶ子とフォークは、 親子の線の一番上のタブと同じ所に入ります。 子とフォークの ⋯ に移す項目はありません。
  親のタブを消すと、 残った子はそのタブ自身の決まりで入る所が決まります

## 届ける前に検査する (任意)

[タブどうしの連絡](agent-messages.md) に検査 (= `agent_message_check`) を設定している場合は、 立てる口に
渡された本文にも同じ検査が掛かります。 子は親の仕事の続きとして扱い、 宛先 (= `{session}`) には親の今の
会話の id が渡ります。 親の会話の記録が見つからない時だけ、 どの会話の id でもない `child:<親のタブの id>`
(= 何も読んでいない相手) が渡ります。 検査が通らなかった時は、 タブを立てません。

子を親と違う作業ディレクトリで動かす場合は、 親が読めて子が読めない物が本文に入らないよう、 起動する側で
確かめてください (= 検査は、 子が親と同じ物を読める前提で通します)。

## 立たない時

| 見えること | 原因 |
|---|---|
| 口が `child_session_unknown_parent` を返す | その id の親のタブが無い |
| 口が `invalid_agent_id` を返す | `agent_id` か、 親のエージェントの `child_agent` が `agents` に無い |
| 口が `child_session_empty` を返す | 本文が空 |
| 口が `child_session_limit` を返す | `child_sessions_max` に書いた数に親の子が届いている。 終わった子を閉じるか、 その鍵を消して上限をなくす |
| 口が `child_session_local_only` を返す | 別の機械から呼ばれた |
| 口が `agent_message_refused` を返す | 検査が本文を通さなかった。 理由が `reason` に入っている |
| `started` が `false` | タブは立ったが、 最初の発話を渡せなかった。 子のタブを開いて発話を送ると、 それが最初の発話として会話が始まる |
