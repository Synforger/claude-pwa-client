// @vitest-environment jsdom
//
// "Your turn" with the other machine's Deck in it: its rows stand in the one order next to this machine's own, each marked with its machine in a small tag, read
// only (no button that answers, "Open there ›" in the place of "Talk ›", which opens that machine's client in a new window); a machine that sleeps or whose
// backend is stopped is one line and none of its rows; the screen asks again every 30 seconds while it is open and a machine is named.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchYourTurn: vi.fn(), fetchChanges: vi.fn(), postAnswer: vi.fn(), postOpenRowConversation: vi.fn(), postOpenTab: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { resetSort } from '../../../src/features/deck/sortState.js'
import { chooseDisplay, resetDisplay } from '../../../src/features/deck/displayState.js'
import { ITEMS_WITH_PEER, MACHINE, TURN_PEER_ASLEEP, TURN_PEER_STOPPED, TURN_WITH_PEER, peerEntry, talkPageOf } from './samplePeers.js'
import { OUTLOOK_RESPONSE } from './sampleBoard.js'
import { applyBoardRead } from '../../../src/features/deck/boardState.js'
import { QUESTION, SAMPLE_RESPONSE } from './sampleYourTurn.js'
import { setSessions } from '../../../src/state/sessions.js'
import { PEER_POLL_MS } from '../../../src/features/deck/usePeerPoll.js'

beforeEach(() => {
  vi.useFakeTimers()
  vi.setSystemTime(new Date('2026-12-13T10:00:00'))
  api.fetchYourTurn.mockResolvedValue(TURN_WITH_PEER)
  api.fetchChanges.mockResolvedValue({ ok: true, changes: [] })
  setSessions([{ id: 'tab-deck', title: 'Deck tab', created_at: 1 }])
  act(() => applyDeckFrame({ revisions: { personal: 1 }, your_turn: 2 }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); resetBoard(); resetSeats(); resetSort(); resetDisplay(); setSessions([]) })
  vi.resetAllMocks()
  vi.useRealTimers()
})

async function show() {
  render(<YourTurn />)
  await act(async () => { await vi.advanceTimersByTimeAsync(0) })
}

const rows = () => screen.getAllByTestId('deck-row')
const rowOf = (title) => rows().find((row) => row.textContent.includes(title))
const part = (row, testid) => row.querySelector(`[data-testid="${testid}"]`)

describe('the other machine\'s rows', () => {
  it('stand among this machine\'s own in the one order, each marked with its machine, and a row of this machine has no such tag', async () => {
    await show()
    expect(rows().map((row) => row.dataset.machine ?? null)).toEqual([null, 'home', null, 'home'])
    expect(part(rowOf('Which seat does home buy?'), 'deck-row-machine').textContent).toBe('home')
    expect(part(rowOf('Where do the books live?'), 'deck-row-machine')).toBeNull()
  })

  it('go to the row\'s conversation in that machine\'s client (a new window on its `?deck=talk` page), where a row of this machine goes to its own conversation', async () => {
    await show()
    const there = part(rowOf('Which seat does home buy?'), 'deck-row-talk-there')
    expect(there.getAttribute('href')).toBe(talkPageOf(77, 'Which seat does home buy?'))
    expect(there.getAttribute('target')).toBe('_blank')
    expect(there.getAttribute('rel')).toContain('noopener')
    expect(there.textContent).toBe('Talk ›')
    expect(part(rowOf('Which seat does home buy?'), 'deck-row-go')).toBeNull()
    expect(part(rowOf('Where do the books live?'), 'deck-row-go').textContent).toBe('Talk ›')
    expect(part(rowOf('Where do the books live?'), 'deck-row-talk-there')).toBeNull()
  })

  it('have their one "Talk ›" in the line of actions on a thing to do and on the news, as a row of this machine does', async () => {
    const todo = { ...peerEntry(QUESTION, 81, 'Home wants a key made'), kind: 'do' }
    const news = { event_id: 90, at: '2026-12-13T08:00:00+09:00', writer_id: 'tab-of-home', item: { ...todo.item, id: 82, title: 'Home wrote the note', state: 'done' }, path: [] }
    api.fetchYourTurn.mockResolvedValue({ ...TURN_WITH_PEER, open: [todo], news: [news] })
    await show()
    for (const [view, rowId, actionsId] of [['dos', 'deck-do-row', 'deck-do-actions'], ['watch', 'deck-news-row', 'deck-news-actions']]) {
      fireEvent.click(screen.getByTestId(`deck-switch-${view}`))
      const found = screen.getByTestId(rowId)
      expect(found.querySelectorAll('[data-testid="deck-row-talk-there"]')).toHaveLength(1)
      expect(part(part(found, actionsId), 'deck-row-talk-there')).not.toBeNull()
    }
  })

  it('open the other machine\'s page through the shared app link when "Talk ›" is pressed, which is a new window off an iPhone', async () => {
    await show()
    const url = talkPageOf(77, 'Which seat does home buy?')
    const opened = vi.spyOn(window, 'open').mockImplementation(() => null)
    fireEvent.click(part(rowOf('Which seat does home buy?'), 'deck-row-talk-there'))
    expect(opened).toHaveBeenCalledWith(url, '_blank', 'noopener,noreferrer')
    opened.mockRestore()
  })

  it('are read only: the drawer has no button that decides by the recommendation, and a row of this machine keeps it', async () => {
    await show()
    fireEvent.click(part(rowOf('Which seat does home buy?'), 'deck-row-toggle'))
    fireEvent.click(part(rowOf('Where do the books live?'), 'deck-row-toggle'))
    expect(part(rowOf('Which seat does home buy?'), 'deck-row-drawer')).not.toBeNull()
    expect(part(rowOf('Which seat does home buy?'), 'deck-decide')).toBeNull()
    expect(part(rowOf('Where do the books live?'), 'deck-decide')).not.toBeNull()
    expect(api.postAnswer).not.toHaveBeenCalled()
  })

  it('do not show a closed tab for the tab of the other machine (its id is not a tab of this one)', async () => {
    await show()
    expect(part(rowOf('Which seat does home buy?'), 'deck-row-tab-note')).toBeNull()
    expect(part(rowOf('Which seat does home buy?'), 'deck-row-tab')).toBeNull()
  })
})

