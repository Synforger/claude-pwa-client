// @vitest-environment jsdom
//
// The seconds on a tool's line: the sum (start = the row with the tool_use, end = the row with the tool_result), the
// format, that a reply read back from the record shows what the live stream showed, and the line on the screen.
import { describe, it, expect, vi, afterEach } from 'vitest'
import { act, cleanup, render, renderHook } from '@testing-library/react'
import '../../../src/features/chat/index.js'
import { formatToolSeconds, toolElapsedMs } from '../../../src/features/chat/toolSeconds.js'
import { processStreamEvent } from '../../../src/features/chat/processStreamEvent.js'
import { useStreamBuffer } from '../../../src/features/chat/useStreamBuffer.js'
import { mergeOlder } from '../../../src/features/chat/olderHistory.js'
import MessageItem from '../../../src/features/chat/MessageItem.jsx'

afterEach(() => { cleanup(); vi.useRealTimers() })

const SECOND = 1000
const MINUTE = 60 * SECOND
const HOUR = 60 * MINUTE

describe('formatToolSeconds', () => {
  it.each([
    [0, '0.0s'],
    [400, '0.4s'],
    [1234, '1.2s'],
    [9999, '9.9s'],
    [10 * SECOND, '10s'],
    [12 * SECOND + 900, '12s'],
    [59 * SECOND + 999, '59s'],
    [MINUTE, '1m00s'],
    [3 * MINUTE + 5 * SECOND, '3m05s'],
    [59 * MINUTE + 59 * SECOND + 999, '59m59s'],
    [HOUR, '1h00m'],
    [HOUR + 2 * MINUTE + 30 * SECOND, '1h02m'],
    [26 * HOUR + 5 * MINUTE, '26h05m'],
  ])('%i ms is %s', (ms, shown) => {
    expect(formatToolSeconds(ms)).toBe(shown)
  })

  it('is null for what is not a time, and never a made-up zero', () => {
    for (const value of [null, undefined, NaN, Infinity, -1, '12']) expect(formatToolSeconds(value)).toBeNull()
  })
})

describe('toolElapsedMs', () => {
  const call = { id: 't1', ts: 1000 }

  it('is the end of the result minus the start of the call', () => {
    expect(toolElapsedMs({ ...call, result: { ts: 3500 } }, 99999, false)).toBe(2500)
    expect(toolElapsedMs({ ...call, result: { ts: 3500 } }, 99999, true)).toBe(2500)
  })

  it('counts from the start to now while the call runs without a result', () => {
    expect(toolElapsedMs(call, 71000, true)).toBe(70000)
  })

  it('shows nothing for a call cut off without a result', () => {
    expect(toolElapsedMs(call, 71000, false)).toBeNull()
  })

  it('shows nothing when the record gave no time to either end', () => {
    expect(toolElapsedMs({ id: 't1', result: { ts: 3500 } }, 0, false)).toBeNull()
    expect(toolElapsedMs({ ...call, result: {} }, 0, false)).toBeNull()
    expect(toolElapsedMs({ id: 't1' }, 5000, true)).toBeNull()
  })

  it('shows nothing when the two times run backwards', () => {
    expect(toolElapsedMs({ ...call, result: { ts: 500 } }, 0, false)).toBeNull()
    expect(toolElapsedMs(call, 500, true)).toBeNull()
  })
})

// One reply written to the record as the rows Claude Code writes: the text, then two calls of one message.id
// (parallel), whose results come back in the other order. Times in epoch ms.
const MESSAGE_ID = 'msg_1'
const call = (id, ts) => ({ type: 'assistant', uuid: MESSAGE_ID, ts, message: { content: [{ type: 'tool_use', id, name: 'Bash', input: { command: id } }] } })
const answer = (id, ts) => ({ type: 'user', ts, message: { content: [{ type: 'tool_result', tool_use_id: id, content: 'ok' }] } })
const RECORD = [
  { type: 'assistant', uuid: MESSAGE_ID, ts: 900, message: { content: [{ type: 'text', text: 'running two' }] } },
  call('slow', 1000),
  call('fast', 1500),
  answer('fast', 1900),
  answer('slow', 1000 + 3 * MINUTE + 5 * SECOND),
]
const EXPECTED = { slow: 3 * MINUTE + 5 * SECOND, fast: 400 }

function screen() {
  let state = { s1: [] }
  const { result } = renderHook(() => useStreamBuffer({ setMessages: (fn) => { state = fn(state) } }))
  const deps = {
    setMessages: (fn) => { state = fn(state) },
    setApiKeySource: () => {},
    cancelAndFlush: result.current.cancelAndFlush,
    scheduleFlush: () => {},
    streamBufRef: { current: {} },
    bufFor: result.current.bufFor,
  }
  const feed = (events, sid = 's1') => { for (const event of events) processStreamEvent(deps, sid, event); deps.cancelAndFlush(sid) }
  return { feed, get: (sid = 's1') => state[sid] || [] }
}

