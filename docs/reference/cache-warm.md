# 黙ったタブの温め

プロンプトキャッシュは、最後に使ってから 1 時間で切れます。切れた後にタブへ話しかけると、Claude は会話の全部を
キャッシュに書き直してから答えるので、長い会話ほど 1 回の起こしが高くつきます。温めは、黙っているタブに、
キャッシュが切れる前に短い 1 通を打ち、Claude に 1 語だけ返させる仕組みです。読んだ時点から持ち時間が 1 時間に
戻るので、次に話しかけた時も会話はキャッシュから読まれます。1 回の温めは会話をキャッシュから読むだけの値段で、
書き直しより 1 桁安く済みます。

既定では何もしません。使うエージェントにだけ、設定を足します。

## 設定

`backend/config.json` の、使いたいエージェントに `warm` を足します。階層ごとに変える時は、エージェントの `tiers` に書きます
([config.md](config.md) の `tiers`)。

```json
"agents": {
  "agent_a": {
    "sleep": { "minutes": 60 },
    "warm": { "minutes": 55, "times": 4, "min_context_pct": 10 }
  }
}
```

| 項目 | 意味 |
|---|---|
| `minutes` | キャッシュの齢 (= 会話が最後に API を呼んでからの分数) がこの分数に届いたら打つ。1〜59 の整数 |
| `times` | 1 回の黙りの間に打つ回数の上限。尽きたら、そのまま冷える。1 以上の整数 |
| `min_context_pct` | context がこの割合より小さい会話は温めない (= 冷えても書き直しが安い)。0〜100、書かなければ 0 |

- `minutes` か `times` を 0 にすると止まります。値が範囲の外の時も止まり、backend の起動の log に
  `warm: setting agents.<agent>.warm.… ` が 1 行ずつ出ます
- `minutes` は、そのエージェントの眠りの分数より 2 以上小さくしてください。そうでないと先に眠り、温めは打たれません
  (起動の log が名指します)
- 子のタブ (`child_agent`) と、聞かれる用のエージェント (`"ask": true`) のタブは、書いても温めません

## 打つ時と打たない時

見回りは 60 秒ごとに全部のタブを見ます。打つのは、キャッシュの齢が `minutes` 以上 60 分未満で、その黙りの間の
温めが `times` に届いておらず、次のどれにも当たらないタブだけです。打たなかった理由は log に出ます。

| 当たる物 | 理由の語 |
|---|---|
| キャッシュの齢が 60 分以上 (= もう切れている。打つと書き直しになる) | `cache_gone` |
| 温めが尽きた・温めの turn が使用量の上限か API の誤りで切れた | `spent`・`warm_stopped` |
| その会話で、温めの返事が道具を呼んだか、決めた 1 語でない事を言った | `warm_broken` |
| 眠っている・眠らせている最中・Claude が居ない | `asleep` |
| 起こされた後に、まだ何も答えていない | `not_answered_since_wake` |
| context が入れ替えの線 (`rollover.working.context_pct`) 以上 (= 入れ替えが受け持つ) | `over_working_line` |
| context が `min_context_pct` 未満 | `small_context` |
| 入れ替えの締めを頼まれた (期限切れを含む) | `close_asked` |
| 今いる口座の使用率が読めない・100% に届いた・止める線か逃げ先の線とその幅に届いた | `account_not_clear` |
| 口座を固定したタブ・逃げ先の口座へ移っているタブ | `pinned`・`moved` |
| 会話が上限の止まりで終わっている・上限の後の続きが残っている | `limit_stop` |
| 最後の turn が中断・API の誤り・答えの長さなどで切れている (= 止まった仕事の続きを起こさない) | `turn_not_clean` |
| メモリが逼迫している ([sleep.md](sleep.md#メモリの逼迫)) | `short_of_memory` |
| 返事の声が点いている (= どれかの画面の 🔊 か、 返事を声にしている app の通話) | `read_aloud` |
| 端末の入力欄に文が在る・入力欄が読めない (= 打つと入力欄を消してしまう) | `typing` |
| 眠りの間に預かった連絡・起動待ちの文が、このタブを待っている | `mail_waiting` |
| 区切りでない (答えている・裏の命令・予約・定期実行・道具の結果待ち・通話・許可の窓・起動の途中)・口座の振り分けの頼みや借りが在る | 眠りと同じ語 ([sleep.md](sleep.md#眠らせる条件)) |

- 画面の入力欄の下書きは端末に届いていないので、温めの妨げになりません
- 打つ時はタブの印を取り、その中でもう一度判定してから打ちます。眠り・口座の見回りとは重なりません
- 打ったのに記録に現れない (= メニューに打った) 温めも数に入れ、`minutes` が経つまで次を打ちません

## 打つ文と返事

```
Sent by the client (the operator did not type this):
<cache-warm n="1" of="4">
This only keeps the prompt cache of this conversation warm. Reply with exactly: warm-ok
Call no tool, start no work and act on nothing earlier in the conversation; it waits for the operator.
</cache-warm>
```

1 行目は client の連絡の行なので、人の発話とは数えません (入れ替えの頼みの数・人の最後の発話)。返事が道具を呼んだり
ほかの事を言ったりしたら (破れ)、その会話では二度と温めません。温めの turn が使用量の上限か API の誤りで切れても、
上限明けの続け ([limit-resume.md](limit-resume.md)) と誤りの後の続け ([error-resume.md](error-resume.md)) は送りません。

## 見え方

- 画面の会話には、温めの文もその返事も出ません。会話の数にも数えないので、一覧の並びも動きません
- 温めの turn は通知を鳴らさず、未読の印も付けません (一覧の推論中の印も出ません)
- 会話の記録 (jsonl) と端末の画面には残ります

## 眠りと入れ替えとの順

- 温めは眠り ([sleep.md](sleep.md)) を延ばしません。眠りの静かな時間は温めの行を数えず、温めでない最後の行から
  `sleep.minutes` で眠ります。眠りの在るエージェントでは、温めは静かな区間ごとに 1 回です (`times` が 2 以上でも、
  2 回目の前に眠ります。話しかけて起こすと、また 1 回温められます)
- 入れ替え ([rollover.md](rollover.md)) は作業中の線だけで決まります。線を越えたタブは温めず、温めの封筒と返事が
  積もって線を越えたタブは、次に入れ替えが頼みます

## 記録 (backend の log)

| 行 | 出る時 |
|---|---|
| `warm: sent session=… n=… of=… cache_age_minutes=… context_pct=… ok=…` | 打った時 |
| `warm: answered session=… n=… cache_read=… cache_write=… input=… output=… seconds=…` | 温めの turn が終わった時 (その返事の使用量) |
| `warm: broke session=… n=… tool=<道具の名前>` か `reply=<返事の頭 40 字>` | 返事が破れた時 (最初に破った物) |
| `warm: spent session=… n=… reason=…` | その黙りの温めが尽きた時 (1 回) |
| `warm: not sent session=… reasons=…` | 打つ齢なのに打たなかった時 (理由の組が変わった時だけ) |
