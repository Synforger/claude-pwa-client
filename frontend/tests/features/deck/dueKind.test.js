import { describe, it, expect } from 'vitest'
import { dueFollowShort, dueFollowText, dueKindText, isEstimateDue } from '../../../src/features/deck/dueKind.js'

// A word is its key with the values after it, so that what is asked of the dictionary can be read.
const t = (key, values) => (values ? `${key}${JSON.stringify(values)}` : key)

describe('how sure a due day is', () => {
  it('is an estimate only for a row that has a due day and says it follows nothing', () => {
    expect(isEstimateDue({ due: '2026-12-20', due_kind: 'estimate' })).toBe(true)
    expect(isEstimateDue({ due: '2026-12-20', due_kind: 'sure' })).toBe(false)
    expect(isEstimateDue({ due: '2026-12-20' })).toBe(false)
    expect(isEstimateDue({ due: null, due_kind: 'estimate' })).toBe(false)
  })

  it('says what a firm day follows, naming the row or the event, or the number when its title is gone', () => {
    expect(dueFollowText({ due_follow: { kind: 'deadline', target: '4', title: 'Launch' } }, t)).toBe('deck.due_follows_deadline{"title":"Launch"}')
    expect(dueFollowText({ due_follow: { kind: 'event', target: 'e1', title: 'Review' } }, t)).toBe('deck.due_follows_event{"title":"Review"}')
    expect(dueFollowText({ due_follow: { kind: 'after', target: '9', title: null } }, t)).toBe('deck.due_follows_after{"title":"#9"}')
    expect(dueFollowText({ due_follow: { kind: 'operator', target: null, title: null } }, t)).toBe('deck.due_follows_operator{"title":""}')
    expect(dueFollowText({ due_follow: null }, t)).toBe('')
    expect(dueFollowText({}, t)).toBe('')
  })

  it('says it in a few words for the column of the list', () => {
    expect(dueFollowShort({ due_follow: { kind: 'deadline', target: '4', title: 'Launch' } }, t)).toBe('deck.due_follows_short_deadline{"title":"Launch"}')
    expect(dueFollowShort({ due_follow: { kind: 'after', target: '9', title: null } }, t)).toBe('deck.due_follows_short_after{"title":"#9"}')
    expect(dueFollowShort({ due_follow: null }, t)).toBe('')
  })

  it('gives the tooltip of a day: the follow of a firm one, the word estimate for an estimate, nothing for a row that does not say or has no day', () => {
    expect(dueKindText({ due: '2026-12-20', due_kind: 'estimate', due_follow: null }, t)).toBe('deck.due_kind_estimate')
    expect(dueKindText({ due: '2026-12-20', due_kind: 'sure', due_follow: { kind: 'deadline', target: '4', title: 'Launch' } }, t)).toBe('deck.due_follows_deadline{"title":"Launch"}')
    expect(dueKindText({ due: '2026-12-20', due_kind: 'sure', due_follow: null }, t)).toBe('deck.due_kind_sure')
    expect(dueKindText({ due: '2026-12-20' }, t)).toBe('')
    expect(dueKindText({ due: null, due_kind: null }, t)).toBe('')
  })
})
