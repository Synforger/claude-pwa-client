# Troubleshooting

セットアップ / 運用時にハマりやすい事例と復旧手順。

## Tailscale: Chromium 系ブラウザで HTTPS 証明書エラー

`NET::ERR_CERTIFICATE_TRANSPARENCY_REQUIRED` 等で接続が拒否される場合。 Tailscale が
発行する Let's Encrypt 証明書周辺で Chromium 系ブラウザが拒否するケースが Tailscale 側の
既知 issue として残存している
([tailscale/tailscale#16179](https://github.com/tailscale/tailscale/issues/16179))。

以下を順に試す:

1. **シークレット / プライベートウィンドウで開き直す** (過去の cert state を回避する。
   上記 issue で workaround として有効報告あり)
2. **Tailscale 管理画面で HTTPS Certificates が有効か確認する**
   ([Tailscale docs](https://tailscale.com/docs/how-to/set-up-https-certificates))
3. **OS の時刻が正しいか確認する** (時刻ズレが大きいと CT 検証に失敗する)

上記で解決しない場合、 direct IP の HTTP フォールバックで暫定回避できる。 backend は通常ホスト機の中
(= `127.0.0.1`) でだけ待ち受けているので、 この回避を使う間だけ `--host 0.0.0.0` で起動し直す:

```
http://<your-tailscale-ip>:8765
```

- **`--host 0.0.0.0` の間は、 同じ LAN の機器からも認証なしで backend に届く**。 信頼できる LAN でだけ使い、
  証明書の問題が解決したら `--host 127.0.0.1` に戻す
- `<your-tailscale-ip>` は Tailscale 管理画面または `tailscale ip` で確認できる (`100.x.x.x`)
- tailnet 内の通信は WireGuard で暗号化されているため、 HTTPS を剥がしても tailnet 内では
  実害が出ない
- HTTP URL のままでもホーム画面追加 (PWA 化) は可能

## Tailscale serve: 状態確認 / 解除

```bash
tailscale serve status        # 現在の serve 設定を表示
tailscale serve reset         # 全 serve 設定をクリア
tailscale serve --bg http://localhost:8765    # backend を / に再マウント
```

複数の mount (= `/` に backend と、 [拡張](../setup/extensions.md) の port) を併用する
場合は `tailscale serve status` で意図通りに登録されているか確認する。

## backend: import 事故 / `__pycache__` 残骸

backend のサブパッケージ構成や import 構造を変更した時は、 古い `__pycache__/*.pyc` が
import 事故 (= 旧名 module が残って ImportError) の温床になる。 再起動前に下記で purge:

```bash
find backend -name __pycache__ -type d -exec rm -rf {} +
```

リネーム / 移動を伴う backend の構造変更後に「直したはずなのに ImportError が出続ける」
場合はまず purge を疑う。

## backend: しばらく何も答えなくなる (機械が重い時など)

画面が固まる・送信が返らない・タブへの連絡が遅れる時は、 backend の event loop が止まっていないかを見る。 loop が
15 秒以上止まると、 backend は全 thread の stack を log の folder の `loop-stall.log` に書き、 loop が戻った時に
`backend.error.log` に 1 行出す。

```
loop stall: the event loop stood still 42s; the stacks are in <log folder>/loop-stall.log
```

`loop-stall.log` の `Timeout (...)!` から次の `--- the stacks above ...` の行までが 1 回分。 event loop の thread
(= 下の方に `run_forever` の行がある stack) のいちばん上の行が、 loop を止めていた呼び出し。 `Current thread` と
書かれた thread があれば、 それは GIL を握ったまま他の thread を全部止めていた呼び出し。 その stack を添えて issue
を出す。 機械そのものが重いだけなら、 macOS の log (`log show`) は同じ時刻にも出続けている。

## backend: 固まったまま戻らない時の見張り (watchdog)

backend の process は生きているのに何も答えなくなった時、 launchd の `KeepAlive` は process が死なない限り起こしません。
`python -m backend.watchdog` は、 backend とは別の process で `/healthz` を見て、 答えなくなったままなら launchd の job を起こす
見張りです。 常駐せず、 launchd が 30 秒ごとに起こして、 1 回見て終わります。

**見るもの**: `http://127.0.0.1:<port>/healthz` に 10 秒の時間切れで 1 回 GET します。 200 が返れば「答えた」、 それ以外
(繋がらない・10 秒答えない・200 以外) は「答えない」です。

**起こす時**: 「答えない」が 120 秒以上続いた時だけです (launchd は前の回の終わりから 30 秒を数えるので、 答えない間は 40 秒おきに見て 4 回目で起こし、 固まってから 160 秒ほどで起こします)。

- job が launchd に居る (`launchctl print gui/<uid>/<label>` が通る): `launchctl kickstart -k gui/<uid>/<label>`
- job が launchd に居ない: `launchctl bootstrap gui/<uid> ~/Library/LaunchAgents/<label>.plist`

起こした後の 120 秒は、 答えなくても数えず、 次の起こしも打ちません (起動の途中を固まりと見ないため)。 その後も答えなければ、
そこから 120 秒を数え直します。

**残すもの**: 状態の file `<data folder>/watchdog/<label>.json` に、 答えなくなった最初の時刻 (`stalled_since`) と、
起こした時刻 (`kicked_at`) を持ちます。 答えたら消え、 どちらも無ければ file 自体がありません。 data folder は backend と同じ置き場
(`backend/_common/paths.py`) なので、 backend の job と同じ環境変数 (`AGENT_PLATFORM_ROOT` など) で起こしてください。
`--state-file` で置き場を直に指すこともできます。

**出すもの**: 標準出力に、 時刻つきの英語 1 行を、 答えなくなり始めた時・起こした時 (載せ直した時を含む)・答えが戻った時にだけ出します。
答え続けている間は何も出さないので、 launchd の log は増えません。

```
2026-12-19T22:50:01+09:00 watchdog com.claudepwa.client: no answer from http://127.0.0.1:8765/healthz within 10s, counting from now
2026-12-19T22:52:01+09:00 watchdog com.claudepwa.client: no answer for 120s; woke with `/bin/launchctl kickstart -k gui/501/com.claudepwa.client`
2026-12-19T22:53:01+09:00 watchdog com.claudepwa.client: answering again 60s after the wake
```

**宣言の例** (backend の plist と並べて置く、 見張りの LaunchAgent。 `/path/to/claude-pwa-client` は自分の置き場に書き換える):

```xml
<key>Label</key>
<string>com.claudepwa.client.watchdog</string>
<key>ProgramArguments</key>
<array>
  <string>/bin/bash</string>
  <string>-lc</string>
  <string>cd /path/to/claude-pwa-client && exec python3 -m backend.watchdog --port 8765 --label com.claudepwa.client</string>
</array>
<key>StartInterval</key>
<integer>30</integer>
<key>RunAtLoad</key>
<true/>
<key>KeepAlive</key>
<false/>
```

標準ライブラリだけで動くので、 `python3` は uv の環境でなくても構いません。 引数は `--port` と `--label` が必須で、
`--stall-sec` (既定 120)・`--timeout-sec` (既定 10)・`--url`・`--state-file`・`--launchctl` (試験用) で変えられます。

## 送った発話に「⚠ Not delivered to claude」 が付く

画面がその発話を「届かなかった」 と決めた印で、 文は入力欄に戻る。 画面は印を付けるたびに、 なぜそう決めたかを
`backend.error.log` に `sw-log` の 1 行で残す。

```
sw-log: {"stage": "send:failed", "sid": "ses_…", "path": "text", "status": null, "error": "AbortError: …", "reason": null, "elapsedMs": 10012, …}
```

- `path`: `text` (文だけの送信)・`files` (添付つきの送信)・`held` (起動を待つ間に預けた文が、 起動の後に入らなかった)
- `status` と `error`: 送信の HTTP の答えの番号か、 答えが来なかった時の誤り。 `AbortError` で `elapsedMs` が 10 秒前後
  なら、 画面が答えを待ちきれずに諦めた (= backend の access log には、 同じ送信が後から 200 で残り、 文は届いていることがある)
- `reason`: backend が打たなかった理由 (`not_ready` = Claude が起動を知らせないまま時間切れ、 など)

## SW (Service Worker) 登録が失効した / 通知が来なくなった

PWA の Service Worker が古い世代のまま居座って Web Push を受け取らなくなる場合がある:

1. iOS Safari の場合は ホーム画面のアイコンを長押し → 削除 → 再度 共有 → ホーム画面に
   追加 で再登録する
2. 通知設定もリセットされるため会話一覧の ⚙ (= 設定) から「通知を有効にする」を再度実行する
3. backend 側で旧 subscription が残っている場合は backend 再起動で stale subscription を
   破棄する

`backend/secrets/` 配下の push subscription JSON を直接削除して backend を再起動すれば
完全リセットできる。

## PWA bundle が更新されない / 古い画面が固着する

SW (`frontend/public/sw.js`) の navigation fetch 戦略は **network-first (cache fallback)**
(= 2026-07-09 再改定)。 起動毎に最新 index.html を network から取得するので、 新 build は
明示操作なしで自動反映される。 オフライン時のみ cache (= 単一キー `/`) にフォールバックして
起動可能。 タブ状態 (= activeId 等) は localStorage にあり SW cache と無関係なので、
network-first でもリセットされない。 hashed asset (`/assets/*`) は内容不変なので cache-first。

iOS は裏に回した PWA をメモリが足りない時に落とし、 前面へ戻した時に起こし直す。 その読み込みは
「写しがあれば写しを使う」 読み方で頼まれ、 ブラウザの HTTP の写しに入口の頁が残っていると、
backend に問い合わせずにそこから起動する (= 写しを取った頃の build が、 何度 deploy しても立ち
続ける)。 なので SW は、 入口の頁を頼まれた読み方によらず `cache: 'no-store'` で network から取り、
backend は入口の頁を `Cache-Control: no-store` で配る (= SW の無い iPhone の app でも、 ブラウザが
入口の頁の写しを持たない。 `no-cache` では戻りの時に backend へ問い合わせず写しから起動することを、
Simulator の Safari で確かめている)。 画面は起動した時と前面へ戻った時に入口の頁を取り直して、
動かしている build が配られている build と違えば、 見られていない時に 1 回だけ読み込み直す。

この確かめを持たない古い build の画面が動き続けている時は、 新しい SW が有効になった時に SW が
その画面を読み込み直す。 読み込み直すのは、 client の画面 (= path が `/`。 `?ses=` の付いた物を含む) で、
かつ裏に回っている (= `WindowClient.visibilityState` が `hidden`) 物だけで、 見えている画面と
`/pptx/` など別の道具の頁は移さない (= 確かめを持つ画面は、 自分で移れることを SW へ名乗るので、 SW は触らない。
打ちかけの添付と声の通話を守る見送りが、 自分で移る時だけ効くため)。 記録 `sw-log` の `update:sw-navigate` には、
移した path の一覧 `moved` と、 見送った数 (= 見えていた画面 `skippedVisible`、 client の画面でない物
`skippedOther`) が残る。

**経緯 (= 2026-06-22 → 07-09 の反転)**: 一時期 navigation を cache-first にしていたが、
(a) 新 build が永遠に反映されない、 (b) キャッシュ key が URL 完全一致 (query 込み) のため
起動経路ごとの URL 違い (`/` / `/?ses=<sid>` / `/?_r=<ts>`) が別世代の index を分裂堆積し
「起動の仕方で新旧がばらつく (= たまに古い版)」 という更新地獄を生んだ。 network-first +
単一キー正規化で両方を根治。

**開いたままの画面** は、 次の時に新しい build が出ていないかを確かめる:

- 画面が起動した時
- 前面へ戻った時 (= 別のアプリから戻った / ロックを解除した)
- backend との接続が開いた時 (= 圏外で手元の控えから起動した画面も、 通信が戻ればここで移る)
- 開いている間は 10 分ごと

新しい build に気づいても、 画面が見えている間は読み込み直さない (= 読み込みの間は画面が黒い)。
気づいた時に見えていれば「移り待ち」にして、 次のどちらかの時に 1 回だけ読み込み直して新しい画面へ移る
(= 打ちかけの入力は残る):

- 裏へ回った時 (= `visibilitychange` で hidden になった時。 その場で読み込み直す)
- 裏で読み込み直せずに前面へ戻った時 (= 開いた直後なので、 起動と同じ見え方になる)

気づいた時に既に裏なら、 その場で移る。 画面が起動した直後の確かめで気づいた時は、 見えていても移る
(= 起動と同じ見え方)。 見えている間は、 時間が経っても、 10 分ごとの確かめでも読み込み直さない。
声の会話を開いている間と、 入力だけの音声入力が声を受けている間 (= 起動中・話している途中・文字にしている途中) と、
選んだだけで送っていない添付が在る間は、 読み込み直しを見送り、 無くなった時に画面が裏なら移る (= 見えていれば、
次に裏へ回った時に移る)。 入力だけの 🎙 が点いているだけなら見送らない (= 移ると 🎙 は消えるので、 押し直す)。

古い build が出た時は、 backend の記録の `sw-log` の行で何が起きたかを見る。 画面が起動するたびに
`update:boot` の行が出て、 `build` が動かしている build、 `served` が配っている build、 `container` が入れ物
(= `app` / `home-screen` / `browser`)、 `navigation` と `transferSize` が頁の読み込み方 (= `transferSize` が 0 なら
手元の控え) を表す。 `update:pending` は新しい build に気づいて移り待ちにした時 (= `from` / `to` / `container`。 service worker の
入れ替えで気づいた時は `to` が null)、 `update:reload` は新しい build へ移った時 (= `when` が移った時 =
`hidden` 裏へ回った時 / `foreground` 前面へ戻った時 / `boot` 起動の直後)、 `update:held` は違う build が
配られているのに移らなかった時の行で、 移ったばかりの build へは 10 分空くまで移り直さない。
見えている間に移っていないことは、 配備の後の `update:reload` に `when` が `hidden` / `foreground` / `boot` 以外が
無いことと、 `update:sw-navigate` の `moved` に見えていた画面が入らないことで確かめる。

iPhone の app の中でも同じに移る (= app を終了させて開き直さなくてよい)。

今の画面がどの build かは、 ドロワー (= 左上 ☰) → ⚙ (= 設定) の「↺ アプリを更新」 の横に
`build <名前>` で出る。 `task build` が最後に印字する入口の file 名 (= `index-<名前>.js`) と
同じなら最新。

`task build` は、 配っている folder を空にせずに載せ替える (= build の最中に開いた画面が
欠けた file を掴まない)。 直近 24 時間に配った build の file は残すので、 見られたまま移らない
古い build の画面も部品を読み込める (= 配った時刻は dist の隣の記録 `.dist-generations.json`。 今の build は
時刻に関係なく残る)。 24 時間より前に配った build の file は消える。 その画面が消えた部品を読みに行った時は、
自動で下の刷新が 1 回走る。

**手動刷新経路** (= 起動中 tab を即最新化したい時) = ドロワー (= 左上 ☰) → ⋯ メニュー →
「↺ アプリを更新」。 `SessionDrawer.handleReset` → `hardRefreshAppShell` が以下を実行:

1. `caches.delete(...)` で SW shell キャッシュを全削除
2. `registration.update()` で新 sw.js を install → activate 待ち
3. cache-bust クエリ付きで `window.location.replace(...)` ハードリロード

1 と 2 は合わせて最大 5 秒で打ち切り、 必ず 3 へ進む (= 圏外などで 1・2 が返らなくても、
押したのに何も起きない、 にはならない)。

**旧 cache-first 版 SW からの移行 (= 一度きり)**: cache-first 時代の SW が居座っていると
network-first 版 sw.js を cache-first で拒むため、 iOS では **ホーム画面アイコン長押し →
App 削除 → Safari で開き直して 共有 → ホーム画面に追加** で一度だけ完全再登録する。 以後は
network-first で自動最新化される。 `SHELL_CACHE` の名前は build が決める (= 画面の bundle か
sw.js が変わると名前が変わり、 旧世代の cache が一掃される)。

## セッション復旧: 直近の claude_sid を取り戻す

PWA タブ (= pwa_sid) の現 claude セッションが事故で消える / 古い backup binding に戻る /
誤って終了してしまった等で「さっきまでの会話に戻したい」 が発生する場合の復旧経路。

backend は **セッション終了ボタン (= `POST /sessions/{sid}/restart`) で claude を kill する
直前に、 その時点の claude_sid を `backend/data/session_history.json` に積む**
(2026-06-22 追加)。 pwa_sid あたり最新 3 件を新しい順で保持し、 同一 sid 連投は dedup、
4 件目以降は古い方から落ちる (= 肥大化しない)。

復旧手順:

```bash
# 1. 直近 3 件の claude_sid 候補を取得
curl http://127.0.0.1:8765/sessions/<pwa_sid>/history
# => {"entries": [
#      {"claude_sid": "734cb67f-...", "ended_at": 1782066736, "jsonl_path": "<jsonl-base>/734cb67f-....jsonl"},
#      ...
#    ]}

# 2. 復旧したい jsonl を確定したら resume 起動
#    (tmux の該当 pane で実行 or tmux send-keys 経由)
claude --resume <claude_sid>
```

backend ログ (`logs/backend.error.log`) を grep して `hooks/event recv: claude_sid=... ->
pwa_sid=<pwa_sid>` を辿る経路も使えるが、 上記 endpoint の方が速い。 履歴ファイルが存在
しない場合 (= 一度も restart していない) は空配列 `{"entries": []}` が返るので、 その時は
ログ grep に倒す。

注意: `DELETE /sessions/{sid}` (= 完全削除) はタブごと消えるため履歴を積まない。
restart (= 終了ボタン) 経路のみ。

## Sunshine (macOS): encoder hang 対策

`launchctl kickstart -k` (SIGTERM) での再起動時に、 ScreenCaptureKit / VideoToolbox の
リソースが graceful shutdown 中に中途解放され、 respawn 後の encoder 初期化でハングする
事例がある。

復旧手順:

```bash
kill -9 <sunshine pid>    # SIGKILL
# KeepAlive による 10 秒後の respawn でクリーンな状態で起動する
```

OS 再起動経由では発生しない。 SIGTERM 経路を避け SIGKILL → KeepAlive respawn を運用標準
にすると安定する。
