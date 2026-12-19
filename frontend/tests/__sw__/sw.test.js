// public/sw.js の fetch 戦略の検査。 SW は bundle に入らない素の script なので、 fake の
// `self` / `caches` / `fetch` を与えた vm 上で読み込み、 登録された fetch listener を直接叩く。
// 見るのは「どの request に respondWith したか」 と「何を cache に保存したか」 の 2 点だけ。
import { describe, it, expect, beforeEach } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import vm from 'node:vm'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const SW_SOURCE = fs.readFileSync(path.join(here, '../../public/sw.js'), 'utf-8')
const ORIGIN = 'https://host.example'

// `replacing`: another worker was active when this one was installed. `screens`: what `clients.matchAll` returns.
function loadSw({ replacing = false, screens = [] } = {}) {
  const listeners = {}
  const puts = []
  const fetched = []
  const logs = []
  const delays = []
  const cache = { put: (key) => { puts.push(typeof key === 'string' ? key : key.url); return Promise.resolve() } }
  const context = {
    self: {
      location: { origin: ORIGIN },
      addEventListener: (type, fn) => { listeners[type] = fn },
      skipWaiting: () => Promise.resolve(),
      clients: { claim: () => Promise.resolve(), matchAll: () => Promise.resolve(screens) },
      registration: { active: replacing ? {} : null },
    },
    // Runs the wait at once and keeps what was asked for
    setTimeout: (fn, ms) => { delays.push(ms); fn(); return 0 },
    caches: {
      open: () => Promise.resolve(cache),
      match: () => Promise.resolve(undefined),
      keys: () => Promise.resolve([]),
      delete: () => Promise.resolve(true),
    },
    fetch: (request, init) => {
      fetched.push(request)
      if (request === '/log/sw') logs.push(JSON.parse(init.body))
      return Promise.resolve({ ok: true, clone() { return this } })
    },
    // Copies the request and lays the init over it, as `new Request(request, init)` does
    Request: class { constructor(input, init = {}) { Object.assign(this, input, init) } },
    URL,
    console,
  }
  vm.runInNewContext(SW_SOURCE, context)
  return { listeners, puts, fetched, delays, logs, context }
}

// fetch listener に 1 件流し、 respondWith された応答の処理 (= cache 保存) が終わるまで待つ。
async function dispatch(sw, { pathname, mode = 'no-cors', destination = '', cache = 'default' }) {
  let responded = null
  const event = {
    request: { method: 'GET', url: `${ORIGIN}${pathname}`, mode, destination, cache },
    respondWith: (p) => { responded = p },
  }
  sw.listeners.fetch(event)
  if (responded) await responded
  return { responded: responded !== null }
}

describe('sw.js fetch strategy', () => {
  let sw
  beforeEach(() => { sw = loadSw() })

  it('stores a top-level navigation under the single "/" key', async () => {
    const r = await dispatch(sw, { pathname: '/?ses=abc', mode: 'navigate', destination: 'document' })
    expect(r.responded).toBe(true)
    expect(sw.puts).toEqual(['/'])
  })

  it('takes the entry page from the network even when the browser asks for a cached copy', async () => {
    const r = await dispatch(sw, { pathname: '/', mode: 'navigate', destination: 'document', cache: 'force-cache' })
    expect(r.responded).toBe(true)
    expect(sw.fetched).toHaveLength(1)
    expect(sw.fetched[0].url).toBe(`${ORIGIN}/`)
    expect(sw.fetched[0].cache).toBe('no-store')
  })

  it('leaves an iframe navigation alone (= it is not the app shell)', async () => {
    const r = await dispatch(sw, { pathname: '/some/page', mode: 'navigate', destination: 'iframe' })
    expect(r.responded).toBe(false)
    expect(sw.puts).toEqual([])
  })

  it.each([
    ['/ext/notes/', 'navigate', 'iframe'],
    ['/ext/notes/', 'navigate', 'document'],
    ['/ext/notes/icon.svg', 'no-cors', 'image'],
    ['/file/view/home/me/pages/deck/index.html', 'navigate', 'document'],
    ['/file/view/home/me/pages/deck/cam/a.png', 'no-cors', 'image'],
  ])('never intercepts embedded app %s (%s / %s)', async (pathname, mode, destination) => {
    const r = await dispatch(sw, { pathname, mode, destination })
    expect(r.responded).toBe(false)
    expect(sw.puts).toEqual([])
  })

  it('still caches the app shell assets', async () => {
    const r = await dispatch(sw, { pathname: '/icon-192.svg', destination: 'image' })
    expect(r.responded).toBe(true)
    expect(sw.puts).toEqual([`${ORIGIN}/icon-192.svg`])
  })

  it('does not intercept API requests', async () => {
    const r = await dispatch(sw, { pathname: '/sessions', destination: '' })
    expect(r.responded).toBe(false)
  })
})


