# iPhone の app を作る (任意)

iPhone では、 ブラウザで開いた画面はホーム画面へ出るとマイクも声も止まります。 この app は同じ画面を包み、
次の 2 つを足します。

- エージェントとの声の会話を、 裏に回っても続ける ([iPhone の app で話す](../reference/voice.md#iphone-の-app-で話す))
- Mac のタブのエージェントが、 iPhone の中の物を読み、 iPhone で操作する ([iPhone をエージェントの手にする](../reference/device-ops.md))。
  Siri・ウィジェット・ロック画面の進み具合・画面の配信もここに入る

画面そのものは backend から読み込むので、 画面の更新に app の作り直しは要りません。

どちらも使わないなら、 この app は要りません (= ブラウザの画面で全部の機能が使えます)。

## 要るもの

- macOS と Xcode 26 以降
- Node.js (= `frontend/` を build できる版)
- Apple ID (= 無料の物で足ります)
- iPhone (= iOS 15 以降) と、 Mac をつなぐケーブル
- iPhone から backend へ `https://` で届く URL (= [Tailscale Serve](https://tailscale.com/kb/1312/serve) など)

## 作る

```sh
cd shell
npm ci
CPC_SHELL_SERVER_URL=https://<host>.<tailnet>.ts.net npm run sync
open ios/App/App.xcodeproj
```

`CPC_SHELL_SERVER_URL` は、 iPhone から backend の画面を開く URL です。 `npm run sync` が app の設定に書き込みます
(= URL を変えた時は、 もう 1 度 `npm run sync` してから作り直す)。

### backend を 2 台以上切り替える

backend を複数の機械で動かしている時は、 `CPC_SHELL_SERVER_URL` の代わりに一覧を渡すと、 1 つの app で行き来できます。

```sh
CPC_SHELL_SERVERS='[{"name":"<名前 1>","url":"https://<host1>.<tailnet>.ts.net"},{"name":"<名前 2>","url":"https://<host2>.<tailnet>.ts.net"}]' npm run sync
```

- 1 番目が**主の先**です。 ウィジェット・Siri・画面の配信・[iPhone をエージェントの手にする](../reference/device-ops.md) 口・app の
  記録は、 どの画面を開いていても主の先と話します
- 会話の一覧の一番上、 ⚙ の左に、 今の先の名前の釦が出ます。 押すと次の先の画面へ移ります (= app は作り直さず、
  同じ画面の中で読み直すので、 通話は切れません)
- 移る前に app が行き先の `/healthz` を叩き、 8 秒以内に 200 が返った時だけ移ります。 返らなければ今の画面のまま
  「(名前) につながりません」 を出します
- 入力だけの聞き取りが動いていれば、 止めて最後の言葉を入力欄に入れてから移ります (= 5 秒で入らなければ、 移るかを
  訊きます)。 送っていない添付は移ると消えるので、 1 度訊きます
- app は最後にいた先を覚え、 次に開いた時はそこから始めます。 その先が答えない時は、 もう一度試すか、 別の先を開くかを
  訊きます
- ウィジェットと Siri からタブを開くと主の先へ、 一覧に在る機械の Deck のリンクを開くとその先へ、 移ってから開きます。
  移る前の確かめ (= 送っていない添付と、 最後の言葉) は釦と同じで、 「いいえ」 なら移らず、 そのリンクは開きません。
  画面の中のほかの先へのリンクは、 既定のブラウザで開きます (= app の中では移りません)

先の切り替えの判断 (どの先にいるか・リンクと page の行き先) は、 iPhone が無くても Mac で試せます。

```sh
task ios:servers-test
```

Xcode で:

1. 左の一覧で `App` を選び、 **Signing & Capabilities** の **Team** に自分の Apple ID を選ぶ
2. 同じ画面の **Bundle Identifier** を、 自分だけの名前に変える (= 例 `com.example.claudepwa`。 無料の Apple ID
   では、 他の人と同じ名前は使えない)
3. `Widgets` と `Broadcast` の target でも同じ **Team** を選び、 **Bundle Identifier** を 2 で決めた名前の後ろに
   `.Widgets` / `.Broadcast` を付けた物にする (= 例 `com.example.claudepwa.Widgets`。 app の中に入る extension は、
   app の名前で始まる必要がある)
4. iPhone をケーブルでつなぎ、 上の行き先に iPhone を選んで ▶ を押す

初めて入れた時は、 iPhone で次の 2 つを済ませます。

- **設定 → プライバシーとセキュリティ → デベロッパモード** をオンにする (= iPhone が再起動する)
- **設定 → 一般 → VPN とデバイス管理** で、 自分の Apple ID の app を **信頼** する

app を開いて 🔊 を押すと、 マイクの許可を訊かれます。

## 使う

backend に会話の部品を入れておきます ([iPhone の app で話す](../reference/voice.md#iphone-の-app-で話す))。

- 無料の Apple ID で入れた app は、 7 日で開けなくなります。 Xcode からもう 1 度 ▶ で入れ直すと、 また 7 日使えます
- app には、 組み込まれる部品 (= Capacitor・Pipecat・WebRTC) のライセンス表示が入っています
  (= `shell/ios/App/App/Acknowledgements.txt`)。 部品の版を変えた時は、 この file も新しい版の物に書き直します。
  一覧は repo の [THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md) にも載っています

## 落ちた時

app が落ちると、 iPhone はその時の記録を残します。 iPhone を Mac につないだまま (= ケーブルか同じ Wi-Fi)、 次で
落ちた理由と場所を出せます。 `<UDID>` は `xcrun devicectl list devices` の Identifier です。

```sh
task ios:crashes DEVICE=<UDID>                     # 一番新しい 1 件
task ios:crashes DEVICE=<UDID> SINCE=2026-10-15    # その日付から後の全部
```

「ended by: TCC — … NS…UsageDescription …」 と出たら、 その許可の文が `Info.plist` に足りていません
(= `task lint` の `ios-privacy-check` が、 足りない文をコードから探します)。

