import { describe, it, expect } from 'vitest'
import { barDaysText, rowLabel, tagText } from '../../../src/features/deck/ganttLabel.js'
import { spanOf } from '../../../src/features/deck/ganttBar.js'
import { TODAY, row } from './sampleBoard.js'

// A stand-in for the words of the screen: the key and the day it was given, so what is told is read without the language.
const t = (key, vars) => (vars?.date ? `${key} ${vars.date}` : key)
const entry = (extra, own = {}) => {
  const item = row(1, 'task', null, 1, 'Title', extra)
  const span = spanOf(item)
  return { item, span, noDate: !span && !extra.state, isSummary: false, ...own }
}

describe('the tag of a row', () => {
  it('names the due day beside a due-day dot, and the deadline when that is the end', () => {
    expect(tagText(entry({ due: '2026-12-20' }), TODAY, t)).toBe('deck.due 12/20')
    expect(tagText(entry({ deadline: '2026-12-25' }), TODAY, t)).toBe('deck.deadline 12/25')
  })

  it('names the start and the want of a due day beside an open bar', () => {
    expect(tagText(entry({ start_planned: '2026-12-08' }), TODAY, t)).toBe('deck.gantt_tag_start 12/8')
  })

  it('says "no days" for a row that has none, and one day beside a dot', () => {
    expect(tagText(entry({}), TODAY, t)).toBe('deck.gantt_tag_none')
    expect(tagText(entry({ start_planned: '2026-12-18', due: '2026-12-18' }), TODAY, t)).toBe('deck.gantt_tag_day 12/18')
  })

  it('is empty for a bar of two days and for a summary of a goal or a project', () => {
    expect(tagText(entry({ start_planned: '2026-12-08', due: '2026-12-14' }), TODAY, t)).toBe('')
    expect(tagText(entry({ start_planned: '2026-12-08', due: '2026-12-08' }, { isSummary: true }), TODAY, t)).toBe('')
  })
})

describe('the days and the label of a row', () => {
  it('are the two days of a bar, the day of a dot, and the tag of every other shape', () => {
    expect(barDaysText(entry({ start_planned: '2026-12-08', due: '2026-12-14' }), TODAY, t)).toBe('12/8 → 12/14')
    expect(barDaysText(entry({ start_planned: '2026-12-08', due: '2026-12-08' }), TODAY, t)).toBe('12/8')
    expect(barDaysText(entry({ due: '2026-12-20' }), TODAY, t)).toBe('deck.due 12/20')
    expect(barDaysText(entry({}), TODAY, t)).toBe('deck.gantt_tag_none')
  })

  it('add how sure the due day is to a bar that ends on it, and only to that', () => {
    const words = (key, vars) => (vars?.date ? `${key} ${vars.date}` : vars?.title !== undefined ? `${key} ${vars.title}` : key)
    const estimate = { start_planned: '2026-12-08', due: '2026-12-14', due_kind: 'estimate', due_follow: null }
    expect(rowLabel(entry(estimate), TODAY, words)).toBe('Title: 12/8 → 12/14 (deck.due_kind_estimate)')
    expect(rowLabel(entry({ ...estimate, due_kind: 'sure', due_follow: { kind: 'deadline', target: '2', title: 'Launch' } }), TODAY, words)).toBe('Title: 12/8 → 12/14 (deck.due_follows_deadline Launch)')
    expect(rowLabel(entry({ ...estimate }, { isSummary: true }), TODAY, words)).toBe('Title: 12/8 → 12/14')
    expect(rowLabel(entry({ start_planned: '2026-12-08', due_kind: 'estimate' }), TODAY, words)).toBe('Title: deck.gantt_tag_start 12/8')
  })

  it('put the title before them, and stand alone for a row put away', () => {
    expect(rowLabel(entry({ start_planned: '2026-12-08' }), TODAY, t)).toBe('Title: deck.gantt_tag_start 12/8')
    expect(rowLabel(entry({ state: 'someday' }), TODAY, t)).toBe('Title')
  })
})
