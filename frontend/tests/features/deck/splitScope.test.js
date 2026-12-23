// The three steps every screen is split by, as pure functions: what a saved choice is read as, which books the first two steps (machine, company or personal) let
// through, the tier the third takes (a tier "and below" or "only" that tier), what a row of another machine is, and the books of several machines in one list.
import { describe, it, expect } from 'vitest'
import {
  ALL, BELOW, COMPANY, HERE, NO_SPLIT, ONLY, PERSONAL, agentChoice, agentChoices, flatBooks, kindOfBook, machineBookName, machineChoice, parseTierChoice, readSplit, resolveScope, resolveTier, rowStays, shownBooks, splitBooks, splitInForce, splitOffers, tierChoiceOf,
} from '../../../src/features/deck/splitScope.js'
import { isInScope, parseTierId, tierResolver } from '../../../src/features/deck/tierId.js'
import { TIER_CLIENT, TIER_DECK, row } from './sampleBoard.js'

const TIER_AP = 'agent_a:tiers/AP'
const book = (name, kind, ...items) => ({ name, kind, items, links: [], health_advice: {} })
const OWN = [
  book('personal', PERSONAL, row(1, 'task', null, 1, 'Deck task', { assignee: TIER_DECK }), row(2, 'task', null, 2, 'Client task', { assignee: TIER_CLIENT })),
  book('company', COMPANY, row(11, 'task', null, 1, 'Guard task', { assignee: 'company_agent:tiers/Guard', book: 'company' })),
]
const THEIRS = [{ machine: 'home', books: [{ ...book('personal', PERSONAL, row(21, 'task', null, 1, 'Home task', { assignee: TIER_DECK, machine: 'home' })), machine: 'home' }] }]
const names = (books) => books.map((entry) => `${entry.machine ?? ''}/${entry.name}`)

describe('what a saved choice is read as', () => {
  it('is "all" for every step when nothing was saved or the value is broken', () => {
    for (const saved of [null, undefined, 'x', 3, []]) expect(readSplit(saved)).toEqual(NO_SPLIT)
  })

  it('takes each step only when it has the right shape, and the others stay "all"', () => {
    expect(readSplit({ agent: 'agent_a', machine: 'home', kind: COMPANY, tier: tierChoiceOf(ONLY, TIER_AP) })).toEqual({ agent: 'agent_a', machine: 'home', kind: COMPANY, tier: `only:${TIER_AP}` })
    expect(readSplit({ agent: '', machine: '', kind: 'both', tier: 'agent_a:tiers/AP' })).toEqual(NO_SPLIT)
    expect(readSplit({ machine: HERE, kind: PERSONAL, tier: 'below:operator' })).toEqual({ agent: ALL, machine: HERE, kind: PERSONAL, tier: ALL })
    // a value kept before the agent step was there starts that step from "all"
    expect(readSplit({ machine: 'home', kind: COMPANY, tier: ALL }).agent).toBe(ALL)
  })

  it('names a tier choice by its way and its tier, and reads it back', () => {
    expect(parseTierChoice(tierChoiceOf(BELOW, TIER_DECK))).toEqual({ mode: BELOW, id: TIER_DECK })
    expect(parseTierChoice(tierChoiceOf(ONLY, TIER_AP))).toEqual({ mode: ONLY, id: TIER_AP })
    for (const text of [ALL, 'only:', 'near:agent_a:tiers/AP', TIER_AP, null]) expect(parseTierChoice(text)).toBeNull()
  })
})

