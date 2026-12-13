// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import {
  UPDATE_CHECK_INTERVAL_MS,
  RELOAD_RETRY_MS,
  CONNECTED_CHECK_GAP_MS,
  runningBuildId,
  checkForUpdate,
  fetchServedBuildId,
  announceSelfUpdating,
  SELF_UPDATING_MESSAGE,
  installUpdateChecks,
  _resetForTest,
} from '../../src/_common/appUpdate.js'

// service worker の入れ物の代わり: 登録の update() を数え、 controllerchange を手で起こせる
function fakeNavigator({ controlled }) {
  const listeners = {}
  const registration = { update: vi.fn(() => Promise.resolve()) }
  return {
    registration,
    serviceWorker: {
      controller: controlled ? {} : null,
      getRegistration: vi.fn(() => Promise.resolve(registration)),
      addEventListener: (type, fn) => { (listeners[type] ||= []).push(fn) },
    },
    fire: (type) => { for (const fn of listeners[type] || []) fn() },
  }
}

function fakeWindow() {
  const target = new EventTarget()
  const stored = new Map()
  return {
    location: { reload: vi.fn() },
    sessionStorage: {
      getItem: (key) => (stored.has(key) ? stored.get(key) : null),
      setItem: (key, value) => { stored.set(key, String(value)) },
    },
    addEventListener: target.addEventListener.bind(target),
    dispatchEvent: target.dispatchEvent.bind(target),
    setInterval: (fn, ms) => setInterval(fn, ms),
  }
}

// 頁の入れ物の代わり: 見えているか (visibilityState) を手で切り替え、 visibilitychange を起こせる
function fakeDocument(visibilityState = 'visible') {
  const target = new EventTarget()
  const doc = {
    visibilityState,
    querySelector: (q) => document.querySelector(q),
    addEventListener: target.addEventListener.bind(target),
    show: () => { doc.visibilityState = 'visible'; target.dispatchEvent(new Event('visibilitychange')) },
    hide: () => { doc.visibilityState = 'hidden'; target.dispatchEvent(new Event('visibilitychange')) },
  }
  return doc
}

beforeEach(() => { vi.useFakeTimers(); _resetForTest(); document.head.innerHTML = '' })
afterEach(() => { vi.useRealTimers() })

describe('runningBuildId', () => {
  it('reads the build off the entry script the page loaded', () => {
    document.head.innerHTML = '<script type="module" crossorigin src="/assets/index-mXKnAty4.js"></script>'
    expect(runningBuildId()).toBe('mXKnAty4')
  })

  it('is null when the page has no entry script (dev server, tests)', () => {
    document.head.innerHTML = '<script type="module" src="/src/main.jsx"></script>'
    expect(runningBuildId()).toBeNull()
  })
})

describe('checkForUpdate', () => {
  it('asks the registration to look for a new service worker', async () => {
    const nav = fakeNavigator({ controlled: true })
    await checkForUpdate(nav)
    expect(nav.registration.update).toHaveBeenCalledTimes(1)
  })

  it('does not throw when the check fails (offline)', async () => {
    const nav = fakeNavigator({ controlled: true })
    nav.registration.update.mockImplementation(() => Promise.reject(new Error('offline')))
    await expect(checkForUpdate(nav)).resolves.toBeUndefined()
  })

  it('does nothing where there is no service worker', async () => {
    await expect(checkForUpdate({})).resolves.toBeUndefined()
  })
})

