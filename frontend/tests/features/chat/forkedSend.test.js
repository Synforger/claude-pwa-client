import { describe, expect, it } from 'vitest'
import { forkOf, withoutSentBubble } from '../../../src/features/chat/forkedSend.js'

describe('forkOf', () => {
  it('names the fork the words went to, with the row the screen lists it by', () => {
    expect(forkOf({ ok: true, forked_to: 'ses_f', forked_session: { id: 'ses_f' } })).toEqual({ id: 'ses_f', session: { id: 'ses_f' } })
  })

  it('is null for a send that went to the tab, and for a broken answer', () => {
    expect(forkOf({ ok: true })).toBeNull()
    expect(forkOf({ ok: true, forked_to: '' })).toBeNull()
    expect(forkOf(null)).toBeNull()
  })

  it('still names the fork when the answer carries no row of it', () => {
    expect(forkOf({ ok: true, forked_to: 'ses_f' })).toEqual({ id: 'ses_f', session: null })
  })
})

describe('withoutSentBubble', () => {
  it('takes the sent bubble and the empty answer bubble behind it out of the tab', () => {
    const messages = [{ id: 'old', role: 'agent', text: 'before' }, { id: 'u', role: 'user', text: 'hi' }, { id: 'a', role: 'agent', streaming: true }]
    expect(withoutSentBubble(messages, m => m.id === 'u')).toEqual([{ id: 'old', role: 'agent', text: 'before' }])
  })

  it('keeps an answer bubble that already holds something', () => {
    const messages = [{ id: 'u', role: 'user', text: 'hi' }, { id: 'a', role: 'agent', streaming: true, text: 'working' }]
    expect(withoutSentBubble(messages, m => m.id === 'u')).toEqual([{ id: 'a', role: 'agent', streaming: true, text: 'working' }])
  })

  it('is null when the bubble is not there', () => {
    expect(withoutSentBubble([{ id: 'x', role: 'user' }], m => m.id === 'u')).toBeNull()
  })
})
