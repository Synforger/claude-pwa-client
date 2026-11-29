// @vitest-environment jsdom
//
// Reading back in the open tab: what is asked of the backend, what ends up on the tab, and how far the list reaches.
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { useCallback, useState } from 'react'
import { renderHook, act } from '@testing-library/react'

const apiFetch = vi.fn()
vi.mock('../../../src/_common/api.js', () => ({ apiFetch: (...args) => apiFetch(...args) }))

import { useReadingBack } from '../../../src/features/chat/useReadingBack.js'
import { noteOpened, noteRecord } from '../../../src/features/chat/historyState.js'
import { clampMessageDict } from '../../../src/features/chat/clampMessages.js'
import { sortByTs } from '../../../src/features/chat/sortByTs.js'
import { displayWindowStart, messageKey } from '../../../src/layout/ChatPanel.jsx'
import { MAX_MESSAGES } from '../../../src/_common/constants.js'

// Message n of a record stands at position n * 10.
const held = (from, to) => Array.from({ length: to - from + 1 }, (_, i) => {
  const n = from + i
  return { id: `id${n}`, role: 'user', text: `m${n}`, uuid: `u${n}`, ts: n * 1000, pos: n * 10 }
})
const event = (n) => ({ type: 'user_message', uuid: `u${n}`, text: `m${n}`, ts: n * 1000 })
const RECORD = { oldest: 10 }
const PAGE = 100

function respondFromRecord() {
  apiFetch.mockImplementation(async (path) => {
    const before = Number(new URL(path, 'http://x').searchParams.get('before'))
    const last = before / 10 - 1
    const numbers = Array.from({ length: Math.min(PAGE, last) }, (_, i) => last - Math.min(PAGE, last) + 1 + i)
    return {
      ok: true,
      json: async () => ({ events: numbers.map(event), positions: numbers.map(n => n * 10), pos: before, ...RECORD }),
    }
  })
}

function mount(sid, initial) {
  const holdPosition = vi.fn()
  const view = renderHook(({ scrolledUp }) => {
    const [messages, setState] = useState({ [sid]: initial })
    const setMessages = useCallback(update => setState(prev => clampMessageDict(prev, update(prev))), [])
    const [frozenFirstKey, setFrozenFirstKey] = useState(null)
    const ordered = sortByTs(messages[sid])
    const shown = ordered.slice(displayWindowStart(ordered, frozenFirstKey))
    const reading = useReadingBack({
      sid, messages: messages[sid], setMessages, shown, scrolledUp, frozenFirstKey, setFrozenFirstKey,
      windowStart: displayWindowStart, keyOf: messageKey, scrollerDomRef: { current: null }, holdPosition,
    })
    return { ...reading, messages: messages[sid], shown }
  }, { initialProps: { scrolledUp: false } })
  return { ...view, holdPosition }
}

// the list scrolled from further down to its top
const arrive = (result) => act(async () => {
  result.current.noteScroll(false)
  await result.current.noteScroll(true)
})
const numbers = (list) => list.map(m => Number(m.uuid.slice(1)))
const asked = () => apiFetch.mock.calls.map(call => call[0])

beforeEach(() => { apiFetch.mockReset(); respondFromRecord() })