describe('a machine that does not answer', () => {
  it('that sleeps is one line with the time it was last seen, and none of its rows', async () => {
    api.fetchYourTurn.mockResolvedValue(TURN_PEER_ASLEEP)
    await show()
    const line = screen.getByTestId('deck-peer-down-line')
    expect(line.textContent).toBe('home is asleep (last seen 03:12)')
    expect(line.dataset.reason).toBe('asleep')
    expect(rows().every((row) => !row.dataset.machine)).toBe(true)
  })

  it('that keeps a book this machine reads as its own says it in the same line, and the rows of that book that were read stay as the rows kept here', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, peer_machines: [MACHINE], peer_unreachable: [], peer_down: {},
      unreachable_books: [{ book: 'personal', machine: MACHINE, why: 'asleep', last_seen: '2026-12-20T03:12:00' }] })
    await show()
    const line = screen.getByTestId('deck-peer-down-line')
    expect(line.textContent).toBe('home is asleep (last seen 03:12)')
    expect(line.dataset.machine).toBe(MACHINE)
    expect(rows().every((row) => !row.dataset.machine)).toBe(true)
  })

  it('whose backend is stopped says so', async () => {
    api.fetchYourTurn.mockResolvedValue(TURN_PEER_STOPPED)
    await show()
    expect(screen.getByTestId('deck-peer-down-line').textContent).toBe('The backend of home is stopped')
  })

  it('leaves no line when every machine answers', async () => {
    await show()
    expect(screen.queryByTestId('deck-peer-down')).toBeNull()
  })

  it('takes back the rows that were shown when the machine falls asleep on the next read', async () => {
    await show()
    expect(rows()).toHaveLength(4)
    api.fetchYourTurn.mockResolvedValue(TURN_PEER_ASLEEP)
    await act(async () => { await vi.advanceTimersByTimeAsync(PEER_POLL_MS) })
    expect(rows().every((row) => !row.dataset.machine)).toBe(true)
    expect(screen.getByTestId('deck-peer-down-line').dataset.machine).toBe('home')
  })
})

describe('the clock', () => {
  it('reads every book again each 30 seconds while the screen is open and another machine is named', async () => {
    await show()
    expect(api.fetchYourTurn).toHaveBeenCalledTimes(1)
    await act(async () => { await vi.advanceTimersByTimeAsync(PEER_POLL_MS) })
    expect(api.fetchYourTurn).toHaveBeenCalledTimes(2)
    expect(api.fetchYourTurn.mock.calls[1][0]).toBeNull()
    await act(async () => { await vi.advanceTimersByTimeAsync(PEER_POLL_MS) })
    expect(api.fetchYourTurn).toHaveBeenCalledTimes(3)
  })

  it('stops with the screen', async () => {
    await show()
    cleanup()
    await act(async () => { await vi.advanceTimersByTimeAsync(PEER_POLL_MS * 3) })
    expect(api.fetchYourTurn).toHaveBeenCalledTimes(1)
  })

  it('does not run when no other machine is named', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, peer_machines: [], peer_unreachable: [], peer_down: {} })
    await show()
    await act(async () => { await vi.advanceTimersByTimeAsync(PEER_POLL_MS * 3) })
    expect(api.fetchYourTurn).toHaveBeenCalledTimes(1)
  })
})

describe('the headings of both machines', () => {
  // Every machine has its own "to do": the headings of both stand in one table, so two of them with one id left old headings on the screen when the operator
  // changed the headings, and pushed the rows away from their heading.
  const open = () => screen.getByTestId('deck-group-open')
  const drawn = () => [...open().querySelectorAll('[data-testid="deck-table-group"], [data-testid="deck-row"]')]
  const countOf = (heading) => Number(heading.querySelector('.deck-table-group-count').textContent)

  it('stay one for each group of each machine after the headings are changed, and each stands over as many rows as it says', async () => {
    act(() => applyBoardRead({ items: ITEMS_WITH_PEER, outlook: OUTLOOK_RESPONSE }))
    await show()
    expect(open().querySelectorAll('[data-testid="deck-machine-heading"]')).toHaveLength(2)
    act(() => chooseDisplay({ turnGroup: ['state'] }))
    act(() => chooseDisplay({ turnGroup: ['milestone'] }))
    act(() => chooseDisplay({ turnGroup: ['state'] }))
    const heads = [...open().querySelectorAll('[data-testid="deck-table-group"]')]
    expect(heads.length).toBeGreaterThan(1)
    expect(heads.every((head) => head.dataset.group.includes('>state:'))).toBe(true)
    expect(new Set(heads.map((head) => head.dataset.group)).size).toBe(heads.length)
    const nodes = drawn()
    heads.forEach((head) => {
      const after = nodes.slice(nodes.indexOf(head) + 1)
      const next = after.findIndex((node) => node.dataset.testid === 'deck-table-group')
      expect(next === -1 ? after.length : next).toBe(countOf(head))
    })
    expect(heads.reduce((sum, head) => sum + countOf(head), 0)).toBe(open().querySelectorAll('[data-testid="deck-row"]').length)
  })
})
