// The settings screen's table of accounts by tier, under the accounts: the hierarchies (every tier no hierarchy holds,
// and each hierarchy row), whose save gives all the tiers inside them its accounts, then the single tiers (a card for
// each row, and one that adds a row). A write also changes which account the tabs that exist belong to, and the card
// that wrote shows the counts of that.
import { useCallback, useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { getSnapshot, subscribe } from '../../state/sessions.js'
import TierAccountAddCard from './TierAccountAddCard.jsx'
import TierAccountCard from './TierAccountCard.jsx'
import { DEFAULT_KEY, splitRows, tierNames, tiersToAdd, writtenKey } from './tierAccountsDraft.js'

function Applied({ counts, removedRows, onRetry }) {
  const t = useT()
  return (
    <div className="settings-block-row" data-testid="settings-tiers-applied" role="status">
      <span className="settings-note">{t('settings.tiers.applied', counts)}</span>
      {removedRows != null && (
        <span className="settings-note" data-testid="settings-tiers-removed-rows">
          {t('settings.tiers.removed_rows', { count: removedRows })}
        </span>
      )}
      {counts.busy > 0 && (
        <button type="button" className="modal-edit-btn" onClick={onRetry} data-testid="settings-tiers-retry">
          {t('settings.tiers.retry')}
        </button>
      )}
    </div>
  )
}

/** `view` = the answer of GET /settings. onSave(update) → { ok, view, reasons } writes with PUT /settings;
 *  onSaveHierarchy(body) → { ok, answer, reasons } writes a hierarchy as a whole. Shows nothing with fewer than two
 *  accounts, where there is nothing to choose. */
export default function TierAccountsSection({ view, onSave, onSaveHierarchy }) {
  const t = useT()
  const { sessions } = useSyncExternalStore(subscribe, getSnapshot)
  const [applied, setApplied] = useState(null)   // { request, counts, removedRows } of the last write
  // A request is `{ update }` (PUT /settings) or `{ body }` (the write of a hierarchy); both answer with the counts.
  const write = useCallback(async (request) => {
    const result = request.body ? await onSaveHierarchy(request.body) : await onSave(request.update)
    const counts = !result.ok ? null : request.body ? result.answer.applied : result.view.tier_accounts_applied
    if (counts) setApplied({ request, counts, removedRows: request.body ? result.answer.removed_rows : null })
    return result
  }, [onSave, onSaveHierarchy])

  const table = view.tier_accounts
  if (!table || view.accounts.length < 2) return null
  const options = view.accounts.map(a => ({ value: a.id, label: a.display_name || a.id }))
  const fallbackAccount = (view.accounts.find(a => a.is_default) || view.accounts[0]).id
  const names = tierNames(table, sessions)
  const { hierarchies, singles } = splitRows(table)
  const choices = tiersToAdd(table, sessions)
  const writtenBy = applied && writtenKey(applied.request)
  const note = applied && (
    <Applied counts={applied.counts} removedRows={applied.removedRows} onRetry={() => write(applied.request)} />
  )
  // The card of a removed row is gone, so its counts show where the rows end.
  const removedRow = applied && writtenBy !== DEFAULT_KEY && !table.tiers[writtenBy]
  const card = (mark, row, hierarchy) => (
    <TierAccountCard key={mark} mark={mark} row={row} tier={names[mark]} options={options} accounts={view.accounts}
      hierarchy={hierarchy} onSave={write}>
      {writtenBy === mark && note}
    </TierAccountCard>
  )

  return (
    <section className="settings-section" data-testid="settings-tiers">
      <h3>{t('settings.tiers.title')}</h3>
      <div className="settings-note settings-tiers-hint">{t('settings.tiers.hint')}</div>
      <div className="settings-block-title settings-tiers-group" data-testid="settings-tiers-hierarchies">
        {t('settings.tiers.hierarchies_title')}
      </div>
      <TierAccountCard mark={null} row={table.default} options={options} accounts={view.accounts} hierarchy onSave={write}>
        {writtenBy === DEFAULT_KEY && note}
      </TierAccountCard>
      {hierarchies.map(([mark, row]) => card(mark, row, true))}
      <div className="settings-block-title settings-tiers-group" data-testid="settings-tiers-singles">
        {t('settings.tiers.singles_title')}
      </div>
      {singles.map(([mark, row]) => card(mark, row, false))}
      {removedRow && note}
      {choices.length > 0 && (
        <TierAccountAddCard choices={choices} options={options} onSave={write}
          defaults={{ parent: table.default.parent || fallbackAccount, child: table.default.child || fallbackAccount }} />
      )}
    </section>
  )
}
