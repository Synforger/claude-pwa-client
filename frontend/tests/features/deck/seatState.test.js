// The choices in the seats of the Deck screen: a window that is read again comes back to what it chose, a window opened new
// starts from the first words, and nothing is written to the device.
import { describe, it, expect, beforeEach, vi } from 'vitest'

const deviceStore = new Map()
globalThis.localStorage = {
  getItem: (k) => (deviceStore.has(k) ? deviceStore.get(k) : null),
  setItem: (k, v) => { deviceStore.set(k, String(v)) },
  removeItem: (k) => { deviceStore.delete(k) },
}
const windowStore = new Map()
globalThis.sessionStorage = {
  getItem: (k) => (windowStore.has(k) ? windowStore.get(k) : null),
  setItem: (k, v) => { windowStore.set(k, String(v)) },
  removeItem: (k) => { windowStore.delete(k) },
  clear: () => windowStore.clear(),
}

// A read of the window again = the module loads anew over the same sessionStorage.
async function readAgain() {
  vi.resetModules()
  return import('../../../src/features/deck/seatState.js')
}

beforeEach(() => {
  deviceStore.clear()
  windowStore.clear()
})

describe('the choices of the seats', () => {
  it('start from the first words in a window that chose nothing', async () => {
    const seats = await readAgain()
    expect(seats.getSnapshot()).toMatchObject({ pane: 'your_turn', turnView: 'questions', taskView: 'list', scope: 'all', calendarView: 'week', calendarScope: 'all', outlookOpen: true })
  })

  it('stay as the window chose them when the window is read again, and a window opened new does not have them', async () => {
    const first = await readAgain()
    first.choose({ pane: 'tasks', taskView: 'kanban', scope: 'tier-x' })
    first.choose({ calendarView: 'month', outlookOpen: false })
    const chosen = first.getSnapshot()

    const again = await readAgain()
    expect(again.getSnapshot()).toEqual(chosen)
    expect(again.getSnapshot()).toMatchObject({ pane: 'tasks', taskView: 'kanban', scope: 'tier-x', calendarView: 'month', outlookOpen: false })

    windowStore.clear()   // a window opened new
    const fresh = await readAgain()
    expect(fresh.getSnapshot()).toMatchObject({ pane: 'your_turn', taskView: 'list', scope: 'all', calendarView: 'week', outlookOpen: true })
  })

  it('are not written to the device, so another window does not start from them', async () => {
    const seats = await readAgain()
    seats.choose({ pane: 'calendar' })
    expect([...deviceStore.keys()].filter((key) => key.includes('seats'))).toEqual([])
  })

  it('take a value of a wrong shape as the first one and keep the others', async () => {
    windowStore.set('cpc.deck.seats', JSON.stringify({ pane: 'gone', taskView: 'gantt', calendarView: 7, outlookOpen: 'yes' }))
    const seats = await readAgain()
    expect(seats.getSnapshot()).toMatchObject({ pane: 'your_turn', taskView: 'gantt', calendarView: 'week', outlookOpen: true })
  })

  it('go back to the first words on a reset, also for the next read of the window', async () => {
    const seats = await readAgain()
    seats.choose({ pane: 'tasks' })
    seats.resetSeats()
    expect(seats.getSnapshot().pane).toBe('your_turn')
    expect((await readAgain()).getSnapshot().pane).toBe('your_turn')
  })
})
