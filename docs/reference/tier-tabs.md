# 階層のタブ

エージェントの folder が持つ階層 (= エージェントそのもの・プロジェクト・サブプロジェクト) ごとに、 backend が
タブを 1 つずつ一覧に置く仕組みです。 置いたタブで話し始めると、 Claude はそのタブの階層で起動します。
新しい機械や新しい場所で client を建てた時も、 階層の folder を足した時も、 タブを開いて最初に階層の名前を
打つ手間がありません。

## 入れ方

`config.json` のエージェントに `tier_tabs: true` を書きます。 起動の仕方を最初の発話から決める起動ラッパ
(= `launcher: true` と `launch_alias`) と、 エージェントの folder (= `cwd`) が要ります。

```json
"agents": {
  "agent_a": {
    "cwd": "/path/to/agents/main",
    "launch_alias": "main",
    "launcher": true,
    "tier_tabs": true
  }
}
```

## どの階層にタブが置かれるか

階層は `cwd` の folder から読みます。 folder の形は `tiers/<A>/tiers/<B>/…` (= どの段も同じ `tiers`) です。

| 階層 | folder | タブの名前 |
|---|---|---|
| `normal` | `cwd` そのもの | エージェントの `display_name` |
| `tiers/<A>` | `cwd/tiers/<A>/` | `<A>` |
| `tiers/<A>/tiers/<B>` | `cwd/tiers/<A>/tiers/<B>/` | `<B>` |
| `tiers/<A>/tiers/<B>/tiers/<C>` | `cwd/tiers/<A>/tiers/<B>/tiers/<C>/` | `<C>` |

タブの名前は、 一番下の段の folder の名前だけです。 一覧は階層の folder の下にタブを並べるので、 上の段の名前は
繰り返しません。 下の段は何段でも階層です。 名前が `_` か `.` で始まる folder は階層ではありません (= `_archive` など)。 git が
無視する folder も階層です。