// A screen as `clients.matchAll` gives it: it can be told to navigate, and says what kind of frame it is and whether
// anybody sees it (a screen is hidden unless a test says it is seen).
function screenAt(id, pathname, { frameType = 'top-level', fails = false, visibilityState = 'hidden', focused = false } = {}) {
  const navigated = []
  const posted = []
  const focusedBy = []
  return {
    id,
    focused,
    posted,
    focusedBy,
    postMessage: (message) => { posted.push(message) },
    focus: () => { focusedBy.push('notification'); return Promise.resolve() },
    url: `${ORIGIN}${pathname}`,
    frameType,
    visibilityState,
    navigated,
    navigate: (url) => { navigated.push(url); return fails ? Promise.reject(new Error('refused')) : Promise.resolve({}) },
  }
}

// Runs install, then activate, the way the browser does for a new worker.
async function install(sw) {
  let installing = null
  sw.listeners.install({ waitUntil: (p) => { installing = p } })
  await installing
}
async function activate(sw) {
  let activating = null
  sw.listeners.activate({ waitUntil: (p) => { activating = p } })
  await activating
}
function announce(sw, id) {
  sw.listeners.message({ data: { type: 'self-updating', build: 'b' }, source: { id } })
}

describe('sw.js moves the screens that cannot move themselves, when a new worker takes over', () => {
  it('reloads a hidden screen that did not announce, onto its own address, and records it', async () => {
    const old = screenAt('c1', '/?ses=ses_a')
    const sw = loadSw({ replacing: true, screens: [old] })
    await install(sw)
    await activate(sw)
    expect(old.navigated).toEqual([`${ORIGIN}/?ses=ses_a`])
    expect(sw.logs).toEqual([
      { stage: 'update:sw-navigate', moved: ['/'], announced: 0, controlled: 1, skippedVisible: 0, skippedOther: 0 },
    ])
  })

  it('leaves a screen somebody is looking at alone, and counts it', async () => {
    const seen = screenAt('c1', '/?ses=ses_a', { visibilityState: 'visible' })
    const hidden = screenAt('c2', '/')
    const sw = loadSw({ replacing: true, screens: [seen, hidden] })
    await install(sw)
    await activate(sw)
    expect(seen.navigated).toEqual([])
    expect(hidden.navigated).toHaveLength(1)
    expect(sw.logs).toEqual([
      { stage: 'update:sw-navigate', moved: ['/'], announced: 0, controlled: 2, skippedVisible: 1, skippedOther: 0 },
    ])
  })

  it('leaves a screen alone when it cannot say whether it is seen', async () => {
    const unknown = screenAt('c1', '/', { visibilityState: null })
    const sw = loadSw({ replacing: true, screens: [unknown] })
    await install(sw)
    await activate(sw)
    expect(unknown.navigated).toEqual([])
  })

  it("leaves the pages of other tools alone even when they are hidden, and counts them", async () => {
    const other = [screenAt('c1', '/pptx/'), screenAt('c2', '/pptx/deck/index.html'), screenAt('c3', '/some/page')]
    const client = screenAt('c4', '/')
    const sw = loadSw({ replacing: true, screens: [...other, client] })
    await install(sw)
    await activate(sw)
    expect(other.flatMap((screen) => screen.navigated)).toEqual([])
    expect(client.navigated).toHaveLength(1)
    expect(sw.logs).toEqual([
      { stage: 'update:sw-navigate', moved: ['/'], announced: 0, controlled: 4, skippedVisible: 0, skippedOther: 3 },
    ])
  })

  it('waits before it moves anything, so a screen has time to announce', async () => {
    const sw = loadSw({ replacing: true, screens: [] })
    await install(sw)
    await activate(sw)
    expect(sw.delays).toEqual([3000])
  })

  it('leaves a screen that announced itself alone, and reloads the one that did not', async () => {
    const modern = screenAt('c1', '/')
    const old = screenAt('c2', '/')
    const sw = loadSw({ replacing: true, screens: [modern, old] })
    await install(sw)
    announce(sw, 'c1')
    await activate(sw)
    expect(modern.navigated).toEqual([])
    expect(old.navigated).toHaveLength(1)
  })

  it('reloads nothing for a first registration (= no worker was active before)', async () => {
    const found = screenAt('c1', '/')
    const sw = loadSw({ replacing: false, screens: [found] })
    await install(sw)
    await activate(sw)
    expect(found.navigated).toEqual([])
    expect(sw.delays).toEqual([])
    expect(sw.logs).toEqual([])
  })

  it('leaves frames and the embedded apps alone, and counts the apps but not the frames', async () => {
    const frame = screenAt('c1', '/', { frameType: 'nested' })
    const embedded = [screenAt('c2', '/ext/fixture/'), screenAt('c4', '/file/page.html')]
    const sw = loadSw({ replacing: true, screens: [frame, ...embedded] })
    await install(sw)
    await activate(sw)
    expect([frame, ...embedded].flatMap((screen) => screen.navigated)).toEqual([])
    expect(sw.logs).toEqual([
      { stage: 'update:sw-navigate', moved: [], announced: 0, controlled: 3, skippedVisible: 0, skippedOther: 2 },
    ])
  })

  it('keeps going when one screen refuses, and records what it started and what failed', async () => {
    const refuses = screenAt('c1', '/', { fails: true })
    const fine = screenAt('c2', '/')
    const sw = loadSw({ replacing: true, screens: [refuses, fine] })
    await install(sw)
    await activate(sw)
    await new Promise((resolve) => setTimeout(resolve, 0))
    expect(fine.navigated).toHaveLength(1)
    expect(sw.logs).toEqual([
      { stage: 'update:sw-navigate', moved: ['/', '/'], announced: 0, controlled: 2, skippedVisible: 0, skippedOther: 0 },
      { stage: 'update:sw-navigate-failed', path: '/' },
    ])
  })

  it('does not wait for a reload to finish: the browser answers it through this worker once it has activated', async () => {
    const slow = screenAt('c1', '/')
    slow.navigate = () => new Promise(() => {})
    const sw = loadSw({ replacing: true, screens: [slow] })
    await install(sw)
    await activate(sw)
  })
})

