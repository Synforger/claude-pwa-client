// 拡張の到達判定 (= 宣言のうち HEAD が通った物だけを宣言順で残す) の検査。
import { describe, it, expect } from 'vitest'
import { frameUrl, isPageOpen, resolveReachable } from '../../../src/features/extensions/useExtensions.js'

const ext = (id) => ({ id, title: id, icon: '🧩', path: `/ext/${id}/` })

describe('features/extensions — resolveReachable', () => {
  it('keeps only reachable extensions, in declared order', async () => {
    const up = new Set(['/ext/c/', '/ext/a/'])
    const out = await resolveReachable([ext('a'), ext('b'), ext('c')], async (p) => up.has(p))
    expect(out.map((e) => e.id)).toEqual(['a', 'c'])
  })

  it('treats a throwing probe as unreachable without dropping the rest', async () => {
    const out = await resolveReachable([ext('a'), ext('b')], async (p) => {
      if (p === '/ext/a/') throw new Error('network')
      return true
    })
    expect(out.map((e) => e.id)).toEqual(['b'])
  })

  it('keeps an extension with its own address without probing it (another origin)', async () => {
    const probed = []
    const out = await resolveReachable(
      [{ ...ext('one'), url: 'https://host.example:3456/' }, { ...ext('two'), tab_urls: {} }, ext('three')],
      async (p) => { probed.push(p); return false },
    )
    expect(out.map((e) => e.id)).toEqual(['one', 'two'])
    expect(probed).toEqual(['/ext/three/'])
  })

  it('keeps an extension with a port of its own without probing it (another origin)', async () => {
    const probed = []
    const out = await resolveReachable([{ ...ext('daw'), https_port: 8444 }], async (p) => { probed.push(p); return false })
    expect(out.map((e) => e.id)).toEqual(['daw'])
    expect(probed).toEqual([])
  })

  it('returns nothing for a missing or malformed declaration', async () => {
    expect(await resolveReachable(undefined, async () => true)).toEqual([])
    expect(await resolveReachable({ id: 'a' }, async () => true)).toEqual([])
  })
})

describe('features/extensions — frameUrl', () => {
  const mine = 'https://host.example:3457/'
  const everyones = 'https://host.example:3456/'

  it("takes the tab's own address, then the address for every tab, then the extension's own page", () => {
    const board = { ...ext('board'), url: everyones, tab_urls: { company: mine } }
    expect(frameUrl(board, 'company')).toBe(mine)
    expect(frameUrl(board, 'home')).toBe(everyones)
    expect(frameUrl(board, null)).toBe(everyones)
    expect(frameUrl({ ...ext('board'), tab_urls: { company: mine } }, 'home')).toBe('/ext/board/')
    expect(frameUrl(ext('board'), 'company')).toBe('/ext/board/')
  })
})

describe('features/extensions — frameUrl of an extension with a port of its own', () => {
  const daw = { ...ext('daw'), https_port: 8444, local_url: 'http://127.0.0.1:8090/' }
  const at = (address) => new URL(address)

  it('opens the port on the host name the screen is at', () => {
    expect(frameUrl(daw, 'home', at('https://mac.example.ts.net/?ses=1'))).toBe('https://mac.example.ts.net:8444/ext/daw/')
  })

  it('opens the local address on the machine itself, and nothing without one', () => {
    for (const screen of ['http://127.0.0.1:8765/', 'http://localhost:8765/', 'http://[::1]:8765/']) {
      expect(frameUrl(daw, 'home', at(screen))).toBe('http://127.0.0.1:8090/')
      expect(frameUrl({ ...daw, local_url: undefined }, 'home', at(screen))).toBe(null)
    }
  })

  it("keeps the written addresses ahead of the port, and never gives the client's own origin", () => {
    const screen = at('https://mac.example.ts.net/')
    const other = 'https://mac.example.ts.net:3456/'
    expect(frameUrl({ ...daw, url: other }, 'home', screen)).toBe(other)
    expect(frameUrl({ ...daw, tab_urls: { home: other } }, 'home', screen)).toBe(other)
    expect(frameUrl({ ...daw, url: 'https://mac.example.ts.net/ext/daw/' }, 'home', screen))
      .toBe('https://mac.example.ts.net:8444/ext/daw/')
    expect(frameUrl({ ...daw, local_url: 'http://127.0.0.1:8765/ext/daw/' }, 'home', at('http://127.0.0.1:8765/')))
      .toBe(null)
  })
})

describe('features/extensions — isPageOpen', () => {
  const list = [{ ...ext('band'), view: 'band' }, { ...ext('reader'), view: 'page' }, ext('old')]

  it('is true only while the open extension is one declared as a page', () => {
    expect(isPageOpen(list, 'reader')).toBe(true)
    expect(isPageOpen(list, 'band')).toBe(false)
    expect(isPageOpen(list, null)).toBe(false)
  })

  it('takes an extension with no view (an older backend) as a band', () => {
    expect(isPageOpen(list, 'old')).toBe(false)
  })

  it('is false for an id that is not in the list (declared but unreachable)', () => {
    expect(isPageOpen(list, 'gone')).toBe(false)
    expect(isPageOpen([], 'reader')).toBe(false)
  })
})