A placed tab belongs to the account the [table of accounts by tier](account-fallback.md#accounts-by-tier) names for its
tier. Where the table names none, it takes the account of the nearest tier above it that has a tab, and the default
account when no tier above has one.

- backend は起動の 90 秒後に 1 回目を見て、 その後は 60 秒ごとに見ます。 1 回目を待つのは、 動いているタブの
  階層を backend が知るまでの間です
- まだタブを置いたことの無い階層にだけ、 タブを置きます。 置いた階層は `tier_tabs.json` (= 運用 state の
  `data/`) に残ります。 置くのは `tier_tabs: true` のエージェントだけです
- 初めて見た時に、 その階層のタブが既にある (= 人が開いたタブ) なら、 新しく置かずに記録だけします。 記録は
  起動ラッパを持つ (= `launcher: true` と `launch_alias` と `cwd`) エージェントの全部で行い、 `tier_tabs` を入れて
  いないエージェントでも、 60 秒ごとの回で、 タブの在る階層が記録に入ります。 タブの無い階層は、 置かず、 記録もしません
- 60 秒ごとの回は、 名前も見ます。 昔の版の名前 (= 上の段の名前を `・` でつないだ形。 `<A>・<B>`) のままのタブは、
  一番下の段の folder の名前に付け替えます。 人が付けた名前と、 子のタブの名前は変えません
- **人が閉じたタブは、 もう置きません**。 戻す時は `tabs open <階層>` を使います (= 下の「1 つだけ置き直す」)
- **＋で立てたタブも、 階層が分かった時に印 (`tier_tab`) を持ちます**。 人が立てて階層で働き始めたタブは、 backend がその階層を知った時 (= `AGENT_TIER` を読んだ時) に印を付けます。 付けるのは、 子のタブでもフォークでもなく、 印がまだ無く、 その階層が `normal` 以外でそのエージェントの folder に在り、 同じエージェントの別のタブがその階層の印を持っていない時だけです (= 1 つの階層の主は 1 本)。 起動の 90 秒後の 1 回目の前に、 今ある記録も同じ決まりで 1 回揃えます (= 印の主が居ない階層は、 その階層で働く一番古いタブに印。 log は `tier tab records settled marked=N reparented=M`)
- **閉じたタブのフォークは、 閉じたタブの親の下へ付け替えます** (= 閉じたタブが一番上なら一番上へ)。 閉じたタブが階層の印を持ち、 同じ階層で働くフォークが居れば、 一番古いそのフォークへ印を移します。 子のタブの `parent_id` は変えません (= 子の見張りと親への知らせが読みます)
- 置いたタブは普通のタブです (= 子のタブではありません)。 一覧では、 その階層の folder の見出しの行の代わりに、 そのタブの行が並びます (= 並びは `child-sessions.md` の「画面の一覧」)

## 話し始めた時

置いたタブでは、 最初の発話が届くまで Claude は動いていません。 最初の発話 (= 人の送信か、 別のタブからの
[連絡](agent-messages.md)) が届くと、 backend は次の封筒で Claude を起動し、 Claude が入力を受け取れるように
なってから、 届いた発話をそのまま次の発話として渡します。

```
Tab opened by the client for its tier (the operator did not type this):
<tab-open>
tier=tiers/<A>/tiers/<B>
</tab-open>
```

- 1 行目は固定です。 起動ラッパは `<tab-open>` の塊の `tier=` の行から階層を読み、 その階層で Claude を
  起動します ([自動の入れ替え](rollover.md) の `<session-rollover phase="start">` と、
  [子のタブ](child-sessions.md) の `<child-start>` と同じ形です)
- 届いた発話は封筒に混ぜずに、 別の発話として渡します。 人の送信は人の発話のまま記録に残ります
- [子のタブ](child-sessions.md#起き直した時の最初の発話) の封筒は、 `tier=` の後ろに子の行も持ちます
- 会話を終えた後 (= セッション終了) の次の発話も、 同じように封筒で起動します。 自動の入れ替えの発話は
  自分で階層を運ぶので、 封筒を付けずにそのまま起動します
- 端末の入力を読む外の道具は、 この 1 行目で始まる発話を人の発話から外してください。 タブどうしの連絡と
  自動の入れ替えの 1 行目と同じ扱いです。 画面は、 この発話を「階層のタブとして起動」 の吹き出しで出します

Claude がまだ動いていない置いたタブも、 `tabs list` に「未起動」 の状態で並び、 `tabs send` で連絡を
送れます (= 置いたタブ以外も同じです。 [連絡](agent-messages.md#claude-が動いていないタブへ送った時))。 連絡の検査 (= `agent_message_check`) は、 まだ何も読んでいない会話を宛先として通します。

## 1 つだけ置き直す

閉じた階層のタブを戻す時は、 そのエージェントのタブの中で次を打ちます。

```sh
tabs open tiers/<A>
```

`tabs` は `POST /tier-tabs` を呼びます。

| 項目 | 中身 |
|---|---|
| `agent_dir` | エージェントの folder (= どれか 1 つのエージェントの `cwd`。 ほかのエージェントの `child_agent` に名指されたエージェントは数えません) |
| `tier` | `normal` / `tiers/<A>/tiers/<B>` (= 下の段は何段でも続く。 そのエージェントに folder がある階層) |

受け付けると、 置いたタブの記録 (= `GET /sessions` の 1 件と同じ形。 `tier_tab` に階層) を返します。 呼べるのは
backend と同じ機械の中からだけです。 `tier_tabs` を入れていないエージェントでも使えます。

| 断る時 | code |
|---|---|
| 別の機械から呼ばれた | `403 tier_tab_local_only` |
| `agent_dir` のエージェントが設定に無い (= 無いか、 2 つ以上ある) | `400 tier_tab_unknown_agent` |
| その階層の folder が無い | `400 tier_tab_unknown_tier` |
| その階層のタブが既にある | `409 tier_tab_exists` |

## 階層の folder を改名する (`cpc retier`)

エージェントの階層の folder を改名すると、 client はタブの階層を古い path のまま持っているので、 タブと階層の
結び付きが切れます。 `cpc retier` は、 古い頭と新しい頭の対応の file 1 本で、 client が持つ階層を一度に付け替えます。

```sh
cpc retier --agent-dir <エージェントの folder> --map <対応の file> --dry-run            # 変わる物の数を見る
cpc retier --agent-dir <エージェントの folder> --map <対応の file> --deck-only --dry-run  # folder を改名した後に、 Deck の帳面だけを見る
cpc retier --agent-dir <エージェントの folder> --map <対応の file> -- <folder を移す命令> …  # 止めて、 移して、 書いて、 起こす
```

| 引数 | 意味 |
|---|---|
| `--agent-dir` | エージェントの folder (= 設定の `agents.<id>.cwd`)。 同じ folder を使う子のエージェントも一緒に移ります |
| `--map` | 対応の file |
| `--dry-run` | 変わる物の数を出すだけです。 backend を止めず、 移す命令も流さず、 何も書きません |
| `--deck-only` | Deck の帳面だけを書き換えます。 folder を改名し終えた後に、 Deck の持ち主・担当・常設の行だけを直す時に使います (= ほかの置き場には触らず、 `--` の移す命令とは一緒に使えません)。 backend を止める決まりは同じです |
| `--stopped` | 呼び手が backend を止めている時。 止めることも起こすこともしません。 backend の port が答えると、 何も書かずに断ります |
| `--label` | backend の LaunchAgent の名前。 既定は、 `~/Library/LaunchAgents/` のうち、 この checkout を `WorkingDirectory` にして `backend.main:app` を起こす 1 本です。 0 本か 2 本以上なら、 この引数を求めて断ります |
| `-- <命令>` | folder を移す命令。 backend を止めた後、 状態を書き換える前に流します。 失敗したら状態は書きません |

### 対応の file

1 行に `<古い頭> <新しい頭>` を空白で区切って書きます。 `#` で始まる行と空行は読みません。

```
projects/org-a                    tiers/org-a
projects/org-a/subprojects/unit-b tiers/org-a/tiers/unit-b
```

- 階層が古い頭と同じか、 `<古い頭>/` で始まる時に、 頭を差し替えます。 一番長い古い頭が勝ちます
- どの古い頭にも当たらない階層は変えません。 2 回打っても、 2 回目は 0 件です
- 新しい頭が古い頭に当たる表 (= 打つたびに動き続ける表) と、 同じ古い頭が 2 回ある表は断ります

### 順番

backend は状態を持っていて書き戻すので、 書き換える間は止めます。

1. `launchctl bootout` で止め、 launchd が忘れるまで待ちます (60 秒まで)
2. port が答えないことを確かめます
3. `--` の後の命令を流します
4. 変える file の控えを取ります
5. 書き換えます。 途中で失敗したら、 控えから戻します
6. `launchctl bootstrap` で起こします。 **1〜5 のどこで断っても失敗しても、 必ず起こします**

タブの Claude は tmux の中で動いているので、 backend を止めても落ちません。 タブの中からこの命令を打てます。

### 書き換える物

| 置き場 | 欄 |
|---|---|
| 状態の `session_meta.json` | そのエージェントのタブの `tier` と `tier_tab` |
| 状態の `tier_tabs.json` | そのエージェントがタブを置いたことのある階層 |
| Deck の帳面 (= 宣言の file が指す SQLite) | `items` の `owner` と `assignee` (= `<エージェントの id>:<階層>` の形で、 そのエージェントの行で階層が移る物だけ)。 まだ配っていない知らせの宛先 (`pending_notices.to_party`) も同じ形で移ります。 常設の行 (= 単発の用事と判断待ちの project と判断待ちの task) は、 鍵 (`permanent_key`、 鍵の元のタブの名前でできています) を、 新しい階層のタブの名前へ付け替えます (= 題と成果物はタブの名前を含まないので動かしません)。 行の本文・頼みの原文と、 追記だけの記録 (`events`) は変えません |
| `tickets/<id>.jsonl` (境界の外と、 エージェントの folder の下の境界の `tickets/`) | 各行の `tier`。 そのエージェントのタブの行と、 この機械が知らないタブ (= 閉じたタブ・別の機械のタブ) の行 |
| 票の置き場の `index.json` | 移った境界の `tickets/` の置き場の鍵 (`place_key`。 folder の path の hash) |
| `page-store/<hash>.json` | 移ったページの保存箱の file 名 (= ページの path の hash) |
| 設定の `tier_accounts.tiers` | 行の鍵 (= 階層の path の hash で作る印。 [`tier_accounts`](config.md#tier_accounts-optional)) |
| 設定の `extensions[].urls.tiers` | 行の鍵 (= 同じ印。 [拡張の宛先](extension-urls.md)) |
| 設定の `calendar.tiers` | 行の鍵 (= 同じ印。 [カレンダー](calendar.md)) |
| 設定の `agents.<id>.tiers` | そのエージェントの行の鍵 (= 階層の path) |
| 設定の `page_origin.folders` | エージェントの folder の中の folder を名指す行 |
| `favorites.txt` | エージェントの folder の中の path の行 |

- 印からは階層の path を引けないので、 状態と folder から分かる階層の印を作って突き合わせます。 どれにも当たらない
  印はそのまま残し、 本数を出します
- 同じ階層をほかのエージェントも持つ時は、 印の行を消さずに、 新しい印の行を写して足します
- 新しい鍵に別の値がもう在る行は変えず、 件数を出します
- 票の本文や題、 メモなど、 人やエージェントが書いた文は変えません
- `page_origin.folders` の `*` を含む行 (= `*/projects/**/pages` の形) は書き換えません。 移した後に配られなくなる
  ページがあれば本数を出すので、 新しい形の行を手で足します

### Deck の常設の行を畳む

新しい階層のタブが retier より先に起きると、 新しい名前の常設の行 (= 鍵が新しい名前の組) が作られて、 古い名前の組と
二重になります。 付け替える先の鍵を持つ行が既に在る時は、 古い行を付け替えずに畳みます。

- 古い行の子の行を、 新しい鍵の行の下へ、 元の順のまま後ろに足して移します。 古い行へ付いていた線・ラベル・配っていない知らせも
  新しい行へ移し、 古い行を消します。 project を畳む時は、 その下の判断待ちの task も同じに畳みます
- 畳むのは常設の行だけです。 ふつうの行はこれまでどおり持ち主・担当だけを付け替えます
- 畳んだ行の記録 (`events`) は追記だけなので残り、 消した行の番号を指したままになります
- `--dry-run` は、 付け替える行の数と畳む常設の行の数に加えて、 畳む行を `Deck で畳む常設の行: <帳面> #<古い番号> → #<入った先の番号>` の形で 1 本ずつ出します
- 古い名前は、 対応の file の古い頭 (と、 状態が名指す階層) から作ります。 持ち主・担当が先に手で直されていて鍵だけが古い名前の組も、 同じに畳みます

```sh
cpc retier --agent-dir <エージェントの folder> --map <対応の file> --deck-only --dry-run   # 見るだけ
cpc retier --agent-dir <エージェントの folder> --map <対応の file> --deck-only             # backend を止めて、 Deck だけを書き、 起こす
```

### 書き換えない物

Claude の会話の記録 (= `.jsonl`) は書き換えません。 改名の前に始まった会話の最初の発話の封筒は、 古い `tier=` の
まま残ります。 動いている会話の階層を一覧が決める時 (= `tabs list`)、 封筒の階層の folder が無ければ、 retier が
付け替えた状態の `tier` を使います (= 封筒の階層の folder が在る間は、 封筒のままです)。 起動ラッパが
階層を決め直す時の行は、 起動ラッパの物です。

### 出力と控え

出力は置き場ごとの件数だけです (= Deck は、 行の数と知らせの数)。 path・階層の名前・印は出しません。

控えは状態の置き場の `backups/retier-<年月日-時分秒>/` に、 `data/`・`tickets/`・`page-store/`・`config/` (= 設定と
お気に入り) の形で置きます。 境界の票の file の控えは境界の外に出さず、 その `tickets/_backups/retier-<年月日-時分秒>/` に
置きます。 戻す時は backend を止めて、 控えを元の場所へ置き直します。

| 終了コード | 意味 |
|---|---|
| 0 | 書き換えた (か、 書き換える物が無い) |
| 2 | 断った。 状態は何も書いていない |
| 1 | 書き換えの途中で失敗して控えから戻した、 または backend を起こせなかった |
