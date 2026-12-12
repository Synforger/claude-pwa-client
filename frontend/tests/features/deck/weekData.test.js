import { describe, it, expect } from 'vitest'
import { rangeFrom, textColorOn, toGridEvents, toTaskEvents } from '../../../src/features/deck/weekData.js'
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

describe('the events of the grid', () => {
  it('draws an event in its calendar\'s color with text that reads on it, and names one with no title', () => {
    const [first, second] = toGridEvents(CALENDAR_RESPONSE.events, '(no title)')
    expect([first.title, first.backgroundColor, first.textColor, first.allDay]).toEqual(['Review', '#9fe1e7', '#111111', false])
    expect([second.title, second.backgroundColor, second.textColor, second.allDay]).toEqual(['(no title)', '#7c6fff', '#ffffff', true])
    expect([textColorOn('#ffffff'), textColorOn('#000000')]).toEqual(['#111111', '#ffffff'])
  })

  it('puts a task on its due day and a deadline on its own day, leaving out done, cancelled, provisional and put-away rows and those with no day', () => {
    const events = toTaskEvents(ITEMS_RESPONSE.books, TODAY, { deadlinePrefix: '⚑ ' })
    expect(events.map((event) => [event.title, event.start])).toEqual([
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
    expect(titles(parseTierId(TIER_DECK))).toEqual(['Tables and rules', 'Where do the books live?'])
    expect(titles(parseTierId('agent_a:tiers/AP'))).toEqual(['Tables and rules', 'Doors for the tabs', 'Release notes', 'Where do the books live?'])
    expect(titles(parseTierId('agent_a:tiers/Other'))).toEqual([])
    expect(titles(null)).toHaveLength(5)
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
