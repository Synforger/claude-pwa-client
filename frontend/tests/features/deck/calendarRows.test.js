import { describe, it, expect } from 'vitest'
import { FIRST_ROWS, calendarRows, dayKey, firstRows, hasDayIn, isLateOn, isListed, isOnCalendar, isQuestion, shownRange } from '../../../src/features/deck/calendarRows.js'
import { orderedBooks } from '../../../src/features/deck/rowOrder.js'
import { parseTierId } from '../../../src/features/deck/tierId.js'
import { PRIORITY } from '../../../src/features/deck/seatState.js'
import { ITEMS_RESPONSE, TIER_CLIENT, TIER_DECK, TODAY, row } from './sampleBoard.js'

const books = ITEMS_RESPONSE.books
const NO_CUT = { tier: null, onlyYou: false }
const titles = (nodes) => nodes.flatMap((node) => [node.item.title, ...titles(node.children)])
const listed = (view) => calendarRows(orderedBooks(books, PRIORITY), view)

describe('the days a view shows the tasks of', () => {
  it('is the day for today, its Monday-to-Sunday week for the week, and its month for the month', () => {
    // 2026-12-12 is a Saturday
    expect(shownRange('today', TODAY)).toEqual({ from: '2026-12-12', to: '2026-12-12' })
    expect(shownRange('week', TODAY)).toEqual({ from: '2026-12-07', to: '2026-12-13' })
    expect(shownRange('week', '2026-12-14')).toEqual({ from: '2026-12-14', to: '2026-12-20' })
    expect(shownRange('month', TODAY)).toEqual({ from: '2026-12-01', to: '2026-12-31' })
    expect(shownRange('month', '2028-02-01')).toEqual({ from: '2028-02-01', to: '2028-02-29' })
  })

  it('is the few days from the first one when the grid of the week shows fewer than seven (three days on a narrow screen)', () => {
    expect(shownRange('week', '2026-12-13', 3)).toEqual({ from: '2026-12-13', to: '2026-12-15' })
    expect(shownRange('week', '2026-12-13', 7)).toEqual({ from: '2026-12-07', to: '2026-12-13' })
  })

  it('writes a local day as YYYY-MM-DD', () => {
    expect(dayKey(new Date(2026, 0, 5, 23, 59))).toBe('2026-01-05')
  })
})

describe('which rows are tasks of the days', () => {
  const range = { from: '2026-12-07', to: '2026-12-13' }

  it('takes a row with its due day or its deadline inside the days, both ends included', () => {
    expect(hasDayIn(row(1, 'task', null, 1, 'a', { due: '2026-12-07' }), range)).toBe(true)
    expect(hasDayIn(row(1, 'task', null, 1, 'a', { deadline: '2026-12-13' }), range)).toBe(true)
    expect(hasDayIn(row(1, 'task', null, 1, 'a', { due: '2026-12-06', deadline: '2026-12-14' }), range)).toBe(false)
    expect(hasDayIn(row(1, 'task', null, 1, 'a'), range)).toBe(false)
  })

  it('takes a task or a subtask being done whatever its day, and no goal or project for that', () => {
    expect(isListed(row(1, 'task', null, 1, 'a', { state: 'doing' }), range)).toBe(true)
    expect(isListed(row(1, 'subtask', null, 1, 'a', { state: 'doing' }), range)).toBe(true)
    expect(isListed(row(1, 'project', null, 1, 'a', { state: 'doing' }), range)).toBe(false)
    expect(isListed(row(1, 'task', null, 1, 'a', { state: 'todo' }), range)).toBe(false)
  })

  it('leaves out a standing row and a cancelled row, with a day or not', () => {
    expect(isOnCalendar(row(1, 'task', null, 1, 'a', { permanent_key: 'waiting' }))).toBe(false)
    expect(isOnCalendar(row(1, 'task', null, 1, 'a', { state: 'cancelled' }))).toBe(false)
    expect(isListed(row(1, 'task', null, 1, 'a', { state: 'cancelled', due: '2026-12-08' }), range)).toBe(false)
    expect(isListed(row(1, 'task', null, 1, 'a', { state: 'done', due: '2026-12-08' }), range)).toBe(true)
  })
})

