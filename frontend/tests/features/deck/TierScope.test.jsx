// @vitest-environment jsdom
//
// The choice of the tiers on the bars and what "all" shows: the choices are "all" and a tier's name with "以下" after it (nothing else: no "とその下", no
// launch setting's name, no choice of a person), the same part on the bar of the task seat and of the calendar seat, and "all" shows the rows of every
// book and every tier in the list.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import ListView from '../../../src/features/deck/ListView.jsx'
import TierScopeSelect from '../../../src/features/deck/TierScopeSelect.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { tRaw } from '../../../src/i18n/t.js'
import { setLang } from '../../../src/state/locale.js'
import { OUTLOOK_RESPONSE, TIER_CLIENT, TIER_DECK, TODAY, row } from './sampleBoard.js'

const COMPANY_TIER = 'company_agent:tiers/Guard'
const personal = (...items) => ({ name: 'personal', items, links: [], health_advice: {} })
const company = (...items) => ({ name: 'company', items, links: [], health_advice: {} })

const PERSONAL = personal(
  row(1, 'goal', null, 1, 'Personal goal'),
  row(2, 'task', 1, 1, 'Deck task', { assignee: TIER_DECK }),
  row(3, 'task', 1, 2, 'Client task', { assignee: TIER_CLIENT }),
)
const COMPANY = company(
  row(11, 'goal', null, 1, 'Company goal', { book: 'company' }),
  row(12, 'task', 11, 1, 'Guard task', { assignee: COMPANY_TIER, book: 'company' }),
)

beforeEach(() => {
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  setLang('ja')
})

afterEach(() => {
  cleanup()
  act(() => { setLang('en'); resetBoard(); resetDeck(); resetFolds(); resetSeats() })
  vi.resetAllMocks()
})

const optionTexts = () => [...screen.getByTestId('scope').querySelectorAll('option')].map((option) => option.textContent)

describe('the choices of the tiers', () => {
  it('are "全部" and a tier\'s name with "以下" after it, in the tree\'s order, with the agent in front when several agents hold rows', () => {
    render(<TierScopeSelect books={[PERSONAL, COMPANY]} value="all" onChange={() => {}} testId="scope" t={tRaw} />)
    expect(optionTexts()).toEqual([
      '全部',
      'agent_a 以下', 'agent_a · AP 以下', 'agent_a · AP / Client 以下', 'agent_a · AP / Deck 以下',
      'company_agent 以下', 'company_agent · Guard 以下',
    ])
  })

  it('have no "とその下", no choice of the operator\'s own rows and no launch setting\'s name', () => {
    render(<TierScopeSelect books={[PERSONAL, COMPANY]} value="all" onChange={() => {}} testId="scope" t={tRaw} />)
    const joined = optionTexts().join('\n')
    for (const word of ['とその下', 'あなた', 'サブエージェント', 'agent_sub']) expect(joined).not.toContain(word)
  })
})

describe('"all"', () => {
  it('shows the rows of every book and every tier of the list, one tree for each book', async () => {
    api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, books: [PERSONAL, COMPANY] })
    render(<ListView />)
    await screen.findAllByTestId('deck-list-book')
    const books = screen.getAllByTestId('deck-list-book')
    expect(books.map((book) => book.getAttribute('data-book'))).toEqual(['personal', 'company'])
    const titles = (book) => within(book).getAllByTestId('deck-list-title').map((node) => node.textContent)
    expect(titles(books[0])).toEqual(['Personal goal', 'Deck task', 'Client task'])
    expect(titles(books[1])).toEqual(['Company goal', 'Guard task'])
  })
})
