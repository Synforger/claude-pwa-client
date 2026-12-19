// Service Worker for Web Push (iOS PWA / Android Chrome compatible)
//
// 仕様 (W3C Push API + Notifications API): push イベント受信時に
// showNotification を呼べば OS 通知として表示される。
// アプリが完全終了していても OS が SW を起こしてくれるので届く。

// アプリシェル (HTML / JS / CSS) のキャッシュ世代名。 名前が変わると activate で旧世代を全削除し
// (= 確実な刷新経路)、 controllerchange で全 client へ新しい bundle の存在を知らせる。
// sw.js は backend が no-cache で配信するので、 新しい sw.js は PWA 起動時に必ず取得される。
// 開いたままの画面は、 前面へ戻った時と一定の間隔で更新を確かめ、 見られていない時に新しい bundle へ移る
// (= src/_common/appUpdate.js)。 見られている間の画面は、 この service worker も読み込み直さない。
//
// 名前は build が決める: 下の置き場所を、 その build の bundle の file 名 (= 中身の hash 入り) と
// 本 file の中身から作った hash で置き換える (= frontend/build/stampServiceWorker.js、 vite plugin)。
// bundle か本 file が変われば名前が変わり、 変わらなければ同じ名前のまま (= 無駄な再読込をしない)。
// 2026-09-23 まで手で版 (= v28 まで) を上げていたが、 上げ忘れた版で既存 client が新しい SW を
// activate せず、 開いたままの画面が差し替えで消えた chunk を読みに行く状態を作ったので build に移した。
const SHELL_CACHE = 'claude-pwa-shell-__BUILD_ID__'

// iframe に嵌める別アプリの置き場 (= 拡張) と、 backend の file の口 (= HTML の page と隣の画像)。
// 本体のアプリシェルではないので SW は一切介入しない (= 保存しない、 cache から返さない)。 file の口を
// 外し忘れると、 PWA の画面ごと開いた HTML が `/` として保存され、 圏外で開くと本体の代わりにそれが出る。
const EMBEDDED_PREFIXES = ['/ext/', '/file/']

// Screens that run `src/_common/appUpdate.js` move themselves to a new build (when nobody is looking at them), and say
// so with a message of this type (`announceSelfUpdating`). A screen of an older build has no such code and no check of
// its own: it would run on for as long as the browser keeps it. So when a new worker takes over, it reloads the screens
// of the client that did not announce and are hidden.
const SELF_UPDATING_MESSAGE = 'self-updating'

// The only path the client's own screen is served at (the entry page, with or without a `?ses=` deep link). Other tools
// serve their pages under the same scope (`/pptx/`, ...): they are not the client's builds and are never moved.
const CLIENT_SCREEN_PATH = '/'

// How long the new worker waits after claiming its screens before it moves those that did not announce: a screen that
// runs the announcing code answers the takeover (controllerchange) at once (measured on WebKit: the announcement
// reached the worker within 2 ms of the claim), so the wait is a margin for a screen busy with something else on a
// phone at that moment.
const SELF_UPDATING_GRACE_MS = 3000

// The ids of the screens that announced themselves to this worker, and whether this worker replaced another one (= a
// first registration reloads nothing: the screens it finds have just loaded).
const selfUpdating = new Set()
let replacedAnotherWorker = false

self.addEventListener('install', (event) => {
  replacedAnotherWorker = !!self.registration.active
  event.waitUntil(self.skipWaiting())
})

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    // 旧世代の shell キャッシュを全削除 (= version 切替時の刷新)。
    const keys = await caches.keys()
    await Promise.all(keys.filter((k) => k !== SHELL_CACHE).map((k) => caches.delete(k)))
    await self.clients.claim()
    if (replacedAnotherWorker) {
      await new Promise((resolve) => setTimeout(resolve, SELF_UPDATING_GRACE_MS))
      await moveScreensThatCannotMoveThemselves()
    }
  })())
})

