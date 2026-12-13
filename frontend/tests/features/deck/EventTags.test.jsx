// @vitest-environment jsdom
//
// The tag of a book on an event, as the content of an event is made and as FullCalendar itself draws (the week's grid and the month's): the event of a book that has a tag shows it in front of
// its title, and the day of a task, which has none, is drawn as FullCalendar draws it.
import { describe, it, expect, afterEach } from 'vitest'
import { render, cleanup, waitFor } from '@testing-library/react'
import { eventContent } from '../../../src/features/deck/eventContent.js'
import MonthGrid from '../../../src/features/deck/MonthGrid.jsx'
import WeekGrid from '../../../src/features/deck/WeekGrid.jsx'
import { rangeFrom } from '../../../src/features/deck/weekData.js'

afterEach(cleanup)

// The day before today and today are in the week and the month that open, whichever day the test runs.
const DAY = new Date()
const dayText = (offset) => new Date(DAY.getFullYear(), DAY.getMonth(), DAY.getDate() + offset, 12).toISOString()
const dateOf = (offset) => dayText(offset).slice(0, 10)
const EVENTS = [
  { id: 'a', title: 'Board', start: `${dateOf(0)}T10:00:00`, end: `${dateOf(0)}T11:00:00`, allDay: false, extendedProps: { tag: 'Company' } },
  { id: 'b', title: 'Trip', start: dateOf(0), allDay: true, extendedProps: { tag: 'Company' } },
  { id: 'c', title: 'Ship Deck', start: dateOf(0), allDay: true },
]
const texts = (container) => [...container.querySelectorAll('.fc-event')].map((node) => node.textContent)

describe('the tags on the grids', () => {
  it('stand in front of the title of an event in the week, and the day of a task keeps its title alone', async () => {
    const { container } = render(<WeekGrid events={EVENTS} range={rangeFrom(DAY)} narrow={false} onDay={() => {}} />)
    await waitFor(() => expect(container.querySelectorAll('.deck-event-tag')).toHaveLength(2))
    const all = texts(container)
    expect(all).toContain('Ship Deck')
    expect(all.filter((text) => text.startsWith('Company'))).toHaveLength(2)
  })

  it('stand in front of the title of an event in the month, and the day of a task keeps its title alone', async () => {
    const { container } = render(<MonthGrid events={EVENTS} narrow={false} onRange={() => {}} onDay={() => {}} />)
    await waitFor(() => expect(container.querySelectorAll('.deck-event-tag')).toHaveLength(2))
    expect(texts(container)).toContain('Ship Deck')
  })
})

describe('the content of an event', () => {
  it('puts the tag of the book in front of the time and the title', () => {
    const content = eventContent({ event: { title: 'Board', extendedProps: { tag: 'Company' } }, timeText: '10:00' })
    expect(content.domNodes.map((node) => [node.className, node.textContent])).toEqual([
      ['deck-tag deck-event-tag', 'Company'], ['fc-event-time', '10:00'], ['fc-event-title', 'Board']])
  })

  it('leaves out the time of an event of whole days', () => {
    const content = eventContent({ event: { title: 'Trip', extendedProps: { tag: 'Company' } }, timeText: '' })
    expect(content.domNodes.map((node) => node.textContent)).toEqual(['Company', 'Trip'])
  })

  it.each([[{ tag: null }], [{}], [undefined]])('is drawn by FullCalendar itself (`true`) for an event with no tag (%j)', (extendedProps) => {
    expect(eventContent({ event: { title: 'Ship Deck', extendedProps }, timeText: '' })).toBe(true)
  })
})
