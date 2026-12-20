import { describe, expect, it } from 'vitest'
import { createCacheWarmFilter, isCacheWarm } from '../../../src/features/chat/cacheWarm.js'
import { CLIENT_NOTICE_OPENING } from '../../../src/features/chat/agentMessage.js'

const WARM = `${CLIENT_NOTICE_OPENING}\n<cache-warm n="1" of="4">\nThis only keeps the prompt cache of this conversation warm. Reply with exactly: warm-ok\n</cache-warm>`
const user = (text) => ({ type: 'user_message', text })
const answer = (...content) => ({ type: 'assistant', message: { content } })
const words = (text) => ({ type: 'text', text })
const thinking = { type: 'thinking', thinking: '' }
const tool = { type: 'tool_use', id: 't', name: 'Bash', input: {} }
const result = { type: 'result', usage: {}, stop_reason: 'end_turn' }

const kept = (events) => {
  const keep = createCacheWarmFilter()
  return events.filter(event => keep(event))
}

describe('cacheWarm', () => {
  it('tells the warm apart from other messages', () => {
    expect(isCacheWarm(WARM)).toBe(true)
    expect(isCacheWarm(`\n${WARM}`)).toBe(true)
    expect(isCacheWarm(`${CLIENT_NOTICE_OPENING}\n<limit-resume account="p">\ngo\n</limit-resume>`)).toBe(false)
    expect(isCacheWarm('warm-ok')).toBe(false)
  })

  it('drops the warm and the quiet answer after it, thinking and the end of the turn included', () => {
    const before = [user('hello'), answer(words('hi')), result]
    expect(kept([...before, user(WARM), answer(thinking), answer(words('warm-ok')), result,
      { type: 'turn_duration', durationMs: 1 }])).toEqual(before)
  })

  it('keeps an answer that breaks the warm, and everything after it', () => {
    const broken = answer(words('Picking the work up again'))
    expect(kept([user(WARM), answer(thinking), broken, answer(tool), result]))
      .toEqual([broken, answer(tool), result])
  })

  it('keeps the next message of the operator; an answer of the one word alone is still dropped', () => {
    const next = [user('next'), answer(words('warm-ok')), result]
    expect(kept([user(WARM), answer(words('warm-ok')), ...next])).toEqual([next[0], next[2]])
  })

  it('drops a lone answer of the word when the page of history starts after the warm', () => {
    expect(kept([answer(words('warm-ok')), user('hello')])).toEqual([user('hello')])
    expect(kept([answer(words('warm-ok and more'))])).toHaveLength(1)
    expect(kept([answer(words('warm-ok'), tool)])).toHaveLength(1)
  })

  it('leaves events of other kinds alone', () => {
    const others = [{ type: 'system_error' }, { type: 'mode', mode: 'x' }]
    expect(kept([user(WARM), ...others])).toEqual(others)
  })
})
