// The Deck button of the top bar: opens the Deck screen and shuts it again when it is pressed while the screen is open (it looks pressed, `aria-pressed`, for as long as it is open),
// and shows how many rows wait for the operator ("your turn", from the `deck` channel). It is the one part of the feature that always stands, so it takes the channel in.

import { useSyncExternalStore } from 'react'
import { getSnapshot as getUiSnapshot, setOverlay, subscribe as subscribeUi } from '../../state/ui.js'
import { useT } from '../../i18n/t.js'
import { getSnapshot, subscribe } from './deckState.js'
import { useDeckChannel } from './useDeckChannel.js'
import './DeckButton.css'

const getDeckOpen = () => !!getUiSnapshot().overlays.deck

export default function DeckButton() {
  const open = useSyncExternalStore(subscribeUi, getDeckOpen)
  const t = useT()
  const { count } = useSyncExternalStore(subscribe, getSnapshot)
  useDeckChannel()
  const label = t('deck.button_label', { count: count ?? 0 })
  return (
    <button
      type="button"
      className="topbar-icon-btn deck-topbar-btn"
      aria-pressed={open}
      onClick={() => setOverlay('deck', !open)}
      aria-label={label}
      title={label}
      data-testid="deck-open-button"
    >
      🗂️
      {count > 0 && <span className="deck-topbar-count" data-testid="deck-count">{count}</span>}
    </button>
  )
}
