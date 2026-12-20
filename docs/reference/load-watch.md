# 負荷の見張り

1 台の Mac で多くのタブが試験や build を並べて流すと、機械が重くなりすぎて操作できなくなります。負荷の見張りは、
機械の負荷を決まった間ごとに測り、**負荷の線**に対する機械の状態を 1 か所で決めて file に書く backend の常駐の見回りです。
線の上では、長く走る重い流しを持つタブに知らせ、線の下に戻ると、線の上で止められたタブを 1 本ずつ起こします。

止めるのはエージェントの側の hook で、見張りは止めません。hook・入口・起動の検査は、見張りが書いた状態の file を読むだけです。
今の値は `tabs capacity` の `load:` の行で読めます ([子のタブ](child-sessions.md#機械の負荷と重い束))。

## 3 つの file

置き場はエージェントの基盤の根 (`$AGENT_PLATFORM_ROOT`) の下です。根の無い機械では、見張りは何も書きません。

| file | 書く物 | 読む物 |
|---|---|---|
| 設定 A: `$AGENT_PLATFORM_ROOT/manifest/load-line.toml` (機械ごとの上書きは `$AGENT_PLATFORM_ROOT/config/platform/load-line.toml`) | 操作者 | 見張り・`tabs capacity`・hook |
| 状態 B: `$AGENT_PLATFORM_ROOT/state/platform/load-line.json` | 見張りだけ | `tabs capacity`・hook・入口・起動の検査 |
| 止めた記録 C: `$AGENT_PLATFORM_ROOT/state/platform/load-blocked.jsonl` | hook と `tabs wait-load` が 1 行足す | 見張りが読んで消す |

### 設定 A

値はコア数に対する倍率と分で書き、機械ごとの数は書きません。鍵ごとに上書きを重ねて読み、書いていない鍵は下の既定の値です。

```toml
[line]
tab_ratio = 0.75       # stop と narrow の入る線: CPU (コア数で数える) ≥ コア数 × tab_ratio
tab_exit_ratio = 0.6   # stop と narrow の出る線: CPU < コア数 × tab_exit_ratio で線の下に戻る
pressure_stop = 4      # メモリの圧 (1 normal・2 warning・4 critical) がこの段以上で stop
[bundles]
cpu_percent = 50       # 重い束とみなす CPU% の合計の下限
age_minutes = 10       # 見張りが持ち主に知らせる束の年齢
notify_minutes = 15    # 同じ束への知らせの間
[hook]
note_minutes = 10      # hook が使う値 (見張りは読みません)
stale_minutes = 3      # 状態 B がこれより古ければ、読み手は信じない
[wake]
interval_minutes = 1   # 見張りが測る間 (止めたタブを起こすのも、この間に 1 本)
[notify]
platform_tier = "tiers/platform"   # 最後の受け手のタブが働く階層 (書かなければ最後の受け手なし)
```

`platform_tier` だけは文字列で、空でない時だけ読みます。書かない時に当てはまる既定の値はありません。

A が無い機械では線を引かず、状態はいつも `under` です。それでも B は書くので、読み手が `unknown` を並べることはありません。

### 状態 B

`tabs capacity --machine --json` が出す形に、`state` を足した物です。

```json
{"at": "2026-12-07T19:00:00+09:00", "cores": 8, "load1": 13.2, "load5": 9.8, "load15": 7.1, "pressure": 1,
 "outside_load": 2.1, "tab_load": 6.4, "tab_heavy_bundles": 1, "top": [ … ], "state": "stop"}
```

B はどのタブの hook も読むので、`top` はどの境界も読んでいない読み手に見せる形で書きます。境界の中で働くタブ (境界を
読んだタブと、階層の folder が境界の中に在るタブ) の束は、`tabs capacity` が伏せるタブの束と同じ形 (階層 `別の境界`・
名前 `(別の境界のタブ)`・作業場と命令の頭は null。[子のタブ](child-sessions.md#機械の負荷と重い束)) にし、タブの id は残します。
作業場が境界の中に在る束と、作業場の読めないタブの外の束も、作業場と命令の頭を null にします。画面の帯は、伏せた束の
名前と階層を backend が引き直して出します。

一時の file に書いてから置き換えるので、読み手が書きかけの file を読むことはありません。見張りが機械を測れなかった回は
何も書かないので、file は古くなり、`stale_minutes` を過ぎると読み手には `unknown` になります。

状態の決め方。`stop` と `narrow` は、同じ測り (CPU をコア数で数えた値) の 2 つの読みで決めます。`tab_load` は全部の
process の CPU% の合計から、タブの外の束の CPU% の合計を引いて 100 で割った値で、claude と MCP の server の分も入り、
0 を下回りません。機械の CPU は `tab_load` + `outside_load` です。1 分の load (`load1`) は見せる数で、状態は決めません:

| 状態 | 入る | 出る |
|---|---|---|
| `stop` | メモリの圧 ≥ `pressure_stop`、か、`tab_load` ≥ コア数 × `tab_ratio` | `tab_load` < コア数 × `tab_exit_ratio` で、圧 < `pressure_stop` |
| `narrow` | 機械の CPU ≥ コア数 × `tab_ratio` だが `stop` でない (タブの外の物が埋めている時) | 機械の CPU < コア数 × `tab_exit_ratio` |
| `under` | ほかの時 | |

`stop` は `narrow` の上の段です。`stop` を出た時に機械の CPU がまだコア数 × `tab_exit_ratio` 以上なら `narrow` になります。
8 コアなら、入る線は 6.0・出る線は 4.8 です。Spotlight のように低い優先度の thread を多く持つ物は 1 分の load だけを押し上げるので、
CPU で数えると線の下に収まり、`under` のままです。
読めなかったメモリの圧は、`pressure_stop` の下として扱います。backend を起動し直した時は、B に書いてあった状態から続けます。

### 止めた記録 C

1 行が、線の上で hook が止めた呼び出し 1 つです。

```json
{"at": "2026-12-07T19:00:00+09:00", "session_id": "<claude の会話>", "tab": "<PWA_SID か null>", "cwd": "…", "command": "<命令の頭>"}
```

タブが自分で「線の下に戻ってから流す」と決めた時は、`tabs wait-load "<戻ったら何をするか>"` が `"kind": "wait"` の行を 1 つ足します
(`session_id` は null、`command` はその文の 300 字まで)。hook の行には `kind` がありません。この命令は backend を通らず、
B と C を直に読み書きするので、backend が止まっている間にも打てます。足した行は、backend が戻った後の線の下で起こしになります。

| 状態 | 命令の答え |
|---|---|
| 器の根 (`AGENT_PLATFORM_ROOT`) が無い | 誤り (見張りが記録を読まないので起こせない) |
| B が `under` | 足さない。「今は線の下です。流してください」 |
| 同じタブの同じ文の行が在る | 足さない。「既に頼んであります」 |
| それ以外 (`narrow`・`stop`・`unknown`・backend が止まっている) | 1 行足す。「線の下に戻ったら起こします」 |

hook と命令は、どちらも file そのものに `flock` を取ってから足し、見張りも同じ lock を取ったまま読み、同じ file を書き直します (別の file を
置き換えない)。書き直しの途中で hook が足そうとした行は lock を待ち、書き直しの後に入るので消えません。

## 線の上: 重い束の持ち主へ知らせる

状態が `narrow` か `stop` の間、CPU% の合計が `cpu_percent` 以上で、一番古い process が `age_minutes` 以上走っているタブの束
(束の意味は [子のタブ](child-sessions.md#機械の負荷と重い束)) について、1 通送ります。同じ束 (process group と最初の process) へは
`notify_minutes` に 1 回までで、送った記録は client の data の folder の `load_notices.json` に残るので、backend を起動し直しても
間の中で 2 通目は出ません。タブの外の束 (VM など) は、知らせる相手が居ないので送りません。

宛先 (線の上では、眠っているタブを起こしません。起こすと Claude が 1 本立ち、負荷が増えるためです):

| 束のタブ | 1 通目 | 2 通目から (1 通目から `notify_minutes` 後もまだ走っている) |
|---|---|---|
| 起きている | そのタブ | そのタブと、子なら親 (親が眠っていれば最後の受け手) |
| 眠っている | 起きている親、親が無いか眠っていれば最後の受け手 | 同じ |
| もう無い (閉じた) | 最後の受け手 | 同じ |

最後の受け手は、設定の `[notify]` の `platform_tier` に書いた階層で働く、子でないタブです (タブが今働く階層で引きます)。
起きている物を先に選び、最後の受け手なので、眠っていても送ります。`platform_tier` を書いていない時と、その階層のタブが
無い時は、どこにも送らず、backend の log に `nobody to tell` の warning を 1 行残します。

文は client の知らせの 1 行目に続く、次の塊です。

```text
Sent by the client (the operator did not type this):
<heavy-bundle tab="ses_…" name="<タブの名前>" state="stop" notice="1">
A bundle of processes of this tab, process group 299, has run for 10 minutes or more while the machine is above its load line.
  - tab … | /srv/work/repo | python3 -c … | 1 process, 99% CPU, 12 MB | 20m00s | orphaned (no parent)
The machine is at state stop: CPU 7.93 of 8 cores (the tabs' own 6.93, outside the tabs 1.00), line 6.0 (8 cores x 0.75); 1-minute load 14.00; …
Choose one: stop it, run it again with fewer processes in parallel, or answer with the reason it has to go on. …
</heavy-bundle>
```

持ち主でないタブへの文には、なぜ自分に届いたか (持ち主が眠っている・もう無い・まだ走っている) の 1 行が入ります。

持ち主のタブへの文は、自分の束なので伏せずに書きます。親と最後の受け手への文は、その受け手に `tabs list` が持ち主の
タブを見せる形で書きます。受け手の知らない境界のタブなら、名前は伏せた名前 (外向きの名前か `(別の境界のタブ)`) で、
束の行は作業場と命令の頭の代わりに `working folder and command hidden` です。もう無いタブの束は伏せます。子が残した束の
知らせ (`<child-bundles-left>`) も、受け手 (親か最後の受け手) に同じ形で伏せ、子の名前も伏せた名前にします。

## 線の下: 止めたタブを起こす

状態が `under` の間、見張りは測るたびに C から 1 つのタブを選んで起こします。一番古い行のタブを先にし、そのタブの行は
全部を 1 通にまとめます (止めた手と `kind: "wait"` の行が混ざっていても 1 通です)。起こした行は C から消し、届かなかった時は行を C に戻して次の回に起こします。`tab` が null の行と、
もう無いタブの行は、起こさずに消します。起こしている途中でまた線を超えたら、線の下に戻るまで起こしません。
待つタブが N 本なら、全員が起きるまで N 回の見回り (N 分) が掛かります。眠ったタブと claude の居ないタブも、今の起こしの道
(`send_to_tab`) で会話を開き直して起こします。

`kind: "wait"` の行の文は、並べる前に封筒のタグの形を潰し (`<agent-message` は `&lt;agent-message` になる)、畳まずに全部並べます。
止めた手は今まで通り 5 件までで、残りは「and N more」です。

```text
Sent by the client (the operator did not type this):
<load-line-under>
The machine is back under its load line, so the commands a hook stopped in this tab above the line may go on now:
  - pytest -n 8 backend/tests (in /work/repo)
Run again what still has to run, one heavy run at a time.
</load-line-under>
```

`tabs wait-load` で頼んだ行は、止めた手の前に「頼まれていた事」として並びます。

```text
The machine is back under its load line, and you asked to be woken when it was. What you said you would do then:
  - run the e2e suite
```

## 閉じた子と眠った子が残した束

子のタブを閉じた時 (`tabs close`) と、子を眠らせた時 (`tabs sleep` と眠りの見回り) に、その子が立てた重い束がまだ走っていれば、
2 秒後に機械を測り、一覧を親へ 1 通送ります (`<child-bundles-left child="…" title="…" event="closed|asleep">`。
1 行に 1 束と、その process group)。束が無ければ何も送りません。線の上で親が眠っている時と、親がもう無い時は、最後の受け手へ送ります。

子のタブの端末には親のタブの id が `PWA_PARENT_SID` で入るので、子の shell が終わった後に残った process も、親を引けます。

## 試す

本物の機械に負荷を掛けずに試す時は、backend の環境変数 `CPC_LOAD_SAMPLE_FILE` に測りの JSON の file を指します
(形は `backend/machine_load/machine_sample.py` の説明にあります)。見張りはその file の値を測った値として使います。
時間の掛かる値 (`age_minutes`・`notify_minutes`・`interval_minutes`) は、A の写しで小さくして試せます。

## 記録

backend の log に `load watch:` の行で残ります: 状態が変わった時 (`state=… (was …)`)、知らせ (`heavy bundle group=… notice=… to=… role=… sent=…`)、
起こし (`woke tab=… calls=… sent=…`)、測れなかった時。閉じた子と眠った子の束は `child bundles:` の行です。
