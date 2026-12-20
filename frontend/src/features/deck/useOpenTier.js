// The tier the open tab works in, for the screens that show the rows of that tier first. Null when no tab is open.

import { useMemo, useSyncExternalStore } from 'react'
import { getSnapshot, subscribe } from '../../state/sessions.js'
import { parseTierId, tabTierId } from './tierId.js'

/** @returns {import('./tierId.js').Tier | null} */
export function useOpenTier() {
  const { sessions, activeId } = useSyncExternalStore(subscribe, getSnapshot)
  return useMemo(() => parseTierId(tabTierId(sessions.find((session) => session.id === activeId))), [sessions, activeId])
}
