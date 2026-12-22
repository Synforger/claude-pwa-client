// The history of a row in its sheet (the way it came to be as it is): a line for each thing that happened, with the time and who did it, and among them the
// entries of the row's `log.md` (what happened, what was decided, the next step), marked as the log's. A row with no folder has no `log.md`: the work done on it is
// written under its own heading. Each of the two has the switch "Newest first ⇅" at its heading, and both start newest first. Used by `ItemSheet.jsx`.

import { inListOrder, useListOrder } from './listOrderState.js'
import OrderToggle from './OrderToggle.jsx'
import { noteLines, recordLines } from './recordLines.js'

/** What happened, what was decided and the next step of an entry of the work done, each with its word. */
function LogParts({ parts }) {
  return (
    <span className="deck-sheet-record-what deck-sheet-record-log">
      {parts.map((part) => (
        <span key={part.name} className="deck-sheet-record-part" data-part={part.name}>
          {part.label && <b>{part.label}</b>}
          {part.text}
        </span>
      ))}
    </span>
  )
}

/** The work done on a row with no folder. */
function SheetNotes({ notes, t }) {
  const order = useListOrder('sheet_notes')
  return (
    <section className="deck-sheet-record deck-sheet-notes" aria-label={t('deck.sheet_notes_title')} data-testid="deck-sheet-notes">
      <div className="deck-sheet-record-head"><h3>{t('deck.sheet_notes_title')}</h3><OrderToggle list="sheet_notes" t={t} /></div>
      <ol className="deck-sheet-record-lines">
        {inListOrder(notes, order, 'newest').map((line) => (
          <li key={line.id} data-testid="deck-sheet-note" data-source="log">
            <time>{line.time}</time>
            <span className="deck-sheet-record-who">{line.who}</span>
            <LogParts parts={line.parts} />
          </li>
        ))}
      </ol>
    </section>
  )
}

/** @param {{ item: object, record: ReturnType<typeof import('./useRecord.js').useRecord>, titleOf: (id: number | null) => string | null, t: Function }} props `record` is what `useRecord` read for the row (the sheet reads it once for this and for the deliverables) */
export default function SheetRecord({ item, record, titleOf, t }) {
  const { status, events, log, notes } = record
  const order = useListOrder('sheet_record')
  const lines = inListOrder(recordLines(events, { t, titleOf, log }), order, 'oldest')
  const worked = item.work_path ? [] : noteLines(notes, { t })
  return (
    <>
      {worked.length > 0 && <SheetNotes notes={worked} t={t} />}
      <section className="deck-sheet-record" aria-label={t('deck.sheet_record_title')} data-testid="deck-sheet-record">
        <div className="deck-sheet-record-head"><h3>{t('deck.sheet_record_title')}</h3><OrderToggle list="sheet_record" t={t} /></div>
        {status === 'loading' && <p className="dim">{t('deck.loading')}</p>}
        {status === 'failed' && <p className="deck-sheet-failed" role="alert" data-testid="deck-sheet-record-failed">{t('deck.sheet_record_failed')}</p>}
        {status === 'ready' && lines.length === 0 && <p className="dim">{t('deck.sheet_record_empty')}</p>}
        <ol className="deck-sheet-record-lines">
          {lines.map((line) => (
            <li key={line.id} data-testid="deck-sheet-record-line" data-source={line.source}>
              <time>{line.time}</time>
              <span className="deck-sheet-record-who">{line.who}</span>
              {line.source === 'log' ? <LogParts parts={line.parts} /> : <span className="deck-sheet-record-what">{line.what}</span>}
            </li>
          ))}
        </ol>
      </section>
    </>
  )
}
