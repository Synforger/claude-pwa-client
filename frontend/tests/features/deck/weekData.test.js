import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, it, expect } from 'vitest'
import { LEVEL_COLORS, monthRange, rangeFrom, textColorOn, toGridEvents, toTaskEvents } from '../../../src/features/deck/weekData.js'
import { parseTierId } from '../../../src/features/deck/tierId.js'
import { CALENDAR_RESPONSE, ITEMS_RESPONSE, TIER_DECK, TODAY, row } from './sampleBoard.js'

// The sample's subtask that is a question of the operator has a day too, and no question stands on the calendar: its sibling 'Write the migration' is given a day
// (the 14th) for the tests of the subtask's colour.
const BOOKS = [{ ...ITEMS_RESPONSE.books[0], items: ITEMS_RESPONSE.books[0].items.map((item) => (item.id === 12 ? { ...item, due: '2026-12-14' } : item)) }]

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
    expect([second.title, second.backgroundColor, second.textColor, second.allDay]).toEqual(['(no title)', '#3a4254', '#ffffff', true])
    expect([textColorOn('#ffffff'), textColorOn('#000000')]).toEqual(['#111111', '#ffffff'])
  })

  it('keeps two books\' events of the same id apart, and gives each the tag its book is called by', () => {
    const events = toGridEvents([{ ...CALENDAR_RESPONSE.events[0], book: 'company' }, CALENDAR_RESPONSE.events[0]], '(no title)',
      (book) => (book === 'company' ? 'Company' : null))
    expect(events.map((event) => [event.id, event.extendedProps.tag])).toEqual([['company:e1', 'Company'], ['personal:e1', null]])
  })

  it('puts a row on its due day and a deadline on its own day, goals and projects too, leaving out the rows with no day', () => {
    const events = toTaskEvents(ITEMS_RESPONSE.books, TODAY, { deadlinePrefix: '⚑ ' })
    expect(events.map((event) => [event.title, event.start])).toEqual([
      ['Ship Deck', '2026-12-28'],
      ['⚑ Ship Deck', '2026-12-31'],
      ['Deck core', '2026-12-20'],
      ['Tables and rules', '2026-12-13'],
      ['Doors for the tabs', '2026-12-14'],
      ['Release notes', '2026-12-20'],
    ])
    expect(events.every((event) => event.allDay)).toBe(true)
  })

  it('draws the day of a row that follows nothing as an estimate, and carries what a firm day follows for its tooltip', () => {
    const books = [{ name: 'personal', items: [
      row(1, 'task', null, 1, 'Guess', { due: '2026-12-20', due_kind: 'estimate' }),
      row(2, 'task', null, 2, 'Firm', { due: '2026-12-21', due_kind: 'sure', deadline: '2026-12-21' }),
      row(3, 'task', null, 3, 'Silent', { due: '2026-12-22' }),
    ] }]
    const events = toTaskEvents(books, TODAY, { deadlinePrefix: '⚑ ', dueNote: (item) => (item.due_kind ? `kind ${item.due_kind}` : '') })
    const byTitle = Object.fromEntries(events.map((event) => [event.title, event]))
    expect(byTitle.Guess.classNames).toContain('deck-week-task-estimate')
    expect(byTitle.Firm.classNames).not.toContain('deck-week-task-estimate')
    expect(byTitle.Silent.classNames).not.toContain('deck-week-task-estimate')
    expect([byTitle.Guess, byTitle.Firm, byTitle.Silent].map((event) => event.extendedProps.dueNote)).toEqual(['kind estimate', 'kind sure', ''])
  })

  it('puts no question of the operator on a day, whoever holds it', () => {
    const titles = toTaskEvents(ITEMS_RESPONSE.books, TODAY, { deadlinePrefix: '⚑ ' }).map((event) => event.title)
    expect(titles).not.toContain('Where do the books live?')
    expect(titles).not.toContain('Spend on the extra seat?')
  })

  it('leaves out a cancelled row and a standing row with a day, and keeps a done row and a provisional one', () => {
    const books = [{ name: 'personal', items: [
      row(1, 'task', null, 1, 'Cancelled', { state: 'cancelled', due: '2026-12-13' }),
      row(2, 'task', null, 2, 'Standing', { permanent_key: 'waiting', due: '2026-12-13' }),
      row(3, 'task', null, 3, 'Done', { state: 'done', due: '2026-12-10' }),
      row(4, 'task', null, 4, 'Maybe', { state: 'provisional', due: '2026-12-20' }),
    ] }]
    expect(toTaskEvents(books, TODAY, { deadlinePrefix: '⚑ ', showProvisional: true }).map((event) => event.title)).toEqual(['✓ Done', '仮 Maybe'])
    expect(toTaskEvents(books, TODAY, { deadlinePrefix: '⚑ ' }).map((event) => event.title)).toEqual(['✓ Done'])
  })

  it('keeps only the rows of the tier given and the tiers below it, and none without a tier, and every row when no tier is given', () => {
    const titles = (tier) => toTaskEvents(ITEMS_RESPONSE.books, TODAY, { deadlinePrefix: '⚑ ', tier }).map((event) => event.title)
    expect(titles(parseTierId(TIER_DECK))).toEqual(['Deck core', 'Tables and rules'])
    expect(titles(parseTierId('agent_a:tiers/AP'))).toEqual(['Deck core', 'Tables and rules', 'Doors for the tabs', 'Release notes'])
    expect(titles(parseTierId('agent_a:tiers/Other'))).toEqual([])
    expect(titles(null)).toHaveLength(6)
  })

})

