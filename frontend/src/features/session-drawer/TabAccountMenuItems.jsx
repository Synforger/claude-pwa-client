// The entries of a tab's ⋯ menu about its accounts: one line saying the account it runs on and whether it is pinned
// there, and the choice of the account its child tabs start on. Switching and pinning are other entries
// (`AccountPin.jsx`). Shown, like those, only when two or more accounts are configured.
import { useT } from '../../i18n/t.js'
import { accountLabelOf } from './sessionAccounts.js'

/** The entries, with the separator above them. onSetChildAccount(tabId, accountId or null = as the tier says).
 *  A child tab has no choice for child tabs, since it opens none. `tierAccounts` = { child_forced } of the table: when the
 *  tier forces an account on the children, a different choice of the tab has no effect, and the menu says so. */
export function TabAccountMenuItems({ session, accounts, defaultAccountId, tierAccounts, onSetChildAccount }) {
  const t = useT()
  if (accounts.length <= 1) return null
  const account = accountLabelOf(session, accounts, defaultAccountId)
  const chosen = session.child_account || null
  const forced = tierAccounts?.child_forced || null
  const forcedName = accounts.find(a => a.id === forced)?.display_name || forced
  const choices = [
    { id: null, name: t('drawer.child_account.by_tier') },
    ...accounts.map(a => ({ id: a.id, name: a.display_name || a.id })),
  ]
  return (
    <>
      <div className="drawer-popup-sep" />
      <div className="drawer-popup-label" data-testid="session-account-now">
        {session.account_pinned === true
          ? t('drawer.tab_account.pinned', { account })
          : t('drawer.tab_account.unpinned', { account })}
      </div>
      {!session.child && (
        <>
          <div className="drawer-popup-label">{t('drawer.child_account.label')}</div>
          {choices.map(choice => (
            <button
              key={choice.id ?? ''}
              className={`drawer-popup-radio ${chosen === choice.id ? 'on' : ''}`}
              aria-pressed={chosen === choice.id}
              onClick={() => onSetChildAccount(session.id, choice.id)}
              data-testid={`session-child-account-${choice.id ?? 'tier'}`}
            >
              <span className="drawer-popup-check">{chosen === choice.id ? '✓' : ''}</span>
              {choice.name}
            </button>
          ))}
          {forced && chosen && chosen !== forced && (
            <div className="drawer-popup-label" data-testid="session-child-account-overridden">
              {t('drawer.child_account.overridden', { account: forcedName })}
            </div>
          )}
        </>
      )}
    </>
  )
}
