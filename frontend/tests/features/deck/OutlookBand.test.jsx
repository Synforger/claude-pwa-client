// @vitest-environment jsdom
//
// The 7-day outlook band: a card for each account with the time its window resets, the plan, the cost and what is left; a mark when
// the plan is over what is left; only dollars and hours for an account with no yardstick; the band folds to its title and keeps the mark when folded.
import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, within } from '@testing-library/react'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import OutlookBand from '../../../src/features/deck/OutlookBand.jsx'
import { tRaw as t } from '../../../src/i18n/t.js'
import { OUTLOOK_RESPONSE, OVER_OUTLOOK } from './sampleBoard.js'

const widthOfTheView = (px) => vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(px)

// A view wide enough for the cards, unless a test says otherwise.
beforeEach(() => widthOfTheView(1000))

afterEach(() => {
  cleanup()
  act(() => resetSeats())
  vi.restoreAllMocks()
})

const cell = (card, id) => within(card).getByTestId(`deck-outlook-${id}`).textContent

describe('the fold', () => {
  it('stands open at first, folds to its title with a press and opens again with another', () => {
    render(<OutlookBand outlook={OUTLOOK_RESPONSE} failed={false} t={t} />)
    const toggle = screen.getByTestId('deck-outlook-fold-toggle')
    expect(toggle.textContent).toContain('7-day window outlook')
    expect(toggle.getAttribute('aria-expanded')).toBe('true')
    fireEvent.click(toggle)
    expect(toggle.getAttribute('aria-expanded')).toBe('false')
    expect(screen.queryByTestId('deck-outlook')).toBeNull()
    fireEvent.click(toggle)
    expect(screen.getAllByTestId('deck-outlook-account')).toHaveLength(2)
  })

  it('shows the mark of a plan over what is left on the title only when folded, and none for an outlook that is not over', () => {
    render(<OutlookBand outlook={OVER_OUTLOOK} failed={false} t={t} />)
    expect(screen.queryByTestId('deck-outlook-fold-over')).toBeNull()
    fireEvent.click(screen.getByTestId('deck-outlook-fold-toggle'))
    expect(screen.getByTestId('deck-outlook-fold-over')).toBeTruthy()
    cleanup()
    render(<OutlookBand outlook={OUTLOOK_RESPONSE} failed={false} t={t} />)
    fireEvent.click(screen.getByTestId('deck-outlook-fold-toggle'))
    expect(screen.queryByTestId('deck-outlook-fold-over')).toBeNull()
  })
})

describe('the outlook band', () => {
  it('shows the account\'s reset, plan, cost and what is left', () => {
    render(<OutlookBand outlook={OUTLOOK_RESPONSE} failed={false} t={t} />)
    const [personal, company] = screen.getAllByTestId('deck-outlook-account')
    expect(personal.textContent).toContain('Personal')
    expect([cell(personal, 'reset'), cell(personal, 'planned'), cell(personal, 'actual'), cell(personal, 'remaining')]).toEqual(['12/16 18:00', '0.8% ($14 · 8h)', '0.3% ($4.5 · 3.5h)', '62%'])
    expect(company.textContent).toContain('Company')
  })

  it('names an account the dictionary has no word for as the backend wrote it', () => {
    render(<OutlookBand outlook={{ ...OUTLOOK_RESPONSE, accounts: [{ ...OUTLOOK_RESPONSE.accounts[0], account: 'team' }] }} failed={false} t={t} />)
    expect(within(screen.getByTestId('deck-outlook-account')).getByText('team')).toBeTruthy()
  })

  it('shows only the dollars and the hours, and "Unknown" for what is left, when the account has no figure in %', () => {
    render(<OutlookBand outlook={OUTLOOK_RESPONSE} failed={false} t={t} />)
    const company = screen.getAllByTestId('deck-outlook-account')[1]
    expect([cell(company, 'planned'), cell(company, 'remaining')]).toEqual(['$8 · 5h', 'Unknown'])
  })

  it('marks an account whose plan is over what is left, and no other', () => {
    render(<OutlookBand outlook={OVER_OUTLOOK} failed={false} t={t} />)
    expect(within(screen.getByTestId('deck-outlook-account')).getByTestId('deck-outlook-over').textContent).toContain('Plan is over what is left')
    cleanup()
    render(<OutlookBand outlook={OUTLOOK_RESPONSE} failed={false} t={t} />)
    expect(screen.queryByTestId('deck-outlook-over')).toBeNull()
  })

  it('says it could not be read, and shows nothing before the first read or with no account', () => {
    render(<OutlookBand outlook={null} failed t={t} />)
    expect(screen.getByTestId('deck-outlook-failed').textContent).toBe('Cannot read the 7-day outlook')
    cleanup()
    const { container } = render(<OutlookBand outlook={{ ok: true, today: '2026-12-12', accounts: [] }} failed={false} t={t} />)
    expect(container.textContent).toBe('')
  })
})

describe('the outlook band on a narrow view', () => {
  it('shows each account as one line with its name, what is left and the plan, and not the cells', () => {
    widthOfTheView(358)
    render(<OutlookBand outlook={OUTLOOK_RESPONSE} failed={false} t={t} />)
    const [personal, company] = screen.getAllByTestId('deck-outlook-account')
    expect(within(personal).getByTestId('deck-outlook-brief').textContent).toBe('Left 62% · Plan 0.8% ($14 · 8h)')
    expect(within(company).getByTestId('deck-outlook-brief').textContent).toBe('Left Unknown · Plan $8 · 5h')
    expect(personal.textContent).toContain('Personal')
    expect(screen.queryByTestId('deck-outlook-reset')).toBeNull()
    expect(screen.getByTestId('deck-outlook').className).toContain('deck-outlook-compact')
  })

  it('keeps the mark for an account whose plan is over what is left, on its line', () => {
    widthOfTheView(358)
    render(<OutlookBand outlook={OVER_OUTLOOK} failed={false} t={t} />)
    expect(within(screen.getByTestId('deck-outlook-account')).getByTestId('deck-outlook-over').getAttribute('aria-label')).toBe('Plan is over what is left')
  })

  it('opens an account to its card when pressed, and folds it again, without opening the others', () => {
    widthOfTheView(358)
    render(<OutlookBand outlook={OUTLOOK_RESPONSE} failed={false} t={t} />)
    const [personal, company] = screen.getAllByTestId('deck-outlook-account')
    fireEvent.click(within(personal).getByTestId('deck-outlook-toggle'))
    expect(within(personal).getByTestId('deck-outlook-reset').textContent).toBe('12/16 18:00')
    expect(within(personal).getByTestId('deck-outlook-actual').textContent).toBe('0.3% ($4.5 · 3.5h)')
    expect(within(personal).queryByTestId('deck-outlook-brief')).toBeNull()
    expect(within(company).queryByTestId('deck-outlook-reset')).toBeNull()
    expect(within(personal).getByTestId('deck-outlook-toggle').getAttribute('aria-expanded')).toBe('true')
    fireEvent.click(within(personal).getByTestId('deck-outlook-toggle'))
    expect(within(personal).queryByTestId('deck-outlook-reset')).toBeNull()
  })

  it('stands as cards, with no line to press, on a wide view', () => {
    render(<OutlookBand outlook={OUTLOOK_RESPONSE} failed={false} t={t} />)
    expect(screen.queryByTestId('deck-outlook-toggle')).toBeNull()
    expect(screen.getAllByTestId('deck-outlook-reset')).toHaveLength(2)
  })
})

