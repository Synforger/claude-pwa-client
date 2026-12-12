import { describe, it, expect, beforeEach, vi } from 'vitest'
import { applyDeckFrame, getSnapshot, resetDeck } from '../../../src/features/deck/deckState.js'
import { readYourTurn } from '../../../src/features/deck/yourTurnReader.js'
import { DECISION, QUESTION, SAMPLE_RESPONSE } from './sampleYourTurn.js'

beforeEach(() => resetDeck())

describe('readYourTurn', () => {
  it('reads every book the first time, then only the books whose number changed', async () => {
    const fetcher = vi.fn().mockResolvedValue(SAMPLE_RESPONSE)
    applyDeckFrame({ revisions: { personal: 1, company: 1 }, your_turn: 2 })
    expect(await readYourTurn({ fetcher })).toBe(true)
    expect(fetcher).toHaveBeenLastCalledWith(null, undefined)

    expect(await readYourTurn({ fetcher })).toBe(false)
    expect(fetcher).toHaveBeenCalledTimes(1)

    applyDeckFrame({ revisions: { personal: 1, company: 2 }, your_turn: 2 })
    fetcher.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [], answered: [], provisional: [] })
    expect(await readYourTurn({ fetcher })).toBe(true)
    expect(fetcher).toHaveBeenLastCalledWith(['company'], undefined)
    expect(getSnapshot().turn.open.map((entry) => entry.item.id)).toEqual([13, 19])
  })

  it('keeps the picture and says what failed when a read fails, and reads again the same books on the next call', async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(SAMPLE_RESPONSE).mockRejectedValueOnce(Object.assign(new Error('x'), { code: 'network' }))
    applyDeckFrame({ revisions: { personal: 1 }, your_turn: 2 })
    await readYourTurn({ fetcher })
    applyDeckFrame({ revisions: { personal: 2 }, your_turn: 2 })
    await readYourTurn({ fetcher })
    expect(getSnapshot().readFailure).toBe('network')
    expect(getSnapshot().turn.open).toHaveLength(2)
    fetcher.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [QUESTION, DECISION] })
    await readYourTurn({ fetcher })
    expect(fetcher).toHaveBeenLastCalledWith(['personal'], undefined)
    expect(getSnapshot().readFailure).toBeNull()
  })

  it('is no failure when the read was cancelled', async () => {
    const fetcher = vi.fn().mockRejectedValue(Object.assign(new Error('aborted'), { name: 'AbortError' }))
    expect(await readYourTurn({ fetcher })).toBe(false)
    expect(getSnapshot().readFailure).toBeNull()
  })
})
