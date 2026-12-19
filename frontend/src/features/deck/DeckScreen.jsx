// The Deck screen (the overlay `deck`, placed by DeckHost): it stands where an extension's page stands, under the chat's title band and
// over the input field, and a view that runs past it scrolls inside it. The seats are on the left and the open seat's view on the right
// on a wide screen, the open seat's view and the seats as a band at the foot on a narrow one (an iPhone).

import { useEffect, useRef, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { setOverlay } from '../../state/ui.js'
import { useEscape } from '../../_common/useEscape.js'
import { useIsWide } from '../../_common/useIsWide.js'
import '../../_common/Modal.css'
import './Deck.css'
import { FIRST_PANE } from './deckPanes.js'
import { getSnapshot, subscribe } from './deckState.js'
import { TURN_QUESTIONS, useSeats } from './seatState.js'
import DeckSheet from './DeckSheet.jsx'
import PaneNav from './PaneNav.jsx'
import { PANE_VIEWS } from './paneViews.js'

// From this width of the screen the seats stand in a column beside the view; below it they are a band at the foot.
const SIDE_BY_SIDE_PX = 720

export default function DeckScreen() {
  const t = useT()
  const { pane, choose } = useSeats()
  const { count } = useSyncExternalStore(subscribe, getSnapshot)
  const screenRef = useRef(null)
  const isWide = useIsWide(screenRef, SIDE_BY_SIDE_PX)
  const onClose = () => setOverlay('deck', false)
  useEscape(onClose)
  // The screen opens again on the first seat, whichever seat a list moved to.
  useEffect(() => () => choose({ pane: FIRST_PANE, turnView: TURN_QUESTIONS }), [choose])
  const View = PANE_VIEWS[pane]
  const nav = <PaneNav active={pane} onPick={(id) => choose({ pane: id })} count={count ?? 0} band={!isWide} t={t} />

  return (
    <div className="deck-screen" ref={screenRef} data-testid="deck-screen">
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
      <DeckSheet />
    </div>
  )
}
