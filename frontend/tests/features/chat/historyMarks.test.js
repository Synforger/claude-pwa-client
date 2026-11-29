import { describe, it, expect } from 'vitest'
import { unreadMark } from '../../../src/features/chat/historyMarks.js'

const shown = (...positions) => positions.map((pos, i) => ({ id: `id${i}`, pos }))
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
