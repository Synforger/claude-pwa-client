// What "your turn" does with its presets (turn/useTurnPresets.js): put one back (the split and the choices of the table), keep the view in force under a name for the screen `turn`.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'

const api = vi.hoisted(() => ({ fetchViewPresets: vi.fn(), putViewPresets: vi.fn() }))
vi.mock('../../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import { chooseDisplay, getSnapshot as getDisplay, resetDisplay } from '../../../../src/features/deck/displayState.js'
import { NO_SPLIT } from '../../../../src/features/deck/splitScope.js'
import { chooseSplit, getSnapshot as getSplit, resetSplit } from '../../../../src/features/deck/splitState.js'
import { resetPresets } from '../../../../src/features/deck/table/presetState.js'
import { applyTurnPreset, saveTurnAs } from '../../../../src/features/deck/turn/useTurnPresets.js'

function makeLocalStorage() {
  let held = {}
  return { getItem: (key) => (key in held ? held[key] : null), setItem: (key, value) => { held[key] = String(value) }, removeItem: (key) => { delete held[key] } }
}

beforeEach(() => {
  vi.stubGlobal('localStorage', makeLocalStorage())
  api.fetchViewPresets.mockResolvedValue({ ok: true, available: true, presets: [], defaults: {} })
  api.putViewPresets.mockImplementation(async (body) => ({ ok: true, available: true, ...body }))
})

afterEach(() => {
  resetDisplay(); resetSplit(); resetPresets()
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

const VIEW = { kind: 'turn', filters: { book: ['personal'], tier: ['below:agent_a:tiers/AP'] }, group: ['milestone'], sort: [{ column: 'rank', direction: 'desc' }], columns: ['theme'] }

describe('putting a preset back', () => {
  it('sets the split (a filter that is not there lets everything through) and the headings, the order and the columns', () => {
    chooseSplit({ ...NO_SPLIT, machine: 'home' })
    applyTurnPreset({ name: 'Mine', screen: 'turn', view: VIEW })
    expect(getSplit()).toMatchObject({ machine: 'all', kind: 'personal', tier: 'below:agent_a:tiers/AP' })
    expect(getDisplay()).toMatchObject({ turnGroup: ['milestone'], turnSort: [{ column: 'rank', direction: 'desc' }], turnColumns: ['theme'] })
  })

  it('does nothing for a view that is not one of this table\'s', () => {
    chooseDisplay({ turnGroup: ['state'] })
    applyTurnPreset({ name: 'Tasks', screen: 'tasks', view: { kind: 'table', group: ['milestone'] } })
    expect(getDisplay().turnGroup).toEqual(['state'])
  })
})

describe('keeping the view', () => {
  it('writes the view in force under the name for the screen `turn`, the tasks\' choices left out', async () => {
    chooseSplit({ ...NO_SPLIT, kind: 'company' })
    chooseDisplay({ turnGroup: ['state', 'theme'], turnSort: [], turnColumns: null, tableGroup: ['milestone'] })
    await saveTurnAs('turn', 'Company')
    expect(api.putViewPresets).toHaveBeenCalledWith({ presets: [{ name: 'Company', screen: 'turn', view: { kind: 'turn', filters: { book: ['company'] }, group: ['state', 'theme'], sort: [], columns: null } }], defaults: {} })
  })
})
