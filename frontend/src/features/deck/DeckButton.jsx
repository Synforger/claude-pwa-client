// The Deck button of the top bar: opens the Deck screen and shows how many rows wait for the operator ("your turn", from the
// `deck` channel). It is the one part of the feature that always stands, so it takes the channel in and registers the screen.

import { useSyncExternalStore } from 'react'
import { setOverlay } from '../../state/ui.js'
import { useT } from '../../i18n/t.js'
import { getSnapshot, subscribe } from './deckState.js'
import { useDeckChannel } from './useDeckChannel.js'
import './index.js'
import './DeckButton.css'

export default function DeckButton() {
  const t = useT()
  const { count } = useSyncExternalStore(subscribe, getSnapshot)
  useDeckChannel()
  const label = t('deck.button_label', { count: count ?? 0 })
  return (
    <button
      type="button"
      className="topbar-icon-btn deck-topbar-btn"
      onClick={() => setOverlay('deck', true)}
      aria-label={label}
      title={label}
      data-testid="deck-open-button"
    >
      🗂️
      {count > 0 && <span className="deck-topbar-count" data-testid="deck-count">{count}</span>}
    </button>
  )
}
