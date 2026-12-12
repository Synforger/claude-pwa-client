// The Deck screen (the overlay `deck`): the seats on the left and the open seat's view on the right on a wide screen, the open
// seat's view and the seats as a band at the foot on a narrow one (an iPhone).

import { useRef, useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { setOverlay } from '../../state/ui.js'
import { useEscape } from '../../_common/useEscape.js'
import { useIsWide } from '../tickets/useIsWide.js'
import '../../_common/Modal.css'
import './Deck.css'
import { FIRST_PANE } from './deckPanes.js'
import { getSnapshot, subscribe } from './deckState.js'
import PaneNav from './PaneNav.jsx'
import { PANE_VIEWS } from './paneViews.js'

// From this width of the screen the seats stand in a column beside the view; below it they are a band at the foot.
const SIDE_BY_SIDE_PX = 720

export default function DeckScreen() {
  const t = useT()
  const [pane, setPane] = useState(FIRST_PANE)
  const { count } = useSyncExternalStore(subscribe, getSnapshot)
  const modalRef = useRef(null)
  const isWide = useIsWide(modalRef, SIDE_BY_SIDE_PX)
  const onClose = () => setOverlay('deck', false)
  useEscape(onClose)
  const View = PANE_VIEWS[pane]
  const nav = <PaneNav active={pane} onPick={setPane} count={count ?? 0} band={!isWide} t={t} />

  return (
    <div className="modal-overlay modal-overlay-preview deck-overlay" onClick={onClose} data-testid="deck-screen">
      <div className="modal deck-modal" ref={modalRef} onClick={(event) => event.stopPropagation()}>
        <div className="modal-header">
          <span className="modal-path deck-heading" data-testid="deck-heading">🗂️ {t('deck.title')}</span>
          <div className="modal-actions">
            <button className="modal-close" onClick={onClose} aria-label={t('common.close')} data-testid="deck-close">✕</button>
          </div>
        </div>
        <div className={`deck-columns${isWide ? ' deck-columns-side' : ''}`}>
          {isWide && nav}
          <div className="deck-view">{View && <View />}</div>
        </div>
        {!isWide && nav}
      </div>
    </div>
  )
}
