// What the calendar draws from today's date and the events of the backend.
import { it, expect } from 'vitest'
import { rangeFrom, textColorOn, toGridEvents } from '../../../src/features/calendar/calendarView.js'

it('reads from the start of today to the start of the day two weeks on, over the end of a month', () => {
  const { start, end } = rangeFrom(new Date(2026, 0, 25, 15, 40))
  expect(start).toEqual(new Date(2026, 0, 25))
  expect(end).toEqual(new Date(2026, 1, 8))
})

it('writes on a light color in black and on a dark one in white', () => {
  expect([textColorOn('#9fe1e7'), textColorOn('#fbd75b'), textColorOn('#3f51b5'), textColorOn('#7c6fff')])
    .toEqual(['#111111', '#111111', '#ffffff', '#ffffff'])
})

it('keeps the color of the calendar and the whole days, and names an event that has no title', () => {
  const drawn = toGridEvents([
    { id: 'a', color: '#3f51b5', title: 'trip', start: '2026-03-04', end: '2026-03-06', all_day: true },
    { id: 'b', color: null, title: '', start: '2026-03-02T10:00:00+09:00', end: '2026-03-02T11:00:00+09:00', all_day: false },
  ], '(no title)')
  expect(drawn).toEqual([
    { id: 'a', title: 'trip', start: '2026-03-04', end: '2026-03-06', allDay: true, backgroundColor: '#3f51b5', borderColor: '#3f51b5', textColor: '#ffffff' },
    { id: 'b', title: '(no title)', start: '2026-03-02T10:00:00+09:00', end: '2026-03-02T11:00:00+09:00', allDay: false, backgroundColor: '#7c6fff', borderColor: '#7c6fff', textColor: '#ffffff' },
  ])
})
