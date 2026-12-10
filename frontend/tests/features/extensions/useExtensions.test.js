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
