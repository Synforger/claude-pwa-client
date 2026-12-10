// The settings screen's table of accounts by tier, under the accounts: a card for every tier that has no row, one for
// each row, and one that adds a row. A write also changes which account the tabs that exist belong to, and the card
// that wrote shows the counts of that.
import { useCallback, useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { getSnapshot, subscribe } from '../../state/sessions.js'
import TierAccountAddCard from './TierAccountAddCard.jsx'
import TierAccountCard from './TierAccountCard.jsx'
import { DEFAULT_KEY, tierNames, tiersToAdd, writtenKey } from './tierAccountsDraft.js'

function Applied({ counts, onRetry }) {
  const t = useT()
  return (
    <div className="settings-block-row" data-testid="settings-tiers-applied" role="status">
      <span className="settings-note">{t('settings.tiers.applied', counts)}</span>
      {counts.busy > 0 && (
        <button type="button" className="modal-edit-btn" onClick={onRetry} data-testid="settings-tiers-retry">
          {t('settings.tiers.retry')}
        </button>
      )}
    </div>
  )
}

/** `view` = the answer of GET /settings. onSave(update) → { ok, view, reasons }. Shows nothing with fewer than two
 *  accounts, where there is nothing to choose. */
export default function TierAccountsSection({ view, onSave }) {
  const t = useT()
  const { sessions } = useSyncExternalStore(subscribe, getSnapshot)
  const [applied, setApplied] = useState(null)   // { update, counts } of the last write
  const write = useCallback(async (update) => {
    const result = await onSave(update)
    const counts = result.ok ? result.view.tier_accounts_applied : null
    if (counts) setApplied({ update, counts })
    return result
  }, [onSave])

  const table = view.tier_accounts
  if (!table || view.accounts.length < 2) return null
  const options = view.accounts.map(a => ({ value: a.id, label: a.display_name || a.id }))
  const fallbackAccount = (view.accounts.find(a => a.is_default) || view.accounts[0]).id
  const names = tierNames(table, sessions)
  const rows = Object.entries(table.tiers).sort(([, a], [, b]) => a.label.localeCompare(b.label))
  const choices = tiersToAdd(table, sessions)
  const writtenBy = applied && writtenKey(applied.update)
  const note = applied && <Applied counts={applied.counts} onRetry={() => write(applied.update)} />
  // The card of a removed row is gone, so its counts show where the rows end.
  const removedRow = applied && writtenBy !== DEFAULT_KEY && !table.tiers[writtenBy]

  return (
    <section className="settings-section" data-testid="settings-tiers">
      <h3>{t('settings.tiers.title')}</h3>
      <div className="settings-note settings-tiers-hint">{t('settings.tiers.hint')}</div>
      <TierAccountCard mark={null} row={table.default} options={options} onSave={write}>
        {writtenBy === DEFAULT_KEY && note}
      </TierAccountCard>
      {rows.map(([mark, row]) => (
        <TierAccountCard key={mark} mark={mark} row={row} tier={names[mark]} options={options} onSave={write}>
          {writtenBy === mark && note}
        </TierAccountCard>
      ))}
      {removedRow && note}
      {choices.length > 0 && (
        <TierAccountAddCard choices={choices} options={options} onSave={write}
          defaults={{ parent: table.default.parent || fallbackAccount, child: table.default.child || fallbackAccount }} />
      )}
    </section>
  )
}
