// @vitest-environment jsdom
//
// The list with the other machine's Deck under this machine's own: a block for each machine that answered, its books named with the machine in a small tag, its rows drawn
// as the list draws its own but read only (no handle, no ⋯ that closes a goal, no deadline that opens a window); a machine that does not answer is one line; the list is read
// again every 30 seconds while it is open and a machine is named.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postReorder: vi.fn(), postState: vi.fn(), patchItem: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import ListView from '../../../src/features/deck/ListView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { chooseDisplay } from '../../../src/features/deck/displayState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { chooseSplit, resetSplit } from '../../../src/features/deck/splitState.js'
import { PEER_POLL_MS } from '../../../src/features/deck/usePeerPoll.js'
import { setSessions } from '../../../src/state/sessions.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE } from './sampleBoard.js'
import { ITEMS_PEER_ASLEEP, ITEMS_WITH_PEER } from './samplePeers.js'

beforeEach(() => {
  vi.useFakeTimers()
  act(() => chooseDisplay({ showProvisional: true }))
  api.fetchItems.mockResolvedValue(ITEMS_WITH_PEER)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetFolds(); resetSeats(); resetSplit(); setSessions([]) })
  vi.resetAllMocks()
  vi.useRealTimers()
})

async function show() {
  render(<ListView />)
  await act(async () => { await vi.advanceTimersByTimeAsync(0) })
}

const books = () => screen.getAllByTestId('deck-list-book')
const peerBook = () => books().find((book) => book.dataset.machine === 'home')
const titleOf = (node) => node.querySelector('[data-testid="deck-list-title"]').textContent

describe('the machine headings of the list', () => {
  it('put each machine\'s books under the machine\'s name, this one first, while every machine is chosen', async () => {
    await show()
    const heads = screen.getAllByTestId('deck-machine-heading')
    expect(heads.map((node) => node.textContent)).toEqual(['work', 'home'])
    const order = [...screen.getByTestId('deck-list').querySelectorAll('[data-testid="deck-machine-heading"], [data-testid="deck-list-book"]')]
    expect(order.map((node) => (node.dataset.testid === 'deck-machine-heading' ? `heading:${node.textContent}` : `book:${node.dataset.machine || 'work'}`))).toEqual(['heading:work', 'book:work', 'heading:home', 'book:home'])
  })

  it('are not there when one machine is chosen, nor when no other machine is named', async () => {
    act(() => chooseSplit({ machine: 'here' }))
    await show()
    expect(screen.queryAllByTestId('deck-machine-heading')).toHaveLength(0)
    cleanup()
    act(() => { resetBoard(); chooseSplit({ machine: 'all' }) })
    api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
    await show()
    expect(screen.queryAllByTestId('deck-machine-heading')).toHaveLength(0)
  })
})

describe('the other machine\'s books in the list', () => {
  it('stand under this machine\'s own, the book named with its machine in a tag and its rows drawn as a list draws them', async () => {
    await show()
    expect(books().map((book) => book.dataset.machine ?? null)).toEqual([null, 'home'])
    expect(within(peerBook()).getByTestId('deck-list-machine').textContent).toBe('home')
    expect(within(peerBook()).getAllByTestId('deck-list-row').map(titleOf)).toEqual(['Home goal', 'Home project', 'Home task'])
  })

  it('are read only: no handle on a row, and none of the writes of a goal or a deadline', async () => {
    await show()
    expect(within(peerBook()).queryAllByTestId('deck-list-handle')).toHaveLength(0)
    expect(within(peerBook()).queryAllByTestId('deck-goal-close-open')).toHaveLength(0)
    expect(within(peerBook()).queryAllByTestId('deck-list-term')[0]?.tagName ?? 'SPAN').not.toBe('BUTTON')
    expect(within(books()[0]).getAllByTestId('deck-list-handle').length).toBeGreaterThan(0)
  })

  it('leave no book of another machine when no machine answered, and say why in one line', async () => {
    api.fetchItems.mockResolvedValue(ITEMS_PEER_ASLEEP)
    await show()
    expect(books().every((book) => !book.dataset.machine)).toBe(true)
    expect(screen.getByTestId('deck-peer-down-line').textContent).toBe('home is asleep (last seen 03:12)')
  })

  it('are read again every 30 seconds while the list is open, and the first read of a machine that then sleeps takes its rows away', async () => {
    await show()
    expect(api.fetchItems).toHaveBeenCalledTimes(1)
    api.fetchItems.mockResolvedValue(ITEMS_PEER_ASLEEP)
    await act(async () => { await vi.advanceTimersByTimeAsync(PEER_POLL_MS) })
    expect(api.fetchItems).toHaveBeenCalledTimes(2)
    expect(books().every((book) => !book.dataset.machine)).toBe(true)
  })

  it('are not read again by a clock when this machine has no other machine', async () => {
    api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
    await show()
    await act(async () => { await vi.advanceTimersByTimeAsync(PEER_POLL_MS * 3) })
    expect(api.fetchItems).toHaveBeenCalledTimes(1)
  })
})
