// The line under the title band of a conversation the operator was sent to from Deck ("to the conversation") while the claude of that tab is still
// being started: the screen moved at once, and a tab that slept long takes a minute or two to take input. When the start failed it says so, and that
// pressing again tries again. Nothing is drawn for a tab that is awake.

import { useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { getSnapshot, subscribe } from '../../state/sessions.js'
import { useTabWake } from './useTabWake.js'
import './TabWakingNote.css'

const getActiveId = () => getSnapshot().activeId

export default function TabWakingNote() {
  const t = useT()
  const sid = useSyncExternalStore(subscribe, getActiveId)
  const wake = useTabWake(sid)
  if (!wake) return null
  return (
    <p className={`deck-waking-note deck-waking-note-${wake}`} role="status" data-testid="tab-waking-note" data-wake={wake}>
      {t(wake === 'waking' ? 'deck.waking' : 'deck.wake_failed')}
    </p>
  )
}
