// @vitest-environment jsdom
//
// "Your turn" and the proposals split by the three choices every screen shares (machine, company or personal, tier): this machine's proposals of both the company's book and
// the personal one stand in the list (nothing is cut by the book's kind unless it is chosen), a question stands under the tier that holds it, and the count of each
// switch is of what is left.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchYourTurn: vi.fn(), fetchChanges: vi.fn(), fetchItems: vi.fn(), fetchOutlook: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { getSnapshot as getDisplay } from '../../../src/features/deck/displayState.js'
import { NO_SPLIT } from '../../../src/features/deck/splitScope.js'
import { chooseSplit, getSnapshot as getSplit, resetSplit } from '../../../src/features/deck/splitState.js'
import { turnPresetOf } from '../../../src/features/deck/turn/turnShape.js'
import { applyTurnPreset } from '../../../src/features/deck/turn/useTurnPresets.js'
import { setSessions } from '../../../src/state/sessions.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE, TIER_CLIENT, TIER_DECK, row } from './sampleBoard.js'
import { PEERS_ANSWER, PEER_QUESTION } from './samplePeers.js'
import { DECISION, PROPOSAL, QUESTION, SAMPLE_RESPONSE } from './sampleYourTurn.js'

const COMPANY_TIER = 'company_agent:tiers/Guard'
const COMPANY_QUESTION = {
  ...QUESTION,
  item: { ...QUESTION.item, id: 61, book: 'company', title: 'Which guard line?', assignee: COMPANY_TIER, counterpart_tab: 'tab-company' },
  order_key: [0, 1, 4, '2026-12-13', 'company', 61],
}
const COMPANY_PROPOSAL = { ...PROPOSAL, id: 2, book: 'company', name: 'guards', tab: 'tab-company', summary: 'Tidy the guard rows', tier: COMPANY_TIER }
const RESPONSE = {
  ...SAMPLE_RESPONSE,
  open: [QUESTION, DECISION, COMPANY_QUESTION, PEER_QUESTION],
  proposals: [PROPOSAL, COMPANY_PROPOSAL],
  book_kinds: { personal: 'personal', company: 'company' },
  ...PEERS_ANSWER,
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-12-13T10:00:00'))
  api.fetchYourTurn.mockResolvedValue(RESPONSE)
  api.fetchChanges.mockResolvedValue({ ok: true, changes: [] })
  // the books the tiers to pick from are found in: the sample's personal book and a company book with a row of the company's tier
  const company = { name: 'company', kind: 'company', links: [], health_advice: {}, items: [row(71, 'task', null, 1, 'Guard task', { book: 'company', assignee: COMPANY_TIER })] }
  api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [...ITEMS_RESPONSE.books, company], machines: [], ...PEERS_ANSWER })
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  setSessions([{ id: 'tab-deck', title: 'Deck tab', created_at: 1, agent_id: 'agent_a', tier: 'tiers/AP/tiers/Deck' }])
  act(() => applyDeckFrame({ revisions: { personal: 1, company: 1 }, your_turn: 4 }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); resetBoard(); resetSeats(); setSessions([]) })
  vi.resetAllMocks()
  vi.useRealTimers()
})

async function show() {
  render(<YourTurn />)
  await act(async () => { await vi.advanceTimersByTimeAsync(0) })
}

const pick = (name, value) => fireEvent.change(screen.getByTestId(`deck-turn-split-${name}`), { target: { value } })
const count = (name) => screen.getByTestId(`deck-switch-count-${name}`).textContent
const proposalNames = () => screen.queryAllByTestId('deck-proposal').map((card) => card.dataset.book)

describe('the bar of your turn', () => {
  it('has the four choices over the questions and the proposals, all at first', async () => {
    await show()
    for (const name of ['agent', 'machine', 'kind', 'tier']) expect(screen.getByTestId(`deck-turn-split-${name}`).value).toBe('all')
    expect(count('questions')).toBe('4')
    expect(count('proposals')).toBe('2')
  })
})

describe('a machine alone with personal books only', () => {
  const alone = { ...RESPONSE, open: [QUESTION, DECISION], proposals: [PROPOSAL], book_kinds: { personal: 'personal' }, peer_machines: [], peer_down: {} }
  beforeEach(() => {
    api.fetchYourTurn.mockResolvedValue(alone)
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, machines: [], peer_machines: [], book_kinds: { personal: 'personal' } })
  })
  afterEach(() => act(() => resetSplit()))

  it('has neither the machine nor the books choice, and a kept one cuts nothing, also when a preset puts it back', async () => {
    act(() => chooseSplit({ machine: 'home', kind: 'company' }))
    await show()
    expect(screen.queryByTestId('deck-turn-split-machine')).toBeNull()
    expect(screen.queryByTestId('deck-turn-split-kind')).toBeNull()
    expect(count('questions')).toBe('2')
    expect(count('proposals')).toBe('1')
    act(() => applyTurnPreset({ name: 'Company', screen: 'turn', view: { ...turnPresetOf({ split: { ...NO_SPLIT, machine: 'here', kind: 'company' }, display: getDisplay() }) } }))
    expect(getSplit()).toMatchObject({ machine: 'here', kind: 'company' })
    expect(count('questions')).toBe('2')
    expect(count('proposals')).toBe('1')
  })
})

describe('the proposals', () => {
  it('stand for both books of this machine at first, and the kind cuts them: the company\'s or the personal ones', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
    expect(proposalNames()).toEqual(['company', 'personal'])
    pick('kind', 'personal')
    expect(proposalNames()).toEqual(['personal'])
    expect(count('proposals')).toBe('1')
    pick('kind', 'company')
    expect(proposalNames()).toEqual(['company'])
    pick('kind', 'all')
    pick('machine', 'home')
    expect(proposalNames()).toEqual([])
  })

  it('are cut by the tier that put them forward', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
    pick('tier', `below:${COMPANY_TIER}`)
    expect(proposalNames()).toEqual(['company'])
  })
})

