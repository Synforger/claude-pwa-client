# 階層のタブ

エージェントの folder が持つ階層 (= エージェントそのもの・組織・プロジェクト・サブプロジェクト) ごとに、 backend が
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

階層は `cwd` の folder から読みます。 文法は 1 通りで、 組織 (`orgs/<O>`) は省けます。 組織を持たないエージェントは
プロジェクトを `cwd` の直下の `projects/` に置き、 組織を持つエージェントは各組織の下の `projects/` に置きます。
両方を持つ folder も同じに読みます。

| 階層 | folder | タブの名前 |
|---|---|---|
| `normal` | `cwd` そのもの | エージェントの `display_name` |
| `orgs/<O>` | `cwd/orgs/<O>/` | `<O>` |
| `orgs/<O>/projects/<P>` | `cwd/orgs/<O>/projects/<P>/` | `<O>・<P>` |
| `orgs/<O>/projects/<P>/subprojects/<S>` | `cwd/orgs/<O>/projects/<P>/subprojects/<S>/` | `<O>・<S>` |
| `projects/<P>` | `cwd/projects/<P>/` | `<P>` |
| `projects/<P>/subprojects/<S>` | `cwd/projects/<P>/subprojects/<S>/` | `<P>・<S>` |
| `projects/<P>/subprojects/<S1>/subprojects/<S2>` | `cwd/projects/<P>/subprojects/<S1>/subprojects/<S2>/` | `<P>・<S2>` |

サブプロジェクトの下の `subprojects/` も、 何段でも階層です。 タブの名前は、 一番外の名前 (= 組織、 無ければ
プロジェクト) と、 その階層の folder の名前の 2 つです。 一覧はタブを一番外の名前の folder に並べるので、 間の段は
名前に入れません。 組織の直下に `subprojects/` は置きません (= 階層になりません)。

置いたタブは、 上の階層のタブのうち一番近いタブの口座で動きます (= 会社の口座の階層の下に置いたタブは、 会社の
口座)。 上の階層は 1 組の folder を上った所で、 組織のプロジェクトの上は組織、 組織と直下のプロジェクトの上は
`normal` です。 上にタブが無ければ、 既定の口座です。 名前が `_` か `.` で始まる folder は階層ではありません
(= `_archive`・`_template-org` など)。 git が無視する folder も階層です。

- backend は起動の 90 秒後に 1 回目を見て、 その後は 60 秒ごとに見ます。 1 回目を待つのは、 動いているタブの
  階層を backend が知るまでの間です
- まだタブを置いたことの無い階層にだけ、 タブを置きます。 置いた階層は `tier_tabs.json` (= 運用 state の
  `data/`) に残ります
- 初めて見た時に、 その階層のタブが既にある (= 人が開いたタブ) なら、 新しく置かずに記録だけします
- **人が閉じたタブは、 もう置きません**。 戻す時は `tabs open <階層>` を使います (= 下の「1 つだけ置き直す」)
- 置いたタブは普通のタブです (= 子のタブではありません)。 一覧では、 その階層の folder の下に並びます

## 話し始めた時

置いたタブでは、 最初の発話が届くまで Claude は動いていません。 最初の発話 (= 人の送信か、 別のタブからの
[連絡](agent-messages.md)) が届くと、 backend は次の封筒で Claude を起動し、 Claude が入力を受け取れるように
なってから、 届いた発話をそのまま次の発話として渡します。

```
Tab opened by the client for its tier (the operator did not type this):
<tab-open>
tier=projects/<P>/subprojects/<S>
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
tabs open projects/<P>
```

`tabs` は `POST /tier-tabs` を呼びます。

| 項目 | 中身 |
|---|---|
| `agent_dir` | エージェントの folder (= どれか 1 つのエージェントの `cwd`。 ほかのエージェントの `child_agent` に名指されたエージェントは数えません) |
| `tier` | `normal` / `orgs/<O>` / `[orgs/<O>/]projects/<P>` / `[orgs/<O>/]projects/<P>/subprojects/<S>` (= `subprojects/<名前>` は何段でも続く。 そのエージェントに folder がある階層) |