// Reloads every screen of the client this worker controls that did not announce itself and is hidden (= nobody sees
// the reload), onto the entry page the network serves now, and records in the backend's log which ones, and how many it
// left alone: `skippedVisible` (= someone is looking at it; a new build waits until it is hidden) and `skippedOther`
// (= not the client's screen: another tool's page or an embedded app). Frames are not screens and are not counted. The
// reloads are started and not awaited: the browser answers a navigation through the worker, and only once the worker
// has finished activating, so waiting for one here would wait for this very activation.
async function moveScreensThatCannotMoveThemselves() {
  const screens = await self.clients.matchAll({ type: 'window', includeUncontrolled: false })
  const moved = []
  let skippedVisible = 0
  let skippedOther = 0
  for (const screen of screens) {
    if (screen.frameType && screen.frameType !== 'top-level') continue
    if (selfUpdating.has(screen.id)) continue
    const { pathname } = new URL(screen.url)
    if (pathname !== CLIENT_SCREEN_PATH) { skippedOther += 1; continue }
    if (screen.visibilityState !== 'hidden') { skippedVisible += 1; continue }
    moved.push(pathname)
    screen.navigate(screen.url).catch(() => diagLog('update:sw-navigate-failed', { path: pathname }))
  }
  if (moved.length + skippedVisible + skippedOther > 0) {
    diagLog('update:sw-navigate', { moved, announced: selfUpdating.size, controlled: screens.length, skippedVisible, skippedOther })
  }
}

// アプリシェルの fetch 戦略 (= 2026-07-09 再改定、 「更新地獄」 の根治)。
//
// 経緯: 2026-06-22 に navigation を network-first → cache-first にした (= 「起動毎に再読み込み
// されて再マウントしてる感覚」 対策)。 しかしこれは副作用として **新 build が永遠に反映されない**
// 更新地獄を生んだ。 しかも navigation を cache-first にすると、 キャッシュ key が URL 完全一致
// (= query 込み) なので、 起動経路ごとに違う URL (`/` / `/?ses=<sid>` / `/?_r=<ts>`) が別々の
// 世代の index.html を保持して分裂堆積し、 「起動の仕方によって新旧がばらつく (= たまに古い版が
// 出る)」 症状になっていた。
//
// 対策: navigation を **network-first (cache fallback)** に戻す。 index.html は数百 byte で
// 毎起動 fetch しても軽い。 「状態リセット」 の懸念は誤りだった (= 会話 / activeId 等の状態は
// localStorage にあり SW cache とは無関係、 index の取得方法を変えてもリセットされない)。
// cache 保存は **単一キー `/` に正規化**して query 違いの世代分裂を根絶する。
//   - navigation (index.html) : network-first。 成功時は常に最新 index を返し `/` 単一キーに
//     保存。 失敗時 (= オフライン) のみ `/` cache にフォールバック (= 圏外でも起動可能)。
//   - hashed assets (/assets/*) / manifest / アイコン : cache-first (= 内容不変、 hash で世代分離)。
//   - API / SSE / WS / 非 GET : 一切 respondWith せず素通り (= ストリーム系を壊さない)。
//   - iframe に嵌める別アプリ (= EMBEDDED_PREFIXES 配下と iframe の遷移) : 素通り。 iframe の遷移も
//     `mode === 'navigate'` で来るので、 区別しないと別アプリの HTML が `/` に保存され、 圏外起動で
//     本体の代わりにそれが出る。
self.addEventListener('fetch', (event) => {
  const req = event.request
  if (req.method !== 'GET') return
  const url = new URL(req.url)
  if (url.origin !== self.location.origin) return
  if (EMBEDDED_PREFIXES.some((prefix) => url.pathname.startsWith(prefix))) return

  // HTML ナビゲーション = network-first (= 常に最新 index、 オフライン時のみ cache fallback)。
  // 対象は top-level の遷移だけ (= iframe の遷移は本体の index ではない)。
  if (req.mode === 'navigate') {
    if (req.destination === 'iframe') return
    event.respondWith((async () => {
      try {
        // Always from the network, whatever cache mode the browser asked for: when iOS brings back a page it
        // dropped in the background, it asks for the entry page "from the cache if there", and fetch(req) then
        // answers from WebKit's HTTP cache without asking the backend, booting whatever build is stored there.
        const fresh = await fetch(new Request(req, { cache: 'no-store' }))
        if (fresh && fresh.ok) {
          const cache = await caches.open(SHELL_CACHE)
          // 単一キー `/` に正規化して保存 (= `/?ses=` / `/?_r=` 等の起動経路 URL 違いで
          // 世代が分裂堆積するのを防ぐ、 更新地獄の直接原因を断つ)。
          cache.put('/', fresh.clone())
        }
        return fresh
      } catch {
        // オフライン: 単一キー `/` の cache にフォールバック (= 圏外でも起動可能)。
        const cached = await caches.match('/')
        return cached || Response.error()
      }
    })())
    return
  }

  // 静的アセットだけ cache-first。 それ以外 (= API / SSE / WS) は介入しない。
  const isShellAsset =
    url.pathname.startsWith('/assets/') ||
    url.pathname === '/manifest.json' ||
    url.pathname.endsWith('.svg') ||
    url.pathname.endsWith('.png') ||
    url.pathname.endsWith('.ico')
  if (!isShellAsset) return

  event.respondWith((async () => {
    const cached = await caches.match(req)
    if (cached) return cached
    const fresh = await fetch(req)
    if (fresh && fresh.ok) {
      const cache = await caches.open(SHELL_CACHE)
      cache.put(req, fresh.clone())
    }
    return fresh
  })())
})