describe('the first two steps', () => {
  it('let every book of every machine through for "all"', () => {
    const left = splitBooks(OWN, THEIRS, NO_SPLIT)
    expect(names(flatBooks(left))).toEqual(['/personal', '/company', 'home/personal'])
  })

  it('cut by the machine: this one only, or one of the others only', () => {
    expect(names(flatBooks(splitBooks(OWN, THEIRS, { ...NO_SPLIT, machine: HERE })))).toEqual(['/personal', '/company'])
    expect(names(flatBooks(splitBooks(OWN, THEIRS, { ...NO_SPLIT, machine: 'home' })))).toEqual(['home/personal'])
  })

  it('cut by the kind inside the machine: the book that declares a boundary is the company\'s, the others are personal, and a book of another machine is always personal', () => {
    expect(names(flatBooks(splitBooks(OWN, THEIRS, { ...NO_SPLIT, kind: COMPANY })))).toEqual(['/company'])
    expect(names(flatBooks(splitBooks(OWN, THEIRS, { ...NO_SPLIT, kind: PERSONAL })))).toEqual(['/personal', 'home/personal'])
    expect(names(flatBooks(splitBooks(OWN, THEIRS, { machine: 'home', kind: COMPANY })))).toEqual([])
    expect(kindOfBook({ kind: COMPANY }, 'home')).toBe(PERSONAL)
    expect(kindOfBook({ kind: COMPANY })).toBe(COMPANY)
    expect(kindOfBook({})).toBe(PERSONAL)
  })

  it('let every machine through for a machine the configuration no longer names', () => {
    expect(machineChoice({ ...NO_SPLIT, machine: 'gone' }, ['home'])).toBe(ALL)
    expect(names(flatBooks(splitBooks(OWN, THEIRS, { ...NO_SPLIT, machine: 'gone' }, ['home'])))).toEqual(['/personal', '/company', 'home/personal'])
  })

  it('decide a row of "your turn" by its machine and its book\'s kind', () => {
    expect(rowStays(NO_SPLIT, { kind: COMPANY })).toBe(true)
    expect(rowStays({ ...NO_SPLIT, machine: HERE }, { machine: 'home' }, ['home'])).toBe(false)
    expect(rowStays({ ...NO_SPLIT, machine: 'home' }, { kind: PERSONAL }, ['home'])).toBe(false)
    expect(rowStays({ ...NO_SPLIT, machine: 'home' }, { machine: 'home' }, ['home'])).toBe(true)
    expect(rowStays({ ...NO_SPLIT, kind: COMPANY }, { machine: 'home' }, ['home'])).toBe(false)
    expect(rowStays({ ...NO_SPLIT, kind: COMPANY }, { kind: COMPANY })).toBe(true)
  })
})

describe('the third step', () => {
  const books = flatBooks({ books: OWN, machines: THEIRS })

  it('is no cut for "all" and for a tier no row stands in', () => {
    expect(resolveTier(ALL, books)).toBeNull()
    expect(resolveTier(tierChoiceOf(BELOW, 'agent_a:tiers/Home'), books)).toBeNull()
  })

  it('takes a tier and the tiers below it, or only the rows that tier itself holds', () => {
    const below = resolveTier(tierChoiceOf(BELOW, TIER_AP), books)
    const only = resolveTier(tierChoiceOf(ONLY, TIER_AP), books)
    const tiers = { ap: parseTierId(TIER_AP), deck: parseTierId(TIER_DECK), client: parseTierId(TIER_CLIENT), other: parseTierId('agent_b:tiers/AP') }
    expect(Object.values(tiers).map((tier) => isInScope(tier, below))).toEqual([true, true, true, false])
    expect(Object.values(tiers).map((tier) => isInScope(tier, only))).toEqual([true, false, false, false])
    expect(isInScope(null, below)).toBe(false)
  })

  it('finds the tier of a row with its own, else of the row above (what the rows of the list are cut by)', () => {
    const items = [row(1, 'project', null, 1, 'P', { owner: TIER_DECK }), row(2, 'task', 1, 1, 'T')]
    const only = resolveTier(tierChoiceOf(ONLY, TIER_DECK), books)
    const tierOf = tierResolver(items)
    expect(items.map((item) => isInScope(tierOf(item), only))).toEqual([true, true])
  })
})

describe('the books of several machines in one list', () => {
  it('puts the books of another machine after this one\'s, under `<machine>/<book>`, so no two rows of two machines share a key', () => {
    const shown = shownBooks(OWN, THEIRS)
    expect(shown.map((entry) => entry.name)).toEqual(['personal', 'company', machineBookName('home', 'personal')])
    expect(shown[2].items.map((item) => [item.book, item.machine])).toEqual([['home/personal', 'home']])
    expect(shown[0]).toBe(OWN[0])
  })

  it('is the books themselves when no machine gave any', () => {
    expect(shownBooks(OWN, [])).toBe(OWN)
  })
})

