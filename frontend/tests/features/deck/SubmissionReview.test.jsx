// @vitest-environment jsdom
//
// A row in review on the screens: on "your turn" it stands among the questions with what to look at and "Pass" / "Send back" in the place of the deciding
// button; the kanban has its column between waiting and done; the table orders it after waiting; a project counts it; its sheet names the reviewer.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, waitFor, act } from '@testing-library/react'

const api = vi.hoisted(() => ({ postReview: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import ReviewActions from '../../../src/features/deck/ReviewActions.jsx'
import { COLUMNS, columnOf } from '../../../src/features/deck/kanbanData.js'
import { rowOf } from '../../../src/features/deck/yourTurnRow.js'
import { sheetFields } from '../../../src/features/deck/sheetFields.js'
import { STATE_ORDER } from '../../../src/features/deck/table/tableSort.js'
import { progressOf } from '../../../src/features/deck/table/progressOf.js'
import { nowFromRows } from '../../../src/features/deck/pages/pageFeed.js'
import { STATE_MARK, ROW_MARK } from '../../../src/features/deck/stateMarks.js'
import { isListed } from '../../../src/features/deck/calendarRows.js'

const t = (key) => key
const ITEM = {
  book: 'personal', id: 7, level: 'task', title: 'Screen pictures', state: 'review', assignee: 'agent_a:tiers/AP', reviewer: 'operator',
  review_note: 'The pictures are ready: https://example.test/pictures', recommendation: 'Ship it', wait_condition: 'an old question', candidates: [], labels: [], marks: [],
}

beforeEach(() => api.postReview.mockResolvedValue({ ok: true, item: { ...ITEM, state: 'doing' }, told: [] }))
afterEach(() => { cleanup(); vi.resetAllMocks() })

describe('the two answers', () => {
  it('passes at once', async () => {
    const done = vi.fn()
    render(<ReviewActions item={{ book: 'personal', id: 7 }} onDone={done} t={t} />)
    await act(async () => fireEvent.click(screen.getByTestId('deck-review-pass')))
    expect(api.postReview).toHaveBeenCalledWith({ book: 'personal', id: 7, verdict: 'pass', reason: '' })
    await waitFor(() => expect(done).toHaveBeenCalled())
  })

  it('sends back only with a line that says what to fix', async () => {
    render(<ReviewActions item={{ book: 'personal', id: 7 }} t={t} />)
    expect(screen.getByTestId('deck-review-fix').disabled).toBe(true)
    fireEvent.change(screen.getByTestId('deck-review-reason'), { target: { value: ' Widen the column ' } })
    await act(async () => fireEvent.click(screen.getByTestId('deck-review-fix')))
    expect(api.postReview).toHaveBeenCalledWith({ book: 'personal', id: 7, verdict: 'fix', reason: 'Widen the column' })
  })
})

describe('a row in review', () => {
  it('shows what to look at and none of the words of an older question', () => {
    const row = rowOf({ item: ITEM, path: [], kind: 'review', order_key: [] })
    expect(row.review).toEqual({ note: ITEM.review_note })
    expect([row.recommendation, row.question, row.waiting]).toEqual(['', '', ''])
  })

  it('has its own column of the kanban between waiting and done', () => {
    expect(COLUMNS).toEqual(['todo', 'doing', 'waiting', 'review', 'done'])
    expect(columnOf(ITEM, '2026-12-20')).toBe('review')
  })

  it('stands after waiting in the order of states and has a mark', () => {
    expect(STATE_ORDER.indexOf('review')).toBe(STATE_ORDER.indexOf('waiting') + 1)
    expect([STATE_MARK.review, ROW_MARK.review]).toEqual(['◎', '◎'])
  })

  it('is counted among the requests of its task and shown with what is moving', () => {
    const requests = new Map([[1, [{ state: 'review' }, { state: 'done' }]]])
    expect(progressOf({ id: 1, level: 'task' }, requests)).toMatchObject({ done: 1, review: 1, total: 2 })
    const book = { items: [{ id: 1, level: 'project' }, { ...ITEM, parent_id: 1 }] }
    expect(nowFromRows({ id: 1, kind: 'project' }, book).doing.map((row) => row.id)).toEqual([7])
  })

  it('is a task of the days while it is looked at, as one being done is', () => {
    const range = { from: '2026-12-20', to: '2026-12-20' }
    expect(isListed({ ...ITEM, due: '2027-01-30' }, range)).toBe(true)
    expect(isListed({ ...ITEM, state: 'todo', due: '2027-01-30' }, range)).toBe(false)
  })

  it('names its reviewer and what to look at in its sheet, only while it is in review', () => {
    const context = { t, today: '2026-12-20', byId: new Map(), links: [], withAgent: false }
    const keys = (item) => sheetFields(item, context).filter(({ lines }) => lines.length > 0).map(({ key }) => key)
    expect(keys(ITEM)).toEqual(expect.arrayContaining(['reviewer', 'review_note']))
    expect(keys({ ...ITEM, state: 'doing' })).not.toContain('reviewer')
  })
})