// 各 client (= タブ) が「今どの session を見ているか」 を保持。 App.jsx が active-session
// メッセージで sid を投げてくる。 push の silent 判定で使う (= 自分が見てる session 宛の
// 通知だけ silent=true で控えめにする)。 SW 再起動で消える + 死んだ client は push 受信時の
// matchAll で掃除する = stale 概念が原理的に発生しない。
const clientActive = {}

self.addEventListener('message', (event) => {
  const d = event.data
  if (d && d.type === 'active-session' && event.source && event.source.id) {
    clientActive[event.source.id] = { sid: d.sid || null }
  }
  if (d && d.type === SELF_UPDATING_MESSAGE && event.source && event.source.id) {
    selfUpdating.add(event.source.id)
  }
})

// 診断ログ: SW 内 console は実機 (iOS PWA) から見れないので backend に POST して
// logs/backend.log に集約する。 通知が届かない時の切り分けに使う。
// fetch 失敗は無視 (= keepalive ベストエフォート)。
function diagLog(stage, extra) {
  try {
    fetch('/log/sw', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      keepalive: true,
      body: JSON.stringify({ stage, ...extra }),
    }).catch(() => {})
  } catch { /* ignore */ }
}

self.addEventListener('push', (event) => {
  diagLog('push:received', { hasData: !!event.data })
  let data = { title: 'Notification', body: '' }
  try {
    if (event.data) {
      const json = event.data.json()
      if (typeof json === 'object' && json) {
        data = { ...data, ...json }
      }
    }
  } catch {
    // 文字列ペイロードはそのまま body に
    try { data.body = event.data.text() } catch { /* ignore */ }
  }

  const options = {
    body: data.body || '',
    icon: '/icon-192.svg',
    badge: '/icon-192.svg',
    tag: data.tag || 'proactive',
    renotify: true,
    // sid (session id) と url 両方持たせる: notificationclick で sid → activeSid 切替、
    // url は新規ウィンドウ open 時の deep link fallback。
    data: { sid: data.sid || null, url: data.url || '/' },
  }
  // ホーム画面アプリアイコンの未読バッジを更新 (Badging API、 iOS 16.4+ PWA 対応)
  // payload に unread_count が載ってるので fetch 不要 = 完全終了状態でも省電力で更新
  diagLog('push:parsed', { title: data.title, sid: data.sid || null, unreadCount: data.unread_count })
  if (typeof data.unread_count === 'number' && self.navigator && self.navigator.setAppBadge) {
    try { self.navigator.setAppBadge(data.unread_count) } catch { /* ignore */ }
  }
  event.waitUntil((async () => {
    // 方針 (W3C 標準 + iOS Safari 仕様準拠): push を受けたら **必ず showNotification を
    // 呼ぶ**。 呼ばないと iOS が「silent push」 と判定し、 3 回連続で発生すると
    // PushSubscription を強制破棄する (= 「放置で通知失効」 の根本原因)。
    // 「自分が見てる session 宛」 の通知は silent=true (= 音/振動なし、 バナーは出るが
    // 控えめ) にして主張を弱める。 これが「常に showNotification + silent オプション」
    // という Web Push 業界標準パターン。
    let isSelfViewing = false
    let clientCount = 0
    let focusedCount = 0
    try {
      const all = await self.clients.matchAll({ type: 'window', includeUncontrolled: true })
      clientCount = all.length
      const liveIds = new Set()
      for (const c of all) {
        liveIds.add(c.id)
        const active = clientActive[c.id]
        const focused = !!c.focused
        if (focused) focusedCount++
        if (data.sid && focused && active && active.sid === data.sid) {
          isSelfViewing = true
        }
        try { c.postMessage({ type: 'push-received', sid: data.sid || null }) } catch { /* ignore */ }
      }
      // 死んだ client の active state を掃除 (= SW 再起動でも消えるが定期的にも縮める)。
      for (const id of Object.keys(clientActive)) {
        if (!liveIds.has(id)) delete clientActive[id]
      }
    } catch (e) {
      diagLog('push:matchAll-error', { err: String(e) })
    }
    // セッションごとの通知モード (both / banner / off) と「自分が見てる session」 を合成して
    // silent / autoClose を決める。 **どの分岐でも showNotification は必ず呼ぶ** (= silent push
    // 判定を避けて iOS の subscription 破棄を構造的に回避する不変条件)。
    //   - 見てる session、 または off : silent + 直後に close (= バナー/通知センターに残さない。 off のタブへは backend が
    //     そもそも送らないので、 ここに来るのは前の版の backend からの push だけ)
    //   - banner                      : silent バナー (= 音なし、 通知センターには残る)
    //   - both (既定)                 : 音 + バナー
    const mode = data.notify_mode || 'both'
    let silent, autoClose
    if (isSelfViewing || mode === 'off') {
      silent = true; autoClose = true
    } else if (mode === 'banner') {
      silent = true; autoClose = false
    } else {
      silent = false; autoClose = false
    }
    diagLog('push:decision', { isSelfViewing, mode, silent, autoClose, clientCount, focusedCount })
    try {
      // iOS Safari の SW が更新サイクル等で registration.showNotification を失う持病があり
      // (= 2026-06-03 実測)、 その場合 showNotification を呼べず「silent push」 扱いで 3 回
      // 連続→ subscription 破棄 (= 通知が勝手に無効化される根本原因)。 壊れてる時は「registration
      // 自体が無いのか / メソッドだけ無いのか」 を診断ログに残す (= 次回の切り分け材料)。
      const reg = self.registration
      if (!reg || typeof reg.showNotification !== 'function') {
        diagLog('push:reg-broken', {
          hasReg: !!reg,
          regType: typeof reg,
          showType: reg ? typeof reg.showNotification : 'no-reg',
          scope: reg ? reg.scope : null,
        })
        // F-19 (= 2026-06-21): 失効を検出したら回復を試みる。
        //   1. registration.update() で新しい SW を取得し直す (= 軽量回復経路、 register
        //      失敗なら何もしない)
        //   2. 全 client に 'sw-broken' postMessage を投げて App 側 (= usePushSubscription)
        //      に SW unregister + reload させる (= 確実な回復経路)
        // 1 で治れば 2 の reload も結果的に害なし (= 新 reg を取りに行くだけ)、 1 で治らず
        // 2 だけが効くケースもある。 どちらか効けば次回 push は通る。
        try { if (reg && typeof reg.update === 'function') reg.update() } catch { /* ignore */ }
        try {
          const clients = await self.clients.matchAll({ type: 'window', includeUncontrolled: true })
          for (const c of clients) {
            try { c.postMessage({ type: 'sw-broken', reason: 'showNotification-missing' }) } catch { /* ignore */ }
          }
        } catch { /* ignore */ }
        return
      }
      await reg.showNotification(data.title || 'Notification', {
        ...options,
        silent,
      })
      // autoClose: showNotification は呼ぶ義務があるので、 呼んだ直後に取り下げる。
      // iOS でバナーが一瞬チラつく可能性はあるが、 通知センターには残らない。
      if (autoClose) {
        try {
          const list = await self.registration.getNotifications({ tag: options.tag })
          for (const n of list) { try { n.close() } catch { /* ignore */ } }
        } catch { /* ignore */ }
      }
      diagLog('push:shown', { title: data.title, silent, autoClose })
    } catch (e) {
      diagLog('push:show-error', { err: String(e) })
    }
  })())
})

