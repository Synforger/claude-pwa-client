// The Deck screen (the overlay `deck`, placed by DeckHost): it stands where an extension's page stands, under the chat's title band and
// over the input field, and a view that runs past it scrolls inside it. It has no bar of its own and no ✕: what it shows begins at its top edge, and it shuts when the Deck button of
// the top bar is pressed again (DeckButton), with Escape, and when another tab is chosen (sessions.js `selectTab`). The seats are on the left and the open seat's view on the right
// on a wide screen, the open seat's view and the seats as a band at the foot on a narrow one (an iPhone). While the page of a goal, a project or a milestone is open (pages/pageState.js, which the
// address follows) it stands where the seat's view stands, and a seat or the way at the head of the page goes back to a seat; the page of a book is the task seat itself.

import { useEffect, useRef, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { setOverlay } from '../../state/ui.js'
import { useEscape } from '../../_common/useEscape.js'
import { useIsWide } from '../../_common/useIsWide.js'
import './Deck.css'
import { FIRST_PANE } from './deckPanes.js'
import { getSnapshot, subscribe } from './deckState.js'
import { TURN_QUESTIONS, useSeats } from './seatState.js'
import DeckSheet from './DeckSheet.jsx'
import PaneNav from './PaneNav.jsx'
import { PANE_VIEWS } from './paneViews.js'
import PageHost from './pages/PageHost.jsx'
import { closePage, followHash, getSnapshot as getPage, subscribe as subscribePage } from './pages/pageState.js'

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
  const { page } = useSyncExternalStore(subscribePage, getPage)
  // The screen opens on the page its address names (the address keeps a page while the screen is shut, so a screen opened again stands on it), else on the first seat, whichever seat a list moved to.
  useEffect(() => followHash(), [])
  useEffect(() => () => choose({ pane: FIRST_PANE, turnView: TURN_QUESTIONS }), [choose])
  // The page of a book is the task seat, which stands over every book.
  const onBookPage = page?.kind === 'book'
  useEffect(() => { if (onBookPage) choose({ pane: 'tasks' }) }, [onBookPage, choose])
  const onRowPage = page !== null && !onBookPage
  const View = PANE_VIEWS[pane]
  const nav = <PaneNav active={pane} onPick={(id) => { closePage(); choose({ pane: id }) }} count={count ?? 0} band={!isWide} t={t} />

  return (
    <div className="deck-screen" ref={screenRef} data-testid="deck-screen">
      <div className={`deck-columns${isWide ? ' deck-columns-side' : ''}`}>
        {isWide && nav}
        <div className="deck-view">{onRowPage ? <PageHost /> : View && <View />}</div>
      </div>
      {!isWide && nav}
      <DeckSheet />
    </div>
  )
}
