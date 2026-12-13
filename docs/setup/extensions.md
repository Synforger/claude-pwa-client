# 拡張を載せる (任意)

別のアプリ (= 自分で作った Web UI) を、 PWA の上部バー右端の 🧩 から開ける**拡張**として載せる手順。
拡張はチャットの上に帯で開くか、 入力欄の上を全部使う頁として開き (= 拡張ごとに選ぶ)、 開いている間もチャット入力欄はそのまま使える。 閉じても拡張の
画面は裏で動き続ける (= 音の再生や接続が切れない)。

拡張の中身は claude-pwa-client の repo に入れない。 本体が知るのは「拡張の名前・アイコン・id・port」
だけで、 拡張への経路は Tailscale Serve が持つ。

## 仕組み

```
[Smartphone]                        [Host machine]
  PWA ── https://<host>/ ─────────▶ backend (claude-pwa-client)
   └ iframe ── https://<host>:<https_port>/ext/<id>/ ──▶ 拡張のプロセス (127.0.0.1:<port>)
                        ↑ Tailscale Serve が <https_port> の /ext/<id> を転送
```

- 拡張は PWA と同じ host 名の別の port に載る (= 別の origin)。 画面は、 今開いている host 名と
  拡張の `https_port` から URL を組む。 拡張の頁は、 PWA が画面に保存した物 (localStorage など) を読めない。
  cookie は port で分かれないので、 秘密を cookie に置かない
- `https_port` を書くのは、 client の origin に別の process の頁を載せないため (= 画面共有の moonlight-web-stream の埋め込みを持たないのも同じ理由)
- `https_port` を持つ拡張は届くかを確かめずに 🧩 の一覧に並ぶ (= 別の origin の返事は画面から読めない)
- 本体は拡張に何も渡さない (= token もテーマも渡さない)。 認証が要るなら拡張が自分で持つ

## 1. 拡張を用意する

拡張は HTTP で自分の画面を配る 1 プロセス。 満たすことは 4 つ:

1. **`127.0.0.1` で待ち受ける** (= tailnet 側の入口は Tailscale Serve の 1 つだけにする)
2. **`/` への `GET` に 2xx を返し、 別の origin の枠に入ることを許す** (= `X-Frame-Options` を返さない。
   要求元を確かめる拡張は、 画面の file だけは別の port の頁からの枠の読み込み (`Sec-Fetch-Site: same-site`) を通す)
3. **画面から自分を呼ぶ URL は相対で書く** (= `fetch('api/status')`、 `<audio src="stream.ogg">`)。
   `/` 始まりで書くと `/ext/<id>/` の外に出て届かない
4. **自分の画面からの要求は、 同じ origin の要求として受ける** (= `Origin` は `https://<host>:<https_port>`)

Tailscale Serve は `/ext/<id>` を取り除いてから転送するので、 拡張のプロセスには `/ext/<id>/api/status`
が `/api/status` として届く (= 拡張は自分がどこに載っているかを知らなくてよい)。

## 2. Tailscale Serve に載せる

PWA 本体を 443 の `/` に載せ済み (= [path-a-chat.md](path-a-chat.md)) の前提で、 拡張ごとに 443 以外の
port を 1 つ選んで 1 行:

```bash
tailscale serve --bg --https=<https_port> --set-path=/ext/<id> http://127.0.0.1:<port>
```

`tailscale serve status` で `<host>:<https_port>` の下に `/ext/<id>` が並んでいれば載っている。
443 に同じ拡張の行が残っていたら外す: `tailscale serve --https=443 --set-path=/ext/<id> off`。

## 3. `backend/config.json` に宣言する

```json
"extensions": [
  { "id": "<id>", "title": "<name>", "icon": "🎛", "https_port": <https_port>,
    "urls": { "local": "http://127.0.0.1:<port>/" } }
]
```

- `https_port`: Tailscale Serve でこの拡張を載せた port。 443 は PWA 本体の port なので書けない。 書かないと
  枠は PWA と同じ origin の `/ext/<id>/` を開き、 その頁は PWA が画面に保存した物を読める
- `urls.local` (任意): 画面を `127.0.0.1` か `localhost` で開いた時 (= この Mac の直) に開く URL。 そこでは
  `https_port` は配られていないので、 書かない拡張は「Mac の直では開けない」と出る
- `id` (必須): 英小文字・数字・ハイフンの 32 文字まで (= 先頭はハイフン不可)。 Tailscale Serve の
  `/ext/<id>` と揃える
- `title` (任意): ボタンの説明と iframe の title。 未指定なら `id`
- `icon` (任意): 🧩 の一覧で名前の前に出す文字 (= 絵文字 1 つを想定)。 未指定なら 🧩
- `view` (任意): 開き方。 未指定なら帯で開く。 `"page"` と書くと頁として開く (= 下の「帯と頁」)

書いたら backend を再起動する (= `task restart`)。 不正な entry はその 1 件だけ捨てられ、 理由が
起動ログに `runtime check: config.extensions[<n>] dropped: ...` として出る。

## 帯と頁

拡張の開き方は 2 通りで、 拡張ごとに `view` で選ぶ。

| `view` | 開いた時の形 | 向いている物 |
|---|---|---|
| `"band"` (= 未指定の時) | チャットの上の帯。 メッセージの一覧は下に残る。 高さは取っ手で変えられる | チャットを読みながら横に出しておく物 (= 操作盤、 再生の画面) |
| `"page"` | 上部バーと入力欄の間を全部使う。 開いている間、 メッセージの一覧は隠れる。 決める高さは無い | 読み物 (= 文書、 一覧、 表) |

どちらも、 開いている間チャット入力欄はそのまま使え、 ✕ か 🧩 で閉じる。 頁を閉じると、 会話の
最新の位置に戻る。

## 使い方

- 上部バー右端の 🧩 をタップすると、 最後に開いた拡張を開く / 畳む (= 端末ごとに覚える、 初回は一覧の先頭)。 長押し (= PC は右クリック) で一覧が開き、 別の拡張を選べる。 畳んでも拡張は動き続ける
- 開けるのは同時に 1 つ (= 別の拡張や 🗂 Deck を開くと、 今の拡張は畳まれる)
- 帯 (= `view` が未指定か `"band"`) の高さは下端の取っ手をドラッグして変えられる (= 画面の 15〜70%、 初期 30%、 端末ごとに保存)。 拡張の画面は、 高さが変わっても縦に詰まって収まる作りにしておくと使いやすい
- 右上の ✕ で畳む (= 拡張は動き続ける)。 帯では、 その左の ⛶ で全画面にもできる

## 詰まった時

| 症状 | 見るところ |
|---|---|
| 🧩 の一覧に出ない | `curl https://<host>/extensions` に載っているか (= `config.json` の書き損じは起動ログ) |
| 枠が白い / つながらない | `curl -I https://<host>:<https_port>/ext/<id>/` が 2xx か (= 拡張のプロセス / Tailscale Serve の行) |
| 枠に 403 が出る | 拡張が要求元を確かめていて、 別の port の頁からの枠の読み込みを断っている (= § 1 の 2) |
| 開くと PWA 本体の画面が出る / 404 | 拡張の画面が `/` 始まりの URL で自分を呼んでいる (= 相対 URL にする) |
| 開いた直後だけ動いて、 閉じると止まる | 拡張の側で `visibilitychange` 等を見て止めていないか (= 本体は iframe を破棄しない) |
