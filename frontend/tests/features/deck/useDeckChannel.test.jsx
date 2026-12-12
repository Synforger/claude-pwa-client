// @vitest-environment jsdom
//
// The `deck` channel of the unified stream reaches the state: the picture it carries sets the count and the revisions, and the
// subscription ends with the screen that took it.
import { describe, it, expect, afterEach, vi } from 'vitest'
import { renderHook, cleanup, act } from '@testing-library/react'

const channel = vi.hoisted(() => ({ handlers: new Set() }))
vi.mock('../../../src/transport/select.ts', () => ({
  deckSse: { subscribe: (handler) => { channel.handlers.add(handler); return () => channel.handlers.delete(handler) } },
}))

import { getSnapshot, resetDeck } from '../../../src/features/deck/deckState.js'
import { useDeckChannel } from '../../../src/features/deck/useDeckChannel.js'

afterEach(() => { cleanup(); act(() => resetDeck()) })

describe('useDeckChannel', () => {
  it('puts each picture of the channel into the state, and stops when the screen is gone', () => {
    const { unmount } = renderHook(() => useDeckChannel())
    expect(channel.handlers.size).toBe(1)
    act(() => { for (const handler of channel.handlers) handler({ revisions: { personal: 3 }, your_turn: 5 }) })
    expect(getSnapshot().count).toBe(5)
    expect(getSnapshot().revisions).toEqual({ personal: 3 })
    unmount()
    expect(channel.handlers.size).toBe(0)
  })
})