describe('installUpdateChecks', () => {
  it('reloads once when a new service worker takes over a page that already had one', () => {
    const nav = fakeNavigator({ controlled: true })
    const win = fakeWindow()
    installUpdateChecks({ win, doc: fakeDocument('hidden'), nav })
    nav.fire('controllerchange')
    nav.fire('controllerchange')
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  it('does not reload for the first registration, and does for the update after it', () => {
    // 初めて開いた頁: service worker が付く (= 更新ではない) → その後に新しい版が来る
    const nav = fakeNavigator({ controlled: false })
    const win = fakeWindow()
    installUpdateChecks({ win, doc: fakeDocument('hidden'), nav })
    nav.fire('controllerchange')
    expect(win.location.reload).not.toHaveBeenCalled()
    nav.fire('controllerchange')
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  // 未送信の添付の見張りの代わり: 在る / 無いを手で切り替え、 変わった知らせを聞き手へ送る
  function fakeUnsent(initial) {
    let any = initial
    const listeners = new Set()
    return {
      hasAny: () => any,
      subscribe: (fn) => { listeners.add(fn); return () => listeners.delete(fn) },
      set: (value) => { any = value; for (const fn of [...listeners]) fn() },
      listeners,
    }
  }

  it('reloads at once when nothing unsent is on the screen', () => {
    const nav = fakeNavigator({ controlled: true })
    const win = fakeWindow()
    installUpdateChecks({ win, doc: fakeDocument('hidden'), nav, unsent: fakeUnsent(false) })
    nav.fire('controllerchange')
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  it('holds the reload while an attachment is picked but not sent, and reloads once it is gone', () => {
    const nav = fakeNavigator({ controlled: true })
    const win = fakeWindow()
    const unsent = fakeUnsent(true)
    installUpdateChecks({ win, doc: fakeDocument('hidden'), nav, unsent })
    nav.fire('controllerchange')
    expect(win.location.reload).not.toHaveBeenCalled()
    // 別の変化 (= もう 1 つ足した等) では移らない
    unsent.set(true)
    expect(win.location.reload).not.toHaveBeenCalled()
    // 送った / 外した
    unsent.set(false)
    expect(win.location.reload).toHaveBeenCalledTimes(1)
    // 以後の変化では読み込み直さず、 見張りも外れている
    unsent.set(true)
    unsent.set(false)
    expect(win.location.reload).toHaveBeenCalledTimes(1)
    expect(unsent.listeners.size).toBe(0)
  })

  it('a second new build during the hold does not add a second reload', () => {
    const nav = fakeNavigator({ controlled: true })
    const win = fakeWindow()
    const unsent = fakeUnsent(true)
    installUpdateChecks({ win, doc: fakeDocument('hidden'), nav, unsent })
    nav.fire('controllerchange')
    nav.fire('controllerchange')
    expect(unsent.listeners.size).toBe(1)
    unsent.set(false)
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  it('checks for a new build when the app comes back to the foreground', async () => {
    const nav = fakeNavigator({ controlled: true })
    const win = fakeWindow()
    installUpdateChecks({ win, doc: fakeDocument(), nav })
    expect(nav.registration.update).not.toHaveBeenCalled()
    win.dispatchEvent(new Event('cpc:fg'))
    await vi.advanceTimersByTimeAsync(0)
    expect(nav.registration.update).toHaveBeenCalledTimes(1)
  })

  it('checks at the interval while the app is visible, and not while it is hidden', async () => {
    const nav = fakeNavigator({ controlled: true })
    const win = fakeWindow()
    const doc = fakeDocument('visible')
    installUpdateChecks({ win, doc, nav })
    await vi.advanceTimersByTimeAsync(UPDATE_CHECK_INTERVAL_MS)
    expect(nav.registration.update).toHaveBeenCalledTimes(1)
    doc.visibilityState = 'hidden'
    await vi.advanceTimersByTimeAsync(UPDATE_CHECK_INTERVAL_MS * 3)
    expect(nav.registration.update).toHaveBeenCalledTimes(1)
    doc.visibilityState = 'visible'
    await vi.advanceTimersByTimeAsync(UPDATE_CHECK_INTERVAL_MS)
    expect(nav.registration.update).toHaveBeenCalledTimes(2)
  })

  it('wires itself once', () => {
    const nav = fakeNavigator({ controlled: true })
    const win = fakeWindow()
    installUpdateChecks({ win, doc: fakeDocument('hidden'), nav })
    installUpdateChecks({ win, doc: fakeDocument('hidden'), nav })
    nav.fire('controllerchange')
    expect(win.location.reload).toHaveBeenCalledTimes(1)
    win.dispatchEvent(new Event('cpc:fg'))
    expect(nav.serviceWorker.getRegistration).toHaveBeenCalledTimes(1)
  })
})

// 入口の頁を配る backend の代わり: 配っている build を差し替えられ、 取りに来た回数を数える
function fakeHttp(build) {
  const http = {
    build,
    fail: false,
    apiFetch: vi.fn((path) => {
      if (http.fail) return Promise.reject(new Error('offline'))
      const html = `<!doctype html><html><head><script type="module" crossorigin src="/assets/index-${http.build}.js"></script></head></html>`
      return Promise.resolve({ ok: path === '/', text: () => Promise.resolve(html) })
    }),
  }
  return http
}

describe('fetchServedBuildId', () => {
  it('reads the build off the entry page the backend serves now', async () => {
    await expect(fetchServedBuildId(fakeHttp('NEWbuild1'))).resolves.toBe('NEWbuild1')
  })

  it('is null when the entry page cannot be fetched (offline)', async () => {
    const http = fakeHttp('NEWbuild1')
    http.fail = true
    await expect(fetchServedBuildId(http)).resolves.toBeNull()
  })
})

describe('installUpdateChecks without a service worker (the iPhone app)', () => {
  // service worker の口が無い入れ物で、 今の画面が OLDbuild1 を動かしている
  // visibility = 画面が見えているか (= 既定は裏。 見えている時の動きは下の別の describe で見る)
  function setup({ served = 'NEWbuild1', unsent = null, visibility = 'hidden' } = {}) {
    document.head.innerHTML = '<script type="module" crossorigin src="/assets/index-OLDbuild1.js"></script>'
    const win = fakeWindow()
    const doc = fakeDocument(visibility)
    const http = fakeHttp(served)
    const send = vi.fn()
    installUpdateChecks({ win, doc, nav: {}, unsent, http, send })
    const foreground = async () => {
      win.dispatchEvent(new Event('cpc:fg'))
      await vi.advanceTimersByTimeAsync(0)
    }
    return { win, doc, http, send, foreground }
  }

  it('reloads once when the backend serves another build and the screen is hidden, and records the move', async () => {
    const { win, send, foreground } = setup()
    await foreground()
    expect(win.location.reload).toHaveBeenCalledTimes(1)
    expect(send).toHaveBeenCalledWith({ stage: 'update:reload', from: 'OLDbuild1', to: 'NEWbuild1', serviceWorker: false, when: 'hidden' })
    await foreground()
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  it('does not reload while the backend serves the build the screen runs', async () => {
    const { win, http, send, foreground } = setup({ served: 'OLDbuild1' })
    await foreground()
    expect(http.apiFetch).toHaveBeenCalledWith('/')
    expect(win.location.reload).not.toHaveBeenCalled()
    expect(send.mock.calls.map(([line]) => line.stage)).toEqual(['update:boot'])
  })

  it('does not reload when the entry page cannot be fetched', async () => {
    const { win, http, foreground } = setup()
    http.fail = true
    await foreground()
    expect(win.location.reload).not.toHaveBeenCalled()
  })

  it('holds the reload while an attachment is picked but not sent', async () => {
    let any = true
    const listeners = new Set()
    const unsent = {
      hasAny: () => any,
      subscribe: (fn) => { listeners.add(fn); return () => listeners.delete(fn) },
    }
    const { win, foreground } = setup({ unsent })
    await foreground()
    expect(win.location.reload).not.toHaveBeenCalled()
    any = false
    for (const fn of [...listeners]) fn()
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  it('does not reload again for a build it already reloaded to (the entry page stayed old somewhere)', async () => {
    document.head.innerHTML = '<script type="module" crossorigin src="/assets/index-OLDbuild1.js"></script>'
    const win = fakeWindow()
    win.sessionStorage.setItem('cpc_update_reloaded_to', JSON.stringify({ build: 'NEWbuild1', at: Date.now() }))
    const send = vi.fn()
    installUpdateChecks({ win, doc: fakeDocument(), nav: {}, http: fakeHttp('NEWbuild1'), send })
    win.dispatchEvent(new Event('cpc:fg'))
    await vi.advanceTimersByTimeAsync(0)
    expect(win.location.reload).not.toHaveBeenCalled()
    expect(send).toHaveBeenCalledWith({ stage: 'update:held', from: 'OLDbuild1', to: 'NEWbuild1' })
  })

  it('moves again once the time to wait has passed (it was brought back to an old page)', async () => {
    document.head.innerHTML = '<script type="module" crossorigin src="/assets/index-OLDbuild1.js"></script>'
    const win = fakeWindow()
    win.sessionStorage.setItem('cpc_update_reloaded_to', JSON.stringify({ build: 'NEWbuild1', at: Date.now() }))
    const doc = fakeDocument('hidden')
    installUpdateChecks({ win, doc, nav: {}, http: fakeHttp('NEWbuild1'), send: vi.fn() })
    await vi.advanceTimersByTimeAsync(RELOAD_RETRY_MS - 1)
    win.dispatchEvent(new Event('cpc:fg'))
    await vi.advanceTimersByTimeAsync(0)
    expect(win.location.reload).not.toHaveBeenCalled()
    // the check of the interval runs only while the screen is seen: it waits, and the screen moves once it is hidden
    doc.show()
    await vi.advanceTimersByTimeAsync(1)
    expect(win.location.reload).not.toHaveBeenCalled()
    doc.hide()
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  it('does not reload when it cannot remember the move, or it would reload at every start', async () => {
    document.head.innerHTML = '<script type="module" crossorigin src="/assets/index-OLDbuild1.js"></script>'
    const win = fakeWindow()
    win.sessionStorage.setItem = () => { throw new Error('private mode') }
    const send = vi.fn()
    installUpdateChecks({ win, doc: fakeDocument(), nav: {}, http: fakeHttp('NEWbuild1'), send })
    await vi.advanceTimersByTimeAsync(0)
    expect(win.location.reload).not.toHaveBeenCalled()
    expect(send).toHaveBeenCalledWith({ stage: 'update:held', from: 'OLDbuild1', to: 'NEWbuild1' })
  })

  it('moves when what it remembered is in the older form', async () => {
    document.head.innerHTML = '<script type="module" crossorigin src="/assets/index-OLDbuild1.js"></script>'
    const win = fakeWindow()
    win.sessionStorage.setItem('cpc_update_reloaded_to', 'NEWbuild1')
    installUpdateChecks({ win, doc: fakeDocument(), nav: {}, http: fakeHttp('NEWbuild1'), send: vi.fn() })
    await vi.advanceTimersByTimeAsync(0)
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  it('remembers the build it reloaded to', async () => {
    const { win, foreground } = setup()
    await foreground()
    expect(JSON.parse(win.sessionStorage.getItem('cpc_update_reloaded_to')).build).toBe('NEWbuild1')
  })

  it('does nothing on a page without an entry script (dev server)', async () => {
    document.head.innerHTML = '<script type="module" src="/src/main.jsx"></script>'
    const win = fakeWindow()
    const http = fakeHttp('NEWbuild1')
    installUpdateChecks({ win, doc: fakeDocument(), nav: {}, http, send: vi.fn() })
    win.dispatchEvent(new Event('cpc:fg'))
    await vi.advanceTimersByTimeAsync(UPDATE_CHECK_INTERVAL_MS)
    expect(http.apiFetch).not.toHaveBeenCalled()
  })

  it('checks at the interval while the app is visible, and not while it is hidden', async () => {
    document.head.innerHTML = '<script type="module" crossorigin src="/assets/index-OLDbuild1.js"></script>'
    const win = fakeWindow()
    const http = fakeHttp('OLDbuild1')
    const doc = fakeDocument('hidden')
    installUpdateChecks({ win, doc, nav: {}, http, send: vi.fn() })
    await vi.advanceTimersByTimeAsync(UPDATE_CHECK_INTERVAL_MS * 2)
    expect(http.apiFetch).toHaveBeenCalledTimes(1)
    doc.visibilityState = 'visible'
    await vi.advanceTimersByTimeAsync(UPDATE_CHECK_INTERVAL_MS)
    expect(http.apiFetch).toHaveBeenCalledTimes(2)
  })
})

describe('a screen that started on an old entry page', () => {
  function start({ served = 'NEWbuild1', win = fakeWindow(), nav = {}, fail = false } = {}) {
    document.head.innerHTML = '<script type="module" crossorigin src="/assets/index-OLDbuild1.js"></script>'
    const http = fakeHttp(served)
    http.fail = fail
    const send = vi.fn()
    const doc = fakeDocument('visible')
    installUpdateChecks({ win, doc, nav, http, send })
    return { win, http, send, doc }
  }

  it('moves to the build the backend serves right after starting, even though the screen is seen', async () => {
    const { win, send } = start()
    await vi.advanceTimersByTimeAsync(0)
    expect(win.location.reload).toHaveBeenCalledTimes(1)
    expect(send).toHaveBeenCalledWith(expect.objectContaining({ stage: 'update:reload', to: 'NEWbuild1', when: 'boot' }))
  })

  it('records which build started, in which container, and how the page was loaded', async () => {
    const win = fakeWindow()
    win.Capacitor = { isNativePlatform: () => true }
    win.performance = { getEntriesByType: () => [{ type: 'back_forward', transferSize: 0 }] }
    const { send } = start({ served: 'OLDbuild1', win })
    await vi.advanceTimersByTimeAsync(0)
    expect(send).toHaveBeenCalledWith({
      stage: 'update:boot',
      build: 'OLDbuild1',
      served: 'OLDbuild1',
      container: 'app',
      serviceWorker: false,
      navigation: 'back_forward',
      transferSize: 0,
    })
  })

  it('tells a home-screen web app from a browser tab', async () => {
    const win = fakeWindow()
    win.matchMedia = () => ({ matches: true })
    const { send } = start({ served: 'OLDbuild1', win })
    await vi.advanceTimersByTimeAsync(0)
    expect(send).toHaveBeenCalledWith(expect.objectContaining({ container: 'home-screen' }))
  })

  it('moves when the connection comes back after starting offline, once the screen is hidden', async () => {
    const { win, http, doc } = start({ fail: true })
    await vi.advanceTimersByTimeAsync(0)
    expect(win.location.reload).not.toHaveBeenCalled()
    http.fail = false
    await vi.advanceTimersByTimeAsync(CONNECTED_CHECK_GAP_MS)
    win.dispatchEvent(new Event('cpc:connected'))
    await vi.advanceTimersByTimeAsync(0)
    expect(win.location.reload).not.toHaveBeenCalled()
    doc.hide()
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  it('does not fetch the entry page again for a connection that opens right after a check', async () => {
    const { win, http } = start({ served: 'OLDbuild1' })
    await vi.advanceTimersByTimeAsync(0)
    win.dispatchEvent(new Event('cpc:connected'))
    await vi.advanceTimersByTimeAsync(0)
    expect(http.apiFetch).toHaveBeenCalledTimes(1)
  })
})

describe('installUpdateChecks with a service worker that does not take the screen over', () => {
  // ホーム画面の PWA: service worker は在るが、 新しい版が有効になった知らせが画面に届かない
  function setup(served) {
    document.head.innerHTML = '<script type="module" crossorigin src="/assets/index-OLDbuild1.js"></script>'
    const nav = fakeNavigator({ controlled: true })
    const win = fakeWindow()
    const http = fakeHttp(served)
    const send = vi.fn()
    installUpdateChecks({ win, doc: fakeDocument('hidden'), nav, http, send })
    const foreground = async () => {
      win.dispatchEvent(new Event('cpc:fg'))
      await vi.advanceTimersByTimeAsync(0)
    }
    return { nav, win, send, foreground }
  }

  it('moves once the entry page names another build, and still asks the service worker to update', async () => {
    const { nav, win, send, foreground } = setup('NEWbuild1')
    await foreground()
    expect(nav.registration.update).toHaveBeenCalledTimes(1)
    expect(win.location.reload).toHaveBeenCalledTimes(1)
    expect(send).toHaveBeenCalledWith({ stage: 'update:reload', from: 'OLDbuild1', to: 'NEWbuild1', serviceWorker: true, when: 'hidden' })
  })

  it('reloads once when both the entry page and the new service worker notice the build', async () => {
    const { nav, win, foreground } = setup('NEWbuild1')
    await foreground()
    nav.fire('controllerchange')
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  it('stays while the entry page names the build the screen runs', async () => {
    const { win, foreground } = setup('OLDbuild1')
    await foreground()
    expect(win.location.reload).not.toHaveBeenCalled()
  })
})

// 新しい build に気づいても、 見られている間は読み込み直さない。 移るのは、 裏へ回った時と、 裏で移れずに前面へ戻った時
describe('a screen that is being looked at', () => {
  // 起動の確かめは今の build と同じ (= 起動では移らない)。 そのあと配られている build を差し替える
  function setup({ withServiceWorker = false, unsent = null, visibility = 'visible' } = {}) {
    document.head.innerHTML = '<script type="module" crossorigin src="/assets/index-OLDbuild1.js"></script>'
    const nav = withServiceWorker ? fakeNavigator({ controlled: true }) : {}
    const win = fakeWindow()
    win.matchMedia = () => ({ matches: true })
    const doc = fakeDocument(visibility)
    const http = fakeHttp('OLDbuild1')
    const send = vi.fn()
    installUpdateChecks({ win, doc, nav, unsent, http, send })
    const foreground = async () => {
      win.dispatchEvent(new Event('cpc:fg'))
      await vi.advanceTimersByTimeAsync(0)
    }
    const lines = (stage) => send.mock.calls.map(([line]) => line).filter((line) => line.stage === stage)
    return { nav, win, doc, http, send, foreground, lines }
  }

  // 未送信の添付の見張りの代わり: 在る / 無いを手で切り替え、 無くなった知らせを聞き手へ送る
  function attachment() {
    let any = true
    const listeners = new Set()
    return {
      hasAny: () => any,
      subscribe: (fn) => { listeners.add(fn); return () => listeners.delete(fn) },
      remove: () => { any = false; for (const fn of [...listeners]) fn() },
    }
  }

  it('does not reload for a new build it notices, and records that it waits', async () => {
    const { win, http, foreground, lines } = setup()
    await vi.advanceTimersByTimeAsync(0)
    http.build = 'NEWbuild1'
    await foreground()
    expect(win.location.reload).not.toHaveBeenCalled()
    expect(lines('update:pending')).toEqual([
      { stage: 'update:pending', from: 'OLDbuild1', to: 'NEWbuild1', container: 'home-screen' },
    ])
    expect(lines('update:reload')).toEqual([])
  })

  it('does not reload however long it is looked at, and records the wait once', async () => {
    const { win, http, lines } = setup()
    await vi.advanceTimersByTimeAsync(0)
    http.build = 'NEWbuild1'
    await vi.advanceTimersByTimeAsync(UPDATE_CHECK_INTERVAL_MS * 6)
    expect(win.location.reload).not.toHaveBeenCalled()
    expect(lines('update:pending')).toHaveLength(1)
  })

  it('reloads once when it goes to the background, and records when', async () => {
    const { win, doc, http, foreground, lines } = setup()
    await vi.advanceTimersByTimeAsync(0)
    http.build = 'NEWbuild1'
    await foreground()
    doc.hide()
    expect(win.location.reload).toHaveBeenCalledTimes(1)
    expect(lines('update:reload')).toEqual([
      { stage: 'update:reload', from: 'OLDbuild1', to: 'NEWbuild1', serviceWorker: false, when: 'hidden' },
    ])
    doc.show()
    doc.hide()
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  it('reloads once when it comes back to the front with the wait still left', async () => {
    const { win, doc, http, foreground, lines } = setup()
    await vi.advanceTimersByTimeAsync(0)
    http.build = 'NEWbuild1'
    await foreground()
    // the page was kept from running its handler in the background, and now comes back
    win.dispatchEvent(new Event('cpc:fg'))
    doc.show()
    expect(win.location.reload).toHaveBeenCalledTimes(1)
    expect(lines('update:reload')).toEqual([expect.objectContaining({ when: 'foreground' })])
  })

  it('does not reload at coming back to the front when nothing waits', async () => {
    const { win, doc } = setup()
    await vi.advanceTimersByTimeAsync(0)
    doc.hide()
    doc.show()
    expect(win.location.reload).not.toHaveBeenCalled()
  })

  it('moves at once when the new build is noticed while it is already in the background', async () => {
    const { win, http, foreground, lines } = setup({ visibility: 'hidden' })
    await vi.advanceTimersByTimeAsync(0)
    http.build = 'NEWbuild1'
    await foreground()
    expect(win.location.reload).toHaveBeenCalledTimes(1)
    expect(lines('update:reload')).toEqual([expect.objectContaining({ when: 'hidden' })])
  })

  it('waits as well when only the new service worker noticed it (the entry page is not known yet)', async () => {
    const { nav, win, doc, lines } = setup({ withServiceWorker: true })
    await vi.advanceTimersByTimeAsync(0)
    nav.fire('controllerchange')
    expect(win.location.reload).not.toHaveBeenCalled()
    expect(lines('update:pending')).toEqual([
      { stage: 'update:pending', from: 'OLDbuild1', to: null, container: 'home-screen' },
    ])
    doc.hide()
    expect(win.location.reload).toHaveBeenCalledTimes(1)
    expect(lines('update:reload')).toEqual([expect.objectContaining({ to: null, serviceWorker: true, when: 'hidden' })])
  })

  it('counts the entry page and the service worker noticing the same build as one wait and one reload', async () => {
    const { nav, win, doc, http, lines } = setup({ withServiceWorker: true })
    await vi.advanceTimersByTimeAsync(0)
    nav.fire('controllerchange')
    http.build = 'NEWbuild1'
    await vi.advanceTimersByTimeAsync(UPDATE_CHECK_INTERVAL_MS)
    expect(lines('update:pending')).toHaveLength(1)
    doc.hide()
    expect(win.location.reload).toHaveBeenCalledTimes(1)
    expect(lines('update:reload')).toEqual([expect.objectContaining({ to: 'NEWbuild1' })])
  })

  it('keeps the hold of an unsent attachment: it moves once the attachment is gone and the screen is in the background', async () => {
    const unsent = attachment()
    const { win, doc, http, foreground } = setup({ unsent })
    await vi.advanceTimersByTimeAsync(0)
    http.build = 'NEWbuild1'
    await foreground()
    doc.hide()
    expect(win.location.reload).not.toHaveBeenCalled()
    unsent.remove()
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  it('does not reload when the attachment is sent while the screen is seen, and moves at the next background', async () => {
    const unsent = attachment()
    const { win, doc, http, foreground } = setup({ unsent })
    await vi.advanceTimersByTimeAsync(0)
    http.build = 'NEWbuild1'
    await foreground()
    // it comes back to the front with the attachment still there: held
    win.dispatchEvent(new Event('cpc:fg'))
    unsent.remove()
    expect(win.location.reload).not.toHaveBeenCalled()
    doc.hide()
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  it('does not reload for a build it already reloaded to, and records that it holds', async () => {
    const { win, doc, http, foreground, lines } = setup()
    win.sessionStorage.setItem('cpc_update_reloaded_to', JSON.stringify({ build: 'NEWbuild1', at: Date.now() }))
    await vi.advanceTimersByTimeAsync(0)
    http.build = 'NEWbuild1'
    await foreground()
    doc.hide()
    expect(win.location.reload).not.toHaveBeenCalled()
    expect(lines('update:pending')).toEqual([])
    expect(lines('update:held')).toEqual([{ stage: 'update:held', from: 'OLDbuild1', to: 'NEWbuild1' }])
  })

  it('does not reload when it cannot remember the move, and does not wait again for that build', async () => {
    const { win, doc, http, foreground, lines } = setup()
    win.sessionStorage.setItem = () => { throw new Error('private mode') }
    await vi.advanceTimersByTimeAsync(0)
    http.build = 'NEWbuild1'
    await foreground()
    doc.hide()
    expect(win.location.reload).not.toHaveBeenCalled()
    expect(lines('update:held')).toEqual([{ stage: 'update:held', from: 'OLDbuild1', to: 'NEWbuild1' }])
    await foreground()
    expect(lines('update:pending')).toHaveLength(1)
  })
})

// The service worker moves the screens that cannot move themselves; a screen running this code says it can.
describe('telling the service worker that this screen moves itself', () => {
  const ENTRY = '<script type="module" crossorigin src="/assets/index-mXKnAty4.js"></script>'

  // A service worker's stand-in that keeps the messages sent to it; `takeOver` hands the screen a new one
  function workerNavigator({ controlled }) {
    const nav = fakeNavigator({ controlled })
    const sent = []
    const worker = () => ({ postMessage: (message) => sent.push(message) })
    if (controlled) nav.serviceWorker.controller = worker()
    nav.takeOver = () => { nav.serviceWorker.controller = worker(); nav.fire('controllerchange') }
    return { nav, sent }
  }

  it('announces the build it runs to the worker that controls it, when it starts', () => {
    document.head.innerHTML = ENTRY
    const { nav, sent } = workerNavigator({ controlled: true })
    installUpdateChecks({ win: fakeWindow(), doc: fakeDocument(), nav })
    expect(sent).toEqual([{ type: SELF_UPDATING_MESSAGE, build: 'mXKnAty4' }])
  })

  it('announces again to the worker that takes over, before it reloads', () => {
    document.head.innerHTML = ENTRY
    const { nav, sent } = workerNavigator({ controlled: true })
    const win = fakeWindow()
    let sentBeforeReload = null
    win.location.reload.mockImplementation(() => { sentBeforeReload = sent.length })
    installUpdateChecks({ win, doc: fakeDocument('hidden'), nav })
    sent.length = 0
    nav.takeOver()
    expect(sentBeforeReload).toBe(1)
    expect(sent).toEqual([{ type: SELF_UPDATING_MESSAGE, build: 'mXKnAty4' }])
    expect(win.location.reload).toHaveBeenCalledTimes(1)
  })

  it('has nobody to tell before the first worker takes the screen, and tells it once it does', () => {
    document.head.innerHTML = ENTRY
    const { nav, sent } = workerNavigator({ controlled: false })
    installUpdateChecks({ win: fakeWindow(), doc: fakeDocument(), nav })
    expect(sent).toEqual([])
    nav.takeOver()
    expect(sent).toEqual([{ type: SELF_UPDATING_MESSAGE, build: 'mXKnAty4' }])
  })

  it('does nothing where there is no service worker, and does not throw when the worker cannot be reached', () => {
    expect(() => announceSelfUpdating('b', {})).not.toThrow()
    const broken = { serviceWorker: { controller: { postMessage: () => { throw new Error('gone') } } } }
    expect(() => announceSelfUpdating('b', broken)).not.toThrow()
  })
})
