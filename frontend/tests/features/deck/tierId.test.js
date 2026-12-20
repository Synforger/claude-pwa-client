import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { resetAgentNames, takeAgentNames } from '../../../src/features/deck/agentNames.js'
import {
  compareTiers, hasSeveralAgents, isInScope, isUnder, orderTiers, ownTierOf, parseTierId, tabTierId, tierLabel, tierResolver,
} from '../../../src/features/deck/tierId.js'
import { AGENT_NAMES, TIER_CLIENT, TIER_DECK } from './sampleBoard.js'

const tier = (id) => parseTierId(id)
const ids = (tiers) => tiers.map((entry) => entry.id)

describe('the tier an id names', () => {
  it('splits the agent and the names of the tier from the outermost', () => {
    expect(tier(TIER_DECK)).toEqual({ id: TIER_DECK, agent: 'agent_a', names: ['AP', 'Deck'] })
    expect(tier('agent_a:tiers/AP')).toMatchObject({ names: ['AP'] })
    expect(tier('agent_a:normal')).toMatchObject({ agent: 'agent_a', names: [] })
  })

  it('is none for the operator, a person\'s name, an empty id or no text', () => {
    for (const text of ['operator', 'someone', ':tiers/AP', 'agent_a:', '', null, undefined]) expect(tier(text)).toBeNull()
  })

  it('takes the tier a row is given from its assignee, else from its owner, and none from the operator, a person or nobody', () => {
    expect(ownTierOf({ assignee: TIER_DECK, owner: TIER_CLIENT }).id).toBe(TIER_DECK)
    expect(ownTierOf({ assignee: null, owner: TIER_CLIENT }).id).toBe(TIER_CLIENT)
    expect(ownTierOf({ assignee: 'operator', owner: null })).toBeNull()
    expect(ownTierOf({ assignee: 'someone', owner: null })).toBeNull()
    expect(ownTierOf({ assignee: null, owner: null })).toBeNull()
  })

  it('gives a row with no tier of its own the tier of the nearest row above it that has one, and no tier when none above has', () => {
    const items = [
      { id: 1, parent_id: null, assignee: null, owner: null },
      { id: 2, parent_id: 1, assignee: null, owner: TIER_DECK },
      { id: 3, parent_id: 2, assignee: TIER_CLIENT, owner: null },
      { id: 4, parent_id: 3, assignee: 'operator', owner: null },
      { id: 5, parent_id: 2, assignee: 'operator', owner: null },
      { id: 6, parent_id: 9, assignee: null, owner: null },
    ]
    const tierOf = tierResolver(items)
    expect(items.map((item) => tierOf(item)?.id ?? null)).toEqual([null, TIER_DECK, TIER_CLIENT, TIER_CLIENT, TIER_DECK, null])
  })

  it('stops at a ring of parents', () => {
    const items = [{ id: 1, parent_id: 2, assignee: null, owner: null }, { id: 2, parent_id: 1, assignee: null, owner: null }]
    const tierOf = tierResolver(items)
    expect(items.map((item) => tierOf(item))).toEqual([null, null])
  })

  it('takes the tier of a tab from its agent and its tier, the agent\'s own folder for none', () => {
    expect(tabTierId({ agent_id: 'agent_a', tier: 'tiers/AP/tiers/Deck' })).toBe(TIER_DECK)
    expect(tabTierId({ agent_id: 'agent_a', tier: null })).toBe('agent_a:normal')
    expect(tabTierId({ tier: 'tiers/AP' })).toBeNull()
    expect(tabTierId(undefined)).toBeNull()
  })
})

