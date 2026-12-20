import { describe, it, expect } from 'vitest'
import { clockText, peerDownText } from '../../../src/features/deck/peerDownText.js'

// The words by their key, so the test does not depend on the words of a language.
const t = (key, values = {}) => `${key}:${Object.entries(values).map(([name, value]) => `${name}=${value}`).join(',')}`

describe('peerDownText', () => {
  it('says a machine off the tailnet sleeps, with the time it was last seen when there is one', () => {
    expect(peerDownText('home', { reason: 'asleep', last_seen: '2026-12-20T03:12:00' }, t)).toBe('deck.peer_asleep:machine=home,time=03:12')
    expect(peerDownText('home', { reason: 'asleep', last_seen: null }, t)).toBe('deck.peer_asleep_unknown:machine=home')
    expect(peerDownText('home', { reason: 'asleep', last_seen: 'not a time' }, t)).toBe('deck.peer_asleep_unknown:machine=home')
  })

  it('says the backend of a machine that is on the tailnet is stopped, and that a machine that answers without the picture does not give it', () => {
    expect(peerDownText('company', { reason: 'backend_stopped', last_seen: null }, t)).toBe('deck.peer_backend_stopped:machine=company')
    expect(peerDownText('company', { reason: 'not_given', last_seen: null }, t)).toBe('deck.peer_not_given:machine=company')
  })

  it('writes the clock time as two digits and two digits', () => {
    expect(clockText('2026-12-20T07:05:00')).toBe('07:05')
    expect(clockText(undefined)).toBe('')
  })
})
