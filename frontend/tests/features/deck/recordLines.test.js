import { afterAll, beforeAll, describe, it, expect, vi } from 'vitest'
import { noteLines, recordLines } from '../../../src/features/deck/recordLines.js'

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

  it('say which screen the operator decided on when it was another machine\'s: `operator@<machine>`', () => {
    const lines = recordLines([
      line(1, 'noted', { proposal: 'map', decision: 'decided', note: 'go' }, ['human', 'operator@home']),
      line(2, 'noted', { proposal: 'map', decision: 'decided', note: 'go' }, ['human', 'operator']),
      line(3, 'noted', { proposal: 'map', decision: 'decided', note: 'go' }, ['human', 'operator@']),
    ], { t, titleOf, now: NOW })
    expect(lines.map(({ who }) => who)).toEqual(['deck.sheet_writer_human_via{"machine":"home"}', '«deck.sheet_writer_human»', '«deck.sheet_writer_human»'])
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

  it('leave the work done on the row and Deck\'s own look at a day out of the history, which the work of a row with no folder is written apart from', () => {
    const lines = recordLines([line(1, 'logged', { what: 'read it' }), line(2, 'patrolled', { next_check: '2026-12-19' }, ['tab', 'deck']), line(3, 'started', {})], { t, titleOf, now: NOW })
    expect(lines.map(({ what }) => what)).toEqual(['«deck.sheet_record_started»'])
  })

  it('write the work done on a row as its notes come (newest first) with the three words of an entry, and leave out the word that is empty', () => {
    const notes = [
      { at: '2026-12-19T09:05:00+09:00', writer_id: 'agent_a:tiers/AP/tiers/Deck', what: 'wrote the test', decided: 'keep it small', next: 'run it' },
      { at: '2026-12-18T09:05:00+09:00', writer_id: 'operator', what: 'read the code', decided: null, next: null },
    ]
    const written = noteLines(notes, { t, now: NOW })
    expect(written.map(({ time, who }) => [time, who])).toEqual([['12/19 09:05', 'AP / Deck'], ['12/18 09:05', '«deck.sheet_writer_human»']])
    expect(written[0].parts.map(({ name, text }) => [name, text])).toEqual([['what', 'wrote the test'], ['decided', 'keep it small'], ['next', 'run it']])
    expect(written[1].parts.map(({ name }) => name)).toEqual(['what'])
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

  it('say the sentence the operator wrote with a decision of a proposal, as passed or as taken back', () => {
    const lines = recordLines([
      line(1, 'noted', { proposal: 'map', decision: 'decided', note: 'keep the legend small' }),
      line(2, 'noted', { proposal: 'map', decision: 'withdrawn', note: 'the legend comes first' }),
    ], { t, titleOf })
    expect(lines.map(({ what }) => what)).toEqual([
      'deck.sheet_record_noted_decided{"proposal":"map","note":"keep the legend small"}', 'deck.sheet_record_noted_withdrawn{"proposal":"map","note":"the legend comes first"}',
    ])
  })

  it('say the sentence the operator wrote with looking at the changes of a tab, as seen or as put back', () => {
    const lines = recordLines([
      line(1, 'noted', { decision: 'seen', note: 'fine' }),
      line(2, 'noted', { decision: 'reverted', note: 'not this way' }),
    ], { t, titleOf })
    expect(lines.map(({ what }) => what)).toEqual(['deck.sheet_record_noted_seen{"proposal":"","note":"fine"}', 'deck.sheet_record_noted_reverted{"proposal":"","note":"not this way"}'])
  })

  it('put the entries of log.md among the lines of the record by their time, told apart by their source, with what happened, what was decided and the next step as parts', () => {
    const entry = (at, fields) => ({ at, what: null, decided: null, next: null, body: null, ...fields })
    const lines = recordLines([
      line(1, 'created', { level: 'task', title: 'Task' }),
      line(3, 'started', {}),
    ], {
      t, titleOf, now: NOW,
      log: [entry('2026-12-12T10:00:00+09:00', { what: 'made it', decided: 'one file', next: 'test it' }), entry('2026-12-13T10:00:00+09:00', { what: 'later' })],
    })
    expect(lines.map(({ source, time }) => [source, time])).toEqual([
      ['event', '12/11 09:05'], ['log', '12/12 10:00'], ['event', '12/13 09:05'], ['log', '12/13 10:00'],
    ])
    expect(lines[1].who).toBe('«deck.sheet_record_log_who»')
    expect(lines[1].parts).toEqual([
      { name: 'what', label: '«deck.sheet_record_log_what»', text: 'made it' },
      { name: 'decided', label: '«deck.sheet_record_log_decided»', text: 'one file' },
      { name: 'next', label: '«deck.sheet_record_log_next»', text: 'test it' },
    ])
    expect(lines[0].parts).toEqual([])
  })

  it('keep the text of log.md that has no time, put it first, and keep every entry of one time in the order of the file', () => {
    const lines = recordLines([line(1, 'created', { level: 'task', title: 'Task' })], {
      t, titleOf, now: NOW,
      log: [
        { at: '2026-12-11T09:05:00+09:00', what: 'b', decided: null, next: null, body: null },
        { at: null, what: null, decided: null, next: null, body: 'written by hand' },
        { at: '2026-12-11T09:05:00+09:00', what: 'c', decided: null, next: null, body: 'extra' },
      ],
    })
    expect(lines.map(({ source }) => source)).toEqual(['log', 'event', 'log', 'log'])
    expect(lines[0]).toMatchObject({ time: '', parts: [{ name: 'body', label: '', text: 'written by hand' }] })
    expect(lines.slice(2).map(({ parts }) => parts[0].text)).toEqual(['b', 'c'])
    expect(lines[3].parts.map(({ name }) => name)).toEqual(['what', 'body'])
  })

})
