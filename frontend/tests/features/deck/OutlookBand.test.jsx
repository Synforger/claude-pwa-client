// @vitest-environment jsdom
//
// The 7-day outlook band: a card for each account with the time its window resets, the plan, the cost and what is left; a mark when
// the plan is over what is left; only dollars and hours for an account with no yardstick.
import { describe, it, expect, afterEach } from 'vitest'
import { render, cleanup, screen, within } from '@testing-library/react'
import OutlookBand from '../../../src/features/deck/OutlookBand.jsx'
import { tRaw as t } from '../../../src/i18n/t.js'
import { OUTLOOK_RESPONSE, OVER_OUTLOOK } from './sampleBoard.js'

afterEach(cleanup)

const cell = (card, id) => within(card).getByTestId(`deck-outlook-${id}`).textContent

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