describe('the rows that are late', () => {
  it('are the rows not done with a due day or a deadline before the day', () => {
    expect(isLateOn(row(1, 'task', null, 1, 'a', { due: '2026-12-11' }), '2026-12-12')).toBe(true)
    expect(isLateOn(row(1, 'task', null, 1, 'a', { due: '2026-12-20', deadline: '2026-12-11' }), '2026-12-12')).toBe(true)
    expect(isLateOn(row(1, 'task', null, 1, 'a', { due: '2026-12-12' }), '2026-12-12')).toBe(false)
    expect(isLateOn(row(1, 'task', null, 1, 'a', { state: 'done', due: '2026-12-01' }), '2026-12-12')).toBe(false)
    expect(isLateOn(row(1, 'task', null, 1, 'a'), '2026-12-12')).toBe(false)
  })

  it('are listed only when asked for the day, and never when cancelled or standing', () => {
    const range = { from: '2026-12-12', to: '2026-12-12' }
    const late = row(1, 'task', null, 1, 'a', { due: '2026-12-10' })
    expect(isListed(late, range)).toBe(false)
    expect(isListed(late, range, '2026-12-12')).toBe(true)
    expect(isListed({ ...late, state: 'cancelled' }, range, '2026-12-12')).toBe(false)
    expect(isListed({ ...late, permanent_key: 'waiting' }, range, '2026-12-12')).toBe(false)
  })
})

