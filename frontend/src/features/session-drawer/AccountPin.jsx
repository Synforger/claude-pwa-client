// Pinning a tab to its account: the 📌 before the account label of a pinned tab, and the entry of the ⋯ menu that
// pins or unpins it. The backend never moves a pinned tab to its fallback account (`docs/reference/account-fallback.md`).
//
// Both appear only where the account label does: when two or more accounts are configured.
import { useT } from '../../i18n/t.js'

/** The 📌 of a pinned tab. */
export function AccountPinMark({ session, accountCount }) {
  const t = useT()
  if (accountCount <= 1 || session.account_pinned !== true) return null
  return (
    <span className="drawer-item-pin" title={t('drawer.account_pin.mark')} data-testid="session-account-pinned">📌</span>
  )
}

/** The menu entry that pins an unpinned tab and unpins a pinned one, with the separator above it. `unpinTo` = the name of the
 *  account the tab belongs to once unpinned, when that is not the one it runs on: the entry says it moves there.
 *  `pinTo` = the name of the account an unpinned tab belongs to while it runs on another: pinning it sends it back there. */
export function AccountPinMenuItem({ session, accountCount, unpinTo, pinTo, onSetPinned }) {
  const t = useT()
  if (accountCount <= 1 || !onSetPinned) return null
  const pinned = session.account_pinned === true
  return (
    <>
      <div className="drawer-popup-sep" />
      <button onClick={() => onSetPinned(session.id, !pinned)} data-testid="session-account-pin-toggle">
        {pinned ? t('drawer.account_pin.off') : t('drawer.account_pin.on')}
      </button>
      {!pinned && pinTo && (
        <div className="drawer-popup-label" data-testid="session-account-pin-to">
          {t('drawer.account_pin.pin_to', { account: pinTo })}
        </div>
      )}
      {pinned && unpinTo && (
        <div className="drawer-popup-label" data-testid="session-account-unpin-to">
          {t('drawer.account_pin.unpin_to', { account: unpinTo })}
        </div>
      )}
    </>
  )
}