const secondsOf = (message) => Object.fromEntries(message.tools.map(tool => [tool.id, toolElapsedMs(tool, 0, false)]))

describe('seconds through the stream', () => {
  it('give each parallel call its own start and end, not the bubble\'s time', () => {
    const { feed, get } = screen()
    feed(RECORD)
    const [bubble] = get()
    expect(bubble.ts).toBe(900)
    expect(bubble.tools.map(tool => tool.ts)).toEqual([1000, 1500])
    expect(secondsOf(bubble)).toEqual(EXPECTED)
  })

  it('give the same seconds to a record read again over what the screen holds', () => {
    const { feed, get } = screen()
    feed(RECORD)
    feed(RECORD)
    expect(get()).toHaveLength(1)
    expect(secondsOf(get()[0])).toEqual(EXPECTED)
  })

  it('give a tool from an older cache, which has no time, the time of its call when the record is read', () => {
    const { feed, get } = screen()
    feed([{ ...RECORD[0], ts: undefined }])
    feed([{ ...call('slow', undefined) }, { ...call('fast', undefined) }])
    expect(get()[0].tools.map(tool => tool.ts)).toEqual([undefined, undefined])
    feed(RECORD)
    expect(secondsOf(get()[0])).toEqual(EXPECTED)
  })

  it('give the same seconds to the part of a reply read further back and joined to the part held', () => {
    // the two reads cut the reply between one call with its result and the next
    const rows = [RECORD[0], call('slow', 1000), answer('slow', 1000 + 3 * MINUTE + 5 * SECOND), call('fast', 1500), answer('fast', 1900)]
    const live = screen()
    live.feed(rows)
    const front = screen()
    front.feed(rows.slice(0, 3), 'older')
    const back = screen()
    back.feed([rows[0], ...rows.slice(3)], 'held')
    const joined = mergeOlder(back.get('held'), front.get('older')).messages
    expect(joined).toHaveLength(1)
    expect(secondsOf(joined[0])).toEqual(secondsOf(live.get()[0]))
    expect(secondsOf(joined[0])).toEqual(EXPECTED)
  })

  it('show nothing for a call the record has no result for, and for rows without a time', () => {
    const { feed, get } = screen()
    feed([{ type: 'assistant', uuid: 'msg_2', message: { content: [{ type: 'tool_use', id: 'cut', name: 'Bash', input: {} }] } }])
    feed([call('open', 5000)])
    const tools = get().flatMap(message => message.tools)
    expect(tools.find(tool => tool.id === 'cut').ts).toBeUndefined()
    expect(toolElapsedMs(tools.find(tool => tool.id === 'open'), 9000, false)).toBeNull()
  })
})

const baseProps = { onOpenFile: () => {}, onAnswer: () => {}, apiKeySource: null, onFork: null }
const tool = (id, startedMs, endedMs) => ({ id, name: 'Bash', label: id, shortLabel: id, ts: startedMs, ...(endedMs == null ? {} : { result: { content: 'ok', is_error: false, ts: endedMs } }) })

describe('the seconds on the tool\'s line', () => {
  it('shows each finished call and counts the running one each second', () => {
    vi.useFakeTimers()
    const start = Date.parse('2026-12-07T10:00:00Z')
    vi.setSystemTime(start + 125 * SECOND)
    const tools = [
      tool('quick', start, start + 400),
      tool('some', start, start + 38 * SECOND),
      tool('long', start, start + 3 * MINUTE + 5 * SECOND),
      tool('running', start),
    ]
    const { container } = render(
      <MessageItem {...baseProps} isLast msg={{ id: 'a1', role: 'agent', streaming: true, text: '', tools }} />,
    )
    const shown = () => [...container.querySelectorAll('.tool-block')].map(line => line.querySelector('[data-testid="tool-seconds"]')?.textContent.trim())
    expect(shown()).toEqual(['· 0.4s', '· 38s', '· 3m05s', '· 2m05s'])
    act(() => { vi.advanceTimersByTime(SECOND) })
    expect(shown()[3]).toBe('· 2m06s')
    expect(shown().slice(0, 3)).toEqual(['· 0.4s', '· 38s', '· 3m05s'])
  })

  it('shows no seconds for a cut-off call in a reply that is not running', () => {
    const { container } = render(
      <MessageItem {...baseProps} msg={{ id: 'a2', role: 'agent', text: '', tools: [tool('cut', 1000)] }} />,
    )
    expect(container.querySelector('[data-testid="tool-seconds"]')).toBeNull()
  })
})
