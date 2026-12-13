# 口座の逃げ先

口座の使用量が上限に近づいたら、その口座のタブを別の口座へ移して作業を続けさせ、上限が戻ったら元の口座へ戻す
仕組みです。タブは同じまま (タブの id・名前・親子の関係は変わりません)、動く口座だけが変わります。

prompt のキャッシュは口座ごとに持たれ、寿命は 60 分です。タブを別の口座で立て直すと、最初の 1 回は会話を丸ごと読み直すので、
キャッシュが効いている時より費用がかかります。そのため、動いているタブ (キャッシュが温かいタブ) は線を超えるまで移さず、
キャッシュが冷えたタブから先に移し、戻すのも冷えた時です ([冷えたタブ](#冷えたタブ))。

既定では何もしません。使う口座にだけ、設定を足します。タブを移さずに止めたい時は、[口座の止める線](account-hold.md)
です (1 つの口座はどちらか一方です)。

> **想定している使い分け**: 勤務先から支給された口座と自分の口座のように、**元々別の主体に属する口座**どうしの
> 切り替えです。1 人が上限を回避する目的で複数の個人契約を回す使い方は想定していません
> ([config.md](config.md) の `accounts` を参照)。

## 設定

`config.json` の、移したい側の口座に `fallback` を足します。

```json
"accounts": {
  "work": {
    "display_name": "Work",
    "env": { "CLAUDE_CONFIG_DIR": "~/.claude-work" },
    "fallback": { "to": "personal", "at_pct": 95, "ahead_pct": 5 }
  },
  "personal": { "display_name": "Personal", "env": {} }
}
```

| 項目 | 意味 |
|---|---|
| `to` | 逃げ先の口座 (`accounts` のキー) |
| `at_pct` | この使用率 (%) 以上になった口座のタブを移す。1 以上 100 以下の整数。既定は無い。5 時間の窓の線で、`seven_day_at_pct` に書かない曜日の 7 日の窓の線でもある |
| `ahead_pct` | 線のどれだけ手前から、キャッシュが冷えたタブを先に移すか (任意)。0 以上 50 以下の整数で、% の幅。既定は 0 で、先回りしない ([先回りして移す](#先回りして移す)) |
| `seven_day_at_pct` | 7 日の窓の線を曜日ごとに変える表 (任意)。曜日の名前から 1 以上 100 以下の整数への対応で、書いた曜日だけが変わる |

- 向きは「`fallback` を書いた口座 → 逃げ先」の 1 本だけです。**逃げ先の口座のタブは、その口座が上限でも移しません**
- 次の `fallback` は無いものとして扱い、起動時に log へ警告を 1 行出します
  - `to` が `accounts` に無い、または口座自身
  - 逃げ先の口座が自分の `fallback` を持っている (逆向きと、つながった連鎖)
  - `at_pct` が 1〜100 の整数でない (書いていない場合も含む)
  - `ahead_pct` が 0〜50 の整数でない
  - `seven_day_at_pct` が表でない、曜日の名前でない項目がある、値が 1〜100 の整数でない
- 逃げ先の口座に [止める線](account-hold.md) (`hold`) が無ければ、逃げ先の使用率は見ません。逃げ先は使い切ります。
  止める線があれば、逃げ先がその線に届いた時にタブを元の口座へ戻し ([逃げ先が線に届いた時](#逃げ先が線に届いた時))、
  その線に届いている逃げ先へは、先回りでも線に届いた時でも移しません ([両方が線に届いた時](#両方が線に届いた時))
- 設定は画面の「設定」から変えられ、変えた値は次の見回りから効きます ([設定の画面](settings-screen.md))。`config.json` を手で書き換えた時は、backend を再起動してください
- 見回りは、[自動の入れ替え](rollover.md) と同じ 60 秒ごとです

### 7 日の線を曜日ごとに変える

7 日の窓の線だけを、曜日ごとに変えられます。5 時間の窓の線は `at_pct` のままです。

```json
"fallback": {
  "to": "personal",
  "at_pct": 95,
  "seven_day_at_pct": { "mon": 70, "tue": 76, "wed": 82, "thu": 88, "fri": 94, "sat": 100, "sun": 70 }
}
```

- 曜日の名前は `mon` `tue` `wed` `thu` `fri` `sat` `sun` です
- 書いた曜日だけが変わります。書いていない曜日と、`seven_day_at_pct` を書いていない口座は、`at_pct` を使います
- 曜日は backend が動く機械の地方時で決め、0:00 に切り替わります
- 移す時も、移ったタブを戻す時も、その時刻の曜日の線を使います。同じ使用率でも、曜日が変わって線が使用率を
  上回れば、戻ります

## 移す条件

次の**全部**がそろったタブを移します。

| 条件 | 内容 |
|---|---|
| 元の口座が線に届いている | その口座の使用率の行 (`rate-limits.jsonl` のうち、値に変化のあった最後の行。[config.md](config.md) の `rate_limits_log`) で、5 時間が `at_pct` 以上か、7 日がその曜日の線 (上の「7 日の線を曜日ごとに変える」) 以上のどちらかで、その窓の `*_resets_at` をまだ過ぎていない。5 時間の枠が無い口座は 7 日だけで決める。口座の行が 1 つも無い時は何も言えないので移さない |
| タブが元の口座で動いている | すでに逃げ先へ移っているタブは対象外 |
| 逃げ先が止める線に届いていない | 逃げ先に [止める線](account-hold.md) があり、使用率がそこに届いているなら、移しません。タブは元の口座に残り、止める線の仕組みが元の口座の上で止めます ([両方が線に届いた時](#両方が線に届いた時))。逃げ先の行が 1 つも無い時は、移します |
| タブが止めても壊れない区切りにある | [眠り](sleep.md) の判定を「親が手で眠らせる時」の形で使う (下の表) |
| タブが眠っていない | 眠っているタブを移すと起こしてしまうので、見回りでは移さない。起こす時に移す (下) |

区切りの判定は、[眠り](sleep.md) の `judge(..., by_hand=True)` です。**60 分の静かな時間は待たず、コンテキストの割合も
見ません。** 次のどれかに当たるタブは移さず、当たらなくなった次の回に移します。

| 当たる条件 | 理由 (log) |
|---|---|
| そのタブで Claude が動いていない | `claude_not_running` |
| Claude が起動の途中 | `starting` |
| Claude が返事を作っている、または積まれた発話がある | `turn_open` |
| 会話の記録が見つからない | `no_record` |
| Claude のすぐ下に、コマンドを走らせている shell か `caffeinate` がある ([sleep.md](sleep.md)) | `processes_running` |
| 起こす予約 (`ScheduleWakeup`) が残っている | `wakeup_scheduled` |
| 定期の予約 (`CronCreate`) が残っている | `cron_scheduled` |
| 会話の最後が、結果のまだ無い道具の呼び出し (結果待ち) | `awaiting_tool_result` |
| 声の通話中 | `voice_call` |
| 自動の入れ替えの最中 (頼みの期限切れは最中と数えない。[rollover.md](rollover.md#締めの手が止まった時)) | `rolling_over` |

**ターンの途中で上限に当たって止まったタブは、止まったこと自体を区切りとして移します。** 会話の最後が、
Claude Code が上限で止まった時に書く行 (誤りの行か知らせ。形は [上限が戻った時の続き](limit-resume.md#止まったタブ))
のタブです。この場合、止まったことで残る見かけだけを見ません:
返事を作っているように見えること (`turn_open`)、結果の無い道具の呼び出し (`awaiting_tool_result`)、起動の途中
(`starting`)。**裏のコマンド・起こす予約・定期の予約・声の通話・入れ替えの最中・Claude が動いていないこと
は、止まったタブでも待ちます**(移すと消えるものを消さないため)。判定は上の表と同じ 1 か所で、止まったタブの
時だけ上の 3 つを外します。

区切りに当たらなかった理由は、同じ理由が続いている間は log に 1 回だけ出ます。

```
account fallback: waits session=ses_0123456789ab account=work reasons=turn_open,processes_running
```

## 先回りして移す

`ahead_pct` を 0 より大きくすると、元の口座の使用率が**線の `ahead_pct` 手前**に届いた時から、**キャッシュが冷えたタブだけ**を
逃げ先へ移します。冷えていないタブ (動いているタブ) は、線を超えるまで元の口座に残します。

先回りの線は、5 時間は `at_pct - ahead_pct`、7 日はその曜日の線 - `ahead_pct` です (どちらも 1 より下には下がりません)。
たとえば `at_pct` が 95 で `ahead_pct` が 5 なら、5 時間の使用率が 90% になった時から、冷えたタブを移します。

先回りで移すのは、次の**全部**がそろったタブです。

| 条件 | 内容 |
|---|---|
| 元の口座が先回りの線に届いている | 5 時間か 7 日の使用率が、先回りの線以上で、その窓の `*_resets_at` をまだ過ぎていない |
| タブのキャッシュが冷えている | 下の [冷えたタブ](#冷えたタブ) のどれか |
| 逃げ先が止める線に届いていない | 逃げ先に止める線があり、使用率がそこに届いているなら、移しません (元の口座はまだ線の手前なので、移した先で止まるだけになるため) |
| 区切りにあり、固定されておらず、眠っていない | 移す条件と同じ |

- 線を超えたら、今までどおりです。残りのタブも区切りで移し、答え続けているタブには区切りを頼みます ([答え続けているタブ](#答え続けているタブ))。**先回りでは頼みません**
- `ahead_pct` が 0 なら、先回りはしません

### 冷えたタブ

キャッシュが冷えているタブは、次のどれかです。

| 冷えたタブ | 内容 |
|---|---|
| 眠っているタブ | 眠っている間にキャッシュは切れます。見回りは起こしてしまうので移さず、起きる時に移します ([眠っているタブ](#眠っているタブ)) |
| 60 分静かなタブ | 会話の記録 (子の記録も) の最後の行から 60 分以上たっています。静かな時間は [眠り](sleep.md) と同じ測り方で、起動し直した時と起きた時からも数え直します |
冷えているかは、区切りを読む時に一緒に読みます。冷えた理由は log に出ます (`cold=quiet`)。

context が入れ替えの線に届いたタブは、冷えたとは数えません。移すと長い会話を移した先で丸ごと読み直しますが、
[自動の入れ替え](rollover.md#新しい会話の口座) は次の会話を、その時に動いてよい口座で立てるので、口座はそこで只で変わります。

## 移す手順

1. 元の口座が線に届いていることと、タブが区切りにあることを、移す直前に確かめます
2. タブの会話を、**逃げ先の口座の** projects folder に新しい会話として書きます
   - 止まっていないタブ: 最後の「終わったターン、または人の発話」まで
   - 止まったタブ: そのターンの道具の結果までを残し、上限で止まった時の行だけを落とす
3. 設定に `lineage_hook` があれば、その命令を 1 回呼びます ([config.md](config.md))。失敗した時はタブに触らず、
   書いた会話を消して、次の回にもう一度試します
4. タブの Claude を止め、同じタブを、書いた会話の `--resume` で立て直します。
   止められなかった時は、書いた会話を消して、口座も会話も変えずに次の回にもう一度試します (画面から移した時は
   `409` `tab_not_stopped`)
5. タブの定義 (`session_meta.json`) に、本来の口座 (`fallback_from`) と、書いた会話の path (`fallback_copy`) を保存します
6. **止まっていたタブには、続けての連絡を 1 通送ります。** 会話の最後は止まった所でなくても、Claude Code が上限で予約した続きがまだ果たされていないタブ (上限の後に裏の仕事の知らせへ答えて区切りに来たタブなど) も同じです。Claude を立て直すとその予約は消えるので、代わりに送ります ([上限が戻った時の続き](limit-resume.md#止まったタブ))。区切りを頼んだタブにも、理由の欄を変えた同じ連絡を 1 通送ります ([答え続けているタブ](#答え続けているタブ))。それ以外のタブには何も送りません

続けての連絡は、client の連絡の 1 行目 (「client が送った、人が打っていない」と分かる固定の行) で始まります。

```
Sent by the client (the operator did not type this):
<account-move from="work" to="personal" reason="limit">
A usage limit stopped this session, so the client moved it to another account. Carry on with the work you were doing before it stopped.
</account-move>
```

### 画面から手で移す時

画面のタブの口座の札から移す時 (`POST /sessions/<タブの id>/account`) は、線も区切りも確かめずに、上の 2〜5 と同じ
手順ですぐ移します。続けての連絡は送りません。Claude を立て直すので、その Claude が裏で動かしていたコマンドは
終わります。立て直した Claude は、終わったコマンドの知らせを会話に書いて入力を待ちます。その知らせには答えないので、
タブは応答中とは数えません。子のタブなら、[止まった子の見回り](child-sessions.md#止まった子の見回り)が親へ知らせます。

どこかの手順が失敗した時、タブは元の口座のまま残り、log に理由が 1 行出ます。

```
account fallback: could not move session=ses_0123456789ab from=work to=personal: <理由>
```

### 口座どうしが会話の記録の folder を共有している時

2 つの口座の `projects` folder が同じ folder (一方がもう一方への symbolic link) なら、会話の記録は口座で分かれません。
この時の移しは、会話を書き写さず、**同じ会話を、同じ id のまま、移し先の口座で開き直します**。新しい会話の file は増えず、
`fallback_copy` も付きません。画面のタブの会話も、1 本のまま続きます。

client は folder を共有にしません。口座の `projects` を同じ folder にするのは使う人の側の設定で、client は 2 つの口座の
`projects` が同じ folder かどうかを読むだけです。同じでなければ (folder が別の時、片方が無い時)、これまでの手順 (上の 1〜6) のままです。

そのまま開き直せるのは、次の**全部**がそろった会話です。

| 条件 | 内容 |
|---|---|
| 区切りを確かめてある | 見回りが移す時は確かめています。眠っているタブは、眠った時点で区切りにあります。[画面から手で移す](#画面から手で移す時)時は動いているタブの区切りを確かめないので、条件を満たしません |
| 記録が行の終わりで終わっている | 書きかけの行が残っていない |
| 最後の会話の行が切れ目と同じ | 上限が書いた行を除いた、最後の「終わったターン、または人の発話」(上限で止まったタブは、そのターンの道具の結果) が、移す時に切る位置と同じ。答えの無い道具の呼び出しや、答え中のターンが後ろにあると、満たしません |

満たさない時は、これまでと同じに会話を新しい id で書きますが、書く先は**移し元の記録と同じ folder** です。移した先の口座へ
写したことにはならないので、`fallback_copy` は付かず、戻す時に消すものもありません。移し元の記録はそのまま残ります。

共有の folder では、client は会話の記録を消しません。共有になる前の移しで `fallback_copy` が残っているタブは、次に口座を
移す時にその印だけを外し、file は消しません。その file はタブの会話の記録だからです。

### 眠っているタブ

見回りは眠っているタブを移しません (移すと起こしてしまうため)。眠っているタブが起きる時に、元の口座が線に届いて
いるか、先回りの線に届いていれば、その場で逃げ先へ移してから起こします。逃げ先で眠っているタブが起きる時は、元の口座が
戻す条件 ([戻す](#戻す)) を満たしていれば、その場で元の口座へ戻してから起こします。眠っているタブは、眠った時点で区切りに
あり、キャッシュは冷えています。

眠っているタブは、移し先が起きる時まで決まりません。そのため一覧 (画面と `tabs list`) の口座の欄には、タブが最後に動いた
口座ではなく、**今起こしたら動く口座**だけを出します (例: `口座=work`)。眠っている事は状態の欄が示します。
この表示は、起きる時に移す判定 (`move_before_wake`) と同じ判定を使い、何も移しません。起きているタブには出ません。

### claude の居ないタブ

claude の居ないタブは、開き直せる会話を持つかどうかで 2 つに分かれます。境は 1 本で、**その会話を開き直す命令があるか**
(`resume_command_for` が命令を返すか) です。会話の記録が残っていても、30 日より古い物や名乗りが未確認の物は開き直せないので、
会話の無い側に入ります。

次の全部が当てはまるタブが、claude の居ないタブです。

- 眠っていない
- 起動の途中でない (起動の口が命令を打っている最中・claude の名乗りを待っている間を含む)
- 端末に claude が居ない。端末があるなら、その shell で命令が走っていない

#### 会話の無いタブ

まだ一度も動いていないタブ (最初の発話を待っているタブや、claude が立ち上がらなかったタブ) には、区切りも、読み直す
キャッシュも、続けて送る連絡もありません。見回りはこのタブの口座を、**最初に起動する時に動く口座**にその場で揃えます。
決まる口座は、眠っているタブが起きる時の口座と同じ判定 ([口座の止める線](account-hold.md) の `clear_account_for`) の答えで、
どの口座にも動ける所が無ければ今の口座のままです。固定したタブ ([口座を固定](#口座を固定)) は、本来の口座へ戻す判定
(`decide`) に従います。

書くのは口座の欄だけです。開き直せない記録が残っていても、その記録は写さず、claude も止めません。端末が残っていれば終わらせます。
端末の環境 (`CLAUDE_CONFIG_DIR`) は端末を作る時に決まり、欄を書き換えるだけでは起動する口座が変わらないためです。端末は次の起動で、
新しい口座の環境で作り直されます。借りと頼みの印 (続けての借り・区切りと止めの頼み) と、逃げた時に書いた記録の印には触れず、
「続けて」も送りません。

同じ判定を、端末を作る直前 (`ensure_pty_session_for` の、端末の有無を確かめた後) にも行うので、見回りより先に最初の発話が来ても、
最初の起動が正しい口座で立ちます。

#### 開き直せる会話を持つタブ

tmux の shell だけが残ったタブと、tmux の無いタブです。子のタブで立った後に claude が落ちた物もここに入ります。見回りは書き換えません。
口座の欄だけを書き換えると、開き直しが別の口座で会話の記録を探すためです。代わりに、**開き直す口が、開き直す前に**
眠っているタブが起きる時と同じ判定 (`move_before_wake`) で口座を揃え、会話ごと移します。移しは自分で開き直すので、口は
その後の状態を見直すだけで、開き直しを重ねて打ちません。

開き直す口は 4 つあり、どれも口の lock (`spawn_lock`・`deciding_launch`) を取る前に呼びます。移しが同じ lock を取り直して詰まる
ことと、判定が呼び手自身を起動の途中と数えることを避けるためです。

| 口 | 呼ぶ所 | 当たるタブ |
|---|---|---|
| 連絡の起こし (`backend/routes/agent_messages.py` の `_wake`) | 端末を立てる前 | shell だけ・tmux 無しの両方 |
| 最初の発話 (`backend/terminal/first_message.py` の `launch_with_first_message`) | 端末を立てる前 | shell だけ・tmux 無しの両方 |
| 端末の起動 (`backend/terminal/session_resolver.py` の `ensure_pty_session_for`) | 起こしの hook (`spawn_lock` の前) | tmux 無しだけ |
| 画面の端末の接続 (`/ws/pty/{sid}`) | `spawn_lock` の前 | tmux 無しだけ |

端末の起動と画面の接続は、画面を購読するたびに全タブへ呼ばれるので、shell だけが残ったタブには移しません (claude を立てないため)。
`terminal` の層は `account_hold` を import できないので、口は起こしの hook (`register_wake_hook`) を呼び、hook の中身
(`new_conversation_account.move_before_reopen`) は起動の時に登録します。

移すべきなのに移せなかった時 (別の移しがそのタブを持っている・移しの失敗) の動きは、口で分かれます。

- 連絡の口は、開き直さずに `agent_message_receiver_not_ready` で断ります (眠っているタブも同じ)。預かった連絡は、預かりの受け渡しが
  次の見回りで続けて送り、断られた間は預かりに残ります
- 画面の口 (端末の起動・画面の接続・最初の発話) は、今の口座で開きます。止める線の見回りが次の区切りで止めます

連絡は、動ける口座が無い間は起こさずに預かります (眠っているタブと同じ。[口座の止める線](account-hold.md))。走ってよいかの判定
(`hold_mail.may_run`) も眠っているタブの枝で決めるので、上限明け・API の誤りの続き・続けての連絡は、動ける別の口座へ移して送られます。

#### 一覧と log

一覧の口座の欄は、会話の無いタブには**最初に起動したら動く口座**を出します (眠っているタブと同じ)。端末の中は見ずに会話の
有無だけで決めるので、claude が立ち上がって会話の記録に結びつく前の数秒は、実際の口座と食い違うことがあります。開き直せる会話を
持つタブは、走っているタブと見分けるのに process の表が要るので、一覧には出しません。

backend の log には、会話の無いタブの書き換えと、書き換えずに留まる時が 1 行ずつ出ます (留まる理由が同じ間は 1 回だけ)。

```
account settle: moved an unstarted tab session=ses_0123456789ab from=work to=personal killed_tmux=1
account settle: an unstarted tab stays session=ses_0123456789ab account=work
```

開き直す前に移した時は、眠っているタブの移しの行に、claude の居ないタブでは `no_claude=1`、眠っているタブでは `asleep=1` の欄が付きます。
預かりの行も、どちらのタブの分かを出し分けます。

```
account fallback: moved session=ses_0123456789ab from=work to=personal no_claude=1
account fallback: moved session=ses_0123456789ab from=work to=personal asleep=1
account hold: kept a message for a tab with no claude session=ses_0123456789ab account=work kept=1
```

## 答え続けているタブ

返事を作り続けているタブ (`turn_open`) は、いつまでも区切りに来ません。口座が線を超えているのに会社の口座を
使い続けてしまう (逃げ先が線を超えているのに逃げ先で動き続けてしまう) ので、**区切りに来てくれるよう、client が 1 回だけ頼みます。** 移すのは頼んだ後も今までどおり、
見回りが区切りで行います。

頼む条件は、次の**全部**です。

| 条件 | 内容 |
|---|---|
| 区切りを待たずに動かす必要がある | 元の口座が線に届き、逃げ先は止める線に届いておらず、タブが元の口座で動いていて、固定されていない。または、逃げ先で動いているタブで、逃げ先が自分の線に届き、元の口座は届いていない ([逃げ先が線に届いた時](#逃げ先が線に届いた時))。先回りの線だけに届いている間と、冷えるのを待つ戻りでは頼まない |
| 区切りに当たらない理由に `turn_open` がある | 返事を作っている最中。裏のコマンドだけ・起こす予約だけ・声の通話だけで止まっているタブには頼まない |
| 上限で止まったタブではない | 止まったタブは、止まったことが区切りなので、そのまま移す |
| 眠っていない | 眠っているタブは起こす時に移す |
| この「線を超えている間」に、まだ頼んでいない | 下の印 |

連絡は、client の連絡の 1 行目で始まります。作業中のタブへは、道具の呼び出しの合間に取り込まれます。

```
Sent by the client (the operator did not type this):
<account-move phase="pause" from="work" to="personal">
使用量が線を超えたので、このタブを Personal の口座へ移します。今の作業を区切りの良い所まで進めて、この返事を終えてください。移した後に、続きを頼む連絡が届きます
</account-move>
```

逃げ先から元の口座へ戻す時は、文だけが変わります。

```
Sent by the client (the operator did not type this):
<account-move phase="pause" from="personal" to="work">
Personal の口座の使用量が線を超えたので、このタブを Work の口座へ戻します。今の作業を区切りの良い所まで進めて、この返事を終えてください。戻した後に、続きを頼む連絡が届きます
</account-move>
```

- **1 回の「線を超えている間」に 1 タブ 1 通です。** 頼んだ時刻をタブの定義 (`session_meta.json`) の
  `pause_asked_at` に残すので、backend を再起動しても 2 通目は送りません。口座が線を下回った時、タブを移した時、
  タブを固定した時に印を消します。次に線を超えた時は、また 1 通送ります
- 頼みを送れたら、続ける仕事が残っている印 (`owes_carry_on`) も立てます。この印が立っている間は、[止める線](account-hold.md#続けての連絡を送るタブ)
  の頼みも含めて、次の頼みを送りません
- 連絡が届かなかった (Claude を起こせない・受け取らない) 時は印を残さず、次の回にもう一度頼みます
- **頼んだタブが区切りに来たら、見回りがそのまま移し (戻し)**、その後に続けての連絡を 1 通送ります。上限で止まった
  タブへの連絡と同じ形で、理由の欄だけが `pause` です。頼んでいないタブが区切りで移った時は、何も送りません。続けての連絡が届かなかった時は
  印が残り、[止める線](account-hold.md#続けての連絡を送るタブ) の見回りが送り直します

```
Sent by the client (the operator did not type this):
<account-move from="work" to="personal" reason="pause">
口座を移しました。止める前の作業を続けてください
</account-move>
```

- **頼んでから 10 分たっても区切りに来ないタブには、もう送りません。** log に 1 行だけ出します。その後そのタブが
  区切りに来れば、移して、続けての連絡を送ります

```
account fallback: asked to pause session=ses_0123456789ab account=work
account fallback: no break after asking to pause session=ses_0123456789ab account=work waited_sec=612
```

## 戻す

移っているタブを元の口座へ戻すのは、次のどれかの時です。どれも、移す時と同じ区切りの判定にあるタブだけです。手順は移す時と
同じで、向きだけが逆です。止まっていたタブと、区切りを頼んだタブには、同じ形の続けての連絡を 1 通送ります。

| 戻す時 | 条件 |
|---|---|
| 冷えた時 | 元の口座が先回りの線 (`ahead_pct` が 0 なら線) を下回っているか、線に届いていた窓の `*_resets_at` を過ぎていて、**タブのキャッシュが冷えている** ([冷えたタブ](#冷えたタブ)) |
| 逃げ先が線に届いた時 | すぐ。キャッシュは待ちません ([逃げ先が線に届いた時](#逃げ先が線に届いた時)) |
| 固定した時・逃げ先の設定を消した時 | すぐ。[口座を固定](#口座を固定)したタブと、移っている間に `fallback` を設定から消したタブです |
| 逃げ先で止まったタブの、元の口座が空いた時 | タブが [止める線](account-hold.md) で止まっていて、元の口座が先回りの線を下回っている時 (逃げ先が止める線に届いている間は、線を下回っていれば足ります)。戻したタブには、続けての連絡を送って続けます ([両方が線に届いた時](#両方が線に届いた時)) |

**動いているタブは、元の口座が線を下回っても戻しません。** 戻すと、会話を丸ごと読み直すことになるためです。キャッシュが
冷える (眠りから起きる・60 分静かになる) か、入れ替えで新しい会話になるまで、逃げ先で動かし続けます。その間、log に 1 回だけ出ます。

```
account fallback: returns when cold session=ses_0123456789ab account=personal home=work
```

元の口座の使用率が先回りの線を下回るまで戻さないのは、戻した直後にまた先回りで移す往復を避けるためです。

- 戻した時、**逃げ先の口座の folder に client が書いた会話の写し (`fallback_copy`) は、client 自身が消します。**
  消すのは、設定した口座の projects folder の直下にある `.jsonl` だけです。タブの会話の記録は消しません。
  2 つ以上の口座が同じ folder を共有している時は、何も消しません ([共有している時](#口座どうしが会話の記録の-folder-を共有している時))
- 全部のタブが逃げ先へ移っている間は、元の口座に新しい使用率の行が増えません。そのため戻るのは、線に届いていた
  窓の `*_resets_at` を過ぎた時です (7 日の窓が線に届いている間は、その窓が戻るまで戻りません)

### 両方が線に届いた時

元の口座が線に届き、逃げ先も [止める線](account-hold.md) に届いている時は、**タブを動かさず、今いる口座の上で止めます。**
線に届いた口座へタブを移すと、移した直後に続けての連絡が届き、線の上の口座で仕事が進んでしまうためです。

- 元の口座で動いているタブは移さず、止める線の仕組みが元の口座の上で止めます。答え続けているタブには、移すための区切りは
  頼まず、止めるための区切りを頼みます。log は次です

```
account fallback: not moved because personal is at its line too session=ses_0123456789ab account=work
```

- 逃げ先で動いているタブは逃げ先に残り、逃げ先の止める線で止まります
- 止まったタブは、**どちらかの口座が線を下回ったら、空いた方の口座で自動で続けます。** 元の口座が先に空けば元の口座へ戻し、
  逃げ先が先に空けば逃げ先へ移して、続けての連絡を 1 通送ります。線に届いている口座では続けません。判定・区切り・冷えの扱いは、
  上の移し方と戻し方と同じ部品です (止まったタブは眠っているので、区切りにあり、キャッシュは冷えています)。
  続け方と log は [止める線の、どちらかの口座が空いたら](account-hold.md#どちらかの口座が空いたら) にあります
- 止まっている間に別のタブから届いた連絡は、タブを起こさずに預かり、続けた後に届けます
  ([止める線の、止まっている間](account-hold.md#止まっている間))

### 逃げ先が線に届いた時

逃げ先の口座に [止める線](account-hold.md) (`hold`) があり、逃げ先で動いているタブの口座がその線に届いたら、
**キャッシュを待たずに、次の区切りで元の口座へ戻します。** 逃げ先の線は、7 日の窓の曜日ごとの線 (`seven_day_at_pct`) と、
5 時間の窓の線 (`five_hour_at_pct`) です。

- 戻すのは、**元の口座が線に届いていない時**だけです。元の口座も線に届いているなら、タブは逃げ先に残り、逃げ先の
  止める線で止まります。仕事が止まるのは、元の口座も逃げ先も線に届いている時だけです ([両方が線に届いた時](#両方が線に届いた時))
- 元の口座の使用率が分からない時 (行が 1 つも無い時) も、タブは逃げ先に残ります
- 答え続けているタブには、区切りに来てくれるよう 1 回だけ頼みます ([答え続けているタブ](#答え続けているタブ))
- 戻した時の log は次です

```
account fallback: back because personal is at its line session=ses_0123456789ab from=personal to=work stopped_by_limit=False continuation_owed=False
```

## 口座を固定

タブごとに「口座を固定」できます。固定したタブは、**元の口座が線を超えても、元の口座に残ります。** 他のタブが
線で逃げ先へ移る間も、残りの枠を使い続けたい要のタブ (まとめの階層のタブなど) に使います。

- 付け外しは、会話の一覧の各行の ⋯ メニューの「口座を固定」/「口座の固定を外す」です。口座を 2 つ以上設定している
  時だけ出ます。固定したタブは、口座の札の前に 📌 が付きます
- 口は `PATCH /sessions/{タブの id}` の `account_pinned` (`true` / `false`) です。タブの名前や通知の設定を変える口と
  同じです。印はタブの定義 (`session_meta.json`) に保存します。設定ファイルには書きません
- 固定したタブは、見回りも、眠っているタブを起こす時の移し替えも、移しません
- **画面で口座を移すと (⋯ メニューの「別の口座で続ける」、`POST /sessions/{タブの id}/account`)、移した先の口座に固定が
  付きます。** 手で選んだ口座へ見回りが数分で移し直すと、選んだ意味が無くなるためです。印は口座を書く同じ手順の中で付き、
  外すのは上の「口座の固定を外す」です。時間では外れません。固定が残っていれば 📌 で気づけます
  - 今動いている口座を選んでも、タブの本来の口座がその口座になり (逃げ先で動いていた時は、元の口座から付け替わり)、
    固定が付きます。印が付いたまま本来の口座が別だと、固定は逃げ先のタブを本来の口座へ戻すので、選んだ口座から戻されます
  - 見回りの移しでは付きません
  - 見回り・上限が戻った時の続けが同じタブを扱っている間は、移しは `409` (`account_busy`) で断られます。少し待って
    もう一度押します
  - 会話を書き出せずに移せなかった時は、固定も付きません。移した先で開けなかった時は、移っているので固定が付きます
- **印が付いた時に逃げ先で動いているタブは、次の区切りで元の口座へ戻します** (線を超えていても)
- [上限が戻った時の続き](limit-resume.md) は、印に関係なく効きます
- 子のタブは、子の本来の口座が親の本来の口座と同じ時だけ、立てた時に親の印を継ぎます ([Accounts by tier](#accounts-by-tier))
- 印を外すと、タブの本来の口座は [段の口座の表](#accounts-by-tier) の口座に戻ります (表がそのタブに何も言わなければ、そのままです)

## Accounts by tier

An agent with a launcher works in tiers (a folder of the agent: `normal`, `tiers/<A>`,
`tiers/<A>/tiers/<B>`). The table of accounts by tier says, for each tier, which account its tab belongs to and
which account the child tabs it opens start on. A typical use is to keep the tab that leads some work on the account that
has that work's tools, and run its children on another one.

Without the table, a tab stays on the account it has, a tab placed for a new tier takes the account of the tier above
it, and **a child tab starts on the default account** (it does not take its parent's account).

```json
"tier_accounts": {
  "default": { "parent": "personal", "child": "personal" },
  "tiers": {
    "3f2a9c01d4e7": { "label": "Company", "parent": "work", "child": "personal",
                      "hierarchy": true, "above": [] }
  }
}
```

A row is keyed by a mark made from the tier's path (the first 12 hex digits of its sha256), so the path of a tier is
written in no setting, answer or log. You do not make the mark yourself: name a tab that works in the tier.

```sh
tabs tier-account <tab id or name> --label Company --parent work --child personal
tabs tier-account <tab id or name> --hierarchy --label Company --parent work --child personal
tabs tier-account <tab id or name> --remove
tabs tier-account --default --parent personal --child personal
tabs tier-account <tab id or name> --only-parent personal --only-child none
```

The settings screen writes the same table (`tier_accounts` of `GET` / `PUT /settings`). A row covers its tier and the
tiers in its folder, and the longest one wins. A tier no row covers takes `default`.

### Hierarchies: setting a whole folder of tiers at once

A row with `"hierarchy": true` is a hierarchy: a tier and all the tiers in its folder. `default` is always the
hierarchy of every tier that no other hierarchy holds. Writing a hierarchy (`tabs tier-account <tab> --hierarchy ...`,
`--default`, or the settings screen's "Save (the tiers inside too)", which is
`POST /settings/tier-accounts/hierarchy` with `{"hierarchy": "<mark>" | "default", "parent", "child", "label"?}`) gives
all of its tiers the same `parent` and `child`: it writes the hierarchy's row and **removes the rows of single tiers
inside it** that were set one by one. Rows outside it, other hierarchies and their own rows stay. The answer carries the
counts of the tabs it changed, as every write of the table does, and how many rows it removed (`removed_rows`).

A row inside a hierarchy is found by `above`: the marks of the tiers that hold the row's tier, which the client writes
with the row. A row written before `above` was kept gets it from the tabs that work in its tier; where no tab tells it,
the row counts as inside no hierarchy, so only a write of `default` removes it. A hierarchy inside another hierarchy is
a hierarchy row, so the outer one's write keeps it, and removes the rows of single tiers in both.

### One account only (`only`)

`parent` and `child` say where the tabs of a tier go by default, and tabs still move to the fallback of their account at
its line. When one account has to carry everything (the other is short of usage), a row or `default` takes an `only`:

```json
"only": { "parent": "personal", "child": "work" }
```

- `only.parent`: the tabs of the tier belong to that account whatever `parent` says. `only.child`: the children they
  open belong to it whatever `child`, `tabs new --account` and the parent's own choice say.
- **A tab kept on an account is never moved off it to a fallback**: not by the patrol, not when it wakes up, not in a new
  conversation. When it runs elsewhere it comes back: at the next break to an account without a fallback, or when the
  account it runs on is at its own line, and once its cache is cold to one that has a fallback. The
  [hold line](account-hold.md) of the account still stops the tab at its line, and so does the fallback line of its own
  account (no other account is offered): the tab stops at a break there, and goes on once the usage is under the line. This
  is not a pin: nothing is pinned, and a pinned tab stays as it is.
- `parent` and `child` stay in the row as the default. Taking `only` off gives them back; the settings screen shows
  "Default (<value>)", "<account> only" for each side, and the values under "Change the default values".
- Writing `only` changes which account the tabs belong to and nothing else: it moves no running tab by itself, and a
  deployment writes no `only`. A tab moves at the next break, when it wakes up or at its rollover, like any change of the
  table.
- A hierarchy's `only` is its row's: a row added inside the hierarchy later does not take it.
- An `only` that cannot be used (not an object of `parent` and `child`, or naming something that is not an account) is
  left out alone; the row stays and the settings report why. Older clients ignore `only`, and writing the table with one
  puts the tabs back on the row's values: take `only` off before going back.

```sh
tabs tier-account <tab> --only-parent personal      # sets one side, keeps the other as the row has it
tabs tier-account <tab> --only-child none           # takes a side off
tabs tier-account <tab> --hierarchy                 # writes the row as it is again, for every tier inside it
```

The first line of the answer says the `only` the row has and the accounts it gives with `only` applied. A command with
`--only-…` and nothing else works on a row that is there.

### Which account a child starts on

The first of these that names one:

0. `only.child` of the parent tier's row (or `default`): it overrides all the others. If `tabs new --account` names the
   very account that is forced, the name is kept. Otherwise the answer of `tabs new` and `tabs child-account` says which
   choice was overridden
1. `tabs new ... --account <account>`
2. the account chosen for the children of the parent tab (`child_account`, `PATCH /sessions/{id}`)
3. `child` of the parent tier's row
4. `child` of `default`, or the default account

That account is the one the child belongs to. As with any new conversation, a child whose account has a
[fallback](#設定) starts on the fallback while its own account is near its line. A child opened with `--account` naming
an account that has a fallback is pinned to it, so that it does not start elsewhere without the tools it was opened for.
`tabs new` prints the account the child runs on, and warns when that account is at its
[hold line](account-hold.md), where the child would stop at once (with `only.child` it says the child waits until the
account is under the line, since no other account is offered).

### What writing the table does to the tabs that exist

Every write of the table, also of the same values, sets which account the tabs belong to: every tab of a tier the table
speaks for, except pinned tabs. A child tab, and a fork of one, belongs to `only.child`, else the account its parent
chose for its children, else `child` of the tier. Nothing is stopped and no tab is moved by the write itself: only the
account a tab belongs to is written, never the account it runs on. A tab moves to the account it now belongs to the way
it always does: at a break (at once to an account without a fallback, once its cache is cold to one with a fallback),
when it wakes up, or at its rollover (a new conversation starts on the account the tab belongs to unless that is at its
hold line).

The answer counts the tabs it changed (`rewritten`), the tabs that already belonged there (`unchanged`), the pinned tabs
it left (`pinned`: the operator's pins and the pins a child got from `--account` naming an account with a fallback or from
its pinned parent), the tabs it left as they are (`kept`) and the tabs another part of the client was moving at that
moment (`busy`; write the table again to take those). Left as they are are the children opened with `--account` (unless
`only.child` names another account, which takes the place of the name), the children whose parent is gone (unless
`only.child` names an account), and the children opened before these were kept.

A tab opened with the + button is not placed by tier; writing the table again brings it in line.

### Talking to another machine

`agent_message_peers.<name>.accounts` limits which tabs may talk to another machine, by the account a tab belongs to.
A child tab passes only when both its own account and the account its parent belonged to are in that list, so running
children on a different account does not open a way their parent does not have.

## 見え方

- 会話の一覧の口座の札は、**今動いている口座**を示します (移っている間は逃げ先)
- 別の機械へ連絡してよいかの判定 ([agent-messages.md](agent-messages.md) の `accounts`) は、**タブの本来の口座**で
  行います。逃げ先へ移っている間だけ送れるようにはなりません
- プッシュ通知は出しません
- backend の log に、移した・先回りで移した・戻した・写しを消した、が 1 行ずつ出ます

```
account fallback: moved session=ses_0123456789ab from=work to=personal stopped_by_limit=False continuation_owed=False
account fallback: moved ahead session=ses_0123456789ab from=work to=personal cold=quiet
account fallback: returned session=ses_0123456789ab from=personal to=work cold=quiet stopped_by_limit=False continuation_owed=False
account fallback: back because personal is at its line session=ses_0123456789ab from=personal to=work stopped_by_limit=False continuation_owed=False
account move: deleted the record the client wrote path=~/.claude/projects/-path-to-agent/3f2a….jsonl
```

留まっている理由も、同じ理由が続いている間は 1 回だけ出ます。

```
account fallback: returns when cold session=ses_0123456789ab account=personal home=work
account fallback: not moved ahead of the line because personal is at its line session=ses_0123456789ab account=work
```

上限で止まったまま残ったタブを、上限が戻った時に続けさせる仕組みは [limit-resume.md](limit-resume.md) です。

## 同じ口座でログインしている口座

設定の 2 つの口座が、実は同じ口座でログインしていることがあります (片方の `.claude.json` に、もう片方と同じアカウントでログインした場合など)。
その 2 つは上限を分け合うので、片方が上限に届けばもう片方も届き、逃げ先に選んでも逃げられません。client は気づけるよう、口座ごとの
`CLAUDE_CONFIG_DIR` の下の `.claude.json` (`CLAUDE_CONFIG_DIR` が無い口座は `~/.claude.json`) の `oauthAccount` を読み、アカウントの uuid と組織の uuid が
同じ口座を「同じ口座でログインしている」と見ます。比べるのはその 2 つの値の hash の頭 12 字だけで、uuid・メール・名前は答えにも log にも出しません。
file が無い・読めない・`oauthAccount` が無い口座は比べません。

- 会話を立てる時の口座の選びと、設定の画面の口座の欄に、`⚠ <相手の名前> と同じ口座でログインしています` を出します (`GET /accounts` の各口座の `same_login_as`)
- `GET /capacity` の `same_login` と `tabs capacity` の `warning:` の行に出ます ([子のタブ](child-sessions.md#立てる前にこの機械の今を見る-tabs-capacity))

client は警告を出すだけで、移す先を変えたり止めたりはしません。直すには、片方の口座で別のアカウントにログインし直すか、逃げ先の設定を外します。

## 動かない時

| 見えること | 原因 |
|---|---|
| 移らない | 口座に `fallback` が無い / 警告の出た `fallback` / 設定の後に backend を再起動していない / `rate-limits.jsonl` にその口座の行が無い |
| `account fallback: waits ... reasons=` が出続ける | 区切りに当たっていない。理由は上の表の通り。`turn_open` なら、タブには 1 回だけ区切りを頼んでいる ([答え続けているタブ](#答え続けているタブ)) |
| `account fallback: could not move ...` が出る | 会話を写せない (切れ目がまだ無い等) / `lineage_hook` が失敗した / 移した先で会話を開けなかった。次の回にもう一度試す |
| 一度も動いていないタブの口座が逃げ先のまま動かない | 起動の途中・端末の shell で命令が走っている・claude が居る・会話を持つ、のどれか ([claude の居ないタブ](#claude-の居ないタブ))。`account settle: … stays` が出ていれば、動ける口座が無い |
| 先回りで移らない | `ahead_pct` が 0 / タブのキャッシュが冷えていない (動いているタブは線を超えるまで移さない) / 逃げ先が止める線に届いている (`not moved ahead of the line` が出る) / 元の口座が先回りの線にまだ届いていない |
| 止まったタブが、片方の口座が空いても止まったまま | [止める線の動かない時](account-hold.md#動かない時) の「逃げ先を持つ口座のタブが、どちらかの口座が空いても止まったまま」 |
| 戻らない | 元の口座の使用率の行が、まだ先回りの線 (`ahead_pct` が 0 なら線) 以上で `*_resets_at` が先 / タブが区切りにいない / タブのキャッシュがまだ温かい (`returns when cold` が出る) |
| 口座の `projects` を共有にしたのに、移すと新しい会話の file ができる | そのまま開き直せる条件を満たしていない ([共有している時](#口座どうしが会話の記録の-folder-を共有している時))。画面から手で移した / 会話の最後が答えの無い道具の呼び出しや答え中のターン / 記録が行の途中で終わっている。新しい file は移し元と同じ folder にでき、移し元は残る |
| 上限で止まったのに移らない | 会話の最後の行が上の形の行でない (一時的な混雑など)。または元の口座の使用率が線に届いていない |
