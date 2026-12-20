// The Deck screen or the extension a window has open over its chat, kept in that window alone (`windowOnlyGet`): a window
// that is read again (a new build) comes back to it, and a window opened new starts at the chat. Called by AppEffects.
//
// `extensionOpen` is one id for a page and for a band alike (which of the two it is the declaration of the extension says,
// and that is known only once the list of extensions has come), so the id is kept whichever it is.

import { windowOnlyGet, windowOnlySet } from '../../_common/storage.js'
import { setOverlay } from '../../state/ui.js'

const PAGE_KEY = 'cpc.window.page'

/** Open again what this window had open (the Deck screen, else the extension), when it kept one. */
export function restoreWindowPage() {
  const saved = windowOnlyGet(PAGE_KEY, null)
  if (!saved || typeof saved !== 'object') return
  if (saved.deck === true) setOverlay('deck', true)
  else if (typeof saved.extensionOpen === 'string' && saved.extensionOpen !== '') setOverlay('extensionOpen', saved.extensionOpen)
}

/** Keep what the window has open now (`overlays.deck`, `overlays.extensionOpen`), also that nothing is open. */
export function saveWindowPage({ deck, extensionOpen }) {
  windowOnlySet(PAGE_KEY, { deck: deck === true, extensionOpen: extensionOpen || null })
}