// Whether `screen` is a screen of the client (= a top-level window on the client's page), not a frame or another
// tool's page
function isClientScreen(screen) {
  if (screen.frameType && screen.frameType !== 'top-level') return false
  try {
    return new URL(screen.url).pathname === CLIENT_SCREEN_PATH
  } catch {
    return false
  }
}

// 通知の開き先 (= payload の url) として使ってよい物: `/` で始まり `//` で始まらない同じ origin の相対 path だけ。
// ほかは `/` (= 開き先なし) に倒す。 backend でも同じ検査をしているが、 SW は外から来た payload をそのまま使わない。
function openPathOf(url) {
  if (typeof url !== 'string' || !url.startsWith('/') || url.startsWith('//') || url.includes('\\')) return '/'
  return url
}

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const data = event.notification.data || {}
  const sid = data.sid || null
  const openPath = openPathOf(data.url)
  // 経路は 2 つだけ:
  //   (a) ホット = client の窓が開いている: client の窓を 1 つだけ選び (= 前にある窓、 無ければ見えている窓、
  //       無ければ最初の窓)、 その窓にだけ postMessage して focus で前へ出す。 ほかの窓は操作者が別の物を見ている
  //       窓なので、 開いているタブを動かさない。 ほかの道具のページと frame は選ばない。 SW と App は
  //       controllerchange で version 整合済。 開き先 (url) が `/` 以外なら `open-link` を送り、 無ければ sid の
  //       `open-session` を送る。
  //   (b) コールド = PWA 完全終了: openWindow で新規起動する。 開き先があればその url、 無ければ `/?ses=<sid>`。
  //       App.jsx は起動時に URL param を読んで画面へ反映する。 cold start の唯一の経路なので汚さではなく仕様。
  const hasOpenPath = openPath !== '/'
  const targetUrl = hasOpenPath ? openPath : (sid ? `/?ses=${encodeURIComponent(sid)}` : '/')
  event.waitUntil((async () => {
    const allClients = await self.clients.matchAll({ type: 'window', includeUncontrolled: true })
    const screens = allClients.filter(isClientScreen)
    if (screens.length > 0) {
      const target = screens.find(c => c.focused)
        || screens.find(c => c.visibilityState === 'visible')
        || screens[0]
      if (hasOpenPath) {
        try { target.postMessage({ type: 'open-link', url: openPath }) } catch { /* ignore */ }
      } else if (sid) {
        try { target.postMessage({ type: 'open-session', sid }) } catch { /* ignore */ }
      }
      if ('focus' in target) {
        try { await target.focus() } catch { /* ignore */ }
      }
      return
    }
    if (self.clients.openWindow) {
      try { await self.clients.openWindow(targetUrl) } catch { /* ignore */ }
    }
  })())
})
