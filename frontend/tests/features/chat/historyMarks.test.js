import { describe, it, expect } from 'vitest'
import { hiddenRollovers, unreadMark } from '../../../src/features/chat/historyMarks.js'

const shown = (...positions) => positions.map((pos, i) => ({ id: `id${i}`, pos }))
const rollovers = [{ pos: 100, at: 1 }, { pos: 300, at: 2 }, { pos: 500, at: 3 }]

describe('hiddenRollovers', () => {
  it('counts the conversations that started above the first message shown, and names the nearest', () => {
    expect(hiddenRollovers(rollovers, shown(400, 600))).toEqual({ count: 2, latest: { pos: 300, at: 2 } })
  })

  it('does not count the conversation that starts at the first message shown', () => {
    expect(hiddenRollovers(rollovers, shown(300, 600))).toEqual({ count: 1, latest: { pos: 100, at: 1 } })
    expect(hiddenRollovers(rollovers, shown(100))).toBeNull()
  })

  it('goes by the oldest position shown, passing over a message the record does not hold yet', () => {
    expect(hiddenRollovers(rollovers, [{ id: 'sent' }, ...shown(600)]).count).toBe(3)
  })

  it('says nothing without a position shown or without rollovers', () => {
    expect(hiddenRollovers(rollovers, [{ id: 'sent' }])).toBeNull()
    expect(hiddenRollovers(undefined, shown(600))).toBeNull()
  })
})

describe('unreadMark', () => {
  const unread = { since: 250, until: 600 }

  it('goes before the first message past what the screen had drawn', () => {
    const list = shown(100, 200, 300, 400)
    expect(unreadMark(unread, list, 100)).toEqual({ before: list[2] })
  })

  it('says the unread messages begin above when the first one shown is already unread', () => {
    expect(unreadMark(unread, shown(300, 400), 100)).toEqual({ earlier: true })
  })

  it('goes before the first message when nothing stands above it', () => {
    const list = shown(300, 400)
    expect(unreadMark(unread, list, 300)).toEqual({ before: list[0] })
  })

  it('leaves what arrived after the tab was opened unmarked', () => {
    expect(unreadMark(unread, shown(100, 200, 700), 100)).toBeNull()
  })

  it('is absent when nothing was unread', () => {
    expect(unreadMark(null, shown(100, 700), 100)).toBeNull()
    expect(unreadMark(unread, shown(100, 200), 100)).toBeNull()
  })
})
