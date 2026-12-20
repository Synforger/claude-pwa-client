// The switch between the seats of the Deck screen: a column on the left of a wide screen, a band at the foot of a narrow one.
// A seat with no view yet stands dim and cannot be pressed.

import { PANES } from './deckPanes.js'
import { PANE_VIEWS } from './paneViews.js'

export default function PaneNav({ active, onPick, count, band, t }) {
  return (
    <nav className={band ? 'deck-nav deck-nav-band' : 'deck-nav deck-nav-side'} aria-label={t('deck.nav_label')} data-testid="deck-nav">
      {PANES.map((pane) => {
        const isOpen = pane.id in PANE_VIEWS
        return (
          <button
            key={pane.id}
            type="button"
            className={`deck-nav-item${pane.id === active ? ' deck-nav-item-active' : ''}`}
            disabled={!isOpen}
            aria-current={pane.id === active ? 'page' : undefined}
            title={isOpen ? undefined : t('deck.pane_soon')}
            onClick={() => onPick(pane.id)}
            data-testid={`deck-nav-${pane.id}`}
          >
            <span className="deck-nav-glyph" aria-hidden="true">{pane.glyph}</span>
            <span className="deck-nav-label">{t(`deck.pane_${pane.id}`)}</span>
            {pane.id === 'your_turn' && count > 0 && <span className="deck-nav-count" data-testid="deck-nav-count">{count}</span>}
          </button>
        )
      })}
    </nav>
  )
}
