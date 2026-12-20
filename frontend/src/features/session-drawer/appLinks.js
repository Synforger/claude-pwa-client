// app の中で、 app を開いた URL (= `claudepwa://open?ses=<sid>`) のタブを開く。 `&call=1` が付いていれば
// (= Siri の「通話」)、 そのタブで声とマイクの会話も始める。
//
// Deck の行や会話の URL (= `claudepwa://open?deck=..`) も同じ受け手が受け、 URL の query をそのまま画面へ渡す
// (= 読むのは URL の経路と同じ `openDeepLink`)。
//
// URL を出すのはホーム画面のウィジェット (= shell/ios/App/Widgets/TabsWidget.swift) と、 ブラウザや PWA の
// Deck の釦 (= _common/appLink.js)。 app 側の受け手は shell/ios/App/App/AppLinkPlugin.swift。 ブラウザの PWA では何もしない。

function capacitor() {
  return typeof window !== 'undefined' ? window.Capacitor : null
}

// app の中で、 app を開いた URL を受ける (= AppLinkPlugin の openSession と openDeck)。 タブなら onOpen(sid, { call })、
// Deck なら onDeck(query) (= host を除いた query の全部。 文字列の辞書) を呼び、 受けを外す関数を返す。
export function listenAppLinks(onOpen, onDeck = () => {}) {
  const cap = capacitor()
  if (!cap?.isNativePlatform?.() || !cap.isPluginAvailable?.('AppLink')) return () => {}
  const handles = [
    cap.Plugins.AppLink.addListener('openSession', ({ sid, call } = {}) => {
      if (sid) onOpen(sid, { call: call === true })
    }),
    cap.Plugins.AppLink.addListener('openDeck', (query) => {
      if (query?.deck) onDeck(query)
    }),
  ]
  return () => { for (const handle of handles) Promise.resolve(handle).then((h) => h?.remove?.()).catch(() => {}) }
}