// A notification pressed while windows of the client are open: one window opens the tab, the others are left as they are
async function pressNotification(sw, sid = 'ses_n', url = undefined) {
  let waited = null
  sw.listeners.notificationclick({ notification: { data: { sid, url }, close: () => {} }, waitUntil: (p) => { waited = p } })
  await waited
}

describe('sw.js opens the tab of a pressed notification in one window only', () => {
  it('opens it in the window in front and leaves the other windows on their own tabs', async () => {
    const behind = screenAt('c1', '/', { visibilityState: 'visible' })
    const front = screenAt('c2', '/', { visibilityState: 'visible', focused: true })
    const hidden = screenAt('c3', '/')
    const sw = loadSw({ screens: [behind, front, hidden] })
    await pressNotification(sw)
    expect(front.posted).toEqual([{ type: 'open-session', sid: 'ses_n' }])
    expect(front.focusedBy).toEqual(['notification'])
    expect([...behind.posted, ...hidden.posted, ...behind.focusedBy, ...hidden.focusedBy]).toEqual([])
  })

  it('takes a window that is seen when none is in front, then the first', async () => {
    const hidden = screenAt('c1', '/')
    const seen = screenAt('c2', '/', { visibilityState: 'visible' })
    let sw = loadSw({ screens: [hidden, seen] })
    await pressNotification(sw)
    expect(seen.posted).toHaveLength(1)
    expect(hidden.posted).toEqual([])

    const first = screenAt('c3', '/')
    const second = screenAt('c4', '/')
    sw = loadSw({ screens: [first, second] })
    await pressNotification(sw)
    expect(first.posted).toHaveLength(1)
    expect(second.posted).toEqual([])
  })

  it("never picks another tool's page or a frame, and opens a new window when no window of the client is open", async () => {
    const tool = screenAt('c1', '/pptx/deck/index.html', { visibilityState: 'visible', focused: true })
    const frame = screenAt('c2', '/', { frameType: 'nested', visibilityState: 'visible' })
    const client = screenAt('c3', '/')
    let sw = loadSw({ screens: [tool, frame, client] })
    await pressNotification(sw)
    expect(client.posted).toHaveLength(1)
    expect([...tool.posted, ...frame.posted]).toEqual([])

    const opened = []
    sw = loadSw({ screens: [tool] })
    sw.context.self.clients.openWindow = (url) => { opened.push(url); return Promise.resolve() }
    await pressNotification(sw)
    expect(tool.posted).toEqual([])
    expect(opened).toEqual(['/?ses=ses_n'])
  })
})

