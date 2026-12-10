// 拡張 (= 別 repo のアプリを `/ext/<id>/` で iframe に嵌める口) の一覧。
//
// backend の `GET /extensions` が config の宣言を返し、 各 path に HEAD を 1 回投げて 2xx の物だけを
// 残す (= 画面共有の `useMoonlightAvailable` と同じ判定)。 宣言していても Tailscale Serve に載って
// いない拡張はボタンを出さない。 🧩 の一覧 (= ExtensionMenu) と枠 (= ExtensionHost) が同じ結果を読むので、 取れた
// 一覧は module に 1 つ持ち、 PWA の再読込まで使う。 タブの段ごとの URL だけは、 枠が取り直す
// (= `useExtensionsForTab`)。
//
// 取れなかった時 (= backend が起き直している間など) は一覧を持たず、 backend とつながった時と 🧩 を押した時に
// 取り直す。
import { useEffect, useState, useSyncExternalStore } from 'react'
import { apiFetch } from '../../_common/api.js'
import { subscribe as subscribeUi, getSnapshot as getUiSnapshot } from '../../state/ui.js'

// 宣言の一覧から、 head(path) が true を返した物だけを宣言順で残す。 1 件の失敗は他を巻き込まない。
// URL を持つ拡張 (= `url` / `tab_urls`) は別の origin にあって HEAD の返事を読めないので、 判定せずに残す。
export async function resolveReachable(declared, head) {
  if (!Array.isArray(declared)) return []
  const reachable = await Promise.all(declared.map(async (ext) => {
    if (ext.url || ext.tab_urls) return true
    try {
      return await head(ext.path)
    } catch {
      return false
    }
  }))
  return declared.filter((_, i) => reachable[i])
}

async function headOk(path) {
  const res = await apiFetch(path, { method: 'HEAD', credentials: 'same-origin' })
  return res.ok
}

// 取れなかった時は null。
async function fetchDeclared() {
  try {
    const res = await apiFetch('/extensions')
    return res.ok ? await res.json() : null
  } catch {
    return null
  }
}

// 取れなかった時は null (= 宣言が空で取れた空の一覧と分ける)。
async function loadExtensions() {
  const declared = await fetchDeclared()
  return declared === null ? null : resolveReachable(declared, headOk)
}

const NO_EXTENSIONS = []
// `list` は取れた一覧 (= 取れるまで null)、 `failed` は最後の回が取れなかったこと。
let loaded = { list: null, failed: false }
let loading = false
let connectedWhileLoading = false
const listeners = new Set()

// 一覧がまだ無く、 取りに行っている最中でもなければ、 取りに行く。
export function loadIfMissing() {
  if (loaded.list || loading) return
  loading = true
  connectedWhileLoading = false
  loadExtensions().then((list) => {
    loading = false
    loaded = { list, failed: list === null }
    listeners.forEach((listener) => listener())
    // 取っている間につながった合図はもう一度は来ないので、 この回が落ちたならここで取り直す。
    if (connectedWhileLoading) loadIfMissing()
  })
}

// `cpc:connected` は backend との接続が開くたびに出る (= transport/unified.ts)。
function onConnected() {
  if (loading) connectedWhileLoading = true
  else loadIfMissing()
}

function subscribe(listener) {
  if (listeners.size === 0) window.addEventListener('cpc:connected', onConnected)
  listeners.add(listener)
  loadIfMissing()
  return () => {
    listeners.delete(listener)
    if (listeners.size === 0) window.removeEventListener('cpc:connected', onConnected)
  }
}

const getLoaded = () => loaded

export function useExtensions() {
  return useSyncExternalStore(subscribe, getLoaded).list ?? NO_EXTENSIONS
}

export function useExtensionsFailed() {
  return useSyncExternalStore(subscribe, getLoaded).failed
}

// 枠に出す URL: そのタブの段の URL、 無ければ全部のタブの URL、 どちらも無ければ拡張の置き場。
export function frameUrl(ext, tabId) {
  return ext.tab_urls?.[tabId] || ext.url || ext.path
}

// `useExtensions` の段ごとの URL を新しくした物。 段ごとの URL を持つ拡張がある時だけ、 タブを切り替えた時と
// 拡張を開け閉めした時に一覧を取り直す (= 画面を読み込んだ後に立ったタブの段を拾う)。
export function useExtensionsForTab(tabId, openId) {
  const extensions = useExtensions()
  const [latest, setLatest] = useState([])
  const byTier = extensions.some((ext) => ext.tab_urls)
  useEffect(() => {
    if (!byTier) return undefined
    let cancelled = false
    fetchDeclared().then((declared) => { if (!cancelled && Array.isArray(declared)) setLatest(declared) })
    return () => { cancelled = true }
  }, [byTier, tabId, openId])
  return extensions.map((ext) => {
    const now = latest.find((other) => other.id === ext.id)
    return now ? { ...ext, tab_urls: now.tab_urls } : ext
  })
}

// 拡張の開き方は宣言の `view` が持つ: 'band' = チャットの上の帯、 'page' = 入力欄の上を全部使う頁。
// 頁が開いている間、 メッセージの一覧と端末はその場所を譲る (= 入力欄は残る)。 枠 (= ExtensionHost) と
// それらが同じ判定を読むように、 判定はここ 1 か所に置く。
export function isPageOpen(extensions, openId) {
  return extensions.some((ext) => ext.id === openId && ext.view === 'page')
}

export function usePageExtensionOpen() {
  const extensions = useExtensions()
  const openId = useSyncExternalStore(subscribeUi, () => getUiSnapshot().overlays.extensionOpen)
  return isPageOpen(extensions, openId)
}
