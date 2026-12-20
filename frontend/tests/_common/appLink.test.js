import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { appLinkUrl, forgetAppLinkResult, openPreferringApp } from '../../src/_common/appLink.js'

const DECK_URL = 'https://home.example.ts.net/?deck=talk&book=personal&id=5&title=Which+seat%3F'
const APP_URL = 'claudepwa://open?deck=talk&book=personal&id=5&title=Which%20seat%3F&host=home.example.ts.net'
const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148'
const MAC = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15'

// window の代わり: 開いた窓・遷移先・覚え・頁の見えかたを持ち、 頁が hidden になる (= app が前に出る) のを起こせる
function fakeWindow({ userAgent = IPHONE, maxTouchPoints = 5, native = false, saved = null } = {}) {
  const store = new Map(saved ? [['cpc_app_link', saved]] : [])
  const listeners = new Set()
  const document = {
    visibilityState: 'visible',
    addEventListener: (type, fn) => type === 'visibilitychange' && listeners.add(fn),
    removeEventListener: (type, fn) => type === 'visibilitychange' && listeners.delete(fn),
  }
  return {
    navigator: { userAgent, maxTouchPoints },
    location: { href: 'https://home.example.ts.net/' },
    localStorage: { getItem: (key) => store.get(key) ?? null, setItem: (key, value) => store.set(key, value), removeItem: (key) => store.delete(key) },
    open: vi.fn(),
    document,
    store,
    hide() {
      document.visibilityState = 'hidden'
      for (const fn of [...listeners]) fn()
    },
    ...(native ? { Capacitor: { isNativePlatform: () => true } } : {}),
  }
}

beforeEach(() => vi.useFakeTimers())
afterEach(() => vi.useRealTimers())

describe('appLinkUrl', () => {
  it('keeps the query of the page and adds the host the page is on', () => {
    expect(appLinkUrl(DECK_URL)).toBe(APP_URL)
    expect(appLinkUrl('https://work.example.ts.net:8443/?deck=item&book=personal&id=9')).toBe('claudepwa://open?deck=item&book=personal&id=9&host=work.example.ts.net%3A8443')
    // 空白は %20、 題の中の + は %2B (= app の受け口は + を空白に戻さない)
    expect(appLinkUrl('https://home.example.ts.net/?deck=talk&title=a+b%2Bc')).toBe('claudepwa://open?deck=talk&title=a%20b%2Bc&host=home.example.ts.net')
  })

  it('is null for a page with no ?deck= and for what is not a web address', () => {
    expect(appLinkUrl('https://home.example.ts.net/?ses=ses_a')).toBeNull()
    expect(appLinkUrl('http://home.example.ts.net/?deck=item')).toBeNull()
    expect(appLinkUrl('not a url')).toBeNull()
  })
})

describe('openPreferringApp', () => {
  it('opens a browser tab inside the iPhone app, on a Mac and on Android, and never touches the memory', async () => {
    for (const win of [
      fakeWindow({ native: true }),
      fakeWindow({ userAgent: MAC, maxTouchPoints: 0 }),
      fakeWindow({ userAgent: 'Mozilla/5.0 (Linux; Android 15) Chrome/130 Mobile Safari/537.36' }),
    ]) {
      expect(await openPreferringApp(DECK_URL, win)).toBe('browser')
      expect(win.open).toHaveBeenCalledWith(DECK_URL, '_blank', 'noopener,noreferrer')
      expect(win.location.href).toBe('https://home.example.ts.net/')
      expect(win.store.size).toBe(0)
    }
  })

  it('opens a browser tab for a page that has no deck to open in the app', async () => {
    const win = fakeWindow()
    expect(await openPreferringApp('https://home.example.ts.net/?ses=ses_a', win)).toBe('browser')
    expect(win.open).toHaveBeenCalledOnce()
    expect(win.location.href).toBe('https://home.example.ts.net/')
  })

  it('counts an iPad that shows itself as a Mac (it has a touch screen) as iOS', async () => {
    const win = fakeWindow({ userAgent: MAC, maxTouchPoints: 5, saved: 'yes' })
    expect(await openPreferringApp(DECK_URL, win)).toBe('app')
    expect(win.location.href).toBe(APP_URL)
  })

  it('goes to the app at once when it is remembered, and opens the browser at once when it is remembered not', async () => {
    const yes = fakeWindow({ saved: 'yes' })
    expect(await openPreferringApp(DECK_URL, yes)).toBe('app')
    expect(yes.location.href).toBe(APP_URL)
    expect(yes.open).not.toHaveBeenCalled()
    const no = fakeWindow({ saved: 'no' })
    expect(await openPreferringApp(DECK_URL, no)).toBe('browser')
    expect(no.open).toHaveBeenCalledWith(DECK_URL, '_blank', 'noopener,noreferrer')
    expect(no.location.href).toBe('https://home.example.ts.net/')
  })

  it('remembers the app when the page goes hidden within 1500 ms, and does not go back to the page', async () => {
    const win = fakeWindow()
    const result = openPreferringApp(DECK_URL, win)
    expect(win.location.href).toBe(APP_URL)
    await vi.advanceTimersByTimeAsync(1000)
    win.hide()
    expect(await result).toBe('app')
    expect(win.store.get('cpc_app_link')).toBe('yes')
    await vi.advanceTimersByTimeAsync(2000)
    expect(win.location.href).toBe(APP_URL)
    expect(win.open).not.toHaveBeenCalled()
  })

  it('remembers no app when the page stays visible for 1500 ms, and goes to the page in the same tab', async () => {
    const win = fakeWindow()
    const result = openPreferringApp(DECK_URL, win)
    await vi.advanceTimersByTimeAsync(1499)
    expect(win.location.href).toBe(APP_URL)
    await vi.advanceTimersByTimeAsync(1)
    expect(await result).toBe('browser')
    expect(win.store.get('cpc_app_link')).toBe('no')
    expect(win.location.href).toBe(DECK_URL)
    expect(win.open).not.toHaveBeenCalled()
  })

  it('still goes to the app when the memory cannot be read or written', async () => {
    const win = fakeWindow()
    win.localStorage = { getItem: () => { throw new Error('private mode') }, setItem: () => { throw new Error('private mode') }, removeItem: () => {} }
    const result = openPreferringApp(DECK_URL, win)
    win.hide()
    expect(await result).toBe('app')
  })
})

describe('forgetAppLinkResult', () => {
  it('clears what was remembered so the next press tries the app again', async () => {
    const win = fakeWindow({ saved: 'no' })
    forgetAppLinkResult(win)
    expect(win.store.has('cpc_app_link')).toBe(false)
    const result = openPreferringApp(DECK_URL, win)
    expect(win.location.href).toBe(APP_URL)
    win.hide()
    expect(await result).toBe('app')
  })
})