describe('the colours of the days of the tasks', () => {
  const byTitle = (title, today = TODAY) => toTaskEvents(BOOKS, today, { deadlinePrefix: '⚑ ' }).find((event) => event.title === title)

  it('are the colours of the five levels, the ones Board.css sets for the name tags', () => {
    const css = readFileSync(resolve(import.meta.dirname, '../../../src/features/deck/Board.css'), 'utf-8')
    for (const [level, color] of Object.entries(LEVEL_COLORS)) expect(css).toContain(`--deck-level-${level}: ${color};`)
    expect(Object.keys(LEVEL_COLORS).sort()).toEqual(['goal', 'milestone', 'project', 'subtask', 'task'])
    expect(new Set(Object.values(LEVEL_COLORS)).size).toBe(5)
  })

  it('draw a milestone with a due day (and one awaiting confirmation) in its own colour, as any level that has a day must be drawn rather than stop the screen', () => {
    const books = [{ name: 'personal', items: [
      row(1, 'milestone', null, 1, 'A milestone', { due: '2026-12-28' }),
      row(2, 'milestone', null, 2, 'A proposed milestone', { state: 'provisional', due: '2026-12-29' }),
    ] }]
    const [held, proposed] = toTaskEvents(books, TODAY, { deadlinePrefix: '⚑ ', showProvisional: true })
    expect([held.backgroundColor, held.borderColor]).toEqual([LEVEL_COLORS.milestone, LEVEL_COLORS.milestone])
    expect(held.textColor).toMatch(/^#(111111|ffffff)$/)
    expect([proposed.backgroundColor, proposed.borderColor, proposed.textColor]).toEqual(['transparent', LEVEL_COLORS.milestone, LEVEL_COLORS.milestone])
    expect(held.classNames).toContain('deck-week-task-milestone')
  })

  it('draw a goal, a project, a task and a subtask each in the colour of its level, and no row in orange', () => {
    expect(byTitle('Ship Deck').backgroundColor).toBe(LEVEL_COLORS.goal)
    expect(byTitle('Deck core').backgroundColor).toBe(LEVEL_COLORS.project)
    expect(byTitle('Tables and rules').backgroundColor).toBe(LEVEL_COLORS.task)
    expect(byTitle('▶ Write the migration').backgroundColor).toBe(LEVEL_COLORS.subtask)
    for (const event of toTaskEvents(BOOKS, TODAY, { deadlinePrefix: '⚑ ' })) expect(JSON.stringify(event)).not.toMatch(/#c2410c|#0e7490|#2f855a|#4a5568/)
  })

  it('draw a day that has passed with a red fill and a deadline with a red outline, and no other row in red', () => {
    const late = (title) => byTitle(title, '2026-12-25')
    expect(late('Deck core').backgroundColor).toBe('#e5534b')
    expect(late('▶ Write the migration').backgroundColor).toBe('#e5534b')
    expect(late('Ship Deck').backgroundColor).toBe(LEVEL_COLORS.goal)
    const deadline = byTitle('⚑ Ship Deck')
    expect([deadline.backgroundColor, deadline.borderColor, deadline.textColor]).toEqual(['transparent', '#e5534b', '#e5534b'])
    expect(deadline.classNames).toContain('deck-week-task-deadline')
  })

  it('put the sign of the state in front of the title: doing ▶, waiting ⏸, done ✓, provisional 仮, and nothing for not started', () => {
    const books = [{ name: 'personal', items: ['doing', 'waiting', 'done', 'provisional', 'todo'].map((state, at) => row(at + 1, 'task', null, at, state, { state, due: '2026-12-20' })) }]
    expect(toTaskEvents(books, TODAY, { deadlinePrefix: '⚑ ', showProvisional: true }).map((event) => event.title)).toEqual(['▶ doing', '\u23F8\uFE0E waiting', '✓ done', '仮 provisional', 'todo'])
  })

  it('draw a provisional row as an outline, and dim a done row by a class', () => {
    const books = [{ name: 'personal', items: [row(1, 'task', null, 1, 'Maybe', { state: 'provisional', due: '2026-12-20' }), row(2, 'task', null, 2, 'Done', { state: 'done', due: '2026-12-10' })] }]
    const [maybe, done] = toTaskEvents(books, TODAY, { deadlinePrefix: '⚑ ', showProvisional: true })
    expect([maybe.backgroundColor, maybe.borderColor]).toEqual(['transparent', LEVEL_COLORS.task])
    expect(maybe.classNames).toContain('deck-week-task-provisional')
    expect(done.classNames).toContain('deck-week-task-done')
    expect(done.backgroundColor).toBe(LEVEL_COLORS.task)
  })

  it('name the level of the row in a class', () => {
    expect(byTitle('▶ Write the migration').classNames).toContain('deck-week-task-subtask')
    expect(byTitle('Deck core').classNames).toContain('deck-week-task-project')
    expect(byTitle('Ship Deck').classNames).toContain('deck-week-task-goal')
    expect(byTitle('Tables and rules').classNames).toContain('deck-week-task-task')
  })
})