describe('the questions', () => {
  it('stand in groups under the name of each machine, this one first, while every machine is chosen', async () => {
    await show()
    const group = screen.getByTestId('deck-group-open')
    expect([...group.querySelectorAll('[data-testid="deck-machine-heading"]')].map((node) => node.textContent)).toEqual(['work', 'home'])
    const order = [...group.querySelectorAll('[data-testid="deck-machine-heading"], [data-testid="deck-row"]')]
    expect(order.map((node) => (node.dataset.testid === 'deck-machine-heading' ? `heading:${node.textContent}` : `row:${node.dataset.machine || 'work'}`))).toEqual(['heading:work', 'row:work', 'row:work', 'row:work', 'heading:home', 'row:home'])
    pick('machine', 'here')
    expect(screen.queryAllByTestId('deck-machine-heading')).toHaveLength(0)
  })

  it('are cut by the machine and by the kind of their book', async () => {
    await show()
    expect(screen.getAllByTestId('deck-row')).toHaveLength(4)
    pick('machine', 'here')
    expect(screen.getAllByTestId('deck-row').map((found) => found.dataset.machine ?? null)).toEqual([null, null, null])
    pick('machine', 'home')
    expect(screen.getAllByTestId('deck-row').map((found) => found.dataset.machine)).toEqual(['home'])
    pick('machine', 'all')
    pick('kind', 'company')
    expect(screen.getAllByTestId('deck-row').map((found) => found.dataset.book)).toEqual(['company'])
    expect(count('questions')).toBe('1')
  })

  it('are cut by the tier that holds them: its own, that of the rows above, or that of the tab that asked; a tier with none left says so', async () => {
    await show()
    pick('tier', `below:${TIER_DECK}`)
    // the sample question (13) stands under a task given to Deck by its way: the sample's way has no owner, so it is held by the tab `tab-deck`, which is in Deck
    expect(screen.getAllByTestId('deck-row').map((found) => found.dataset.item)).toEqual(expect.arrayContaining(['13']))
    expect(screen.queryAllByTestId('deck-row').some((found) => found.dataset.book === 'company')).toBe(false)
    pick('tier', `below:${TIER_CLIENT}`)
    expect(screen.queryAllByTestId('deck-row')).toHaveLength(0)
    expect(screen.getByTestId('deck-turn-none-shown')).toBeTruthy()
  })
})

describe('the proposals of the other machine', () => {
  const THEIRS = {
    ...PROPOSAL, id: 9, summary: 'Home\'s tidy-up', machine: 'home', talk_url: 'http://home.test:8765/?deck=talk&book=personal&proposal=9&summary=x',
    entries: PROPOSAL.entries.map((entry) => ({ ...entry, item: { ...entry.item, machine: 'home', open_url: 'http://home.test:8765/?deck=item&book=personal&id=1' } })),
  }

  beforeEach(() => {
    api.fetchYourTurn.mockResolvedValue({ ...RESPONSE, proposals: [PROPOSAL, THEIRS, COMPANY_PROPOSAL] })
  })

  const cardOf = (machine) => screen.getAllByTestId('deck-proposal').find((card) => (card.dataset.machine ?? null) === machine)

  it('stand under the name of their machine, with the machine in a tag: "Talk ›" opens that machine\'s client, and the buttons of the head decide it there', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
    expect(screen.getAllByTestId('deck-proposal')).toHaveLength(3)
    const there = cardOf('home')
    expect(there.querySelector('[data-testid="deck-proposal-machine"]').textContent).toBe('home')
    const talk = there.querySelector('[data-testid="deck-proposal-talk-there"]')
    expect(talk.getAttribute('href')).toContain('?deck=talk&book=personal&proposal=9')
    expect(talk.getAttribute('target')).toBe('_blank')
    expect(there.querySelector('[data-testid="deck-proposal-go"]')).toBeNull()
    // the same two buttons as a proposal of this machine: Pass and Take back
    expect(there.querySelector('[data-testid="deck-proposal-decide"]')).not.toBeNull()
    expect(there.querySelector('[data-testid="deck-proposal-withdraw"]')).not.toBeNull()
    expect(cardOf(null).querySelector('[data-testid="deck-proposal-machine"]')).toBeNull()
  })

  it('stand in groups under the name of each machine, this one first, while every machine is chosen', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
    const heads = screen.getAllByTestId('deck-machine-heading')
    expect(heads.map((node) => node.textContent)).toEqual(['work', 'home'])
    // each heading stands before the cards of its machine
    const order = [...screen.getByTestId('deck-inbox-proposals').querySelectorAll('[data-testid="deck-machine-heading"], [data-testid="deck-proposal"]')]
    expect(order.map((node) => node.dataset.testid === 'deck-proposal' ? `card:${node.dataset.machine || 'work'}` : `heading:${node.textContent}`)).toEqual(['heading:work', 'card:work', 'card:work', 'heading:home', 'card:home'])
    pick('machine', 'here')
    expect(screen.queryAllByTestId('deck-machine-heading')).toHaveLength(0)
    pick('machine', 'home')
    expect(screen.queryAllByTestId('deck-machine-heading')).toHaveLength(0)
  })

  it('are cut by the machine: this one only, or the other machine only', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
    pick('machine', 'here')
    expect(screen.getAllByTestId('deck-proposal').every((card) => !card.dataset.machine)).toBe(true)
    pick('machine', 'home')
    expect(screen.getAllByTestId('deck-proposal').map((card) => card.dataset.machine)).toEqual(['home'])
  })
})
