// Deck のリンク (= `?deck=` を持つ https の URL) を、 入っていれば iPhone の app で、 無ければブラウザで開く。
// 呼び手は Deck の行と会話の「開く」 釦。 app の受け口は shell/ios/App/App/AppLinkPlugin.swift (`claudepwa://open?deck=..&host=..`)。
//
// 「app が入っているか」 を web から見る口は iOS に無い。 無料の署名では Universal Links も使えないので、 iOS の Safari と
// ホーム画面の PWA は `claudepwa://` へ遷移して試し、 app が前に出たか (= この頁が hidden になったか) を見て、 結果をこの入れ物の
// localStorage に覚える。 覚えは期限を持たない (= app の無い端末の警告は最初の 1 回だけ)。 後から app を入れた端末は
// `forgetAppLinkResult` で覚えを消す。 iPhone の app の中と、 iOS 以外 (Mac・PC・Android) は今まで通りブラウザの新しい窓。

const APP_SCHEME_URL = 'claudepwa://open'
const LS_APP_LINK = 'cpc_app_link'
const REMEMBERED_APP = 'yes'
const REMEMBERED_NO_APP = 'no'
// app が前に出て頁が hidden になるまでの待ち。 app が無いと iOS は警告を出して遷移を取り消し、 頁へは失敗の知らせが来ない
// (= 待ち切って hidden にならなければ無いと見る)。 app の起動は 1 秒前後なので、 遅い端末の余裕を足した値
const APP_LAUNCH_WAIT_MS = 1500

// https の URL を app を開く URL にする (= query は同じ、 行き先の機械の host を足す)。 `deck` の無い URL と読めない URL は null
export function appLinkUrl(url) {
  let page
  try { page = new URL(url) } catch { return null }
  if (page.protocol !== 'https:' || !page.searchParams.has('deck')) return null
  const params = new URLSearchParams(page.search)
  params.set('host', page.host)
  // 空白は `%20` で書く (= URLSearchParams の文字列は空白を `+` にするが、 app の受け口の URLComponents は `+` を空白に戻さない)
  const query = [...params].map(([name, value]) => `${encodeURIComponent(name)}=${encodeURIComponent(value)}`).join('&')
  return `${APP_SCHEME_URL}?${query}`
}

// iOS の Safari とホーム画面の PWA か (= iPadOS 13 以降は UA が Macintosh になるので、 タッチを持つ Mac 形も数える)
function isIos(win) {
  const ua = win.navigator?.userAgent || ''
  if (/iPhone|iPad|iPod/.test(ua)) return true
  return /Macintosh/.test(ua) && (win.navigator?.maxTouchPoints || 0) > 1
}

function remembered(win) {
  try { return win.localStorage.getItem(LS_APP_LINK) } catch { return null }
}

function remember(win, value) {
  try { win.localStorage.setItem(LS_APP_LINK, value) } catch { /* private mode は覚えずに毎回試す */ }
}

// 待ちの間に頁が hidden になったか。 hidden になった時点で true、 待ち切って hidden でなければ false
function becomesHidden(win) {
  const doc = win.document
  return new Promise((resolve) => {
    const finish = (hidden) => {
      clearTimeout(timer)
      doc.removeEventListener('visibilitychange', onChange)
      resolve(hidden)
    }
    const onChange = () => { if (doc.visibilityState === 'hidden') finish(true) }
    const timer = setTimeout(() => finish(doc.visibilityState === 'hidden'), APP_LAUNCH_WAIT_MS)
    doc.addEventListener('visibilitychange', onChange)
  })
}

/**
 * 押した時に呼ぶ。 app で開こうとしたら 'app'、 ブラウザで開いたら 'browser' で終わる。
 * 押した操作の中で同期に遷移か窓を始める (= timer からの新しい窓は Safari が塞ぐため、 試しが外れた時の戻りは同じタブ)。
 * @param {string} url 開く https の URL
 * @param {Window} [win]
 * @returns {Promise<'app' | 'browser'>}
 */
export async function openPreferringApp(url, win = window) {
  const appUrl = win.Capacitor?.isNativePlatform?.() || !isIos(win) ? null : appLinkUrl(url)
  const openInBrowser = () => {
    win.open(url, '_blank', 'noopener,noreferrer')
    return 'browser'
  }
  const saved = appUrl ? remembered(win) : null
  if (!appUrl || saved === REMEMBERED_NO_APP) return openInBrowser()
  win.location.href = appUrl
  if (saved === REMEMBERED_APP) return 'app'
  if (await becomesHidden(win)) {
    remember(win, REMEMBERED_APP)
    return 'app'
  }
  remember(win, REMEMBERED_NO_APP)
  win.location.href = url
  return 'browser'
}

// app の覚えを消す。 app を後から入れた端末で、 次に押した時にもう 1 度試させる
export function forgetAppLinkResult(win = window) {
  try { win.localStorage.removeItem(LS_APP_LINK) } catch { /* ignore */ }
}
