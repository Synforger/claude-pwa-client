// features/deck wiring entry.
//
// The Deck screen: opened from the top bar's Deck button (`deck`), shown by OverlayHost while `ui.overlays.deck` is set. The
// component is not imported statically (a lazy chunk; the contract test greps for it).

import { register as registerOverlay } from '../../core/overlayRegistry.js'

registerOverlay('deck', {
  dispatch: () => null,
  Component: () => import('./DeckScreen.jsx'),
})