describe('the name of a tier on the screen', () => {
  beforeEach(() => takeAgentNames({ agents: AGENT_NAMES }))
  afterEach(() => resetAgentNames())

  it('is its names joined, the agent in front only when asked, and the agent\'s name (never its id) for its own folder', () => {
    expect(tierLabel(tier(TIER_DECK), { withAgent: false })).toBe('AP / Deck')
    expect(tierLabel(tier(TIER_DECK), { withAgent: true })).toBe('Alpha · AP / Deck')
    expect(tierLabel(tier('agent_a:normal'), { withAgent: false })).toBe('Alpha')
    expect(tierLabel(tier('agent_a:normal'), { withAgent: true })).toBe('Alpha')
  })

  it('names an agent of the other machine by that machine\'s table, and never writes an id the tables do not hold', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    takeAgentNames({ agents: AGENT_NAMES, peer_agents: { home: { agent_a: 'Helper', agent_z: 'Zed' } } })
    // the row of the other machine is named by its machine's table (the same id is another agent there), and an id only that machine holds is named too
    expect(tierLabel(tier('agent_a:normal'), { withAgent: false, machine: 'home' })).toBe('Helper')
    expect(tierLabel(tier('agent_a:normal'), { withAgent: false })).toBe('Alpha')
    expect(tierLabel(tier('agent_z:tiers/AP'), { withAgent: true })).toBe('Zed · AP')
    // an id in no table is not written: the screen says it does not know the agent, and the id is kept once in the console
    expect(tierLabel(tier('agent_x:tiers/AP'), { withAgent: true })).toBe('(unknown agent) · AP')
    expect(tierLabel(tier('agent_x:normal'), { withAgent: false })).toBe('(unknown agent)')
    expect(warn).toHaveBeenCalledTimes(1)
    expect(warn.mock.calls[0][0]).toContain('agent_x')
    warn.mockRestore()
  })

  it('puts the agent in front only when the rows belong to more than one agent', () => {
    const book = (...assignees) => ({ items: assignees.map((assignee) => ({ assignee, owner: null })) })
    expect(hasSeveralAgents([book(TIER_DECK, TIER_CLIENT, 'operator')])).toBe(false)
    expect(hasSeveralAgents([book(TIER_DECK), book('agent_b:tiers/Home')])).toBe(true)
  })
})

describe('the order of the tiers', () => {
  const all = ['agent_a:tiers/Platform', 'agent_a:tiers/AP-x', 'agent_a:tiers/AP/tiers/Deck', 'agent_a:tiers/AP', 'agent_a:tiers/AP/tiers/Client', 'agent_a:normal', 'agent_b:tiers/Home'].map(tier)

  it('is the tree\'s order: by agent, a tier before the tiers below it, and a name never between a tier and its children', () => {
    expect(ids([...all].sort(compareTiers))).toEqual([
      'agent_a:normal', 'agent_a:tiers/AP', 'agent_a:tiers/AP/tiers/Client', 'agent_a:tiers/AP/tiers/Deck', 'agent_a:tiers/AP-x', 'agent_a:tiers/Platform', 'agent_b:tiers/Home',
    ])
  })

  it('puts the open tab\'s tier and the tiers below it first, each part in the tree\'s order', () => {
    expect(ids(orderTiers(all, tier('agent_a:tiers/AP')))).toEqual([
      'agent_a:tiers/AP', 'agent_a:tiers/AP/tiers/Client', 'agent_a:tiers/AP/tiers/Deck', 'agent_a:normal', 'agent_a:tiers/AP-x', 'agent_a:tiers/Platform', 'agent_b:tiers/Home',
    ])
    expect(ids(orderTiers(all, tier(TIER_DECK)))[0]).toBe(TIER_DECK)
    expect(ids(orderTiers(all, null))).toEqual(ids([...all].sort(compareTiers)))
  })

  it('counts the agent\'s own folder as above every tier of the agent, and a tier of another agent as outside', () => {
    expect(isUnder(tier(TIER_DECK), tier('agent_a:normal'))).toBe(true)
    expect(isUnder(tier(TIER_DECK), tier('agent_b:normal'))).toBe(false)
    expect(isUnder(tier('agent_a:tiers/AP'), tier(TIER_DECK))).toBe(false)
  })

  it('keeps the tiers of the open tier and below it in a scope, and no row without a tier', () => {
    const scope = tier('agent_a:tiers/AP')
    expect(isInScope(tier(TIER_DECK), scope)).toBe(true)
    expect(isInScope(tier('agent_a:tiers/Platform'), scope)).toBe(false)
    expect(isInScope(null, scope)).toBe(false)
  })
})
