// The sheet of an event of a calendar: what the calendar read gave of it, as text. An event is read only (a calendar is read, never written from here). Used by `DeckSheet.jsx`.

import { useT } from '../../i18n/t.js'
import { eventFields } from './eventFields.js'
import { labelOr } from './labelOr.js'
import SheetFields from './SheetFields.jsx'
import SheetFrame from './SheetFrame.jsx'

/** @param {{ event: Parameters<typeof eventFields>[0] }} props */
export default function EventSheet({ event }) {
  const t = useT()
  const title = event.title || t('deck.week_no_title')
  const fields = eventFields(event, { t, bookName: (book) => labelOr(t, `deck.book_${book}`, book) })
  const head = (
    <>
      <span className="deck-sheet-event-dot" style={event.color ? { background: event.color } : undefined} aria-hidden="true" />
      <strong className="deck-sheet-title" data-testid="deck-sheet-title">{title}</strong>
      <span className="deck-sheet-state">{t('deck.sheet_event')}</span>
    </>
  )
  return (
    <SheetFrame title={title} head={head} t={t}>
      <SheetFields fields={fields} t={t} />
      <p className="deck-note" data-testid="deck-sheet-event-note">{t('deck.sheet_event_note')}</p>
    </SheetFrame>
  )
}
