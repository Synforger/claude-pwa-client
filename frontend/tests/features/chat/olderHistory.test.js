import { describe, it, expect } from 'vitest'
import { mergeOlder } from '../../../src/features/chat/olderHistory.js'
import { oldestPos, withPos } from '../../../src/features/chat/messagePos.js'

const user = (n, extra = {}) => ({ id: `id${n}`, role: 'user', uuid: `u${n}`, pos: n * 10, ...extra })
const tool = (id) => ({ id, name: 'Bash' })

describe('mergeOlder', () => {
  it('puts what was read further back in front, and says which messages are new', () => {
    const { messages, added } = mergeOlder([user(3), user(4)], [user(1), user(2)])
    expect(messages.map(m => m.uuid)).toEqual(['u1', 'u2', 'u3', 'u4'])
    expect(added.map(m => m.uuid)).toEqual(['u1', 'u2'])
  })

  it('keeps a message both hold once, as the screen has it, at the earlier position', () => {
    const held = [user(3, { id: 'kept', pos: undefined }), user(4)]
    const { messages, added } = mergeOlder(held, [user(2), user(3)])
    expect(messages.map(m => m.id)).toEqual(['id2', 'kept', 'id4'])
    expect(messages[1].pos).toBe(30)
    expect(added).toHaveLength(1)
  })

  it('joins the two parts of one reply without losing text or tools', () => {
    const held = [{ id: 'h', role: 'agent', uuid: 'm1', text: '', tools: [tool('t2')], pos: 50 }]
    const older = [{ id: 'o', role: 'agent', uuid: 'm1', text: 'reading', tools: [tool('t1')], pos: 40 }]
    const { messages, added } = mergeOlder(held, older)
    expect(messages).toEqual([{ ...held[0], text: 'reading', thinking: undefined, tools: [tool('t1'), tool('t2')], pos: 40 }])
    expect(added).toEqual([])
  })

  it('does not take a system card and a reply of the same uuid for one message', () => {
    const card = { id: 'c', role: 'system', kind: 'attachment', uuid: 'x' }
    const reply = { id: 'r', role: 'agent', uuid: 'x', text: 'a', tools: [] }
    expect(mergeOlder([reply], [card]).messages).toHaveLength(2)
  })

  it('knows a question by its call when its bubble has no uuid', () => {
    const asked = (id) => ({ id, role: 'agent', askUserQuestion: { tool_use_id: 'q1' } })
    expect(mergeOlder([asked('h')], [asked('o')]).messages.map(m => m.id)).toEqual(['h'])
  })
})

describe('positions of messages', () => {
  it('finds the oldest, passing over messages without one', () => {
    expect(oldestPos([{ id: 'sent' }, user(4), user(2)])).toBe(20)
    expect(oldestPos([{ id: 'sent' }])).toBeUndefined()
  })

  it('lowers the position of the message named and returns the same list when nothing changes', () => {
    const list = [user(3)]
    expect(withPos(list, 'u3', 10)[0].pos).toBe(10)
    expect(withPos(list, 'u3', 90)).toBe(list)
    expect(withPos(list, 'nope', 10)).toBe(list)
    expect(withPos(list, 'u3', undefined)).toBe(list)
  })
})
