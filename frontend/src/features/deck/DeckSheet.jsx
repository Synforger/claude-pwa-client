// The sheet over the Deck screen, when one is open: the sheet of the row or of the event that was pressed (`sheetState.js`). Mounted by `DeckScreen.jsx`.

import { useSyncExternalStore } from 'react'
import EventSheet from './EventSheet.jsx'
import ItemSheet from './ItemSheet.jsx'
import { getSnapshot, subscribe } from './sheetState.js'

export default function DeckSheet() {
  const { target } = useSyncExternalStore(subscribe, getSnapshot)
  if (!target) return null
  // Opened on another row or event, the sheet starts again (the form is not carried over).
  if (target.kind === 'row') return <ItemSheet key={`${target.book}:${target.id}`} book={target.book} id={target.id} />
  return <EventSheet key={`${target.event.book ?? ''}:${target.event.id}`} event={target.event} />
}
