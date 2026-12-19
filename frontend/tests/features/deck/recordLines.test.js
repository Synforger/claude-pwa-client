import { afterAll, beforeAll, describe, it, expect, vi } from 'vitest'
import { recordLines } from '../../../src/features/deck/recordLines.js'

// The time of this machine is Japan's, so that a time the backend gives in UTC is read as it would be on the operator's.
beforeAll(() => vi.stubEnv('TZ', 'Asia/Tokyo'))
afterAll(() => vi.unstubAllEnvs())
const NOW = new Date('2026-12-19T03:00:00Z')

// A word is its key with the values after it; a word with no values is the key in guillemets (so that a key the dictionary lacks is told from one it has).
const t = (key, values) => (values ? `${key}${JSON.stringify(values)}` : `«${key}»`)
const titleOf = (id) => (id === 9 ? 'Nine' : null)
const line = (id, kind, payload, writer = ['tab', 'agent_a:tiers/AP/tiers/Deck']) => ({ id, at: `2026-12-1${id}T09:05:00+09:00`, writer_kind: writer[0], writer_id: writer[1], kind, payload })

describe('the lines of a record', () => {
  it('say when, who and what, in the order they come, a tab by its tier and the operator as you', () => {
    const lines = recordLines([
      line(1, 'created', { level: 'task', title: 'Task' }),
      line(2, 'state_changed', { from: 'todo', to: 'cancelled', reason: 'not needed' }, ['human', 'operator']),
    ], { t, titleOf, now: NOW })
    expect(lines.map(({ who }) => who)).toEqual(['AP / Deck', '«deck.sheet_writer_human»'])
    expect(lines[0].what).toBe('deck.sheet_record_created{"level":"«deck.list_level_task»","title":"Task"}')
    expect(lines[1].what).toBe('deck.sheet_record_state{"from":"«deck.state_todo»","to":"«deck.state_cancelled»"} (deck.sheet_record_reason{"reason":"not needed"})')
    expect(lines[0].time).toBe('12/11 09:05')
  })

  it('write the time in the time of this machine, whatever offset the record keeps, with the year only for another year', () => {
    const [utc, last] = recordLines([
      { ...line(1, 'started', {}), at: '2026-12-01T09:09:00+00:00' },
      { ...line(2, 'started', {}), at: '2025-12-30T16:00:00+00:00' },
    ], { t, titleOf, now: NOW })
    expect(utc.time).toBe('12/1 18:09')
    expect(last.time).toBe('2025/12/31 01:00')
  })

  it('write a changed field from its old value to its new one, and "none" for a value that was empty', () => {
    const [due, estimate] = recordLines([
      line(1, 'dates_changed', { due: { from: null, to: '2026-12-20' } }),
      line(2, 'estimate_changed', { estimate_hours: { from: 1, to: 2 } }),
    ], { t, titleOf })
    expect(due.what).toBe('deck.sheet_record_change{"field":"«deck.sheet_f_due»","from":"«deck.proposal_none»","to":"2026-12-20"}')
    expect(estimate.what).toBe('deck.sheet_record_change{"field":"«deck.sheet_f_estimate_hours»","from":"1","to":"2"}')
  })

  it('name the row a link or a dependency is about, a position as a place from 1, and leave out the marks that a change was seen', () => {
    const lines = recordLines([
      line(1, 'link_added', { kind: 'depends', other_id: 9, external_db: null }),
      line(2, 'reordered', { from: 0, to: 2 }),
      line(3, 'reviewed', { event_id: 1 }, ['human', 'operator']),
      line(4, 'dependency_resolved', { prerequisite_id: 9, prerequisite_title: 'Nine' }),
    ], { t, titleOf })
    expect(lines.map(({ what }) => what)).toEqual([
      'deck.sheet_record_link_added{"title":"Nine"}', 'deck.sheet_record_reordered{"from":1,"to":3}', 'deck.sheet_record_dependency_resolved{"title":"Nine"}',
    ])
  })
})