describe('useReadingBack', () => {
  it('widens the list over what the tab holds before it asks the backend for more', async () => {
    noteRecord('ses_w', RECORD)
    const { result, holdPosition } = mount('ses_w', held(201, 350))
    expect(numbers(result.current.shown)[0]).toBe(251)
    await arrive(result)
    expect(numbers(result.current.shown)[0]).toBe(201)
    expect(asked()).toEqual([])
    expect(holdPosition).toHaveBeenCalled()
  })

  it('reads what comes before the oldest message held and keeps all of it past the limit of the tab', async () => {
    noteRecord('ses_r', RECORD)
    const { result, rerender } = mount('ses_r', held(251, 350))
    await arrive(result)
    rerender({ scrolledUp: true })
    await arrive(result)
    await arrive(result)
    expect(asked()).toEqual([
      '/jsonl/history/ses_r?before=2510', '/jsonl/history/ses_r?before=1510', '/jsonl/history/ses_r?before=510'])
    expect(numbers(result.current.shown)).toEqual(held(1, 350).map(m => Number(m.uuid.slice(1))))
    expect(result.current.messages.length).toBeGreaterThan(MAX_MESSAGES)
  })

  it('asks for nothing once the first message of the record is held', async () => {
    noteRecord('ses_o', RECORD)
    const { result } = mount('ses_o', held(1, 50))
    await arrive(result)
    expect(asked()).toEqual([])
  })

  it('cuts the tab to its limit again when the reader is back at the bottom', async () => {
    noteRecord('ses_b', RECORD)
    const { result, rerender } = mount('ses_b', held(151, 350))
    rerender({ scrolledUp: true })
    await arrive(result)
    await arrive(result)
    expect(result.current.messages.length).toBeGreaterThan(MAX_MESSAGES)
    rerender({ scrolledUp: false })
    expect(result.current.messages).toHaveLength(MAX_MESSAGES)
    expect(numbers(result.current.messages).at(-1)).toBe(350)
  })

  it('reads back to where the unread messages begin on a press of their line, and marks the first one', async () => {
    noteRecord('ses_l', RECORD)
    noteOpened('ses_l', 1000, 3500)
    const { result } = mount('ses_l', held(321, 350))
    await act(() => result.current.lines.unread.onPress())
    expect(asked()).toEqual([
      '/jsonl/history/ses_l?before=3210', '/jsonl/history/ses_l?before=2210', '/jsonl/history/ses_l?before=1210'])
    expect(numbers(result.current.shown)[0]).toBe(100)
    expect(result.current.lines.unread.before.uuid).toBe('u101')
  })

  it('reads back to the first message of the record when all of it was unread', async () => {
    noteRecord('ses_n', RECORD)
    noteOpened('ses_n', 5, 1500)
    const { result } = mount('ses_n', held(121, 150))
    await act(() => result.current.lines.unread.onPress())
    expect(numbers(result.current.shown)[0]).toBe(1)
    expect(result.current.lines.unread.before.uuid).toBe('u1')
  })

  it('lets a press made during a read wait for it and then read back to the unread messages', async () => {
    noteRecord('ses_p', RECORD)
    noteOpened('ses_p', 2000, 3500)
    const { result } = mount('ses_p', held(321, 350))
    await act(async () => {
      result.current.noteScroll(true)
      await result.current.lines.unread.onPress()
    })
    expect(numbers(result.current.shown)[0]).toBe(200)
    expect(asked()).toEqual(['/jsonl/history/ses_p?before=3210', '/jsonl/history/ses_p?before=2210'])
  })

  it('marks where the unread messages begin, above the list or inside it', async () => {
    noteRecord('ses_u', RECORD)
    noteOpened('ses_u', 3000, 3500)
    const inside = mount('ses_u', held(281, 350))
    expect(inside.result.current.lines.unread.before.uuid).toBe('u301')
    noteOpened('ses_u', 1000, 3500)
    const above = mount('ses_u', held(281, 350))
    expect(above.result.current.lines.unread).toMatchObject({ earlier: true })
  })

  it('reads once for each arrival at the top, however many scrolls report it', async () => {
    noteRecord('ses_a', RECORD)
    const { result } = mount('ses_a', held(251, 350))
    await arrive(result)
    await act(async () => {
      await result.current.noteScroll(true)
      await result.current.noteScroll(true)
    })
    expect(asked()).toHaveLength(1)
  })

  it('leaves the tab as it is when the history cannot be read', async () => {
    noteRecord('ses_f', RECORD)
    apiFetch.mockResolvedValue({ ok: false })
    const { result, holdPosition } = mount('ses_f', held(251, 300))
    await arrive(result)
    expect(numbers(result.current.messages)).toEqual(numbers(held(251, 300)))
    expect(holdPosition).not.toHaveBeenCalled()
  })
})
