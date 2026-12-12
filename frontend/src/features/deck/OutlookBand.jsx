// The 7-day outlook over the task seat and the calendar seat, a band that folds to its title (the mark of a plan over what is left stays on it
// when folded): one card for each account with the time its window resets, what is planned in it,
// what it has cost and what is left, and a mark when the plan is more than what is left. On a narrow view (an iPhone) each account is
// one line (its name, what is left, the plan and the mark) that opens to the card when pressed, so the screen below keeps its room.

import { useRef, useState } from 'react'
import { useIsWide } from '../../_common/useIsWide.js'
import { labelOr } from './labelOr.js'
import { accountCells } from './outlookData.js'
import { useSeats } from './seatState.js'

// From this width of the view the cards stand open; below it each account is a line.
const CARDS_PX = 640

function Cell({ label, value, testId }) {
  return (
    <div className="deck-outlook-cell">
      <span className="deck-outlook-label">{label}</span>
      <span className="deck-outlook-value" data-testid={testId}>{value}</span>
    </div>
  )
}

function OverMark({ t }) {
  return <span className="deck-outlook-over" title={t('deck.outlook_over_hint')} data-testid="deck-outlook-over">⚠ {t('deck.outlook_over')}</span>
}

function Account({ account, compact, open, onToggle, t }) {
  const cells = accountCells(account)
  const name = labelOr(t, `deck.account_${cells.name}`, cells.name)
  const unknown = t('deck.outlook_unknown')
  const showsCells = !compact || open
  return (
    <div className={`deck-outlook-card${cells.over ? ' deck-outlook-card-over' : ''}`} data-testid="deck-outlook-account" data-account={cells.name}>
      {compact ? (
        <button type="button" className="deck-outlook-head deck-outlook-toggle" aria-expanded={open} onClick={onToggle} data-testid="deck-outlook-toggle">
          <span className="deck-outlook-name">{name}</span>
          {!open && (
            <span className="deck-outlook-brief" data-testid="deck-outlook-brief">
              {t('deck.outlook_remaining')} {cells.remaining ?? unknown} · {t('deck.outlook_planned_short')} {cells.planned}
            </span>
          )}
          {cells.over && <span className="deck-outlook-over-icon" aria-label={t('deck.outlook_over')} title={t('deck.outlook_over_hint')} data-testid="deck-outlook-over">⚠</span>}
          <span className="deck-outlook-chevron" aria-hidden="true">{open ? '▾' : '▸'}</span>
        </button>
      ) : (
        <div className="deck-outlook-head">
          <span className="deck-outlook-name">{name}</span>
          {cells.over && <OverMark t={t} />}
        </div>
      )}
      {showsCells && (
        <div className="deck-outlook-cells">
          <Cell label={t('deck.outlook_reset')} value={cells.reset ?? unknown} testId="deck-outlook-reset" />
          <Cell label={t('deck.outlook_planned')} value={cells.planned} testId="deck-outlook-planned" />
          <Cell label={t('deck.outlook_actual')} value={cells.actual} testId="deck-outlook-actual" />
          <Cell label={t('deck.outlook_remaining')} value={cells.remaining ?? unknown} testId="deck-outlook-remaining" />
        </div>
      )}
    </div>
  )
}

function Accounts({ accounts, t }) {
  const bandRef = useRef(null)
  const isWide = useIsWide(bandRef, CARDS_PX)
  const [opened, setOpened] = useState(() => new Set())
  const toggle = (name) => setOpened((was) => {
    const next = new Set(was)
    if (next.has(name)) next.delete(name)
    else next.add(name)
    return next
  })
  return (
    <section className={`deck-outlook${isWide ? '' : ' deck-outlook-compact'}`} ref={bandRef} aria-label={t('deck.outlook_title')} data-testid="deck-outlook">
      {accounts.map((account) => (
        <Account key={account.account} account={account} compact={!isWide} open={opened.has(account.account)} onToggle={() => toggle(account.account)} t={t} />
      ))}
    </section>
  )
}

export default function OutlookBand({ outlook, failed, t }) {
  const { outlookOpen, choose } = useSeats()
  if (failed) return <p className="deck-note" data-testid="deck-outlook-failed">{t('deck.outlook_failed')}</p>
  if (!outlook || !Array.isArray(outlook.accounts) || outlook.accounts.length === 0) return null
  const anyOver = outlook.accounts.some((account) => accountCells(account).over)
  return (
    <div className="deck-outlook-fold" data-testid="deck-outlook-fold">
      <button type="button" className="deck-outlook-fold-toggle" aria-expanded={outlookOpen} onClick={() => choose({ outlookOpen: !outlookOpen })} data-testid="deck-outlook-fold-toggle">
        <span aria-hidden="true">{outlookOpen ? '▾' : '▸'}</span> {t('deck.outlook_title')}
        {!outlookOpen && anyOver && <span className="deck-outlook-over" data-testid="deck-outlook-fold-over">⚠ {t('deck.outlook_over')}</span>}
      </button>
      {outlookOpen && <Accounts accounts={outlook.accounts} t={t} />}
    </div>
  )
}
