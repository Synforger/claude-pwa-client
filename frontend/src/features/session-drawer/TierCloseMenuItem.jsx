// The entry "close the tier" of the ⋯ menu of a tab placed for a tier (`tier_tab`). It opens the confirmation card
// (`TierCloseCard.jsx`); nothing is closed by pressing it.
import { useT } from '../../i18n/t.js'
import { openTierClose } from './tierCloseStore.js'

/** The menu entry, with the separator above it; nothing for a tab that is not placed for a tier. `onOpen` closes the menu. */
export function TierCloseMenuItem({ session, onOpen }) {
  const t = useT()
  if (!session.tier_tab) return null
  return (
    <>
      <div className="drawer-popup-sep" />
      <button
        onClick={() => { onOpen?.(); openTierClose(session) }}
        data-testid="session-tier-close"
      >
        {t('drawer.tier_close.menu')}
      </button>
    </>
  )
}
