// The confirmation card of closing a tier: what the close takes (tabs, Deck's rows, the folder's destination), and the
// buttons. It shows while the store (`tierCloseStore.js`) holds a tab, in the same frame as the other confirmations.
import { useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { subscribe, getSnapshot, cancelTierClose, confirmTierClose } from './tierCloseStore.js'
import './TierCloseCard.css'

/** The card, or nothing while no tier is being closed. Mounted once, by the list. */
export function TierCloseCard() {
  const t = useT()
  const { phase, session, card, error } = useSyncExternalStore(subscribe, getSnapshot)
  if (phase === 'idle') return null
  const busy = phase === 'looking' || phase === 'closing'
  return (
    <div className="confirm-overlay" onClick={busy ? undefined : cancelTierClose} data-testid="tier-close-card">
      <div className="confirm-dialog tier-close-card" onClick={e => e.stopPropagation()}>
        <p className="confirm-text">{t('drawer.tier_close.title', { name: session.title })}</p>
        {phase === 'looking' && <p className="tier-close-note">{t('drawer.tier_close.looking')}</p>}
        {phase === 'closing' && <p className="tier-close-note">{t('drawer.tier_close.closing')}</p>}
        {phase === 'error' && <p className="tier-close-error" data-testid="tier-close-error">{error}</p>}
        {phase !== 'error' && card && (
          <dl className="tier-close-rows">
            <dt>{t('drawer.tier_close.tabs')}</dt><dd>{card.tabs}</dd>
            <dt>{t('drawer.tier_close.rows')}</dt><dd>{card.hidden}</dd>
            <dt>{t('drawer.tier_close.standing')}</dt><dd>{card.permanent}</dd>
            <dt>{t('drawer.tier_close.reassigned')}</dt><dd>{card.assigned_elsewhere.length}</dd>
            {card.stops_first > 0 && (<><dt>{t('drawer.tier_close.running')}</dt><dd>{card.stops_first}</dd></>)}
            {card.closed_below > 0 && (<><dt>{t('drawer.tier_close.below')}</dt><dd>{card.closed_below}</dd></>)}
            {card.move_skipped
              ? (<><dt>{t('drawer.tier_close.folder')}</dt><dd data-testid="tier-close-move-skipped">{t(`drawer.tier_close.move_skipped.${card.folder_state}`)}</dd></>)
              : (<><dt>{t('drawer.tier_close.destination')}</dt><dd className="tier-close-path">{card.destination}</dd></>)}
          </dl>
        )}
        {phase !== 'error' && card && <p className="tier-close-note">{t('drawer.tier_close.kept')}</p>}
        <div className="confirm-actions">
          <button onClick={cancelTierClose} disabled={busy} className="confirm-btn no">
            {t(phase === 'error' ? 'drawer.tier_close.dismiss' : 'drawer.tier_close.cancel')}
          </button>
          {phase !== 'error' && (
            <button onClick={confirmTierClose} disabled={phase !== 'ready'} className="confirm-btn yes" data-testid="tier-close-confirm">
              {t('drawer.tier_close.confirm')}
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
