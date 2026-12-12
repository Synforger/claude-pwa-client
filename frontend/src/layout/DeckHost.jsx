// Where the Deck screen stands: Layout puts this right after the extension frame, so the screen takes the same place as an extension's
// page (under the chat's title band, over the input field). It draws nothing until `ui.overlays.deck` is set, and loads the screen's
// chunk when it is first opened.

import { Suspense, lazy, useSyncExternalStore } from 'react'
import { getSnapshot, subscribe } from '../state/ui.js'
import LazyBoundary from './LazyBoundary.jsx'

const DeckScreen = lazy(() => import('../features/deck/DeckScreen.jsx'))

const getDeckOpen = () => !!getSnapshot().overlays.deck

export default function DeckHost() {
  const open = useSyncExternalStore(subscribe, getDeckOpen)
  if (!open) return null
  return (
    <LazyBoundary>
      <Suspense fallback={null}>
        <DeckScreen />
      </Suspense>
    </LazyBoundary>
  )
}
