// @vitest-environment jsdom
//
// "Seen all" of the look group: one press marks seen every news and card of changes the split shows now, one call for each book; what the split cuts away and the rows of another machine stay.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchYourTurn: vi.fn(), fetchChanges: vi.fn(), fetchItems: vi.fn(), postSeenChanges: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
vi.mock('../../../src/_common/useIsWide.js', () => ({ useIsWide: () => true }))

import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { resetDisplay } from '../../../src/features/deck/displayState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { chooseSplit, resetSplit } from '../../../src/features/deck/splitState.js'
import { ANSWERED, SAMPLE_RESPONSE } from './sampleYourTurn.js'

const KINDS = { personal: 'personal', work: 'company' }
const itemOf = (book, id, extra = {}) => ({ ...ANSWERED.item, book, id, title: `row ${book} ${id}`, state: 'done', ...extra })
const newsOf = (book, eventId, extra = {}) => ({ event_id: eventId, at: '2026-12-13T08:30:00+09:00', writer_id: 'tab-deck', item: itemOf(book, eventId, extra), path: [] })
const changeOf = (book, eventId) => ({
  book, event_id: eventId, item_id: eventId, at: '2026-12-13T09:10:00+09:00', writer_id: 'tab-deck', writer_alive: true, kind: 'created', payload: { review: true }, item: itemOf(book, eventId),
})

function answers({ news = [], changes = [] }) {
  api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [], answered: [], proposals: [], news, book_kinds: KINDS })
  api.fetchChanges.mockResolvedValue({ ok: true, changes })
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-12-13T10:00:00'))
  api.fetchItems.mockResolvedValue({ ok: true, today: '2026-12-13', books: [], machines: [], peer_machines: [], peer_unreachable: [], peer_down: {} })
  api.postSeenChanges.mockResolvedValue({ ok: true, seen: 1, told: [] })
  act(() => applyDeckFrame({ revisions: { personal: 1, work: 1 }, your_turn: 2 }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); resetBoard(); resetSeats(); resetDisplay(); resetSplit() })
  vi.resetAllMocks()
  vi.useRealTimers()
})

async function show() {
  render(<YourTurn />)
  fireEvent.click(await screen.findByTestId('deck-switch-watch'))
  await waitFor(() => expect(screen.queryByTestId('deck-loading')).toBeNull())
}
const titles = () => screen.queryAllByTestId('deck-news-row').map((row) => row.querySelector('[data-testid="deck-row-title"]').textContent)
const cards = () => screen.queryAllByTestId('deck-changed')
const seeAll = () => screen.getByTestId('deck-see-all')

describe('"Seen all"', () => {
  it('marks the news and the changes with one press and one call for the book, with no sentence, and both leave', async () => {
    answers({ news: [newsOf('personal', 1), newsOf('personal', 2)], changes: [changeOf('personal', 3)] })
    await show()
    await waitFor(() => expect(seeAll().textContent).toBe('Seen all (3)'))
    fireEvent.click(seeAll())
    await waitFor(() => expect(screen.queryByTestId('deck-see-all')).toBeNull())
    expect([titles(), cards()]).toEqual([[], []])
    expect(api.postSeenChanges.mock.calls).toEqual([[{ book: 'personal', eventIds: [1, 2, 3] }]])
  })

  it('cannot be pressed while the press is on its way', async () => {
    answers({ news: [newsOf('personal', 1)] })
    api.postSeenChanges.mockReturnValue(new Promise(() => {}))
    await show()
    fireEvent.click(await screen.findByTestId('deck-see-all'))
    await waitFor(() => expect(seeAll().disabled).toBe(true))
  })

  it('leaves what the split cuts away', async () => {
    answers({ news: [newsOf('personal', 1), newsOf('work', 2)], changes: [changeOf('personal', 3), changeOf('work', 4)] })
    act(() => chooseSplit({ kind: 'company' }))
    await show()
    await waitFor(() => expect(seeAll().textContent).toBe('Seen all (2)'))
    fireEvent.click(seeAll())
    await waitFor(() => expect(screen.queryByTestId('deck-see-all')).toBeNull())
    expect(api.postSeenChanges.mock.calls).toEqual([[{ book: 'work', eventIds: [2, 4] }]])
    act(() => resetSplit())
    expect(titles()).toEqual(['row personal 1'])
    expect(cards()).toHaveLength(1)
  })

  it('takes away what was marked before a book refused, keeps the rest and says why in one line', async () => {
    answers({ news: [newsOf('personal', 1), newsOf('work', 2)] })
    api.postSeenChanges.mockResolvedValueOnce({ ok: true, seen: 1, told: [] }).mockRejectedValueOnce(new DeckApiError('deck_refused', 'the book is closed', 409))
    await show()
    fireEvent.click(await screen.findByTestId('deck-see-all'))
    expect((await screen.findByTestId('deck-see-all-error')).textContent).toBe('the book is closed')
    expect(titles()).toEqual(['row work 2'])
    expect(seeAll().textContent).toBe('Seen all (1)')
    expect(seeAll().disabled).toBe(false)
  })

  it('is not drawn when there is nothing to mark, and neither counts nor marks the rows of another machine', async () => {
    answers({ news: [newsOf('personal', 9, { machine: 'home' })] })
    await show()
    await waitFor(() => expect(titles()).toHaveLength(1))
    expect(screen.queryByTestId('deck-see-all')).toBeNull()
  })

  it('makes one call for each book however many lines it has', async () => {
    answers({ changes: [...Array.from({ length: 250 }, (_, at) => changeOf('personal', at + 1)), changeOf('work', 900)] })
    await show()
    fireEvent.click(await screen.findByTestId('deck-see-all'))
    await waitFor(() => expect(screen.queryByTestId('deck-see-all')).toBeNull())
    expect(api.postSeenChanges.mock.calls.map(([call]) => [call.book, call.eventIds.length]).sort()).toEqual([['personal', 250], ['work', 1]])
  })
})
