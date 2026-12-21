import { describe, it, expect, vi, beforeEach } from 'vitest'

const api = vi.hoisted(() => ({ call: vi.fn() }))
vi.mock('../../../../src/features/deck/deckApi.js', () => ({ call: api.call }))

import { fetchQuestionsOf, fetchTimeline } from '../../../../src/features/deck/pages/pageApi.js'

const question = (id, askedAt, answeredAt = null) => ({ id, item_id: id, title: `q${id}`, asked_at: askedAt, answered_at: answeredAt, answer: answeredAt ? 'a' : null })

// Braces: a returned function would be run by the runner as the cleanup of the hook.
beforeEach(() => { api.call.mockReset() })

describe('the timeline door', () => {
  it('is read for the row in the path, as the list the door answers', async () => {
    api.call.mockResolvedValue([{ at: 'x', kind: 'done', item_id: 1, title: 't', line: 'l', refs: [] }])
    expect(await fetchTimeline({ book: 'my book', id: 2 })).toHaveLength(1)
    expect(api.call).toHaveBeenCalledWith('/deck/operator/items/my%20book/2/timeline', { signal: undefined })
  })
})

describe('the questions of several rows', () => {
  it('are read one row at a time, put together once each and newest first by the time they were answered, or asked', async () => {
    api.call.mockImplementation(async (path) => ({ ok: true, questions: path.includes('/1/') ? [question(1, '2026-12-01T10:00:00+09:00', '2026-12-05T10:00:00+09:00'), question(2, '2026-12-03T10:00:00+09:00')] : [question(2, '2026-12-03T10:00:00+09:00'), question(3, '2026-12-04T10:00:00+09:00')] }))
    const found = await fetchQuestionsOf([{ book: 'b', id: 1 }, { book: 'b', id: 2 }])
    expect(found.map((one) => one.id)).toEqual([1, 3, 2])
    expect(api.call).toHaveBeenCalledTimes(2)
  })

  it('are none for no rows', async () => {
    expect(await fetchQuestionsOf([])).toEqual([])
    expect(api.call).not.toHaveBeenCalled()
  })
})