describe('the agent, the first step', () => {
  const AGENTS = agentChoices(OWN, THEIRS)

  it('lists the agents the rows stand under, in the order of their ids, the other machines\' rows too', () => {
    expect(AGENTS).toEqual(['agent_a', 'company_agent'])
    expect(agentChoices([], [])).toEqual([])
  })

  it('is read as "all" for an agent no row stands under any more', () => {
    expect(agentChoice({ ...NO_SPLIT, agent: 'agent_a' }, AGENTS)).toBe('agent_a')
    expect(agentChoice({ ...NO_SPLIT, agent: 'gone' }, AGENTS)).toBe(ALL)
    expect(agentChoice(NO_SPLIT, AGENTS)).toBe(ALL)
  })

  it('cuts to the agent\'s rows, all its tiers; with a tier of that agent chosen it cuts to the tier; a tier of another agent is not read', () => {
    const left = flatBooks(splitBooks(OWN, THEIRS, NO_SPLIT))
    expect(resolveScope(NO_SPLIT, left, AGENTS)).toBeNull()
    const agent = resolveScope({ ...NO_SPLIT, agent: 'company_agent' }, left, AGENTS)
    expect(agent).toMatchObject({ agent: 'company_agent', names: [], only: false })
    expect(isInScope(parseTierId('company_agent:tiers/Guard'), agent)).toBe(true)
    expect(isInScope(parseTierId(TIER_DECK), agent)).toBe(false)
    const tier = resolveScope({ ...NO_SPLIT, agent: 'agent_a', tier: tierChoiceOf(BELOW, TIER_DECK) }, left, AGENTS)
    expect(tier).toMatchObject({ id: TIER_DECK, only: false })
    // a tier of agent_a is kept while the agent chosen is company_agent: the choice of the tier is not read, the agent's rows are what is cut to
    expect(resolveScope({ ...NO_SPLIT, agent: 'company_agent', tier: tierChoiceOf(BELOW, TIER_DECK) }, left, AGENTS)).toMatchObject({ agent: 'company_agent', names: [] })
    // an agent that is gone cuts nothing
    expect(resolveScope({ ...NO_SPLIT, agent: 'gone' }, left, AGENTS)).toBeNull()
  })
})

const UNREAD = { loaded: false, books: [], machines: [], peers: { machines: [] }, kinds: {} }
const read = (more) => ({ ...UNREAD, loaded: true, ...more })
const TURN = { loaded: false, peers: { machines: [] }, kinds: {} }

describe('what the machine and the books steps have to choose between', () => {
  it('is not said while neither picture was read', () => {
    expect(splitOffers(UNREAD, TURN)).toBeNull()
  })

  it('is the machine step only with another machine, and the books step only with books of both kinds', () => {
    expect(splitOffers(read({ books: [book('personal', PERSONAL)] }), TURN)).toEqual({ machine: false, kind: false })
    expect(splitOffers(UNREAD, { loaded: true, peers: { machines: ['home'] }, kinds: { a: COMPANY, b: PERSONAL } })).toEqual({ machine: true, kind: true })
    expect(splitOffers(read({ kinds: { a: COMPANY } }), TURN)).toEqual({ machine: false, kind: false })
  })

  it('counts the books another machine gave as personal', () => {
    expect(splitOffers(read({ kinds: { a: COMPANY }, machines: THEIRS, peers: { machines: ['home'] } }), TURN)).toEqual({ machine: true, kind: true })
  })
})

describe('what a chosen step is read as', () => {
  const chosen = { ...NO_SPLIT, machine: HERE, kind: COMPANY }

  it('is "all" for a step with nothing to choose, and what was chosen for the others', () => {
    expect(splitInForce(chosen, { machine: false, kind: false })).toEqual({ ...chosen, machine: ALL, kind: ALL })
    expect(splitInForce(chosen, { machine: true, kind: false })).toEqual({ ...chosen, kind: ALL })
  })

  it('is what was chosen when both steps are offered, or while nothing was read', () => {
    expect(splitInForce(chosen, { machine: true, kind: true })).toBe(chosen)
    expect(splitInForce(chosen, null)).toBe(chosen)
  })
})
