import { describe, it, expect } from 'vitest'
import { addDays, finishDay, pickToday } from '../../../src/features/deck/todayData.js'
import { ITEMS_RESPONSE, TODAY, row } from './sampleBoard.js'

describe('the rows to do today', () => {
  it('takes the open tasks and subtasks due within three days or being done, in the order of the one list, with their way', () => {
    const entries = pickToday(ITEMS_RESPONSE.books, TODAY)
    expect(entries.map((entry) => entry.item.title)).toEqual([
      'Tables and rules', 'Write the migration', 'Where do the books live?', 'Doors for the tabs', 'Spend on the extra seat?',
    ])
    expect(entries[2].way).toBe('Ship Deck › Deck core › Tables and rules')
    expect(entries[1].due).toBeNull()
  })

  it('leaves out what is waiting, put away, done or provisional, a row with no place in the order, and one due after the three days', () => {
    const items = [
      row(1, 'task', null, 1, 'Waiting', { state: 'waiting', due: TODAY, rank: 0 }),
      row(2, 'task', null, 2, 'No place', { due: TODAY, rank: null }),
      row(3, 'task', null, 3, 'Far', { due: '2026-12-16', rank: 1 }),
      row(4, 'task', null, 4, 'Near', { due: '2026-12-15', rank: 2 }),
      row(5, 'project', null, 5, 'A project', { due: TODAY, rank: 3 }),
    ]
    expect(pickToday([{ name: 'personal', items }], TODAY).map((entry) => entry.item.title)).toEqual(['Near'])
  })

  it('leaves out a standing row, which only holds the rows under it, though it is always being done', () => {
    const items = [
      row(1, 'task', null, 1, 'Waiting for a decision', { state: 'doing', permanent_key: 'decisions', rank: 0 }),
      row(2, 'subtask', 1, 1, 'A decision', { due: TODAY, rank: 1 }),
    ]
    expect(pickToday([{ name: 'personal', items }], TODAY).map((entry) => entry.item.title)).toEqual(['A decision'])
  })

  it('puts the books together by the place in each book, then by the nearer day, then by the book', () => {
    const a = { name: 'a', items: [row(1, 'task', null, 1, 'A first', { book: 'a', due: '2026-12-14', rank: 0 })] }
    const b = { name: 'b', items: [row(1, 'task', null, 1, 'B first', { book: 'b', due: '2026-12-13', rank: 0 }), row(2, 'task', null, 2, 'B second', { book: 'b', due: TODAY, rank: 1 })] }
    expect(pickToday([a, b], TODAY).map((entry) => entry.item.title)).toEqual(['B first', 'A first', 'B second'])
  })

  it('counts the day by the calendar and takes the earlier of the due day and the deadline', () => {
    expect([addDays('2026-12-30', 3), addDays('2026-02-27', 2)]).toEqual(['2027-01-02', '2026-03-01'])
    expect(finishDay({ due: '2026-12-20', deadline: '2026-12-18' })).toBe('2026-12-18')
    expect(finishDay({ due: null, deadline: null })).toBeNull()
  })
})