受け付けると、 置いたタブの記録 (= `GET /sessions` の 1 件と同じ形。 `tier_tab` に階層) を返します。 呼べるのは
backend と同じ機械の中からだけです。 `tier_tabs` を入れていないエージェントでも使えます。

| 断る時 | code |
|---|---|
| 別の機械から呼ばれた | `403 tier_tab_local_only` |
| `agent_dir` のエージェントが設定に無い (= 無いか、 2 つ以上ある) | `400 tier_tab_unknown_agent` |
| その階層の folder が無い | `400 tier_tab_unknown_tier` |
| その階層のタブが既にある | `409 tier_tab_exists` |

## エージェントの folder を動かした後 (`cpc retier`)

エージェントの階層の folder を動かした時 (= プロジェクトを組織の下へ移した時など)、 client の状態はタブの階層を
古い名前のまま持っています。 そのままだと、 置いたタブは古い階層で起動し、 backend は新しい階層を「まだタブの無い
階層」と読んで 2 本目のタブを置きます。 folder を動かした後に、 `cpc retier` で状態の階層を書き換えます。

```sh
cpc retier --agent-dir <エージェントの folder> --map <対応の file> --dry-run   # 変わる物を見る
cpc retier --agent-dir <エージェントの folder> --map <対応の file>             # 写しを取ってから書く
```

**backend を止めてから打ちます**。 backend は状態を持って書き戻すので、 動いている間に書いても上書きされます。
backend の port (= `--port`、 無ければ `PWA_PORT`、 repo の根の `.env` の `PORT`、 8765) に答えがあると、 何も
書かずに 2 で終わります。 `--dry-run` は backend が動いていても打てます。

### 対応の file

1 行に `<古い頭> <新しい頭>` を空白で区切って書きます。 `#` で始まる行と空行は読みません。

```
# org-a のプロジェクトを組織にし、 その下のサブプロジェクトを組織のプロジェクトにする
projects/org-a/subprojects orgs/org-a/projects
projects/org-a orgs/org-a
```

- 階層が古い頭と同じか、 `<古い頭>/` で始まる時だけ、 頭を新しい頭に差し替えます。 長い古い頭から先に当てます
- どの古い頭にも当たらない階層は変えません。 書き換えた階層は古い頭で始まらないので、 2 回打っても 2 回目は 0 件です
- path を持つ欄は、 `--agent-dir` の下の部分に同じ対応を当てます

### 書き換える物

`--agent-dir` を `cwd` に持つエージェント (= そこを共にする子のエージェントも) の行だけを変えます。 ほかの
エージェントの行は、 同じ名前の階層でも変えません。

| file | 欄 |
|---|---|
| 状態の `data` の `session_meta.json` | 各タブの `tier` と `tier_tab` |
| 状態の `data` の `tier_tabs.json` | タブを置いたことのある階層 |
| `tickets/<id>.jsonl` (境界の外と、 `--agent-dir` の下の境界の `tickets/`) | 各行の `tier`。 この機械が知らないタブ (= 閉じたタブ・別の機械のタブ) の行も変え、 その数を別に出します |
| 票の置き場 (`tickets`) の `index.json` | 動いた境界の `tickets/` の置き場の鍵 (`place_key`。 folder の path の hash) |
| `page-store/<hash>.json` | 動いたページの保存箱 (= 名前がページの path の hash) |

設定 (`config.json`) は書きません。 直す行 (= エージェントの `tiers` の鍵と、 エージェントの folder を名指す
`page_origin.folders`) を `設定 (手で直す…)` の行で出すので、 手で直します。 組織のページを配るには、
`page_origin.folders` に `*/orgs/**/pages` を足します ([config.md](config.md) の `page_origin`)。

出力は、 file ごとに変える件数と最初の 3 件の `古い → 新しい`、 最後に計です。

### 写しと戻し方

書く前に、 変える file を写します。 状態の file は `backups/retier-<年月日-時分秒>/` (= 状態の置き場の中。 状態の
置き場からの path のまま)、 境界の票の file はその境界の中の `tickets/_backups/retier-<年月日-時分秒>/` です。
戻す時は、 backend を止めて、 写しを元の場所に置き直します (= 保存箱は、 写しの名前のまま `page-store/` に戻します)。
