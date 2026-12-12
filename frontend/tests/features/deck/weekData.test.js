import { describe, it, expect } from 'vitest'
import { monthRange, rangeFrom, textColorOn, toGridEvents, toTaskEvents } from '../../../src/features/deck/weekData.js'
import { parseTierId } from '../../../src/features/deck/tierId.js'
import { CALENDAR_RESPONSE, ITEMS_RESPONSE, TIER_DECK, TODAY } from './sampleBoard.js'

describe('the range that is read', () => {
  it('runs from the Monday of the week before this one to five weeks later, at the start of a day', () => {
    // 2026-12-12 is a Saturday: its week's Monday is 12-07, the week before starts on 11-30
    const { start, end } = rangeFrom(new Date(2026, 11, 12, 15, 30))
    expect([start.getFullYear(), start.getMonth(), start.getDate(), start.getHours()]).toEqual([2026, 10, 30, 0])
    expect([end.getMonth(), end.getDate(), end.getHours()]).toEqual([0, 4, 0])
    expect(rangeFrom(new Date(2026, 11, 14)).start.getDate()).toBe(7)
  })
})

describe('the range of a month', () => {
  const days = (range) => [range.start, range.end].map((day) => [day.getFullYear(), day.getMonth() + 1, day.getDate(), day.getDay(), day.getHours()])

  it('runs from the Monday on or before the 1st to the Monday after the last week, the weeks the month has and no more', () => {
    // December 2026 starts on a Tuesday and January 2027 on a Friday: five weeks
    expect(days(monthRange(new Date(2026, 11, 12, 15, 30)))).toEqual([[2026, 11, 30, 1, 0], [2027, 1, 4, 1, 0]])
    // February 2027 starts on a Monday and March on a Monday: four weeks
    expect(days(monthRange(new Date(2027, 1, 20)))).toEqual([[2027, 2, 1, 1, 0], [2027, 3, 1, 1, 0]])
  })

  it('is never longer than six weeks, well inside the 62 days the backend reads', () => {
    for (let month = 0; month < 24; month += 1) {
      const { start, end } = monthRange(new Date(2026, month, 15))
      expect(Math.round((end - start) / 86_400_000)).toBeLessThanOrEqual(42)
    }
  })
})

describe('the events of the grid', () => {
  it('draws an event in its calendar\'s color with text that reads on it, and names one with no title', () => {
    const [first, second] = toGridEvents(CALENDAR_RESPONSE.events, '(no title)')
    expect([first.title, first.backgroundColor, first.textColor, first.allDay]).toEqual(['Review', '#9fe1e7', '#111111', false])
    expect([second.title, second.backgroundColor, second.textColor, second.allDay]).toEqual(['(no title)', '#7c6fff', '#ffffff', true])
    expect([textColorOn('#ffffff'), textColorOn('#000000')]).toEqual(['#111111', '#ffffff'])
  })

  it('puts a row on its due day and a deadline on its own day, goals and projects too, leaving out done, cancelled, provisional and put-away rows and those with no day', () => {
    const events = toTaskEvents(ITEMS_RESPONSE.books, TODAY, { deadlinePrefix: '⚑ ' })
    expect(events.map((event) => [event.title, event.start])).toEqual([
      ['Ship Deck', '2026-12-28'],
      ['⚑ Ship Deck', '2026-12-31'],
      ['Deck core', '2026-12-20'],
      ['Tables and rules', '2026-12-13'],
      ['Doors for the tabs', '2026-12-14'],
      ['Release notes', '2026-12-20'],
      ['Where do the books live?', '2026-12-13'],
      ['Spend on the extra seat?', '2026-12-15'],
    ])
    expect(events.every((event) => event.allDay)).toBe(true)
  })

  it('keeps only the rows of the tier given and the tiers below it, and none without a tier, and every row when no tier is given', () => {
    const titles = (scope) => toTaskEvents(ITEMS_RESPONSE.books, TODAY, { deadlinePrefix: '⚑ ', scope }).map((event) => event.title)
    expect(titles(parseTierId(TIER_DECK))).toEqual(['Deck core', 'Tables and rules', 'Where do the books live?'])
    expect(titles(parseTierId('agent_a:tiers/AP'))).toEqual(['Deck core', 'Tables and rules', 'Doors for the tabs', 'Release notes', 'Where do the books live?'])
    expect(titles(parseTierId('agent_a:tiers/Other'))).toEqual([])
    expect(titles(null)).toHaveLength(8)
  })

  it('draws a past day red, a task being done in the accent color, and a deadline of another day with its mark', () => {
    const books = [{ name: 'personal', items: [
      { ...ITEMS_RESPONSE.books[0].items.find((item) => item.id === 5), due: '2026-12-10' },
      { ...ITEMS_RESPONSE.books[0].items.find((item) => item.id === 12), due: '2026-12-13' },
      { ...ITEMS_RESPONSE.books[0].items.find((item) => item.id === 6), due: '2026-12-14', deadline: '2026-12-18' },
    ] }]
    const events = toTaskEvents(books, TODAY, { deadlinePrefix: '⚑ ' })
    expect(events.map((event) => [event.title, event.start, event.backgroundColor])).toEqual([
      ['Tables and rules', '2026-12-10', '#e5534b'],
      ['Write the migration', '2026-12-13', '#7c6fff'],
      ['Doors for the tabs', '2026-12-14', '#4a5568'],
      ['⚑ Doors for the tabs', '2026-12-18', '#c2410c'],
    ])
  })
})

describe('the colors that tell the kinds of rows apart', () => {
  const byTitle = (title) => toTaskEvents(ITEMS_RESPONSE.books, TODAY, { deadlinePrefix: '⚑ ' }).find((event) => event.title === title)

  it('draws a question to the operator, a project, a goal and a task each in a color of its own, and every one of them red once its day is past', () => {
    const colors = ['Where do the books live?', 'Deck core', 'Ship Deck', 'Tables and rules'].map((title) => byTitle(title).backgroundColor)
    expect(new Set(colors).size).toBe(3)
    expect(colors[1]).toBe(colors[2])
    expect(byTitle('Where do the books live?').backgroundColor).not.toBe(byTitle('Tables and rules').backgroundColor)
    const late = toTaskEvents(ITEMS_RESPONSE.books, '2026-12-30', { deadlinePrefix: '⚑ ' })
    expect(late.find((event) => event.title === 'Where do the books live?').backgroundColor).toBe('#e5534b')
    expect(late.find((event) => event.title === 'Deck core').backgroundColor).toBe('#e5534b')
  })

  it('names the kind of the row in a class, a question to the operator apart from the subtasks', () => {
    expect(byTitle('Where do the books live?').classNames).toContain('deck-week-task-question')
    expect(byTitle('Deck core').classNames).toContain('deck-week-task-project')
    expect(byTitle('Ship Deck').classNames).toContain('deck-week-task-goal')
    expect(byTitle('Tables and rules').classNames).toContain('deck-week-task-task')
  })
})
