// What the split leaves of what waits for the operator: the questions, the answered rows, the proposals and the changes, cut by the machine, the kind of the book and the
// tier that holds the row (its own, that of the row above it, or that of the tab that asked).
import { describe, it, expect } from 'vitest'
import { COMPANY, HERE, NO_SPLIT, PERSONAL, resolveTier } from '../../../src/features/deck/splitScope.js'
import { splitTurn, tierOfRow } from '../../../src/features/deck/turnSplit.js'
import { TIER_CLIENT, TIER_DECK, row } from './sampleBoard.js'

const COMPANY_TIER = 'company_agent:tiers/Guard'
const entry = (id, book, extra = {}, path = []) => ({ item: { ...row(id, 'task', null, id, `Q${id}`, { book }), ...extra }, path })
const bundle = (id, book, tier) => ({ id, book, tier, entries: [], tab: null })
const kinds = { personal: PERSONAL, company: COMPANY }
const turn = {
  open: [
    entry(1, 'personal', { assignee: TIER_DECK }),
    entry(2, 'company', { assignee: COMPANY_TIER }),
    entry(3, 'personal', { assignee: 'operator', counterpart_tab: 'tab-client' }),
    entry(4, 'personal', { assignee: 'operator' }, [{ id: 9, level: 'project', title: 'P', assignee: null, owner: TIER_CLIENT }]),
    entry(5, 'personal', { assignee: TIER_DECK, machine: 'home' }),
  ],
  answered: [entry(6, 'company', { assignee: COMPANY_TIER })],
  proposals: [bundle(1, 'personal', TIER_DECK), bundle(2, 'company', COMPANY_TIER)],
}
const changes = [{ book: 'personal', item: row(1, 'task', null, 1, 'a', { assignee: TIER_DECK }) }, { book: 'company', item: row(2, 'task', null, 1, 'b', { assignee: COMPANY_TIER }) }]
const tabs = { 'tab-client': { id: 'tab-client', agent_id: 'agent_a', tier: 'tiers/AP/tiers/Client' } }
const cut = (split, scope = null) => splitTurn(turn, changes, { split: { ...NO_SPLIT, ...split }, kinds, names: ['home'], scope, tabs })
const ids = (rows) => rows.map((found) => found.item.id)

describe('the tier of a row of "your turn"', () => {
  it('is its own, else that of the nearest row above it that has one, else that of the tab that asked', () => {
    expect(tierOfRow(turn.open[0].item, tabs, []).id).toBe(TIER_DECK)
    expect(tierOfRow(turn.open[3].item, tabs, turn.open[3].path).id).toBe(TIER_CLIENT)
    expect(tierOfRow(turn.open[2].item, tabs, []).id).toBe(TIER_CLIENT)
    expect(tierOfRow(turn.open[1].item, {}, [])?.id).toBe(COMPANY_TIER)
    expect(tierOfRow({ assignee: 'operator', counterpart_tab: 'gone' }, tabs, [])).toBeNull()
  })
})

describe('the split of what waits', () => {
  it('leaves everything for "all" in every step', () => {
    const all = cut({})
    expect(ids(all.open)).toEqual([1, 2, 3, 4, 5])
    expect(all.proposals).toHaveLength(2)
    expect(all.changes).toHaveLength(2)
  })

  it('cuts by the machine: this one\'s rows, or the other machine\'s', () => {
    expect(ids(cut({ machine: HERE }).open)).toEqual([1, 2, 3, 4])
    expect(ids(cut({ machine: 'home' }).open)).toEqual([5])
    expect(cut({ machine: 'home' }).proposals).toEqual([])
  })

  it('cuts by the kind of the book inside the machine, the proposals and the changes with the questions and the answered rows', () => {
    const company = cut({ kind: COMPANY })
    expect(ids(company.open)).toEqual([2])
    expect(ids(company.answered)).toEqual([6])
    expect(company.proposals.map((found) => found.book)).toEqual(['company'])
    expect(company.changes.map((found) => found.book)).toEqual(['company'])
    const personal = cut({ kind: PERSONAL })
    expect(ids(personal.open)).toEqual([1, 3, 4, 5])
    expect(personal.answered).toEqual([])
  })

  it('cuts by the tier, "and below" or "only"', () => {
    const books = [{ name: 'personal', items: [row(1, 'task', null, 1, 'a', { assignee: TIER_DECK }), row(2, 'task', null, 2, 'b', { assignee: TIER_CLIENT })] }]
    const below = cut({}, resolveTier('below:agent_a:tiers/AP', books))
    expect(ids(below.open)).toEqual([1, 3, 4, 5])
    expect(below.proposals.map((found) => found.tier)).toEqual([TIER_DECK])
    expect(below.changes).toHaveLength(1)
    expect(ids(cut({}, resolveTier('only:agent_a:tiers/AP', books)).open)).toEqual([])
    expect(ids(cut({}, resolveTier(`only:${TIER_CLIENT}`, books)).open)).toEqual([3, 4])
  })

  it('cuts by the three steps together', () => {
    const books = [{ name: 'personal', items: [row(1, 'task', null, 1, 'a', { assignee: TIER_DECK })] }]
    expect(ids(cut({ machine: HERE, kind: PERSONAL }, resolveTier(`below:${TIER_DECK}`, books)).open)).toEqual([1])
  })
})
