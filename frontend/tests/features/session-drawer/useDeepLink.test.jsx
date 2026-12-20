// @vitest-environment jsdom
//
// useDeepLink: 画面を開いた URL の印 (= ?ses= / ?preview=) を読んで、 タブを切り替える・file のプレビューを開く。
// ?deck=your-turn / ?deck=item&book=&id= は Deck の「あなたの番」と一覧の行の 1 枚を開く。
// 印は一度読んだら URL から消す (= 読み込み直しで同じプレビューが開き直さない)。 SW が通知から送る
// `open-link` も同じ読み方で開く。
import { describe, it, expect, vi, afterEach } from 'vitest'
import { act, renderHook } from '@testing-library/react'
import { useDeepLink } from '../../../src/features/session-drawer/useDeepLink.js'
import { resetSeats, getSnapshot as seats } from '../../../src/features/deck/seatState.js'
import { closeSheet, getSnapshot as sheet } from '../../../src/features/deck/sheetState.js'
import { getSnapshot, setOverlay } from '../../../src/state/ui.js'

function openAt(search) {
  window.history.replaceState({}, '', `/${search}`)
}

afterEach(() => {
  setOverlay('previewPath', null)
  setOverlay('deck', false)
  resetSeats()
  closeSheet()
  vi.unstubAllGlobals()
  openAt('')
})

// SW が窓へ送る message を流し込める serviceWorker の代わり
function stubServiceWorker() {
  const worker = new EventTarget()
  vi.stubGlobal('navigator', { ...navigator, serviceWorker: worker })
  return (data) => act(() => { worker.dispatchEvent(Object.assign(new Event('message'), { data })) })
}

describe('useDeepLink', () => {
  it('opens the file of ?preview= in the preview, and removes the mark from the URL', () => {
    openAt('?preview=~%2Fnotes%2Fmemo.md')
    const setActiveId = vi.fn()
    renderHook(() => useDeepLink(setActiveId))
    expect(getSnapshot().overlays.previewPath).toBe('~/notes/memo.md')
    expect(setActiveId).not.toHaveBeenCalled()
    expect(window.location.search).toBe('')
  })

  it('switches to the tab of ?ses=, and leaves the preview closed', () => {
    openAt('?ses=ses_a')
    const setActiveId = vi.fn()
    renderHook(() => useDeepLink(setActiveId))
    expect(setActiveId).toHaveBeenCalledWith('ses_a')
    expect(getSnapshot().overlays.previewPath).toBe(null)
    expect(window.location.search).toBe('')
  })

  it('opens "your turn" of Deck for ?deck=your-turn, and removes the marks from the URL', () => {
    openAt('?deck=your-turn')
    renderHook(() => useDeepLink(vi.fn()))
    expect(getSnapshot().overlays.deck).toBe(true)
    expect(seats()).toMatchObject({ pane: 'your_turn', turnView: 'questions' })
    expect(window.location.search).toBe('')
  })

  it('opens the sheet of the row of ?deck=item&book=&id= on the task seat, and removes all three marks', () => {
    openAt('?deck=item&book=personal&id=287')
    renderHook(() => useDeepLink(vi.fn()))
    expect(getSnapshot().overlays.deck).toBe(true)
    expect(seats().pane).toBe('tasks')
    expect(sheet().target).toEqual({ kind: 'row', book: 'personal', id: 287 })
    expect(window.location.search).toBe('')
  })

  it('opens no row for a mark that names no row, and still removes the marks', () => {
    openAt('?deck=item&book=personal&id=abc')
    renderHook(() => useDeepLink(vi.fn()))
    expect(getSnapshot().overlays.deck).toBe(false)
    expect(sheet().target).toBe(null)
    expect(window.location.search).toBe('')
  })

  it('leaves a book and id alone when no ?deck= comes with them', () => {
    openAt('?book=x&id=1')
    renderHook(() => useDeepLink(vi.fn()))
    expect(window.location.search).toBe('?book=x&id=1')
  })

  it('opens the same things for an open-link message of the service worker, and leaves the URL as it is', () => {
    const post = stubServiceWorker()
    openAt('?keep=1')
    const setActiveId = vi.fn()
    renderHook(() => useDeepLink(setActiveId))
    post({ type: 'open-link', url: '/?deck=item&book=personal&id=12' })
    expect(sheet().target).toEqual({ kind: 'row', book: 'personal', id: 12 })
    expect(getSnapshot().overlays.deck).toBe(true)
    post({ type: 'open-link', url: '/?deck=your-turn' })
    expect(seats()).toMatchObject({ pane: 'your_turn', turnView: 'questions' })
    expect(window.location.search).toBe('?keep=1')
  })

  it('ignores an open-link message that is not a path of this origin', () => {
    const post = stubServiceWorker()
    renderHook(() => useDeepLink(vi.fn()))
    post({ type: 'open-link', url: 'https://evil.example/?deck=your-turn' })
    post({ type: 'open-link', url: '//evil.example/?deck=your-turn' })
    post({ type: 'open-session', sid: 'ses_a' })
    expect(getSnapshot().overlays.deck).toBe(false)
  })

  it('opens the row of an app link `openDeck` the same way as the page address, and the tab of `openSession`', () => {
    const fired = {}
    const plugin = { addListener: vi.fn((name, fn) => { fired[name] = fn; return Promise.resolve({ remove: vi.fn() }) }) }
    vi.stubGlobal('Capacitor', { isNativePlatform: () => true, isPluginAvailable: (name) => name === 'AppLink', Plugins: { AppLink: plugin } })
    const setActiveId = vi.fn()
    renderHook(() => useDeepLink(setActiveId))
    act(() => { fired.openDeck({ deck: 'item', book: 'personal', id: '287' }) })
    expect(getSnapshot().overlays.deck).toBe(true)
    expect(seats().pane).toBe('tasks')
    expect(sheet().target).toEqual({ kind: 'row', book: 'personal', id: 287 })
    act(() => { fired.openSession({ sid: 'ses_a' }) })
    expect(setActiveId).toHaveBeenCalledWith('ses_a')
  })
})