describe('the tasks as a tree', () => {
  it('shows the week as goal → project → task → subtasks, the rows in the order of what to do first, and counts the rows themselves, not the rows above them', () => {
    const { sections, count } = listed({ range: shownRange('week', TODAY), ...NO_CUT })
    expect(sections.map(({ book }) => book)).toEqual(['personal'])
    expect(titles(sections[0].nodes)).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration'])
    expect(count).toBe(2)
  })

  it('makes today the same set for one day: the rows due or with a deadline that day and the rows being done', () => {
    const today = listed({ range: shownRange('today', TODAY), ...NO_CUT })
    expect(titles(today.sections[0].nodes)).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration'])
    expect(today.count).toBe(1)
    const thirteenth = listed({ range: shownRange('today', '2026-12-13'), ...NO_CUT })
    expect(thirteenth.count).toBe(2)
  })

  it('makes the month the same set for the month, the goals and projects that have a day in it too', () => {
    const { sections, count } = listed({ range: shownRange('month', TODAY), ...NO_CUT })
    expect(titles(sections[0].nodes)).toEqual([
      'Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration', 'Doors for the tabs', 'Deploy', 'Release notes',
    ])
    expect(count).toBe(6)
  })

  it('leaves the open questions of the operator out of the days and counts them apart, the answered ones and the ones the days do not reach not counted', () => {
    const month = calendarRows(books, { range: shownRange('month', TODAY), ...NO_CUT })
    expect(titles(month.sections[0].nodes)).not.toContain('Where do the books live?')
    expect(titles(month.sections[0].nodes)).not.toContain('Spend on the extra seat?')
    expect(month.questionCount).toBe(2)
    expect(calendarRows(books, { range: { from: '2026-12-15', to: '2026-12-15' }, ...NO_CUT }).questionCount).toBe(1)
    expect(calendarRows(books, { range: { from: '2027-03-01', to: '2027-03-07' }, ...NO_CUT }).questionCount).toBe(0)
  })

  it('takes a subtask only a human can finish as a question, and a task given to the operator as an ordinary task', () => {
    expect(isQuestion(row(1, 'subtask', 1, 1, 'a', { assignee: 'operator' }))).toBe(true)
    expect(isQuestion(row(1, 'subtask', 1, 1, 'a', { assignee: TIER_DECK, needs_human: true }))).toBe(true)
    expect(isQuestion(row(1, 'task', null, 1, 'a', { assignee: 'operator' }))).toBe(false)
    expect(isOnCalendar(row(1, 'task', null, 1, 'a', { assignee: 'operator' }))).toBe(true)
    expect(isOnCalendar(row(1, 'subtask', 1, 1, 'a', { assignee: 'operator' }))).toBe(false)
  })

  it('shows only the rows being done for days that hold no day of any row, and no section for a book with no row', () => {
    const far = listed({ range: shownRange('week', '2027-03-01'), ...NO_CUT })
    expect(titles(far.sections[0].nodes)).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration'])
    expect(far.count).toBe(1)
    expect(calendarRows([{ name: 'empty', items: [] }], { range: shownRange('week', TODAY), ...NO_CUT })).toEqual({ sections: [], count: 0, questionCount: 0 })
  })

  it('leaves a provisional row out of the tasks of the days unless it is asked for', () => {
    const month = shownRange('month', TODAY)
    const withDay = [{ ...books[0], items: books[0].items.map((item) => (item.title === 'Maybe a map screen' ? { ...item, due: '2026-12-20' } : item)) }]
    expect(titles(calendarRows(withDay, { range: month, ...NO_CUT }).sections[0].nodes)).not.toContain('Maybe a map screen')
    expect(titles(calendarRows(withDay, { range: month, ...NO_CUT, showProvisional: true }).sections[0].nodes)).toContain('Maybe a map screen')
  })

  it('keeps the rows of the tier given and the tiers below it, each with the rows above it', () => {
    const month = shownRange('month', TODAY)
    const client = listed({ range: month, tier: parseTierId(TIER_CLIENT), onlyYou: false })
    expect(titles(client.sections[0].nodes)).toEqual(['Ship Deck', 'Deck core', 'Doors for the tabs', 'Deploy', 'Release notes'])
    expect(client.count).toBe(2)
    const deck = listed({ range: month, tier: parseTierId(TIER_DECK), onlyYou: false })
    expect(titles(deck.sections[0].nodes)).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration'])
  })

  it('keeps the tasks given to the operator when only those are asked for, and none of the questions', () => {
    const own = [{ ...books[0], items: books[0].items.map((item) => (item.title === 'Release notes' ? { ...item, assignee: 'operator' } : item)) }]
    const { sections, count } = calendarRows(own, { range: shownRange('month', TODAY), tier: null, onlyYou: true })
    expect(titles(sections[0].nodes)).toEqual(['Ship Deck', 'Deploy', 'Release notes'])
    expect(count).toBe(1)
    expect(listed({ range: shownRange('month', TODAY), tier: null, onlyYou: true }).sections).toEqual([])
  })
})

describe('the first rows of the tasks', () => {
  const month = () => calendarRows(books, { range: shownRange('month', TODAY), ...NO_CUT })

  it('keeps the first five rows of the set with the rows above them and cuts the rest, the rows above only the cut ones too', () => {
    const { sections, count } = month()
    expect(FIRST_ROWS).toBe(5)
    expect(count).toBe(6)
    // the set is Ship Deck, Deck core, Tables and rules, Write the migration, Doors for the tabs, Release notes: "Deploy" only holds the last
    expect(titles(firstRows(sections, FIRST_ROWS)[0].nodes)).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration', 'Doors for the tabs'])
    expect(titles(firstRows(sections, 6)[0].nodes)).toEqual(titles(sections[0].nodes))
    expect(titles(firstRows(sections, 1)[0].nodes)).toEqual(['Ship Deck'])
  })

  it('leaves no section for a book whose rows are all past the limit', () => {
    expect(firstRows([{ book: 'a', nodes: month().sections[0].nodes }, { book: 'b', nodes: month().sections[0].nodes }], 2).map(({ book }) => book)).toEqual(['a'])
  })
})

