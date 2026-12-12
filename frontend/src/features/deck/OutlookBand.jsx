// The 7-day outlook over the list and the week: one card for each account with the time its window resets, what is planned in it,
// what it has cost and what is left, and a mark when the plan is more than what is left.

import { labelOr } from './labelOr.js'
import { accountCells } from './outlookData.js'

function Cell({ label, value, testId }) {
  return (
    <div className="deck-outlook-cell">
      <span className="deck-outlook-label">{label}</span>
      <span className="deck-outlook-value" data-testid={testId}>{value}</span>
    </div>
  )
}

export default function OutlookBand({ outlook, failed, t }) {
  if (failed) return <p className="deck-note" data-testid="deck-outlook-failed">{t('deck.outlook_failed')}</p>
  if (!outlook || !Array.isArray(outlook.accounts) || outlook.accounts.length === 0) return null
  return (
    <section className="deck-outlook" aria-label={t('deck.outlook_title')} data-testid="deck-outlook">
      {outlook.accounts.map((account) => {
        const cells = accountCells(account)
        return (
          <div key={cells.name} className={`deck-outlook-card${cells.over ? ' deck-outlook-card-over' : ''}`} data-testid="deck-outlook-account" data-account={cells.name}>
            <div className="deck-outlook-head">
              <span className="deck-outlook-name">{labelOr(t, `deck.account_${cells.name}`, cells.name)}</span>
              {cells.over && <span className="deck-outlook-over" title={t('deck.outlook_over_hint')} data-testid="deck-outlook-over">⚠ {t('deck.outlook_over')}</span>}
            </div>
            <div className="deck-outlook-cells">
              <Cell label={t('deck.outlook_reset')} value={cells.reset ?? t('deck.outlook_unknown')} testId="deck-outlook-reset" />
              <Cell label={t('deck.outlook_planned')} value={cells.planned} testId="deck-outlook-planned" />
              <Cell label={t('deck.outlook_actual')} value={cells.actual} testId="deck-outlook-actual" />
              <Cell label={t('deck.outlook_remaining')} value={cells.remaining ?? t('deck.outlook_unknown')} testId="deck-outlook-remaining" />
            </div>
          </div>
        )
      })}
    </section>
  )
}