describe('sw.js opens the open address (url) of a pressed notification', () => {
  it('sends open-link to the one window and focuses it, instead of the tab of the sid', async () => {
    const behind = screenAt('c1', '/', { visibilityState: 'visible' })
    const front = screenAt('c2', '/', { visibilityState: 'visible', focused: true })
    const sw = loadSw({ screens: [behind, front] })
    await pressNotification(sw, null, '/?deck=your-turn')
    expect(front.posted).toEqual([{ type: 'open-link', url: '/?deck=your-turn' }])
    expect(front.focusedBy).toEqual(['notification'])
    expect([...behind.posted, ...behind.focusedBy]).toEqual([])
    await pressNotification(sw, 'ses_n', '/?deck=item&book=personal&id=3')
    expect(front.posted.at(-1)).toEqual({ type: 'open-link', url: '/?deck=item&book=personal&id=3' })
  })

  it('opens a new window at the address when no window of the client is open', async () => {
    const opened = []
    const sw = loadSw({ screens: [] })
    sw.context.self.clients.openWindow = (url) => { opened.push(url); return Promise.resolve() }
    await pressNotification(sw, null, '/?deck=your-turn')
    expect(opened).toEqual(['/?deck=your-turn'])
  })

  it('does what it did before for no address or "/", and falls back to "/" for an address outside', async () => {
    const front = screenAt('c1', '/', { visibilityState: 'visible', focused: true })
    const sw = loadSw({ screens: [front] })
    await pressNotification(sw, 'ses_n', undefined)
    await pressNotification(sw, 'ses_n', '/')
    await pressNotification(sw, 'ses_n', 'https://evil.example/')
    await pressNotification(sw, 'ses_n', '//evil.example/')
    expect(front.posted).toEqual(Array(4).fill({ type: 'open-session', sid: 'ses_n' }))

    const opened = []
    const bare = loadSw({ screens: [] })
    bare.context.self.clients.openWindow = (url) => { opened.push(url); return Promise.resolve() }
    await pressNotification(bare, null, '//evil.example/')
    expect(opened).toEqual(['/'])
  })
})
